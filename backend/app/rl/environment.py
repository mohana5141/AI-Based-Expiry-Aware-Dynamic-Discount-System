import numpy as np
from typing import Tuple, Dict, Any


class RetailExpiryEnv:
    """
    Retail Simulation Environment for Safety-First Perishable Inventory Discounting.
    All demand and sales outcomes here are controlled synthetic simulations.

    State Representation (36 discrete states):
        - days_bin: 0 (<=1 day before safety hold), 1 (2-3 days), 2 (4-6 days), 3 (>6 days)
        - stock_bin: 0 (Low: 1-10), 1 (Medium: 11-30), 2 (High: >30)
        - demand_scenario: 0 (Slow day), 1 (Regular day), 2 (Peak day)

    Discrete Actions:
        0: 0% discount
        1: 15% discount
        2: 30% discount
        3: 50% discount
        4: 75% discount

    Safety & Economics:
        - Base Price: default 10.00
        - Unit Cost Price: default 5.00
        - Safety Window: When days_remaining <= 0 (inside final 24h safety hold),
          units are blocked from sale and become unsold safety-blocked/waste inventory.
        - Reward distinguishes contribution profit (revenue - COGS), waste cost
          (unsold units * cost_price, counted once at termination), and positive-margin
          customer satisfaction. Negative contribution profit is never rewarded.
    """

    ACTIONS = [0.0, 0.15, 0.30, 0.50, 0.75]

    def __init__(
        self,
        base_price: float = 10.0,
        cost_price: float = 5.0,
        initial_stock: int = 30,
        shelf_life_days: int = 7,
        safety_hold_days: int = 1,
        seed: int = 42,
    ):
        self.base_price = base_price
        self.cost_price = cost_price
        self.initial_stock = initial_stock
        self.shelf_life_days = shelf_life_days
        self.safety_hold_days = safety_hold_days
        self.rng = np.random.default_rng(seed)

        self.current_stock = initial_stock
        self.days_remaining = shelf_life_days
        self.demand_scenario = 1  # 0: Slow, 1: Regular, 2: Peak

    @staticmethod
    def get_days_bin(days: int) -> int:
        if days <= 1:
            return 0
        elif days <= 3:
            return 1
        elif days <= 6:
            return 2
        else:
            return 3

    @staticmethod
    def get_stock_bin(stock: int) -> int:
        if stock <= 10:
            return 0
        elif stock <= 30:
            return 1
        else:
            return 2

    def get_state(self) -> Tuple[int, int, int]:
        d_bin = self.get_days_bin(self.days_remaining)
        s_bin = self.get_stock_bin(self.current_stock)
        return (d_bin, s_bin, self.demand_scenario)

    @classmethod
    def state_to_key(cls, state: Tuple[int, int, int]) -> str:
        return f"{state[0]}_{state[1]}_{state[2]}"

    def reset(self, stock: int = None, days: int = None) -> Tuple[int, int, int]:
        self.current_stock = stock if stock is not None else self.initial_stock
        self.days_remaining = days if days is not None else self.shelf_life_days
        self.demand_scenario = int(self.rng.choice([0, 1, 2], p=[0.25, 0.50, 0.25]))
        return self.get_state()

    def simulate_demand(self, discount_pct: float) -> int:
        """
        Simulate controlled synthetic customer demand responding to price discount
        and remaining shelf-life using Poisson footfall and Binomial conversion.
        """
        if self.days_remaining < self.safety_hold_days or self.current_stock <= 0:
            return 0

        scenario_bases = {0: 4, 1: 8, 2: 14}
        base_customers = scenario_bases.get(self.demand_scenario, 8)
        footfall = self.rng.poisson(base_customers)

        shelf_factor = 0.85 if self.days_remaining <= 2 else 1.0
        discount_boost = discount_pct * 1.05
        buy_prob = min(0.96, (0.25 + discount_boost) * shelf_factor)

        units_sold = int(self.rng.binomial(n=max(0, footfall), p=buy_prob))
        return min(units_sold, self.current_stock)

    def step(self, action_idx: int) -> Tuple[Tuple[int, int, int], float, bool, Dict[str, Any]]:
        discount_pct = self.ACTIONS[action_idx]

        # Independent safety block: never sell inside the safety-hold window
        if self.days_remaining < self.safety_hold_days:
            waste_cost = round(self.current_stock * self.cost_price, 2)
            safety_blocked = self.current_stock
            reward = -waste_cost
            info = {
                "units_sold": 0,
                "revenue": 0.0,
                "cogs": 0.0,
                "gross_profit": 0.0,
                "discount_cost": 0.0,
                "wastage_cost": waste_cost,
                "safety_blocked_units": safety_blocked,
                "remaining_stock": self.current_stock,
                "days_remaining": self.days_remaining,
                "discount_pct": 0.0,
                "price": self.base_price,
                "is_safety_blocked": True,
            }
            return self.get_state(), reward, True, info

        discounted_price = round(self.base_price * (1.0 - discount_pct), 2)
        units_sold = self.simulate_demand(discount_pct)
        self.current_stock -= units_sold

        daily_revenue = round(units_sold * discounted_price, 2)
        daily_cogs = round(units_sold * self.cost_price, 2)
        contribution_profit = round(daily_revenue - daily_cogs, 2)
        discount_cost = round(units_sold * (self.base_price - discounted_price), 2)

        # Customer satisfaction bonus only when contribution profit is non-negative
        satisfaction_bonus = 0.0
        if contribution_profit >= 0 and units_sold > 0 and discount_pct > 0:
            satisfaction_bonus = round(units_sold * discount_pct * 0.25, 2)

        # Advance time by 1 day
        self.days_remaining -= 1

        # Terminate if stock depleted OR entering final safety-hold / expired boundary
        in_safety_window = self.days_remaining < self.safety_hold_days
        terminated = (self.current_stock <= 0) or in_safety_window

        wastage_cost = 0.0
        safety_blocked_units = 0
        if terminated and self.current_stock > 0 and in_safety_window:
            # Count unsold inventory cost ONCE (no double counting)
            wastage_cost = round(self.current_stock * self.cost_price, 2)
            safety_blocked_units = self.current_stock

        # Never reward negative contribution profit
        if contribution_profit < 0:
            reward = round(contribution_profit * 1.5 - wastage_cost, 2)
        else:
            reward = round(contribution_profit + satisfaction_bonus - wastage_cost, 2)

        if not terminated:
            self.demand_scenario = int(self.rng.choice([0, 1, 2], p=[0.25, 0.50, 0.25]))

        info = {
            "units_sold": units_sold,
            "revenue": daily_revenue,
            "cogs": daily_cogs,
            "gross_profit": contribution_profit,
            "discount_cost": discount_cost,
            "wastage_cost": wastage_cost,
            "safety_blocked_units": safety_blocked_units,
            "remaining_stock": self.current_stock,
            "days_remaining": self.days_remaining,
            "discount_pct": discount_pct,
            "price": discounted_price,
            "is_safety_blocked": False,
        }

        return self.get_state(), reward, terminated, info
