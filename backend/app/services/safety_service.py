from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple
from app.core.expiry import (
    resolve_expiry_timestamp,
    compute_remaining_shelf_life,
    calculate_days_until_expiry,
    get_expiry_urgency_band,
)
from app.services.settings_service import settings_service


class SafetyEligibilityService:
    """
    Centralized, independent backend customer-safety & product eligibility service.
    Customer safety rules here cannot be overridden by the RL model, pricing engine, or frontend.

    Conservative application defaults (configurable by admin):
      - NORMAL_SALE (GREEN): > 48 hours remaining
      - EXPIRY_WARNING (AMBER / "Expiring Soon"): 24 < remaining <= 48 hours
      - SAFETY_HOLD (RED / "Safety Hold"): 0 < remaining <= 24 hours -> NOT ELIGIBLE FOR SALE
      - EXPIRED (RED / "Expired"): remaining <= 0 or status == EXPIRED -> NOT ELIGIBLE FOR SALE
    """

    @staticmethod
    def resolve_thresholds(category: Optional[str], config: Dict[str, Any]) -> Tuple[float, float, bool]:
        global_warning = float(config.get("expiry_warning_hours", 48.0))
        global_blocking = float(config.get("safety_blocking_hours", 24.0))
        cat_policies = config.get("category_safety_policies") or {}

        is_category_override = False
        eff_warning = global_warning
        eff_blocking = global_blocking

        if category and category in cat_policies:
            policy = cat_policies[category] or {}
            cat_block = float(policy.get("safety_blocking_hours", global_blocking))
            cat_warn = float(policy.get("warning_hours", global_warning))
            if cat_block > eff_blocking:
                eff_blocking = cat_block
                is_category_override = True
            if cat_warn > eff_warning:
                eff_warning = cat_warn
                is_category_override = True

        if eff_warning < eff_blocking:
            eff_warning = eff_blocking

        return eff_warning, eff_blocking, is_category_override

    @classmethod
    def evaluate_batch(
        cls,
        batch: Dict[str, Any],
        product: Optional[Dict[str, Any]] = None,
        config: Optional[Dict[str, Any]] = None,
        now_utc: Optional[datetime] = None,
        db=None,
        record_events: bool = False,
    ) -> Dict[str, Any]:
        if config is None:
            config = settings_service.get_typed_config(db)

        store_tz = config.get("store_timezone", "Asia/Kolkata")
        default_time = config.get("default_date_only_expiry_time", "23:59:59")

        exp_utc, precision, exp_date_obj, exp_time_str = resolve_expiry_timestamp(
            expiry_date=batch["expiry_date"],
            expiry_time=batch.get("expiry_time"),
            expiry_timestamp=batch.get("expiry_timestamp"),
            store_timezone=batch.get("store_timezone") or store_tz,
            default_date_only_time=default_time,
        )

        shelf = compute_remaining_shelf_life(exp_utc, now_utc)
        remaining_seconds = shelf["remaining_seconds"]
        remaining_hours = shelf["remaining_hours"]
        days_until_expiry = calculate_days_until_expiry(exp_date_obj)
        urgency_band = get_expiry_urgency_band(days_until_expiry)

        category = product.get("category") if product else None
        warning_hours, blocking_hours, is_cat_override = cls.resolve_thresholds(category, config)

        batch_status = str(batch.get("status", "ACTIVE")).upper()
        current_qty = int(batch.get("current_qty", 0))
        product_active = bool(product.get("is_active", True)) if product else True

        # Independent safety classification hierarchy
        is_eligible = False
        risk_level = "RED"
        eligibility_status = "EXPIRED"
        status_label = "Expired"
        restriction_reason: Optional[str] = None

        if not product_active:
            eligibility_status = "INACTIVE_PRODUCT"
            status_label = "Product Inactive"
            risk_level = "RED"
            restriction_reason = "Product is marked inactive and removed from POS sale."
        elif batch_status == "DISCARDED":
            eligibility_status = "DISCARDED"
            status_label = "Discarded"
            risk_level = "RED"
            restriction_reason = "Batch has been discarded and recorded as waste."
        elif current_qty <= 0 or batch_status == "SOLD_OUT":
            eligibility_status = "SOLD_OUT"
            status_label = "Sold Out"
            risk_level = "RED"
            restriction_reason = "Batch has 0 remaining units in stock."
        elif batch_status == "EXPIRED" or remaining_seconds <= 0:
            eligibility_status = "EXPIRED"
            status_label = "Expired"
            risk_level = "RED"
            restriction_reason = (
                f"Batch expiry timestamp has passed ({shelf['human_readable']}). "
                "Sale strictly prohibited for customer safety."
            )
            # Sync batch status if still marked ACTIVE in DB
            if db is not None and batch_status == "ACTIVE":
                db["batches"].update_one(
                    {"batch_id": batch["batch_id"], "status": "ACTIVE"},
                    {"$set": {"status": "EXPIRED"}},
                )
        elif remaining_hours <= blocking_hours:
            eligibility_status = "SAFETY_HOLD"
            status_label = "Safety Hold"
            risk_level = "RED"
            policy_note = f" ({category} policy: {blocking_hours:.0f}h)" if is_cat_override else f" (policy: {blocking_hours:.0f}h)"
            restriction_reason = (
                f"Batch is inside the configured final safety window{policy_note} "
                f"with {shelf['human_readable']}. Automatically held from sale."
            )
        elif remaining_hours <= warning_hours:
            is_eligible = True
            eligibility_status = "EXPIRY_WARNING"
            status_label = "Expiring Soon"
            risk_level = "AMBER"
            restriction_reason = None
        else:
            is_eligible = True
            eligibility_status = "NORMAL_SALE"
            status_label = "Normal Sale"
            risk_level = "GREEN"
            restriction_reason = None

        if record_events and db is not None and eligibility_status in ("EXPIRY_WARNING", "SAFETY_HOLD", "EXPIRED"):
            cls._record_expiry_event_once(
                db=db,
                batch=batch,
                product=product,
                event_type=eligibility_status,
                exp_date_str=exp_date_obj.isoformat(),
                remaining_hours=remaining_hours,
                human_readable=shelf["human_readable"],
                current_qty=current_qty,
            )

        return {
            "batch_id": int(batch["batch_id"]),
            "is_sellable": is_eligible,
            "eligibility_status": eligibility_status,
            "status_label": status_label,
            "risk_level": risk_level,
            "restriction_reason": restriction_reason,
            "expiry_timestamp": exp_utc.isoformat(),
            "expiry_precision": precision,
            "expiry_time": exp_time_str,
            "store_timezone": batch.get("store_timezone") or store_tz,
            "remaining_seconds": remaining_seconds,
            "remaining_hours": remaining_hours,
            "remaining_shelf_life_text": shelf["human_readable"],
            "days_until_expiry": days_until_expiry,
            "urgency_band": urgency_band,
            "applied_warning_hours": warning_hours,
            "applied_safety_blocking_hours": blocking_hours,
            "category_policy_applied": is_cat_override,
            "safety_disclaimer": (
                "Thresholds are conservative application defaults; actual sale eligibility "
                "must comply with manufacturer labeling and food safety regulations."
            ),
        }

    @staticmethod
    def _record_expiry_event_once(
        db,
        batch: Dict[str, Any],
        product: Optional[Dict[str, Any]],
        event_type: str,
        exp_date_str: str,
        remaining_hours: float,
        human_readable: str,
        current_qty: int,
    ):
        """Records an expiry transition event idempotently (no duplicate events)."""
        try:
            db["expiry_events"].update_one(
                {
                    "batch_id": int(batch["batch_id"]),
                    "event_type": event_type,
                    "event_date": exp_date_str,
                },
                {
                    "$setOnInsert": {
                        "batch_id": int(batch["batch_id"]),
                        "batch_code": batch.get("batch_code"),
                        "product_id": batch.get("product_id"),
                        "product_name": product.get("name") if product else "Unknown Product",
                        "event_type": event_type,
                        "event_date": exp_date_str,
                        "remaining_hours_at_event": remaining_hours,
                        "shelf_life_note": human_readable,
                        "affected_qty": current_qty,
                        "recorded_at": datetime.now(timezone.utc).isoformat(),
                    }
                },
                upsert=True,
            )
        except Exception:
            # Never fail read paths on non-critical audit logging
            pass


safety_service = SafetyEligibilityService()
