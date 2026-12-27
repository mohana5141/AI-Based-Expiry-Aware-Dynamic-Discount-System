import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.rl.agent import QLearningAgent
from app.rl.baseline import run_policy_simulation
from app.core.config import settings


def main():
    print("=" * 72)
    print("  EXPERIMENT: Safety-First RL Agent vs Fixed-Rule Baseline Evaluation")
    print("=" * 72)
    print("Note: Results are generated under controlled synthetic retail simulation.")
    print("Demand obeys stochastic Poisson footfall and Binomial purchase elasticity.\n")

    agent = QLearningAgent()
    if os.path.exists(settings.RL_MODEL_PATH):
        agent.load_policy(settings.RL_MODEL_PATH)
        print(f"[+] Loaded trained policy ({len(agent.q_table)} states, version={agent.policy_version}).")
    else:
        print("[!] Policy file not found. Train the agent first with scripts/train_rl_agent.py.")
        return

    episodes = 200
    seed = 123
    print(f"[*] Running {episodes} comparative evaluation episodes (Seed: {seed})...\n")

    rl_results = run_policy_simulation(policy_type="RL", rl_agent=agent, num_episodes=episodes, seed=seed)
    baseline_results = run_policy_simulation(policy_type="BASELINE", rl_agent=None, num_episodes=episodes, seed=seed)

    print(f"{'Metric':<28} | {'Fixed-Rule Baseline':<20} | {'RL Agent (Q-Learning)':<20}")
    print("-" * 74)
    print(f"{'Total Revenue':<28} | {baseline_results['total_revenue']:<20.2f} | {rl_results['total_revenue']:<20.2f}")
    print(f"{'Contribution Profit':<28} | {baseline_results['contribution_profit']:<20.2f} | {rl_results['contribution_profit']:<20.2f}")
    print(f"{'Units Sold':<28} | {baseline_results['total_units_sold']:<20} | {rl_results['total_units_sold']:<20}")
    print(f"{'Sell-Through Rate %':<28} | {baseline_results['sell_through_rate_pct']:<19.2f}% | {rl_results['sell_through_rate_pct']:<19.2f}%")
    print(f"{'Safety-Blocked / Waste':<28} | {baseline_results['total_wastage_units']:<20} | {rl_results['total_wastage_units']:<20}")
    print(f"{'Waste Cost':<28} | {baseline_results['total_wastage_cost']:<20.2f} | {rl_results['total_wastage_cost']:<20.2f}")
    print(f"{'Average Discount %':<28} | {baseline_results['avg_discount_pct']:<19.1f}% | {rl_results['avg_discount_pct']:<19.1f}%")
    print("-" * 74)

    profit_diff = rl_results["contribution_profit"] - baseline_results["contribution_profit"]
    wastage_avoided = baseline_results["total_wastage_units"] - rl_results["total_wastage_units"]
    print(f"\n[Verdict] Profit Diff: {profit_diff:+.2f} | Unsold Units Avoided: {wastage_avoided:+d} units.")
    print("=" * 72)


if __name__ == "__main__":
    main()
