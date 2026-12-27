import { useEffect, useState } from 'react';
import { Scale, RefreshCw } from 'lucide-react';
import type { PricingDecisionLog } from '../types';
import { api } from '../api';

interface PricingDecisionsPageProps {
  currency: string;
  globalSearch: string;
}

export function PricingDecisionsPage({ currency, globalSearch }: PricingDecisionsPageProps) {
  const [decisions, setDecisions] = useState<PricingDecisionLog[]>([]);
  const [policyFilter, setPolicyFilter] = useState('');
  const [loading, setLoading] = useState(false);

  const loadDecisions = async () => {
    try {
      setLoading(true);
      const data = await api.getPricingDecisions(150, policyFilter || undefined);
      setDecisions(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDecisions();
  }, [policyFilter]);

  const q = globalSearch.trim().toLowerCase();
  const filtered = decisions.filter((d) => {
    if (!q) return true;
    return (
      (d.product_name?.toLowerCase().includes(q) ?? false) ||
      (d.sku?.toLowerCase().includes(q) ?? false) ||
      (d.batch_code?.toLowerCase().includes(q) ?? false) ||
      d.state_key.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-2">
          <Scale className="h-4 w-4 text-blue-600 dark:text-blue-400" />
          <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
            MongoDB Pricing Decision Audit Logs ({filtered.length})
          </span>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={policyFilter}
            onChange={(e) => setPolicyFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Policies</option>
            <option value="RL_Q_LEARNING">RL Q-Learning</option>
            <option value="SAFETY_BLOCKED">Safety Blocked</option>
            <option value="FIXED_RULE_FALLBACK">Fixed Rule Fallback</option>
          </select>
          <button
            onClick={loadDecisions}
            className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            title="Refresh logs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Product / Batch</th>
                <th className="px-4 py-3">State Key</th>
                <th className="px-4 py-3">Policy</th>
                <th className="px-4 py-3">Discount</th>
                <th className="px-4 py-3">Final Price</th>
                <th className="px-4 py-3">Explanation / Safety Gate</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filtered.map((d) => (
                <tr key={d.log_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {new Date(d.timestamp).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {d.product_name || `Batch #${d.batch_id}`}
                    </div>
                    <div className="font-mono text-[11px] text-slate-500">
                      {d.batch_code || `#${d.batch_id}`} &bull; {d.demand_scenario}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{d.state_key}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        d.policy_type === 'SAFETY_BLOCKED'
                          ? 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                          : d.policy_type === 'RL_Q_LEARNING'
                          ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                          : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                      }`}
                    >
                      {d.policy_type}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold">
                    {d.recommended_discount_pct}%
                  </td>
                  <td className="px-4 py-3 text-xs font-bold">
                    {d.final_price != null ? `${currency}${d.final_price.toFixed(2)}` : 'Blocked'}
                  </td>
                  <td className="max-w-md px-4 py-3 text-xs text-slate-600 dark:text-slate-300">
                    {d.explanation}
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-xs text-slate-500">
                    No pricing decision logs recorded yet. Inspect a batch in Expiry Radar or complete a POS checkout to generate audited logs.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
