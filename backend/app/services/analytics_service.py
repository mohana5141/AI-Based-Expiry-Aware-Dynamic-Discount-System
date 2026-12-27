from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, List, Optional
from datetime import datetime, date, timezone
from app.db.mongodb import mongo_manager
from app.core.expiry import parse_date_value
from app.services.safety_service import safety_service
from app.services.settings_service import settings_service


def _q2(val: Decimal) -> float:
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _in_date_range(iso_ts: Any, start_date: Optional[date], end_date: Optional[date]) -> bool:
    if start_date is None and end_date is None:
        return True
    try:
        d = parse_date_value(iso_ts)
    except Exception:
        return False
    if start_date is not None and d < start_date:
        return False
    if end_date is not None and d > end_date:
        return False
    return True


class AnalyticsService:
    @staticmethod
    def _filtered_sales(db, start_date: Optional[date] = None, end_date: Optional[date] = None):
        sales = list(db["sales"].find({}))
        if start_date is None and end_date is None:
            return sales
        return [s for s in sales if _in_date_range(s.get("sold_at"), start_date, end_date)]

    @staticmethod
    def get_overview(start_date: Optional[date] = None, end_date: Optional[date] = None) -> Dict[str, Any]:
        db = mongo_manager.get_database()
        config = settings_service.get_typed_config(db)

        sales = AnalyticsService._filtered_sales(db, start_date, end_date)
        sales_count = len(sales)
        sale_ids = {s["sale_id"] for s in sales}

        revenue_dec = Decimal("0.00")
        cogs_dec = Decimal("0.00")
        profit_dec = Decimal("0.00")
        savings_dec = Decimal("0.00")
        units_sold = 0
        weighted_discount_sum = Decimal("0.00")

        for s in sales:
            revenue_dec += Decimal(str(s.get("total_amount", 0.0)))
            cogs_dec += Decimal(str(s.get("total_cost", 0.0)))
            profit_dec += Decimal(str(s.get("total_profit", 0.0)))
            units_sold += int(s.get("total_items", 0))

        sale_items = list(db["sale_items"].find({}))
        if start_date is not None or end_date is not None:
            sale_items = [it for it in sale_items if it.get("sale_id") in sale_ids]

        for item in sale_items:
            qty = int(item.get("quantity", 0))
            base_u = Decimal(str(item.get("base_unit_price", 0.0)))
            final_u = Decimal(str(item.get("final_unit_price", 0.0)))
            disc_pct = Decimal(str(item.get("discount_pct", 0.0)))
            savings_dec += (base_u - final_u) * Decimal(qty)
            weighted_discount_sum += disc_pct * Decimal(qty)

        avg_discount_pct = (
            float((weighted_discount_sum / Decimal(units_sold)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
            if units_sold > 0
            else 0.0
        )

        # Products & Batches live safety evaluation
        products = list(db["products"].find({}))
        product_map = {p["product_id"]: p for p in products}
        total_products = len(products)

        batches = list(db["batches"].find({}))
        active_batches = 0
        available_units = 0
        expiring_batches = 0
        expiring_soon_units = 0
        safety_hold_batches = 0
        safety_blocked_units = 0
        expired_batches = 0
        expired_units = 0
        total_initial_units = 0

        inventory_exposure_dec = Decimal("0.00")
        potential_expired_loss_dec = Decimal("0.00")

        risk_buckets = {
            "GREEN": {"label": "Normal Sale", "batches": 0, "units": 0},
            "AMBER": {"label": "Expiring Soon", "batches": 0, "units": 0},
            "RED_SAFETY_HOLD": {"label": "Safety Hold", "batches": 0, "units": 0},
            "RED_EXPIRED": {"label": "Expired / Discarded", "batches": 0, "units": 0},
            "SOLD_OUT": {"label": "Sold Out", "batches": 0, "units": 0},
        }

        for b in batches:
            prod = product_map.get(b.get("product_id"))
            total_initial_units += int(b.get("initial_qty", 0))
            qty = int(b.get("current_qty", 0))
            cost_dec = Decimal(str(prod.get("cost_price", 0.0))) if prod else Decimal("0.00")
            ev = safety_service.evaluate_batch(b, prod, config=config, db=db, record_events=False)
            elig = ev["eligibility_status"]

            if elig == "NORMAL_SALE":
                active_batches += 1
                available_units += qty
                risk_buckets["GREEN"]["batches"] += 1
                risk_buckets["GREEN"]["units"] += qty
            elif elig == "EXPIRY_WARNING":
                active_batches += 1
                available_units += qty
                expiring_batches += 1
                expiring_soon_units += qty
                inventory_exposure_dec += Decimal(qty) * cost_dec
                risk_buckets["AMBER"]["batches"] += 1
                risk_buckets["AMBER"]["units"] += qty
            elif elig == "SAFETY_HOLD":
                safety_hold_batches += 1
                safety_blocked_units += qty
                inventory_exposure_dec += Decimal(qty) * cost_dec
                risk_buckets["RED_SAFETY_HOLD"]["batches"] += 1
                risk_buckets["RED_SAFETY_HOLD"]["units"] += qty
            elif elig in ("EXPIRED", "DISCARDED"):
                expired_batches += 1
                expired_units += qty
                potential_expired_loss_dec += Decimal(qty) * cost_dec
                risk_buckets["RED_EXPIRED"]["batches"] += 1
                risk_buckets["RED_EXPIRED"]["units"] += qty
            elif elig == "SOLD_OUT":
                risk_buckets["SOLD_OUT"]["batches"] += 1

        # Actual waste recorded in waste_records
        waste_docs = list(db["waste_records"].find({}))
        if start_date is not None or end_date is not None:
            waste_docs = [w for w in waste_docs if _in_date_range(w.get("created_at"), start_date, end_date)]
        actual_waste_cost_dec = Decimal("0.00")
        discarded_units = 0
        for w in waste_docs:
            actual_waste_cost_dec += Decimal(str(w.get("waste_cost", 0.0)))
            discarded_units += int(w.get("discarded_qty", 0))

        # Total waste cost combines actual discarded waste + unrecovered expired inventory cost (clearly separated too)
        combined_waste_cost_dec = actual_waste_cost_dec + potential_expired_loss_dec
        sell_through_rate = round((units_sold / max(1, total_initial_units)) * 100.0, 2) if total_initial_units > 0 else 0.0

        return {
            "total_products": total_products,
            "active_batches": active_batches,
            "available_units": available_units,
            "current_inventory_units": available_units,
            "expiring_batches": expiring_batches,
            "expiring_soon_units": expiring_soon_units,
            "safety_hold_batches": safety_hold_batches,
            "safety_blocked_units": safety_blocked_units,
            "expired_batches": expired_batches,
            "expired_units": expired_units,
            "discarded_units": discarded_units,
            "sales_count": sales_count,
            "units_sold": units_sold,
            "revenue": _q2(revenue_dec),
            "cogs": _q2(cogs_dec),
            "contribution_profit": _q2(profit_dec),
            "gross_profit": _q2(profit_dec),
            "customer_savings": _q2(savings_dec),
            "total_discount_given": _q2(savings_dec),
            "avg_discount_pct": avg_discount_pct,
            "actual_waste_cost": _q2(actual_waste_cost_dec),
            "expired_inventory_cost": _q2(potential_expired_loss_dec),
            "estimated_wastage_cost": _q2(combined_waste_cost_dec),
            "inventory_exposure_cost": _q2(inventory_exposure_dec),
            "sell_through_rate_pct": sell_through_rate,
            "expiry_risk_distribution": [
                {"key": k, **v} for k, v in risk_buckets.items()
            ],
        }

    @staticmethod
    def get_timeseries(start_date: Optional[date] = None, end_date: Optional[date] = None) -> List[Dict[str, Any]]:
        db = mongo_manager.get_database()
        sales = AnalyticsService._filtered_sales(db, start_date, end_date)
        waste_docs = list(db["waste_records"].find({}))
        if start_date is not None or end_date is not None:
            waste_docs = [w for w in waste_docs if _in_date_range(w.get("created_at"), start_date, end_date)]

        daily_buckets: Dict[str, Dict[str, Any]] = {}

        def _ensure_day(day_str: str):
            if day_str not in daily_buckets:
                daily_buckets[day_str] = {
                    "revenue": Decimal("0.00"),
                    "profit": Decimal("0.00"),
                    "savings": Decimal("0.00"),
                    "waste_cost": Decimal("0.00"),
                    "units_sold": 0,
                    "waste_units": 0,
                }

        for s in sales:
            sold_at_raw = s.get("sold_at")
            try:
                day_str = parse_date_value(sold_at_raw).isoformat()
            except Exception:
                day_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

            _ensure_day(day_str)
            daily_buckets[day_str]["revenue"] += Decimal(str(s.get("total_amount", 0.0)))
            daily_buckets[day_str]["profit"] += Decimal(str(s.get("total_profit", 0.0)))
            daily_buckets[day_str]["savings"] += Decimal(str(s.get("total_customer_savings", 0.0)))
            daily_buckets[day_str]["units_sold"] += int(s.get("total_items", 0))

        for w in waste_docs:
            try:
                day_str = parse_date_value(w.get("created_at")).isoformat()
            except Exception:
                day_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            _ensure_day(day_str)
            daily_buckets[day_str]["waste_cost"] += Decimal(str(w.get("waste_cost", 0.0)))
            daily_buckets[day_str]["waste_units"] += int(w.get("discarded_qty", 0))

        result = []
        for day in sorted(daily_buckets.keys()):
            d = daily_buckets[day]
            result.append({
                "date": day,
                "revenue": _q2(d["revenue"]),
                "profit": _q2(d["profit"]),
                "contribution_profit": _q2(d["profit"]),
                "customer_savings": _q2(d["savings"]),
                "waste_cost": _q2(d["waste_cost"]),
                "units_sold": d["units_sold"],
                "waste_units": d["waste_units"],
            })
        return result

    @staticmethod
    def get_category_distribution(start_date: Optional[date] = None, end_date: Optional[date] = None) -> List[Dict[str, Any]]:
        db = mongo_manager.get_database()
        sales = AnalyticsService._filtered_sales(db, start_date, end_date)
        sale_ids = {s["sale_id"] for s in sales}

        products = list(db["products"].find({}))
        product_cat_map = {p["product_id"]: p.get("category", "General") for p in products}
        batches = list(db["batches"].find({}))
        batch_to_cat = {b["batch_id"]: product_cat_map.get(b.get("product_id"), "General") for b in batches}

        sale_items = list(db["sale_items"].find({}))
        if start_date is not None or end_date is not None:
            sale_items = [it for it in sale_items if it.get("sale_id") in sale_ids]

        category_map: Dict[str, Dict[str, Any]] = {}
        for item in sale_items:
            cat = batch_to_cat.get(item.get("batch_id"), "General")
            if cat not in category_map:
                category_map[cat] = {"revenue": Decimal("0.00"), "profit": Decimal("0.00"), "units": 0}
            category_map[cat]["revenue"] += Decimal(str(item.get("line_total", 0.0)))
            category_map[cat]["profit"] += Decimal(str(item.get("line_profit", 0.0)))
            category_map[cat]["units"] += int(item.get("quantity", 0))

        return [
            {
                "category": cat,
                "revenue": _q2(vals["revenue"]),
                "profit": _q2(vals["profit"]),
                "units": vals["units"],
            }
            for cat, vals in sorted(category_map.items())
        ]

    @staticmethod
    def get_discount_distribution(start_date: Optional[date] = None, end_date: Optional[date] = None) -> List[Dict[str, Any]]:
        db = mongo_manager.get_database()
        sales = AnalyticsService._filtered_sales(db, start_date, end_date)
        sale_ids = {s["sale_id"] for s in sales}

        sale_items = list(db["sale_items"].find({}))
        if start_date is not None or end_date is not None:
            sale_items = [it for it in sale_items if it.get("sale_id") in sale_ids]

        buckets: Dict[float, Dict[str, Any]] = {}
        for item in sale_items:
            tier = round(float(item.get("discount_pct", 0.0)), 1)
            if tier not in buckets:
                buckets[tier] = {"count": 0, "revenue": Decimal("0.00")}
            buckets[tier]["count"] += int(item.get("quantity", 0))
            buckets[tier]["revenue"] += Decimal(str(item.get("line_total", 0.0)))

        return [
            {
                "discount_pct": tier,
                "count": data["count"],
                "revenue": _q2(data["revenue"]),
            }
            for tier, data in sorted(buckets.items())
        ]

    @staticmethod
    def get_expiry_analytics() -> Dict[str, Any]:
        db = mongo_manager.get_database()
        overview = AnalyticsService.get_overview()
        waste_records = list(db["waste_records"].find({}).sort("created_at", -1).limit(50))
        expiry_events = list(db["expiry_events"].find({}).sort("recorded_at", -1).limit(50))
        for doc in waste_records:
            doc.pop("_id", None)
        for doc in expiry_events:
            doc.pop("_id", None)
        return {
            "summary": {
                "active_batches": overview["active_batches"],
                "expiring_batches": overview["expiring_batches"],
                "safety_hold_batches": overview["safety_hold_batches"],
                "expired_batches": overview["expired_batches"],
                "available_units": overview["available_units"],
                "expiring_soon_units": overview["expiring_soon_units"],
                "safety_blocked_units": overview["safety_blocked_units"],
                "expired_units": overview["expired_units"],
                "discarded_units": overview["discarded_units"],
                "actual_waste_cost": overview["actual_waste_cost"],
                "expired_inventory_cost": overview["expired_inventory_cost"],
                "inventory_exposure_cost": overview["inventory_exposure_cost"],
            },
            "risk_distribution": overview["expiry_risk_distribution"],
            "recent_waste_records": waste_records,
            "recent_expiry_events": expiry_events,
        }


analytics_service = AnalyticsService()
