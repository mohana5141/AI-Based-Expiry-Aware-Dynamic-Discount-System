import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from app.core.config import settings
from app.core.expiry import calculate_days_until_expiry
from app.db.mongodb import mongo_manager
from app.rl.environment import RetailExpiryEnv
from app.rl.agent import QLearningAgent
from app.rl.baseline import FixedRuleBaseline
from app.services.safety_service import safety_service
from app.services.settings_service import settings_service


def _d(val: Any) -> Decimal:
    return Decimal(str(val))


def _q2(val: Decimal) -> float:
    return float(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class PricingService:
    """
    Safety-First Dynamic Pricing Engine:
      1. Validate product existence
      2. Validate batch existence
      3. Check stock availability
      4. Check product expiry
      5. Check safety eligibility (independent SafetyEligibilityService)
      6. Check configured pricing restrictions
      7. Consult RL model or fixed-rule baseline policy
      8. Validate & clamp selected discount against cost floor / min price / max discount
      9. Calculate final price with Decimal-safe arithmetic
     10. Record pricing decision log
    """

    def __init__(self):
        self.agent = QLearningAgent()
        self.is_model_loaded = False
        self.load_model()

    def load_model(self) -> bool:
        model_path = settings.RL_MODEL_PATH
        if os.path.exists(model_path):
            self.is_model_loaded = self.agent.load_policy(model_path)
        else:
            self.is_model_loaded = False
        return self.is_model_loaded

    def recommend_discount(
        self,
        batch_data: Any,
        db=None,
        record_decision: bool = False,
        demand_scenario: int = 1,
        context_label: str = "PRICING_LOOKUP",
    ) -> Dict[str, Any]:
        """
        Evaluates safety eligibility first, then determines safe dynamic pricing.
        Accepts a batch dict (with optional nested `product`) or legacy dict/object.
        """
        if isinstance(batch_data, dict):
            product = batch_data.get("product")
            if product is None and db is not None and "product_id" in batch_data:
                product = db["products"].find_one({"product_id": batch_data["product_id"]})
            product = product or {}
            batch_doc = batch_data
        else:
            product = getattr(batch_data, "product", None) or {}
            batch_doc = {
                "batch_id": getattr(batch_data, "batch_id", 0),
                "product_id": getattr(batch_data, "product_id", 0),
                "batch_code": getattr(batch_data, "batch_code", "N/A"),
                "current_qty": getattr(batch_data, "current_qty", 0),
                "expiry_date": getattr(batch_data, "expiry_date", None),
                "expiry_time": getattr(batch_data, "expiry_time", None),
                "expiry_timestamp": getattr(batch_data, "expiry_timestamp", None),
                "status": getattr(batch_data, "status", "ACTIVE"),
            }

        # Step 1 & 2: Product and batch basics
        regular_price_dec = _d(product.get("base_price", batch_doc.get("base_price", 0.0)))
        cost_price_dec = _d(product.get("cost_price", batch_doc.get("cost_price", 0.0)))
        market_ref_raw = product.get("market_reference_price")
        market_ref_price = _q2(_d(market_ref_raw)) if market_ref_raw is not None else None

        stock = int(batch_doc.get("current_qty", 0))
        config = settings_service.get_typed_config(db)

        # Steps 3, 4, 5: Independent Safety & Expiry Eligibility Check
        if batch_doc.get("expiry_date") is not None or batch_doc.get("expiry_timestamp") is not None:
            eligibility = safety_service.evaluate_batch(
                batch=batch_doc,
                product=product if product else None,
                config=config,
                db=db,
                record_events=record_decision,
            )
        else:
            days_left = int(batch_doc.get("days_until_expiry", 7))
            is_ok = stock > 0 and days_left > 0
            eligibility = {
                "batch_id": int(batch_doc.get("batch_id", 0)),
                "is_sellable": is_ok,
                "eligibility_status": "NORMAL_SALE" if is_ok else "EXPIRED",
                "status_label": "Normal Sale" if is_ok else "Blocked",
                "risk_level": "GREEN" if is_ok else "RED",
                "restriction_reason": None if is_ok else "Batch ineligible for sale.",
                "remaining_hours": float(days_left * 24),
                "remaining_shelf_life_text": f"{days_left} days remaining",
                "days_until_expiry": days_left,
                "urgency_band": "NORMAL",
                "expiry_timestamp": None,
                "expiry_precision": "DATE_ONLY",
            }

        days_left = int(eligibility["days_until_expiry"])

        # Blocked pricing decision if NOT eligible for sale
        if not eligibility["is_sellable"]:
            blocked_decision = {
                "batch_id": int(batch_doc.get("batch_id", 0)),
                "product_id": int(product.get("product_id", batch_doc.get("product_id", 0))),
                "product_name": product.get("name", "Unknown Product"),
                "sku": product.get("sku", "N/A"),
                "category": product.get("category", "General"),
                "batch_code": batch_doc.get("batch_code", "N/A"),
                "days_until_expiry": days_left,
                "remaining_hours": eligibility["remaining_hours"],
                "remaining_shelf_life_text": eligibility["remaining_shelf_life_text"],
                "urgency_band": eligibility["urgency_band"],
                "risk_level": eligibility["risk_level"],
                "eligibility_status": eligibility["eligibility_status"],
                "status_label": eligibility["status_label"],
                "stock_level": stock,
                "base_price": _q2(regular_price_dec),
                "regular_price": _q2(regular_price_dec),
                "market_reference_price": market_ref_price,
                "cost_price": _q2(cost_price_dec),
                "recommended_discount_pct": 0.0,
                "discount_amount": 0.0,
                "final_unit_price": None,
                "final_price": None,
                "customer_savings": 0.0,
                "market_savings": None,
                "policy_type": "SAFETY_BLOCKED",
                "policy_version": "safety-gate-1.0",
                "explanation": eligibility["restriction_reason"] or "Batch is blocked from sale by safety policy.",
                "safety_restriction": eligibility["restriction_reason"],
                "is_sellable": False,
                "is_blocked": True,
                "state_key": "SAFETY_BLOCKED",
            }
            if record_decision and db is not None:
                self._record_decision_log(db, blocked_decision, context_label)
            return blocked_decision

        # Step 6 & 7: Consult RL model or Fixed-Rule Baseline ONLY AFTER passing safety gate
        effective_days_for_rl = max(1, days_left)
        d_bin = RetailExpiryEnv.get_days_bin(effective_days_for_rl)
        s_bin = RetailExpiryEnv.get_stock_bin(stock)
        state = (d_bin, s_bin, demand_scenario)
        state_key = RetailExpiryEnv.state_to_key(state)

        if self.is_model_loaded:
            action_idx = self.agent.choose_action(state, explore=False)
            candidate_discount = Decimal(str(RetailExpiryEnv.ACTIONS[action_idx]))
            policy_type = "RL_Q_LEARNING"
            policy_version = self.agent.policy_version
            explanation = (
                f"RL agent selected {int(candidate_discount * 100)}% discount for state {state_key} "
                f"({eligibility['remaining_shelf_life_text']}, stock={stock} units)."
            )
        else:
            candidate_discount = Decimal(str(FixedRuleBaseline.get_discount(effective_days_for_rl)))
            policy_type = "FIXED_RULE_FALLBACK"
            policy_version = "fallback-1.0"
            explanation = (
                f"Fixed-rule fallback selected {int(candidate_discount * 100)}% discount "
                f"({eligibility['remaining_shelf_life_text']})."
            )

        # Step 8: Validate against configured pricing restrictions (max discount, min price, cost floor)
        max_discount_pct = Decimal(str(config.get("max_permitted_discount_pct", 75.0)))
        min_selling_price = Decimal(str(config.get("min_permitted_selling_price", 0.0)))
        cost_floor_enforced = bool(config.get("cost_floor_enforced", True))

        allowed_tiers = [Decimal(str(a)) for a in RetailExpiryEnv.ACTIONS if Decimal(str(a * 100)) <= max_discount_pct]
        if not allowed_tiers:
            allowed_tiers = [Decimal("0")]

        if candidate_discount * Decimal("100") > max_discount_pct:
            candidate_discount = max(allowed_tiers)
            explanation += f" Clamped to max permitted discount ({float(max_discount_pct):.0f}%)."

        effective_floor = min_selling_price
        if cost_floor_enforced and cost_price_dec > effective_floor:
            effective_floor = cost_price_dec

        if regular_price_dec > Decimal("0"):
            tentative_disc_amt = (regular_price_dec * candidate_discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            tentative_final = regular_price_dec - tentative_disc_amt
            if tentative_final < effective_floor:
                valid_tiers = [
                    t for t in allowed_tiers
                    if (regular_price_dec - (regular_price_dec * t).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) >= effective_floor
                ]
                candidate_discount = max(valid_tiers) if valid_tiers else Decimal("0")
                explanation += f" Adjusted to {int(candidate_discount * 100)}% to preserve price floor ({config.get('currency_symbol', '₹')}{_q2(effective_floor):.2f})."

        # Step 9: Decimal-safe final monetary calculations
        discount_pct_dec = (candidate_discount * Decimal("100")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        discount_amount_dec = (regular_price_dec * discount_pct_dec / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        final_price_dec = (regular_price_dec - discount_amount_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        customer_savings_dec = (regular_price_dec - final_price_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        market_savings = None
        if market_ref_price is not None:
            m_sav = _d(market_ref_price) - final_price_dec
            market_savings = _q2(m_sav) if m_sav > Decimal("0") else 0.0

        decision = {
            "batch_id": int(batch_doc.get("batch_id", 0)),
            "product_id": int(product.get("product_id", batch_doc.get("product_id", 0))),
            "product_name": product.get("name", "Unknown Product"),
            "sku": product.get("sku", "N/A"),
            "category": product.get("category", "General"),
            "batch_code": batch_doc.get("batch_code", "N/A"),
            "days_until_expiry": days_left,
            "remaining_hours": eligibility["remaining_hours"],
            "remaining_shelf_life_text": eligibility["remaining_shelf_life_text"],
            "urgency_band": eligibility["urgency_band"],
            "risk_level": eligibility["risk_level"],
            "eligibility_status": eligibility["eligibility_status"],
            "status_label": eligibility["status_label"],
            "stock_level": stock,
            "base_price": _q2(regular_price_dec),
            "regular_price": _q2(regular_price_dec),
            "market_reference_price": market_ref_price,
            "cost_price": _q2(cost_price_dec),
            "recommended_discount_pct": float(discount_pct_dec),
            "discount_amount": _q2(discount_amount_dec),
            "final_unit_price": _q2(final_price_dec),
            "final_price": _q2(final_price_dec),
            "customer_savings": _q2(customer_savings_dec),
            "market_savings": market_savings,
            "policy_type": policy_type,
            "policy_version": policy_version,
            "explanation": explanation,
            "safety_restriction": None,
            "is_sellable": True,
            "is_blocked": False,
            "state_key": state_key,
        }

        # Step 10: Record decision
        if record_decision and db is not None:
            self._record_decision_log(db, decision, context_label)

        return decision

    @staticmethod
    def _record_decision_log(db, decision: Dict[str, Any], context_label: str):
        try:
            log_id = mongo_manager.get_next_sequence("log_id")
            db["rl_decision_logs"].insert_one(
                {
                    "log_id": log_id,
                    "batch_id": decision["batch_id"],
                    "product_id": decision["product_id"],
                    "product_name": decision["product_name"],
                    "sku": decision["sku"],
                    "batch_code": decision["batch_code"],
                    "days_to_expiry": decision["days_until_expiry"],
                    "remaining_hours": decision["remaining_hours"],
                    "eligibility_status": decision["eligibility_status"],
                    "stock_level": decision["stock_level"],
                    "demand_scenario": context_label,
                    "state_key": decision["state_key"],
                    "recommended_discount_pct": decision["recommended_discount_pct"],
                    "base_price": decision["base_price"],
                    "cost_price": decision["cost_price"],
                    "final_price": decision["final_unit_price"],
                    "customer_savings": decision["customer_savings"],
                    "policy_type": decision["policy_type"],
                    "policy_version": decision["policy_version"],
                    "explanation": decision["explanation"],
                    "safety_restriction": decision["safety_restriction"],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        except Exception:
            pass


pricing_service = PricingService()
