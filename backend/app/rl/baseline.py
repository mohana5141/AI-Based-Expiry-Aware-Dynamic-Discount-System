import numpy as np
from typing import Dict, Any, Optional
from app.rl.environment import RetailExpiryEnv
from app.rl.agent import QLearningAgent


class FixedRuleBaseline:
    """
    Fixed-rule heuristic pricing baseline for comparison with RL.
    Standard retail clearance markdown rules (subject to independent safety gate):
      - > 5 days until expiry: 0% discount
      - 4 to 5 days: 15% discount
      - 2 to 3 days: 30% discount
      - 1 day (last eligible day before 24h safety hold): 50% discount
      - <= 0 days: blocked by safety gate (0% / not sellable)
    """

    @staticmethod
    def get_discount(days_remaining: int) -> float:
        if days_remaining > 5:
            return 0.0
        elif days_remaining >= 4:
            return 0.15
        elif days_remaining >= 2:
            return 0.30
        elif days_remaining == 1:
            return 0.50
        else:
            return 0.0

    @classmethod
    def get_action_index(cls, days_remaining: int) -> int:
        discount = cls.get_discount(days_remaining)
        try:
            return RetailExpiryEnv.ACTIONS.index(discount)
        except ValueError:
            return 0


def _clamp_action_to_cost_floor(action_idx: int, base_price: float, cost_price: float) -> int:
    """Ensures simulated pricing obeys the cost-price floor constraint."""
    discount = RetailExpiryEnv.ACTIONS[action_idx]
    if round(base_price * (1.0 - discount), 2) >= cost_price:
        return action_idx
    valid_indices = [
        i for i, d in enumerate(RetailExpiryEnv.ACTIONS)
        if round(base_price * (1.0 - d), 2) >= cost_price
    ]
    return max(valid_indices) if valid_indices else 0


def run_policy_simulation(
    policy_type: str,
    rl_agent: Optional[QLearningAgent] = None,
    num_episodes: int = 100,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Evaluates either the RL policy or the Fixed-Rule baseline across identical
    controlled synthetic simulation scenarios, random seeds, and safety gates.
    """
    env = RetailExpiryEnv(seed=seed)
    total_revenue = 0.0
    total_cogs = 0.0
    total_profit = 0.0
    total_customer_savings = 0.0
    total_units_sold = 0
    total_initial_units = 0
    total_wastage_units = 0
    total_safety_blocked_units = 0
    total_wastage_cost = 0.0
    total_discounts_applied = []

    for ep in range(num_episodes):
        starting_stock = 30 + (ep % 5) * 5
        starting_days = 7
        total_initial_units += starting_stock
        state = env.reset(stock=starting_stock, days=starting_days)
        done = False

        while not done:
            days_left = env.days_remaining
            if policy_type == "RL" and rl_agent is not None:
                action_idx = rl_agent.choose_action(state, explore=False)
            else:
                action_idx = FixedRuleBaseline.get_action_index(days_left)

            # Enforce identical cost-floor constraint on both policies
            action_idx = _clamp_action_to_cost_floor(action_idx, env.base_price, env.cost_price)

            discount = RetailExpiryEnv.ACTIONS[action_idx]
            if days_left >= env.safety_hold_days:
                total_discounts_applied.append(discount)

            next_state, reward, done, info = env.step(action_idx)
            total_revenue += info["revenue"]
            total_cogs += info["cogs"]
            total_profit += info["gross_profit"]
            total_customer_savings += info["discount_cost"]
            total_units_sold += info["units_sold"]

            if done and info["remaining_stock"] > 0:
                total_wastage_units += info["remaining_stock"]
                total_safety_blocked_units += info.get("safety_blocked_units", info["remaining_stock"])
                total_wastage_cost += info["wastage_cost"]

            state = next_state

    avg_discount = float(np.mean(total_discounts_applied)) if total_discounts_applied else 0.0
    sell_through_rate = (total_units_sold / max(1, total_initial_units)) * 100.0
    wastage_rate = (total_wastage_units / max(1, total_initial_units)) * 100.0

    return {
        "policy": policy_type,
        "simulation_label": "SIMULATED_SYNTHETIC_DEMAND",
        "episodes": num_episodes,
        "total_revenue": round(total_revenue, 2),
        "total_cogs": round(total_cogs, 2),
        "contribution_profit": round(total_profit, 2),
        "total_profit": round(total_profit, 2),
        "total_customer_savings": round(total_customer_savings, 2),
        "total_units_sold": total_units_sold,
        "total_initial_units": total_initial_units,
        "sell_through_rate_pct": round(sell_through_rate, 2),
        "total_wastage_units": total_wastage_units,
        "safety_blocked_units": total_safety_blocked_units,
        "total_wastage_cost": round(total_wastage_cost, 2),
        "avg_discount_pct": round(avg_discount * 100, 1),
        "wastage_rate_pct": round(wastage_rate, 2),
    }
