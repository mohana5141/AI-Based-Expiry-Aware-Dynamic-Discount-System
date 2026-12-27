import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from typing import List, Dict, Any
from fastapi import HTTPException
from app.db.mongodb import mongo_manager
from app.schemas.schemas import CheckoutRequest, CartItemInput
from app.services.pricing_service import pricing_service
from app.services.safety_service import safety_service
from app.services.settings_service import settings_service


def _d(val: Any) -> Decimal:
    return Decimal(str(val))


def _q2(val: Decimal) -> float:
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class CheckoutService:
    """
    Handles POS cart validation and atomic checkout transactions using MongoDB:
      1. Independently validates batch existence, product status, live expiry timestamp,
         and safety-hold eligibility on the backend.
      2. Recalculates official dynamic discount and unit prices via PricingService (Decimal-safe).
      3. Supports idempotency keys to prevent duplicate checkout processing.
      4. Uses MongoDB multi-document transactions when supported (Atlas / Replica Set),
         and atomic conditional $inc ($gte guard) with compensatory rollback on standalone MongoDB.
      5. Records Sale, SaleItem lines, RL Decision Logs, and Stock Movements.
    """

    @staticmethod
    def validate_cart(items: List[CartItemInput]) -> Dict[str, Any]:
        db = mongo_manager.get_database()
        config = settings_service.get_typed_config(db)

        batch_requests: Dict[int, int] = {}
        for item in items:
            batch_requests[item.batch_id] = batch_requests.get(item.batch_id, 0) + item.quantity

        valid_items = []
        invalid_items = []
        regular_subtotal = Decimal("0.00")
        final_payable = Decimal("0.00")

        for batch_id, qty_req in batch_requests.items():
            batch = db["batches"].find_one({"batch_id": batch_id})
            if not batch:
                invalid_items.append({
                    "batch_id": batch_id,
                    "product_name": "Unknown Batch",
                    "batch_code": "N/A",
                    "requested_qty": qty_req,
                    "reason": f"Batch #{batch_id} no longer exists.",
                    "eligibility_status": "NOT_FOUND",
                })
                continue

            product = db["products"].find_one({"product_id": batch["product_id"]})
            if not product:
                invalid_items.append({
                    "batch_id": batch_id,
                    "product_name": "Unknown Product",
                    "batch_code": batch.get("batch_code", "N/A"),
                    "requested_qty": qty_req,
                    "reason": "Associated product not found.",
                    "eligibility_status": "NOT_FOUND",
                })
                continue

            eligibility = safety_service.evaluate_batch(
                batch=batch, product=product, config=config, db=db, record_events=True
            )
            if not eligibility["is_sellable"]:
                invalid_items.append({
                    "batch_id": batch_id,
                    "product_name": product["name"],
                    "batch_code": batch.get("batch_code", "N/A"),
                    "requested_qty": qty_req,
                    "reason": eligibility["restriction_reason"] or "Item is not eligible for sale.",
                    "eligibility_status": eligibility["eligibility_status"],
                })
                continue

            available_qty = int(batch.get("current_qty", 0))
            if qty_req > available_qty:
                invalid_items.append({
                    "batch_id": batch_id,
                    "product_name": product["name"],
                    "batch_code": batch.get("batch_code", "N/A"),
                    "requested_qty": qty_req,
                    "available_qty": available_qty,
                    "reason": f"Requested quantity ({qty_req}) exceeds available stock ({available_qty}).",
                    "eligibility_status": "INSUFFICIENT_STOCK",
                })
                continue

            pricing = pricing_service.recommend_discount(
                {"product": product, **batch}, db=db, record_decision=False
            )
            if not pricing["is_sellable"] or pricing["final_unit_price"] is None:
                invalid_items.append({
                    "batch_id": batch_id,
                    "product_name": product["name"],
                    "batch_code": batch.get("batch_code", "N/A"),
                    "requested_qty": qty_req,
                    "reason": pricing.get("safety_restriction") or "Pricing blocked by safety policy.",
                    "eligibility_status": pricing.get("eligibility_status", "SAFETY_HOLD"),
                })
                continue

            qty_dec = Decimal(qty_req)
            reg_unit = _d(pricing["regular_price"])
            final_unit = _d(pricing["final_unit_price"])
            disc_unit = reg_unit - final_unit
            line_regular = (reg_unit * qty_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_total = (final_unit * qty_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_savings = line_regular - line_total

            regular_subtotal += line_regular
            final_payable += line_total

            valid_items.append({
                "batch_id": batch_id,
                "product_id": int(product["product_id"]),
                "product_name": product["name"],
                "sku": product["sku"],
                "batch_code": batch.get("batch_code"),
                "quantity": qty_req,
                "available_qty": available_qty,
                "regular_unit_price": _q2(reg_unit),
                "recommended_discount_pct": pricing["recommended_discount_pct"],
                "discount_amount_per_unit": _q2(disc_unit),
                "final_unit_price": _q2(final_unit),
                "line_regular_total": _q2(line_regular),
                "line_savings": _q2(line_savings),
                "line_total": _q2(line_total),
                "remaining_shelf_life_text": eligibility["remaining_shelf_life_text"],
                "eligibility_status": eligibility["eligibility_status"],
                "policy_type": pricing["policy_type"],
                "policy_version": pricing["policy_version"],
                "explanation": pricing["explanation"],
            })

        total_savings = (regular_subtotal - final_payable).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "is_valid": len(invalid_items) == 0 and len(valid_items) > 0,
            "has_invalid_items": len(invalid_items) > 0,
            "valid_items": valid_items,
            "invalid_items": invalid_items,
            "regular_subtotal": _q2(regular_subtotal),
            "total_customer_savings": _q2(total_savings),
            "final_payable_amount": _q2(final_payable),
            "validated_at": datetime.now(timezone.utc).isoformat(),
        }

    @staticmethod
    def process_checkout(request: CheckoutRequest) -> Dict[str, Any]:
        if not request.items:
            raise HTTPException(status_code=400, detail="Cart is empty.")

        db = mongo_manager.get_database()

        # Idempotency check to prevent duplicate checkout processing
        if request.idempotency_key:
            existing_sale = db["sales"].find_one({"idempotency_key": request.idempotency_key})
            if existing_sale:
                return existing_sale

        # Consolidate items if multiple of same batch submitted
        batch_requests: Dict[int, int] = {}
        for item in request.items:
            batch_requests[item.batch_id] = batch_requests.get(item.batch_id, 0) + item.quantity

        supports_tx = False
        try:
            conn_info = mongo_manager.check_connection()
            supports_tx = conn_info.get("supports_transactions", False)
        except Exception:
            supports_tx = False

        if supports_tx and mongo_manager.client is not None:
            return CheckoutService._process_with_transaction(db, request, batch_requests)
        return CheckoutService._process_with_safe_atomic_fallback(db, request, batch_requests)

    @staticmethod
    def _validate_and_prepare(db, batch_requests: Dict[int, int]):
        """Independent backend safety, stock, and Decimal-safe price calculation."""
        config = settings_service.get_typed_config(db)
        prepared_lines = []
        batches_to_update = []
        pricing_logs_to_create = []
        stock_movements_to_create = []

        total_regular_amount = Decimal("0.00")
        total_sale_amount = Decimal("0.00")
        total_sale_cost = Decimal("0.00")
        total_sale_units = 0

        for batch_id, qty_requested in batch_requests.items():
            batch = db["batches"].find_one({"batch_id": batch_id})
            if not batch:
                raise HTTPException(status_code=404, detail=f"Batch {batch_id} not found.")

            product = db["products"].find_one({"product_id": batch["product_id"]})
            if not product:
                raise HTTPException(status_code=404, detail=f"Product for batch {batch_id} not found.")

            eligibility = safety_service.evaluate_batch(
                batch=batch, product=product, config=config, db=db, record_events=True
            )

            if not eligibility["is_sellable"]:
                status_tag = eligibility["eligibility_status"]
                if status_tag == "EXPIRED":
                    raise HTTPException(
                        status_code=400,
                        detail=f"Batch {batch.get('batch_code')} is expired ({eligibility['remaining_shelf_life_text']}) and cannot be sold.",
                    )
                if status_tag == "SAFETY_HOLD":
                    raise HTTPException(
                        status_code=400,
                        detail=f"Safety Hold: Batch {batch.get('batch_code')} ({product.get('name')}) is inside the final safety window ({eligibility['remaining_shelf_life_text']}) and is blocked from sale.",
                    )
                raise HTTPException(
                    status_code=400,
                    detail=eligibility["restriction_reason"] or f"Batch {batch.get('batch_code')} cannot be sold.",
                )

            current_qty = int(batch.get("current_qty", 0))
            if current_qty < qty_requested:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient inventory for {product.get('name')} (Batch {batch.get('batch_code')}). Available: {current_qty}, Requested: {qty_requested}.",
                )

            # Compute authoritative backend discount & final price
            pricing = pricing_service.recommend_discount(
                {"product": product, **batch},
                db=db,
                record_decision=False,
                context_label="CHECKOUT_EVENT",
            )
            if not pricing["is_sellable"] or pricing["final_unit_price"] is None:
                raise HTTPException(
                    status_code=400,
                    detail=pricing.get("safety_restriction") or "Item blocked by pricing safety policy.",
                )

            discount_pct = float(pricing["recommended_discount_pct"])
            base_unit_dec = _d(pricing["regular_price"])
            final_unit_dec = _d(pricing["final_unit_price"])
            unit_cost_dec = _d(product["cost_price"])
            qty_dec = Decimal(qty_requested)

            discount_amt_unit = base_unit_dec - final_unit_dec
            line_regular = (qty_dec * base_unit_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_total = (qty_dec * final_unit_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_cost = (qty_dec * unit_cost_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_profit = (line_total - line_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_savings = (line_regular - line_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            item_id = mongo_manager.get_next_sequence("item_id")
            line_item = {
                "item_id": item_id,
                "batch_id": batch_id,
                "batch_code": batch.get("batch_code"),
                "product_id": int(product["product_id"]),
                "product_name": product["name"],
                "sku": product["sku"],
                "quantity": qty_requested,
                "base_unit_price": _q2(base_unit_dec),
                "discount_pct": discount_pct,
                "discount_amount": _q2(discount_amt_unit),
                "final_unit_price": _q2(final_unit_dec),
                "unit_cost": _q2(unit_cost_dec),
                "line_regular_total": _q2(line_regular),
                "line_savings": _q2(line_savings),
                "line_total": _q2(line_total),
                "line_profit": _q2(line_profit),
                "policy_type": pricing["policy_type"],
                "policy_version": pricing["policy_version"],
            }
            prepared_lines.append(line_item)

            now_iso = datetime.now(timezone.utc).isoformat()
            log_id = mongo_manager.get_next_sequence("log_id")
            pricing_logs_to_create.append({
                "log_id": log_id,
                "batch_id": batch_id,
                "product_id": int(product["product_id"]),
                "product_name": product["name"],
                "sku": product["sku"],
                "batch_code": batch.get("batch_code"),
                "days_to_expiry": eligibility["days_until_expiry"],
                "remaining_hours": eligibility["remaining_hours"],
                "eligibility_status": eligibility["eligibility_status"],
                "stock_level": current_qty - qty_requested,
                "demand_scenario": "CHECKOUT_EVENT",
                "state_key": pricing["state_key"],
                "recommended_discount_pct": discount_pct,
                "base_price": _q2(base_unit_dec),
                "cost_price": _q2(unit_cost_dec),
                "final_price": _q2(final_unit_dec),
                "customer_savings": _q2(discount_amt_unit),
                "policy_type": pricing["policy_type"],
                "policy_version": pricing["policy_version"],
                "explanation": f"POS Checkout ({qty_requested} units @ {discount_pct}% off): {pricing['explanation']}",
                "timestamp": now_iso,
            })

            stock_movements_to_create.append({
                "batch_id": batch_id,
                "product_id": int(product["product_id"]),
                "movement_type": "POS_SALE",
                "qty_delta": -qty_requested,
                "qty_before": current_qty,
                "qty_after": current_qty - qty_requested,
                "note": f"Sold {qty_requested} units via POS checkout",
                "timestamp": now_iso,
            })

            batches_to_update.append({
                "batch_id": batch_id,
                "qty_to_deduct": qty_requested,
                "discount_pct": discount_pct,
            })

            total_regular_amount += line_regular
            total_sale_amount += line_total
            total_sale_cost += line_cost
            total_sale_units += qty_requested

        total_profit = (total_sale_amount - total_sale_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_savings = (total_regular_amount - total_sale_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return (
            prepared_lines,
            batches_to_update,
            pricing_logs_to_create,
            stock_movements_to_create,
            _q2(total_regular_amount),
            _q2(total_savings),
            _q2(total_sale_amount),
            _q2(total_sale_cost),
            _q2(total_profit),
            total_sale_units,
        )

    @staticmethod
    def _build_sale_doc(
        sale_id: int,
        request: CheckoutRequest,
        prepared_lines: List[Dict[str, Any]],
        total_regular_amount: float,
        total_customer_savings: float,
        total_sale_amount: float,
        total_sale_cost: float,
        total_sale_profit: float,
        total_sale_units: int,
    ) -> Dict[str, Any]:
        sale_code = f"TXN-{uuid.uuid4().hex[:8].upper()}"
        doc = {
            "sale_id": sale_id,
            "sale_code": sale_code,
            "total_regular_amount": total_regular_amount,
            "total_customer_savings": total_customer_savings,
            "total_amount": total_sale_amount,
            "total_cost": total_sale_cost,
            "total_profit": total_sale_profit,
            "total_items": total_sale_units,
            "payment_method": request.payment_method,
            "sold_at": datetime.now(timezone.utc).isoformat(),
            "items": prepared_lines,
        }
        if request.idempotency_key:
            doc["idempotency_key"] = request.idempotency_key
        return doc

    @staticmethod
    def _process_with_safe_atomic_fallback(db, request: CheckoutRequest, batch_requests: Dict[int, int]):
        """
        Standalone MongoDB concurrency-safe implementation using atomic $inc with $gte guard
        and compensatory rollback if any subsequent decrement fails.
        """
        (
            prepared_lines,
            batches_to_update,
            pricing_logs_to_create,
            stock_movements_to_create,
            total_regular_amount,
            total_customer_savings,
            total_sale_amount,
            total_sale_cost,
            total_sale_profit,
            total_sale_units,
        ) = CheckoutService._validate_and_prepare(db, batch_requests)

        decremented = []
        try:
            for b in batches_to_update:
                res = db["batches"].find_one_and_update(
                    {
                        "batch_id": b["batch_id"],
                        "current_qty": {"$gte": b["qty_to_deduct"]},
                        "status": "ACTIVE",
                    },
                    {
                        "$inc": {"current_qty": -b["qty_to_deduct"]},
                        "$set": {"current_discount_pct": b["discount_pct"]},
                    },
                )
                if not res:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Stock condition changed for batch {b['batch_id']}. Please refresh cart.",
                    )
                decremented.append(b)

            for b in batches_to_update:
                db["batches"].update_one(
                    {"batch_id": b["batch_id"], "current_qty": {"$lte": 0}},
                    {"$set": {"status": "SOLD_OUT", "current_qty": 0}},
                )

            sale_id = mongo_manager.get_next_sequence("sale_id")
            sale_doc = CheckoutService._build_sale_doc(
                sale_id,
                request,
                prepared_lines,
                total_regular_amount,
                total_customer_savings,
                total_sale_amount,
                total_sale_cost,
                total_sale_profit,
                total_sale_units,
            )
            db["sales"].insert_one(sale_doc)

            for item in prepared_lines:
                item["sale_id"] = sale_id
            if prepared_lines:
                db["sale_items"].insert_many(prepared_lines)
            if pricing_logs_to_create:
                db["rl_decision_logs"].insert_many(pricing_logs_to_create)
            if stock_movements_to_create:
                for mv in stock_movements_to_create:
                    mv["reference_id"] = sale_doc["sale_code"]
                db["stock_movements"].insert_many(stock_movements_to_create)

            return sale_doc

        except Exception as e:
            for b in decremented:
                db["batches"].update_one(
                    {"batch_id": b["batch_id"]},
                    {
                        "$inc": {"current_qty": b["qty_to_deduct"]},
                        "$set": {"status": "ACTIVE"},
                    },
                )
            if isinstance(e, HTTPException):
                raise e
            raise HTTPException(status_code=500, detail=f"Checkout transaction failed: {str(e)}")

    @staticmethod
    def _process_with_transaction(db, request: CheckoutRequest, batch_requests: Dict[int, int]):
        """Multi-document ACID transaction for MongoDB Atlas / Replica Sets."""
        with mongo_manager.client.start_session() as session:
            with session.start_transaction():
                try:
                    (
                        prepared_lines,
                        batches_to_update,
                        pricing_logs_to_create,
                        stock_movements_to_create,
                        total_regular_amount,
                        total_customer_savings,
                        total_sale_amount,
                        total_sale_cost,
                        total_sale_profit,
                        total_sale_units,
                    ) = CheckoutService._validate_and_prepare(db, batch_requests)

                    for b in batches_to_update:
                        res = db["batches"].find_one_and_update(
                            {
                                "batch_id": b["batch_id"],
                                "current_qty": {"$gte": b["qty_to_deduct"]},
                                "status": "ACTIVE",
                            },
                            {
                                "$inc": {"current_qty": -b["qty_to_deduct"]},
                                "$set": {"current_discount_pct": b["discount_pct"]},
                            },
                            session=session,
                        )
                        if not res:
                            raise HTTPException(
                                status_code=409,
                                detail=f"Stock condition changed for batch {b['batch_id']}. Please refresh cart.",
                            )
                        db["batches"].update_one(
                            {"batch_id": b["batch_id"], "current_qty": {"$lte": 0}},
                            {"$set": {"status": "SOLD_OUT", "current_qty": 0}},
                            session=session,
                        )

                    sale_id = mongo_manager.get_next_sequence("sale_id")
                    sale_doc = CheckoutService._build_sale_doc(
                        sale_id,
                        request,
                        prepared_lines,
                        total_regular_amount,
                        total_customer_savings,
                        total_sale_amount,
                        total_sale_cost,
                        total_sale_profit,
                        total_sale_units,
                    )
                    db["sales"].insert_one(sale_doc, session=session)

                    for item in prepared_lines:
                        item["sale_id"] = sale_id
                    if prepared_lines:
                        db["sale_items"].insert_many(prepared_lines, session=session)
                    if pricing_logs_to_create:
                        db["rl_decision_logs"].insert_many(pricing_logs_to_create, session=session)
                    if stock_movements_to_create:
                        for mv in stock_movements_to_create:
                            mv["reference_id"] = sale_doc["sale_code"]
                        db["stock_movements"].insert_many(stock_movements_to_create, session=session)

                    return sale_doc
                except HTTPException:
                    session.abort_transaction()
                    raise
                except Exception as e:
                    session.abort_transaction()
                    raise HTTPException(status_code=500, detail=f"Checkout transaction failed: {str(e)}")


checkout_service = CheckoutService()
