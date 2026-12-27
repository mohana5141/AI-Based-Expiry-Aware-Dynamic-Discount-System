import { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { BrainCircuit, Play, RefreshCw, Info } from 'lucide-react';
import type { RLPerformanceResponse } from '../types';
import { api } from '../api';
import { useChartTheme } from '../hooks/useChartTheme';

interface RlPerformancePageProps {
  currency: string;
}

export function RlPerformancePage({ currency }: RlPerformancePageProps) {
  const chart = useChartTheme();
  const [data, setData] = useState<RLPerformanceResponse | null>(null);
  const [episodes, setEpisodes] = useState(200);
  const [seed, setSeed] = useState(42);
  const [trainEpisodes, setTrainEpisodes] = useState(3000);
  const [trainMsg, setTrainMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadPerformance = async () => {
    try {
      setLoading(true);
      const res = await api.getRLPerformance(episodes, seed);
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPerformance();
  }, [episodes, seed]);

  const handleTrain = async () => {
    try {
      setTrainMsg(`Training Q-Learning agent (${trainEpisodes} episodes)...`);
      await api.trainRLPolicy({
        episodes: trainEpisodes,
        learning_rate: 0.1,
        discount_factor: 0.95,
        epsilon: 0.25,
      });
      setTimeout(async () => {
        await loadPerformance();
        setTrainMsg('Training completed! Updated Q-table and MongoDB model metadata.');
      }, 3500);
    } catch (err: unknown) {
      setTrainMsg(err instanceof Error ? err.message : 'Training failed');
    }
  };

  const comp = data?.comparison;
  const chartData = comp
    ? [
        {
          metric: `Revenue (${currency})`,
          Baseline: comp.baseline_rule.total_revenue,
          RL: comp.rl_agent.total_revenue,
        },
        {
          metric: `Profit (${currency})`,
          Baseline: comp.baseline_rule.contribution_profit,
          RL: comp.rl_agent.contribution_profit,
        },
        {
          metric: `Waste Cost (${currency})`,
          Baseline: comp.baseline_rule.total_wastage_cost,
          RL: comp.rl_agent.total_wastage_cost,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Synthetic Simulation Label */}
      <div className="flex items-start gap-3 rounded-xl border border-blue-200 bg-blue-50/70 p-4 text-xs text-blue-900 dark:border-blue-800/70 dark:bg-blue-950/40 dark:text-blue-200">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
        <div>
          <strong>Controlled Synthetic Simulation Notice:</strong> Training and benchmark metrics
          below use controlled synthetic Poisson demand and Binomial purchase elasticity. Both
          the RL agent and Fixed-Rule baseline obey identical backend safety-blocking and cost-floor
          restrictions. Model training runs offline and never overrides live safety rules.
        </div>
      </div>

      {/* Top Row: Model Status & Benchmark */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 lg:col-span-4">
          <div className="flex items-center gap-2">
            <BrainCircuit className="h-5 w-5 text-blue-600 dark:text-blue-400" />
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Q-Learning Model Status
            </h2>
          </div>

          <div className="mt-4 space-y-2.5 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-500">Policy Type</span>
              <strong>{data?.status.policy_type || '—'}</strong>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Model Version</span>
              <strong>{data?.status.policy_version || '—'}</strong>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Learned States (36 max)</span>
              <strong>{data?.status.state_count ?? 0}</strong>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Last Trained</span>
              <span>
                {data?.status.last_trained
                  ? new Date(data.status.last_trained).toLocaleString()
                  : 'Pre-trained artifact'}
              </span>
            </div>
            <div className="pt-1">
              <div className="mb-1.5 text-slate-500">Allowed Discount Actions</div>
              <div className="flex flex-wrap gap-1.5">
                {data?.status.allowed_actions.map((a) => (
                  <span
                    key={a}
                    className="rounded-md bg-slate-100 px-2 py-0.5 font-mono font-semibold dark:bg-slate-800"
                  >
                    {a}%
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-5 border-t border-slate-200 pt-4 dark:border-slate-800">
            <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
              Training Episodes
            </label>
            <div className="flex gap-2">
              <input
                type="number"
                min="100"
                max="20000"
                step="500"
                value={trainEpisodes}
                onChange={(e) => setTrainEpisodes(Number(e.target.value))}
                className="w-28 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
              />
              <button
                onClick={handleTrain}
                className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
              >
                <Play className="h-3.5 w-3.5" />
                Retrain Policy
              </button>
            </div>
            {trainMsg && (
              <p className="mt-2 rounded-lg bg-slate-50 p-2 text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                {trainMsg}
              </p>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 lg:col-span-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                RL Q-Learning vs Fixed-Rule Baseline (Synthetic Benchmark)
              </h2>
              <p className="text-xs text-slate-500">
                Evaluated under identical random seed and stochastic demand
              </p>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <select
                value={episodes}
                onChange={(e) => setEpisodes(Number(e.target.value))}
                className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 dark:border-slate-700 dark:bg-slate-800"
              >
                <option value={100}>100 Episodes</option>
                <option value={200}>200 Episodes</option>
                <option value={500}>500 Episodes</option>
              </select>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
                className="w-20 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 dark:border-slate-700 dark:bg-slate-800"
                title="Random Seed"
              />
              <button
                onClick={loadPerformance}
                className="rounded-lg border border-slate-200 p-1.5 dark:border-slate-700"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>

          {comp && (
            <>
              <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke={chart.gridStroke} />
                      <XAxis dataKey="metric" stroke={chart.axisStroke} fontSize={11} />
                      <YAxis stroke={chart.axisStroke} fontSize={11} />
                      <Tooltip contentStyle={chart.tooltipStyle} />
                      <Legend wrapperStyle={chart.legendStyle} />
                      <Bar dataKey="Baseline" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="RL" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                      <tr>
                        <th className="py-2">Metric</th>
                        <th className="py-2">Baseline</th>
                        <th className="py-2">RL Agent</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      <tr>
                        <td className="py-1.5">Contribution Profit</td>
                        <td>
                          {currency}
                          {comp.baseline_rule.contribution_profit.toFixed(2)}
                        </td>
                        <td className="font-bold text-emerald-600 dark:text-emerald-400">
                          {currency}
                          {comp.rl_agent.contribution_profit.toFixed(2)} (
                          {comp.relative_profit_improvement_pct >= 0 ? '+' : ''}
                          {comp.relative_profit_improvement_pct}%)
                        </td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Revenue</td>
                        <td>
                          {currency}
                          {comp.baseline_rule.total_revenue.toFixed(2)}
                        </td>
                        <td className="font-semibold">
                          {currency}
                          {comp.rl_agent.total_revenue.toFixed(2)}
                        </td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Sell-Through Rate</td>
                        <td>{comp.baseline_rule.sell_through_rate_pct}%</td>
                        <td className="font-semibold">{comp.rl_agent.sell_through_rate_pct}%</td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Safety-Blocked / Expired Units</td>
                        <td>{comp.baseline_rule.safety_blocked_units}</td>
                        <td className="font-semibold">{comp.rl_agent.safety_blocked_units}</td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Waste Cost</td>
                        <td>
                          {currency}
                          {comp.baseline_rule.total_wastage_cost.toFixed(2)}
                        </td>
                        <td className="font-semibold">
                          {currency}
                          {comp.rl_agent.total_wastage_cost.toFixed(2)} ({comp.waste_reduction_pct}% red.)
                        </td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Average Discount</td>
                        <td>{comp.baseline_rule.avg_discount_pct}%</td>
                        <td>{comp.rl_agent.avg_discount_pct}%</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700 dark:border-slate-800 dark:bg-slate-800/60 dark:text-slate-300">
                <strong>Evaluation Verdict:</strong> {comp.summary_verdict}
              </div>
            </>
          )}
        </div>
      </div>

      {/* 36-State Q-Table Explorer */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white">
          Learned 36-State Q-Table Policy Matrix
        </h3>
        <p className="mb-3 text-xs text-slate-500">
          State format: <code>daysBin_stockBin_demandScenario</code> &bull; Best action selected via argmax Q(s, a)
        </p>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {data?.q_table.map((row) => (
            <div
              key={row.state}
              className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-800/50"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono font-bold text-slate-700 dark:text-slate-200">
                  {row.state}
                </span>
                <span className="rounded bg-blue-100 px-1.5 py-0.5 text-[11px] font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                  {row.best_discount_pct}%
                </span>
              </div>
              <div className="mt-1 truncate font-mono text-[10px] text-slate-500">
                maxQ: {Math.max(...row.q_values).toFixed(1)}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
