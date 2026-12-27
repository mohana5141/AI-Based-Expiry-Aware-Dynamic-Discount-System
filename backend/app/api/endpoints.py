import re
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from app.core.config import settings
from app.core.expiry import (
    resolve_expiry_timestamp,
    parse_date_value,
    parse_datetime_utc,
)
from app.db.mongodb import mongo_manager
from app.schemas.schemas import (
    ProductCreate, ProductUpdate, ProductResponse,
    BatchCreate, BatchUpdate, BatchDiscardRequest, BatchResponse,
    PricingRecommendation, CartValidateRequest, CheckoutRequest, SaleReceiptResponse,
    AnalyticsSummary, TimeseriesPoint, CategorySales, DiscountDistributionItem,
    AIStatusResponse, TrainRequest, SimulationComparisonResponse,
    HealthResponse, SettingsItem, AppearanceSettingsUpdate, PolicySettingsUpdate, SystemInfoResponse,
)
from app.services.pricing_service import pricing_service
from app.services.checkout_service import checkout_service
from app.services.analytics_service import analytics_service
from app.services.safety_service import safety_service
from app.services.settings_service import settings_service
from app.rl.environment import RetailExpiryEnv
from app.rl.agent import QLearningAgent
from app.rl.baseline import run_policy_simulation

api_router = APIRouter()

training_lock = False


def _parse_iso_dt(val: Any, fallback_now: bool = True) -> Optional[datetime]:
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    if isinstance(val, str):
        try:
            return parse_datetime_utc(val)
        except Exception:
            pass
    return datetime.now(timezone.utc) if fallback_now else None


def format_product(prod: dict) -> dict:
    return {
        "product_id": int(prod["product_id"]),
        "name": prod["name"],
        "sku": prod["sku"],
        "category": prod["category"],
        "base_price": float(prod["base_price"]),
        "cost_price": float(prod["cost_price"]),
        "market_reference_price": float(prod["market_reference_price"]) if prod.get("market_reference_price") is not None else None,
        "is_active": bool(prod.get("is_active", True)),
        "created_at": _parse_iso_dt(prod.get("created_at")),
        "updated_at": _parse_iso_dt(prod.get("updated_at"), fallback_now=False),
    }


def format_batch(
    batch: dict,
    product: Optional[dict] = None,
    config: Optional[Dict[str, Any]] = None,
    db=None,
    record_events: bool = False,
) -> dict:
    exp_date_obj = parse_date_value(batch["expiry_date"])
    mfg_raw = batch.get("manufacturing_date")
    mfg_date = parse_date_value(mfg_raw) if mfg_raw else None

    eligibility = safety_service.evaluate_batch(
        batch=batch,
        product=product,
        config=config,
        db=db,
        record_events=record_events,
    )
    pricing = pricing_service.recommend_discount(
        {"product": product, **batch} if product else batch,
        db=db,
        record_decision=False,
    )

    current_qty = int(batch.get("current_qty", 0))
    cost_price = Decimal(str(product.get("cost_price", 0.0))) if product else Decimal("0.00")
    exposure = float((cost_price * Decimal(current_qty)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    return {
        "batch_id": int(batch["batch_id"]),
        "product_id": int(batch["product_id"]),
        "batch_code": batch["batch_code"],
        "initial_qty": int(batch["initial_qty"]),
        "current_qty": current_qty,
        "manufacturing_date": mfg_date,
        "expiry_date": exp_date_obj,
        "expiry_time": eligibility["expiry_time"],
        "expiry_timestamp": _parse_iso_dt(eligibility["expiry_timestamp"]),
        "expiry_precision": eligibility["expiry_precision"],
        "store_timezone": eligibility["store_timezone"],
        "current_discount_pct": float(batch.get("current_discount_pct", 0.0)),
        "status": "EXPIRED" if eligibility["eligibility_status"] == "EXPIRED" and batch.get("status") == "ACTIVE" else batch.get("status", "ACTIVE"),
        "days_until_expiry": eligibility["days_until_expiry"],
        "remaining_hours": eligibility["remaining_hours"],
        "remaining_shelf_life_text": eligibility["remaining_shelf_life_text"],
        "urgency_band": eligibility["urgency_band"],
        "risk_level": eligibility["risk_level"],
        "eligibility_status": eligibility["eligibility_status"],
        "status_label": eligibility["status_label"],
        "is_sellable": eligibility["is_sellable"],
        "restriction_reason": eligibility["restriction_reason"],
        "recommended_discount_pct": pricing["recommended_discount_pct"],
        "inventory_exposure_cost": exposure,
        "created_at": _parse_iso_dt(batch.get("created_at")),
        "product": format_product(product) if product else None,
    }


def _format_sale(s: dict) -> dict:
    items = s.get("items", [])
    formatted_items = []
    computed_reg_total = 0.0
    for it in items:
        qty = int(it.get("quantity", 1))
        base_u = float(it.get("base_unit_price", 0.0))
        final_u = float(it.get("final_unit_price", 0.0))
        line_reg = float(it.get("line_regular_total", round(base_u * qty, 2)))
        line_tot = float(it.get("line_total", round(final_u * qty, 2)))
        line_sav = float(it.get("line_savings", round(max(0.0, line_reg - line_tot), 2)))
        disc_amt = float(it.get("discount_amount", round(max(0.0, base_u - final_u), 2)))
        computed_reg_total += line_reg

        formatted_items.append({
            "item_id": int(it.get("item_id", 0)),
            "batch_id": int(it.get("batch_id", 0)),
            "batch_code": it.get("batch_code"),
            "product_name": it.get("product_name", "Item"),
            "sku": it.get("sku"),
            "quantity": qty,
            "base_unit_price": base_u,
            "discount_pct": float(it.get("discount_pct", 0.0)),
            "discount_amount": disc_amt,
            "final_unit_price": final_u,
            "unit_cost": float(it.get("unit_cost", 0.0)),
            "line_regular_total": line_reg,
            "line_savings": line_sav,
            "line_total": line_tot,
            "line_profit": float(it.get("line_profit", 0.0)),
            "policy_type": it.get("policy_type"),
            "policy_version": it.get("policy_version"),
        })

    total_amount = float(s["total_amount"])
    total_reg = float(s.get("total_regular_amount", round(computed_reg_total, 2)))
    total_sav = float(s.get("total_customer_savings", round(max(0.0, total_reg - total_amount), 2)))

    return {
        "sale_id": int(s["sale_id"]),
        "sale_code": s["sale_code"],
        "total_regular_amount": total_reg,
        "total_customer_savings": total_sav,
        "total_amount": total_amount,
        "total_cost": float(s["total_cost"]),
        "total_profit": float(s["total_profit"]),
        "total_items": int(s["total_items"]),
        "payment_method": s.get("payment_method", "CASH"),
        "sold_at": _parse_iso_dt(s.get("sold_at")),
        "items": formatted_items,
    }


# ----------------- Health -----------------
@api_router.get("/health", response_model=HealthResponse)
def health_check():
    conn_info = mongo_manager.check_connection()
    agent = pricing_service.agent

    return HealthResponse(
        status="healthy" if conn_info["connected"] else "degraded",
        service=settings.PROJECT_NAME,
        database_connected=conn_info["connected"],
        database_name=conn_info["database"],
        database_provider="MongoDB",
        environment_type=conn_info["environment"],
        database_ping_ms=conn_info["ping_ms"],
        supports_transactions=conn_info.get("supports_transactions", False),
        model_loaded=pricing_service.is_model_loaded,
        model_version=agent.policy_version if pricing_service.is_model_loaded else "fallback-1.0",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


# ----------------- Products Endpoints -----------------
@api_router.get("/products", response_model=List[ProductResponse])
def get_products(
    search: Optional[str] = None,
    category: Optional[str] = None,
    active_only: bool = False,
):
    db = mongo_manager.get_database()
    query: Dict[str, Any] = {}
    if active_only:
        query["is_active"] = True
    if category:
        query["category"] = {"$regex": f"^{re.escape(category)}$", "$options": "i"}
    if search:
        search_regex = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"name": search_regex}, {"sku": search_regex}, {"category": search_regex}]

    products = list(db["products"].find(query).sort("name", 1))
    return [format_product(p) for p in products]


@api_router.post("/products", response_model=ProductResponse, status_code=201)
def create_product(product_in: ProductCreate):
    db = mongo_manager.get_database()
    existing = db["products"].find_one({"sku": product_in.sku})
    if existing:
        raise HTTPException(status_code=400, detail=f"Product with SKU '{product_in.sku}' already exists.")

    product_id = mongo_manager.get_next_sequence("product_id")
    now = datetime.now(timezone.utc)

    doc = {
        "product_id": product_id,
        "name": product_in.name,
        "sku": product_in.sku,
        "category": product_in.category,
        "base_price": round(product_in.base_price, 2),
        "cost_price": round(product_in.cost_price, 2),
        "market_reference_price": round(product_in.market_reference_price, 2) if product_in.market_reference_price is not None else None,
        "is_active": product_in.is_active,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }
    db["products"].insert_one(doc)
    return format_product(doc)


@api_router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: int):
    db = mongo_manager.get_database()
    prod = db["products"].find_one({"product_id": product_id})
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found.")
    return format_product(prod)


@api_router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(product_id: int, product_in: ProductUpdate):
    db = mongo_manager.get_database()
    prod = db["products"].find_one({"product_id": product_id})
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found.")

    update_data = product_in.model_dump(exclude_unset=True)
    if not update_data:
        return format_product(prod)

    if "sku" in update_data and update_data["sku"] != prod["sku"]:
        conflict = db["products"].find_one({"sku": update_data["sku"], "product_id": {"$ne": product_id}})
        if conflict:
            raise HTTPException(status_code=400, detail=f"Product with SKU '{update_data['sku']}' already exists.")

    next_base = update_data.get("base_price", prod["base_price"])
    next_cost = update_data.get("cost_price", prod["cost_price"])
    if next_cost > next_base:
        raise HTTPException(status_code=400, detail="cost_price cannot be greater than base_price.")

    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    db["products"].update_one({"product_id": product_id}, {"$set": update_data})
    updated_prod = db["products"].find_one({"product_id": product_id})
    return format_product(updated_prod)


# ----------------- Batches & Safety Endpoints -----------------
@api_router.get("/batches", response_model=List[BatchResponse])
def get_batches(
    status: Optional[str] = None,
    product_id: Optional[int] = None,
    search: Optional[str] = None,
):
    db = mongo_manager.get_database()
    config = settings_service.get_typed_config(db)
    query: Dict[str, Any] = {}
    if product_id:
        query["product_id"] = product_id
    if status:
        query["status"] = status

    batches = list(db["batches"].find(query).sort("expiry_date", 1))
    products = list(db["products"].find({}))
    product_map = {p["product_id"]: p for p in products}

    formatted = [format_batch(b, product_map.get(b.get("product_id")), config=config, db=db) for b in batches]
    if search:
        q = search.lower()
        formatted = [
            b for b in formatted
            if q in b["batch_code"].lower()
            or (b["product"] and (q in b["product"]["name"].lower() or q in b["product"]["sku"].lower()))
        ]
    return formatted


@api_router.post("/batches", response_model=BatchResponse, status_code=201)
def create_batch(batch_in: BatchCreate):
    db = mongo_manager.get_database()
    prod = db["products"].find_one({"product_id": batch_in.product_id})
    if not prod:
        raise HTTPException(status_code=404, detail=f"Product {batch_in.product_id} not found.")

    config = settings_service.get_typed_config(db)
    store_tz = batch_in.store_timezone or config.get("store_timezone", "Asia/Kolkata")
    default_time = config.get("default_date_only_expiry_time", "23:59:59")

    exp_utc, precision, exp_date_obj, exp_time_str = resolve_expiry_timestamp(
        expiry_date=batch_in.expiry_date,
        expiry_time=batch_in.expiry_time,
        expiry_timestamp=batch_in.expiry_timestamp,
        store_timezone=store_tz,
        default_date_only_time=default_time,
    )

    batch_id = mongo_manager.get_next_sequence("batch_id")
    now_iso = datetime.now(timezone.utc).isoformat()
    curr_qty = batch_in.current_qty if batch_in.current_qty is not None else batch_in.initial_qty

    doc = {
        "batch_id": batch_id,
        "product_id": batch_in.product_id,
        "batch_code": batch_in.batch_code,
        "initial_qty": batch_in.initial_qty,
        "current_qty": curr_qty,
        "manufacturing_date": batch_in.manufacturing_date.isoformat() if batch_in.manufacturing_date else None,
        "expiry_date": exp_date_obj.isoformat(),
        "expiry_time": exp_time_str,
        "expiry_timestamp": exp_utc.isoformat(),
        "expiry_precision": precision,
        "store_timezone": store_tz,
        "current_discount_pct": 0.0,
        "status": "ACTIVE" if curr_qty > 0 else "SOLD_OUT",
        "created_at": now_iso,
    }
    db["batches"].insert_one(doc)
    db["stock_movements"].insert_one({
        "batch_id": batch_id,
        "product_id": batch_in.product_id,
        "movement_type": "INBOUND_DELIVERY",
        "qty_delta": curr_qty,
        "qty_before": 0,
        "qty_after": curr_qty,
        "note": f"Batch {batch_in.batch_code} registered",
        "timestamp": now_iso,
    })
    return format_batch(doc, prod, config=config, db=db)


@api_router.get("/batches/expiring", response_model=List[BatchResponse])
def get_expiring_batches(
    max_days: int = Query(5, description="Lookahead window in days"),
):
    db = mongo_manager.get_database()
    config = settings_service.get_typed_config(db)
    batches = list(db["batches"].find({"status": "ACTIVE", "current_qty": {"$gt": 0}}).sort("expiry_date", 1))
    products = list(db["products"].find({}))
    product_map = {p["product_id"]: p for p in products}

    results = []
    for b in batches:
        fb = format_batch(b, product_map.get(b.get("product_id")), config=config, db=db)
        if 0 <= fb["days_until_expiry"] <= max_days:
            results.append(fb)
    return results


@api_router.get("/expiry/radar", response_model=List[BatchResponse])
def get_expiry_radar(
    product_id: Optional[int] = None,
    category: Optional[str] = None,
    risk_level: Optional[str] = None,
    sale_eligibility: Optional[str] = None,
    max_hours: Optional[float] = None,
    expiry_date: Optional[date] = None,
    search: Optional[str] = None,
):
    """Real-time Expiry Radar with live safety evaluation and multi-criteria filtering."""
    db = mongo_manager.get_database()
    config = settings_service.get_typed_config(db)
    query: Dict[str, Any] = {}
    if product_id is not None:
        query["product_id"] = product_id

    batches = list(db["batches"].find(query).sort("expiry_date", 1))
    products = list(db["products"].find({}))
    product_map = {p["product_id"]: p for p in products}

    results = []
    for b in batches:
        prod = product_map.get(b.get("product_id"))
        fb = format_batch(b, prod, config=config, db=db, record_events=True)

        if category and (not prod or prod.get("category", "").lower() != category.lower()):
            continue
        if risk_level and fb["risk_level"].upper() != risk_level.upper():
            continue
        if sale_eligibility:
            se = sale_eligibility.upper()
            if se == "ELIGIBLE" and not fb["is_sellable"]:
                continue
            elif se == "BLOCKED" and fb["is_sellable"]:
                continue
            elif se not in ("ELIGIBLE", "BLOCKED") and fb["eligibility_status"] != se:
                continue
        if max_hours is not None and fb["remaining_hours"] > max_hours:
            continue
        if expiry_date is not None and fb["expiry_date"] != expiry_date:
            continue
        if search:
            q = search.lower()
            if not (
                q in fb["batch_code"].lower()
                or (prod and (q in prod["name"].lower() or q in prod["sku"].lower() or q in prod["category"].lower()))
            ):
                continue
        results.append(fb)

    results.sort(key=lambda x: x["remaining_hours"])
    return results


@api_router.get("/batches/{batch_id}", response_model=BatchResponse)
def get_batch(batch_id: int):
    db = mongo_manager.get_database()
    batch = db["batches"].find_one({"batch_id": batch_id})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    prod = db["products"].find_one({"product_id": batch["product_id"]})
    config = settings_service.get_typed_config(db)
    return format_batch(batch, prod, config=config, db=db)


@api_router.get("/batches/{batch_id}/eligibility")
def get_batch_eligibility(batch_id: int):
    db = mongo_manager.get_database()
    batch = db["batches"].find_one({"batch_id": batch_id})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    prod = db["products"].find_one({"product_id": batch["product_id"]})
    config = settings_service.get_typed_config(db)
    return safety_service.evaluate_batch(batch=batch, product=prod, config=config, db=db, record_events=True)


@api_router.get("/batches/{batch_id}/history")
def get_batch_history(batch_id: int):
    db = mongo_manager.get_database()
    batch = db["batches"].find_one({"batch_id": batch_id})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    prod = db["products"].find_one({"product_id": batch["product_id"]})
    config = settings_service.get_typed_config(db)

    expiry_events = list(db["expiry_events"].find({"batch_id": batch_id}).sort("recorded_at", -1).limit(50))
    pricing_logs = list(db["rl_decision_logs"].find({"batch_id": batch_id}).sort("timestamp", -1).limit(50))
    movements = list(db["stock_movements"].find({"batch_id": batch_id}).sort("timestamp", -1).limit(50))
    waste_records = list(db["waste_records"].find({"batch_id": batch_id}).sort("created_at", -1).limit(20))

    for col_list in (expiry_events, pricing_logs, movements, waste_records):
        for item in col_list:
            item.pop("_id", None)

    return {
        "batch": format_batch(batch, prod, config=config, db=db),
        "expiry_events": expiry_events,
        "pricing_decisions": pricing_logs,
        "stock_movements": movements,
        "waste_records": waste_records,
    }


@api_router.post("/batches/{batch_id}/discard")
def discard_batch_waste(batch_id: int, req: BatchDiscardRequest):
    """Records actual discarded inventory in `waste_records` and updates batch stock/status."""
    db = mongo_manager.get_database()
    batch = db["batches"].find_one({"batch_id": batch_id})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    prod = db["products"].find_one({"product_id": batch["product_id"]})
    if not prod:
        raise HTTPException(status_code=404, detail="Associated product not found.")

    curr_qty = int(batch.get("current_qty", 0))
    if curr_qty <= 0:
        raise HTTPException(status_code=400, detail="Batch has 0 units available to discard.")

    discard_qty = req.discard_qty if req.discard_qty is not None else curr_qty
    if discard_qty > curr_qty:
        raise HTTPException(status_code=400, detail=f"Cannot discard {discard_qty} units; only {curr_qty} in batch.")

    remaining_qty = curr_qty - discard_qty
    next_status = "DISCARDED" if remaining_qty == 0 else batch.get("status", "ACTIVE")
    now_iso = datetime.now(timezone.utc).isoformat()
    waste_cost = float((Decimal(str(prod["cost_price"])) * Decimal(discard_qty)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    db["batches"].update_one(
        {"batch_id": batch_id},
        {"$set": {"current_qty": remaining_qty, "status": next_status}},
    )

    waste_id = mongo_manager.get_next_sequence("waste_id")
    waste_doc = {
        "waste_id": waste_id,
        "batch_id": batch_id,
        "batch_code": batch["batch_code"],
        "product_id": prod["product_id"],
        "product_name": prod["name"],
        "category": prod["category"],
        "discarded_qty": discard_qty,
        "unit_cost": float(prod["cost_price"]),
        "waste_cost": waste_cost,
        "reason": req.reason,
        "created_at": now_iso,
    }
    db["waste_records"].insert_one(waste_doc)
    db["stock_movements"].insert_one({
        "batch_id": batch_id,
        "product_id": prod["product_id"],
        "movement_type": "WASTE_DISCARD",
        "qty_delta": -discard_qty,
        "qty_before": curr_qty,
        "qty_after": remaining_qty,
        "note": f"Discarded {discard_qty} units: {req.reason}",
        "timestamp": now_iso,
    })

    waste_doc.pop("_id", None)
    return waste_doc


@api_router.patch("/batches/{batch_id}", response_model=BatchResponse)
def update_batch(batch_id: int, batch_in: BatchUpdate):
    db = mongo_manager.get_database()
    batch = db["batches"].find_one({"batch_id": batch_id})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")

    update_data = batch_in.model_dump(exclude_unset=True)
    if "status" in update_data and hasattr(update_data["status"], "value"):
        update_data["status"] = update_data["status"].value

    config = settings_service.get_typed_config(db)
    if any(k in update_data for k in ("expiry_date", "expiry_time", "expiry_timestamp")):
        exp_utc, precision, exp_date_obj, exp_time_str = resolve_expiry_timestamp(
            expiry_date=update_data.get("expiry_date", batch["expiry_date"]),
            expiry_time=update_data.get("expiry_time", batch.get("expiry_time")),
            expiry_timestamp=update_data.get("expiry_timestamp"),
            store_timezone=batch.get("store_timezone") or config["store_timezone"],
            default_date_only_time=config["default_date_only_expiry_time"],
        )
        update_data["expiry_date"] = exp_date_obj.isoformat()
        update_data["expiry_time"] = exp_time_str
        update_data["expiry_timestamp"] = exp_utc.isoformat()
        update_data["expiry_precision"] = precision

    if update_data:
        db["batches"].update_one({"batch_id": batch_id}, {"$set": update_data})

    updated = db["batches"].find_one({"batch_id": batch_id})
    prod = db["products"].find_one({"product_id": updated["product_id"]})
    return format_batch(updated, prod, config=config, db=db)


# ----------------- Dynamic Pricing Endpoints -----------------
def _get_pricing_for_batch(batch_id: int, log_decision: bool = False) -> PricingRecommendation:
    db = mongo_manager.get_database()
    batch = db["batches"].find_one({"batch_id": batch_id})
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    prod = db["products"].find_one({"product_id": batch["product_id"]})
    if not prod:
        raise HTTPException(status_code=404, detail="Associated product not found.")

    decision = pricing_service.recommend_discount(
        {"product": prod, **batch},
        db=db,
        record_decision=log_decision,
        context_label="PRICING_API_LOOKUP",
    )
    return PricingRecommendation(**decision)


@api_router.get("/price/{batch_id}", response_model=PricingRecommendation)
def get_recommended_price(batch_id: int, record_log: bool = False):
    return _get_pricing_for_batch(batch_id, log_decision=record_log)


@api_router.get("/pricing/batches/{batch_id}", response_model=PricingRecommendation)
def get_batch_pricing_decision(batch_id: int, record_log: bool = True):
    return _get_pricing_for_batch(batch_id, log_decision=record_log)


@api_router.get("/pricing/decisions")
def get_pricing_decisions(limit: int = Query(100, ge=1, le=500), policy_type: Optional[str] = None):
    db = mongo_manager.get_database()
    query: Dict[str, Any] = {}
    if policy_type:
        query["policy_type"] = policy_type
    logs = list(db["rl_decision_logs"].find(query).sort("timestamp", -1).limit(limit))
    for log in logs:
        log.pop("_id", None)
    return logs


# ----------------- POS Cart Validation & Checkout -----------------
@api_router.post("/pos/cart/validate")
def validate_pos_cart(request: CartValidateRequest):
    return checkout_service.validate_cart(request.items)


@api_router.post("/checkout", response_model=SaleReceiptResponse)
def checkout(request: CheckoutRequest):
    sale_doc = checkout_service.process_checkout(request)
    return _format_sale(sale_doc)


@api_router.post("/pos/checkout", response_model=SaleReceiptResponse)
def pos_checkout(request: CheckoutRequest):
    sale_doc = checkout_service.process_checkout(request)
    return _format_sale(sale_doc)


@api_router.get("/sales", response_model=List[SaleReceiptResponse])
def get_sales(
    limit: int = 50,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    db = mongo_manager.get_database()
    sales = list(db["sales"].find({}).sort("sold_at", -1))
    if start_date is not None or end_date is not None:
        filtered = []
        for s in sales:
            try:
                sd = parse_date_value(s.get("sold_at"))
            except Exception:
                continue
            if start_date and sd < start_date:
                continue
            if end_date and sd > end_date:
                continue
            filtered.append(s)
        sales = filtered
    return [_format_sale(s) for s in sales[:limit]]


# ----------------- Analytics Endpoints -----------------
@api_router.get("/analytics/summary", response_model=AnalyticsSummary)
def get_analytics_summary(start_date: Optional[date] = None, end_date: Optional[date] = None):
    return analytics_service.get_overview(start_date=start_date, end_date=end_date)


@api_router.get("/analytics/overview", response_model=AnalyticsSummary)
def get_analytics_overview(start_date: Optional[date] = None, end_date: Optional[date] = None):
    return analytics_service.get_overview(start_date=start_date, end_date=end_date)


@api_router.get("/analytics/timeseries", response_model=List[TimeseriesPoint])
def get_analytics_timeseries(start_date: Optional[date] = None, end_date: Optional[date] = None):
    return analytics_service.get_timeseries(start_date=start_date, end_date=end_date)


@api_router.get("/analytics/categories", response_model=List[CategorySales])
def get_analytics_categories(start_date: Optional[date] = None, end_date: Optional[date] = None):
    return analytics_service.get_category_distribution(start_date=start_date, end_date=end_date)


@api_router.get("/analytics/discounts", response_model=List[DiscountDistributionItem])
def get_analytics_discounts(start_date: Optional[date] = None, end_date: Optional[date] = None):
    return analytics_service.get_discount_distribution(start_date=start_date, end_date=end_date)


@api_router.get("/analytics/expiry")
def get_analytics_expiry():
    return analytics_service.get_expiry_analytics()


@api_router.get("/analytics/profit")
def get_analytics_profit(start_date: Optional[date] = None, end_date: Optional[date] = None):
    return {
        "overview": analytics_service.get_overview(start_date=start_date, end_date=end_date),
        "timeseries": analytics_service.get_timeseries(start_date=start_date, end_date=end_date),
        "categories": analytics_service.get_category_distribution(start_date=start_date, end_date=end_date),
        "discounts": analytics_service.get_discount_distribution(start_date=start_date, end_date=end_date),
    }


# ----------------- AI / RL Management -----------------
@api_router.get("/ai/status", response_model=AIStatusResponse)
def get_ai_status():
    agent = pricing_service.agent
    db = mongo_manager.get_database()
    meta = db["model_metadata"].find_one({"version": agent.policy_version}, sort=[("trained_at", -1)])
    last_trained = meta.get("trained_at") if meta else agent.last_trained

    return AIStatusResponse(
        model_loaded=pricing_service.is_model_loaded,
        policy_type="RL_Q_LEARNING" if pricing_service.is_model_loaded else "FIXED_RULE_FALLBACK",
        policy_version=agent.policy_version,
        state_count=len(agent.q_table),
        allowed_actions=[a * 100 for a in RetailExpiryEnv.ACTIONS],
        model_path="trained_policy.json (Local Persistent Policy)",
        last_trained=last_trained,
        training_summary=agent.training_summary or {},
    )


def _train_worker(req: TrainRequest):
    global training_lock
    try:
        env = RetailExpiryEnv(seed=req.seed)
        agent = QLearningAgent(
            learning_rate=req.learning_rate,
            discount_factor=req.discount_factor,
            epsilon=req.epsilon,
            epsilon_decay=req.epsilon_decay,
            seed=req.seed,
        )

        rewards_history = []
        for _ in range(req.episodes):
            state = env.reset(stock=int(env.rng.integers(15, 45)), days=int(env.rng.integers(3, 10)))
            total_ep_reward = 0.0
            done = False
            while not done:
                action = agent.choose_action(state, explore=True)
                next_state, reward, done, _ = env.step(action)
                agent.update(state, action, reward, next_state, done)
                total_ep_reward += reward
                state = next_state
            agent.decay_epsilon()
            rewards_history.append(round(total_ep_reward, 2))

        completed_at = datetime.now(timezone.utc).isoformat()
        avg_last = round(float(sum(rewards_history[-50:]) / 50.0), 2) if len(rewards_history) >= 50 else 0.0
        summary = {
            "episodes": req.episodes,
            "final_epsilon": round(agent.epsilon, 4),
            "states_learned": len(agent.q_table),
            "avg_reward_last_50": avg_last,
            "completed_at": completed_at,
            "seed": req.seed,
        }
        agent.save_policy(settings.RL_MODEL_PATH, summary)

        db = mongo_manager.get_database()
        db["model_metadata"].update_one(
            {"version": agent.policy_version},
            {
                "$set": {
                    "version": agent.policy_version,
                    "learning_rate": req.learning_rate,
                    "discount_factor": req.discount_factor,
                    "episodes": req.episodes,
                    "final_epsilon": round(agent.epsilon, 4),
                    "states_learned": len(agent.q_table),
                    "actions": [0.0, 0.15, 0.3, 0.5, 0.75],
                    "avg_reward_last_50": avg_last,
                    "trained_at": completed_at,
                }
            },
            upsert=True,
        )

        pricing_service.load_model()
        pricing_service.agent.last_trained = completed_at
    finally:
        training_lock = False


@api_router.post("/ai/train")
def train_rl_policy(req: TrainRequest, background_tasks: BackgroundTasks):
    global training_lock
    if training_lock:
        raise HTTPException(status_code=409, detail="A training run is already in progress.")
    training_lock = True
    background_tasks.add_task(_train_worker, req)
    return {
        "status": "training_started",
        "message": f"Training job with {req.episodes} episodes queued in background.",
        "config": req.model_dump(),
    }


def _build_simulation_comparison(episodes: int = 100, seed: int = 42) -> Dict[str, Any]:
    rl_agent = pricing_service.agent if pricing_service.is_model_loaded else None
    rl_res = run_policy_simulation(policy_type="RL", rl_agent=rl_agent, num_episodes=episodes, seed=seed)
    baseline_res = run_policy_simulation(policy_type="BASELINE", rl_agent=None, num_episodes=episodes, seed=seed)

    base_profit = baseline_res["contribution_profit"]
    rl_profit = rl_res["contribution_profit"]
    if base_profit != 0:
        rel_profit_pct = round(((rl_profit - base_profit) / abs(base_profit)) * 100.0, 2)
    else:
        rel_profit_pct = 0.0

    base_waste = baseline_res["total_wastage_units"]
    rl_waste = rl_res["total_wastage_units"]
    if base_waste > 0:
        waste_red_pct = round(((base_waste - rl_waste) / base_waste) * 100.0, 2)
    else:
        waste_red_pct = 0.0

    if rl_profit > base_profit and rl_waste <= base_waste:
        verdict = (
            f"Under identical synthetic demand (seed={seed}, {episodes} episodes), the RL Q-Learning policy "
            f"achieved higher contribution profit ({rl_profit:.2f} vs {base_profit:.2f}, {rel_profit_pct:+.1f}%) "
            f"and reduced unsold waste by {base_waste - rl_waste} units ({waste_red_pct:+.1f}%)."
        )
    elif rl_profit >= base_profit:
        verdict = (
            f"Under synthetic demand (seed={seed}, {episodes} episodes), RL contribution profit was {rl_profit:.2f} "
            f"vs baseline {base_profit:.2f} ({rel_profit_pct:+.1f}%), with {rl_waste} unsold units vs {base_waste} baseline."
        )
    else:
        verdict = (
            f"Under synthetic demand (seed={seed}, {episodes} episodes), the fixed-rule baseline outperformed RL on profit "
            f"({base_profit:.2f} vs {rl_profit:.2f}). Retraining or tuning hyperparameters is recommended."
        )

    return {
        "simulation_episodes": episodes,
        "comparison_seed": seed,
        "scenarios_evaluated": episodes * 7,
        "simulation_disclaimer": "Controlled synthetic simulation using stochastic Poisson footfall and Binomial purchase elasticity; both policies obey identical safety-blocking and cost-floor constraints.",
        "rl_agent": rl_res,
        "baseline_rule": baseline_res,
        "waste_reduction_pct": waste_red_pct,
        "relative_profit_improvement_pct": rel_profit_pct,
        "summary_verdict": verdict,
    }


@api_router.get("/ai/simulation-comparison", response_model=SimulationComparisonResponse)
def compare_simulation(episodes: int = 100, seed: int = 42):
    return _build_simulation_comparison(episodes=episodes, seed=seed)


@api_router.get("/rl/performance")
def get_rl_performance(episodes: int = 100, seed: int = 42):
    db = mongo_manager.get_database()
    status = get_ai_status()
    comparison = _build_simulation_comparison(episodes=episodes, seed=seed)
    metadata_history = list(db["model_metadata"].find({}).sort("trained_at", -1).limit(10))
    for m in metadata_history:
        m.pop("_id", None)

    agent = pricing_service.agent
    q_table_preview = [
        {
            "state": k,
            "q_values": v,
            "best_discount_pct": int(RetailExpiryEnv.ACTIONS[v.index(max(v))] * 100) if v else 0,
        }
        for k, v in sorted(agent.q_table.items())
    ]

    return {
        "status": status.model_dump(),
        "comparison": comparison,
        "q_table": q_table_preview,
        "metadata_history": metadata_history,
    }


# ----------------- Settings, Notifications & System Endpoints -----------------
@api_router.get("/settings", response_model=List[SettingsItem])
def get_settings():
    db = mongo_manager.get_database()
    return settings_service.get_all_items(db)


@api_router.get("/settings/config")
def get_typed_settings():
    db = mongo_manager.get_database()
    return settings_service.get_typed_config(db)


@api_router.patch("/settings")
@api_router.put("/settings")
def update_policy_settings(payload: PolicySettingsUpdate):
    db = mongo_manager.get_database()
    updates = payload.model_dump(exclude_unset=True)
    if "expiry_warning_hours" in updates and "safety_blocking_hours" in updates:
        if updates["expiry_warning_hours"] < updates["safety_blocking_hours"]:
            raise HTTPException(
                status_code=400,
                detail="expiry_warning_hours must be greater than or equal to safety_blocking_hours.",
            )
    return settings_service.update_settings(updates, db=db)


@api_router.patch("/settings/appearance", response_model=SettingsItem)
def update_appearance(appearance: AppearanceSettingsUpdate):
    db = mongo_manager.get_database()
    settings_service.update_settings({"theme": appearance.theme}, db=db)
    return SettingsItem(key="theme", value=appearance.theme, description="Current color theme")


@api_router.get("/notifications")
def get_notifications():
    """Returns real-time inventory safety and expiry alerts derived from MongoDB state."""
    db = mongo_manager.get_database()
    config = settings_service.get_typed_config(db)
    batches = list(db["batches"].find({"current_qty": {"$gt": 0}}))
    products = {p["product_id"]: p for p in db["products"].find({})}

    alerts = []
    for b in batches:
        prod = products.get(b["product_id"])
        ev = safety_service.evaluate_batch(b, prod, config=config, db=db, record_events=False)
        status = ev["eligibility_status"]
        if status in ("SAFETY_HOLD", "EXPIRED", "EXPIRY_WARNING"):
            alerts.append({
                "batch_id": b["batch_id"],
                "batch_code": b["batch_code"],
                "product_name": prod["name"] if prod else "Product",
                "category": prod["category"] if prod else "General",
                "current_qty": int(b["current_qty"]),
                "risk_level": ev["risk_level"],
                "eligibility_status": status,
                "status_label": ev["status_label"],
                "remaining_shelf_life_text": ev["remaining_shelf_life_text"],
                "remaining_hours": ev["remaining_hours"],
                "message": ev["restriction_reason"] or f"Approaching expiry ({ev['remaining_shelf_life_text']}).",
            })

    alerts.sort(key=lambda x: x["remaining_hours"])
    return alerts


@api_router.get("/system/info", response_model=SystemInfoResponse)
def get_system_info():
    conn_info = mongo_manager.check_connection()
    db = mongo_manager.get_database()

    counts = {
        "products": db["products"].count_documents({}),
        "batches": db["batches"].count_documents({}),
        "sales": db["sales"].count_documents({}),
        "sale_items": db["sale_items"].count_documents({}),
        "rl_decision_logs": db["rl_decision_logs"].count_documents({}),
        "waste_records": db["waste_records"].count_documents({}),
        "expiry_events": db["expiry_events"].count_documents({}),
        "application_settings": db["application_settings"].count_documents({}),
    }

    agent = pricing_service.agent
    model_info = {
        "loaded": pricing_service.is_model_loaded,
        "version": agent.policy_version,
        "state_count": len(agent.q_table),
        "actions": [a * 100 for a in RetailExpiryEnv.ACTIONS],
    }

    return SystemInfoResponse(
        database=conn_info,
        counts=counts,
        model=model_info,
        system_time=datetime.now(timezone.utc).isoformat(),
    )
