import json
import os
from typing import Dict, List, Optional, Tuple
import numpy as np
from app.rl.environment import RetailExpiryEnv


class QLearningAgent:
    """
    Tabular Q-Learning Agent for Dynamic Expiry Discounting (36-state MDP).

    Q-learning Update Rule:
        Q(s, a) <- Q(s, a) + alpha * [ r + gamma * max_a' Q(s', a') - Q(s, a) ]

    State: (days_bin [0..3], stock_bin [0..2], demand_scenario [0..2]) -> 36 states
    Action: Choice of discount tier [0%, 15%, 30%, 50%, 75%]
    """

    def __init__(
        self,
        learning_rate: float = 0.1,
        discount_factor: float = 0.95,
        epsilon: float = 0.2,
        epsilon_decay: float = 0.995,
        min_epsilon: float = 0.02,
        seed: int = 42,
    ):
        self.alpha = learning_rate
        self.gamma = discount_factor
        self.epsilon = epsilon
        self.epsilon_decay = epsilon_decay
        self.min_epsilon = min_epsilon
        self.rng = np.random.default_rng(seed)

        self.q_table: Dict[str, List[float]] = {}
        self.actions = RetailExpiryEnv.ACTIONS
        self.policy_version = "v2.0"
        self.last_trained: Optional[str] = None
        self.training_summary: Dict = {}

    def get_q_values(self, state_key: str) -> List[float]:
        if state_key not in self.q_table:
            self.q_table[state_key] = [0.0] * len(self.actions)
        return self.q_table[state_key]

    def choose_action(self, state: Tuple[int, int, int], explore: bool = True) -> int:
        state_key = RetailExpiryEnv.state_to_key(state)
        q_vals = self.get_q_values(state_key)

        if explore and self.rng.random() < self.epsilon:
            return int(self.rng.integers(0, len(self.actions)))

        max_val = max(q_vals)
        best_indices = [i for i, v in enumerate(q_vals) if v == max_val]
        return int(self.rng.choice(best_indices))

    def update(
        self,
        state: Tuple[int, int, int],
        action: int,
        reward: float,
        next_state: Tuple[int, int, int],
        terminated: bool,
    ):
        s_key = RetailExpiryEnv.state_to_key(state)
        q_vals = self.get_q_values(s_key)
        current_q = q_vals[action]

        if terminated:
            target = reward
        else:
            next_key = RetailExpiryEnv.state_to_key(next_state)
            next_max_q = max(self.get_q_values(next_key))
            target = reward + self.gamma * next_max_q

        self.q_table[s_key][action] = round(current_q + self.alpha * (target - current_q), 4)

    def decay_epsilon(self):
        self.epsilon = max(self.min_epsilon, self.epsilon * self.epsilon_decay)

    def save_policy(self, file_path: str, training_summary: Optional[Dict] = None):
        os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
        self.training_summary = training_summary or {}
        if self.training_summary.get("completed_at"):
            self.last_trained = self.training_summary["completed_at"]
        data = {
            "policy_version": self.policy_version,
            "actions": self.actions,
            "learning_rate": self.alpha,
            "discount_factor": self.gamma,
            "q_table": self.q_table,
            "training_summary": self.training_summary,
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def load_policy(self, file_path: str) -> bool:
        if not os.path.exists(file_path):
            return False
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.policy_version = data.get("policy_version", "v1.0")
            self.actions = data.get("actions", self.actions)
            self.q_table = data.get("q_table", {})
            self.training_summary = data.get("training_summary", {})
            self.last_trained = self.training_summary.get("completed_at")
            return True
        except Exception:
            return False
