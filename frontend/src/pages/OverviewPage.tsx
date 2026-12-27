import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  Cell,
} from 'recharts';
import {
  Package,
  Layers,
  Boxes,
  AlertTriangle,
  ShieldAlert,
  XCircle,
  IndianRupee,
  TrendingUp,
  Sparkles,
  Trash2,
  ArrowRight,
  ShoppingCart,
} from 'lucide-react';
import type { AnalyticsSummary, Batch, NavTab, TimeseriesPoint } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { useChartTheme } from '../hooks/useChartTheme';

interface OverviewPageProps {
  analytics: AnalyticsSummary | null;
  timeseries: TimeseriesPoint[];
  batches: Batch[];
  currency: string;
  onNavigate: (tab: NavTab) => void;
  onAddToCart: (batch: Batch) => void;
}

const RISK_COLORS: Record<string, string> = {
  GREEN: '#10b981',
  AMBER: '#f59e0b',
  RED_SAFETY_HOLD: '#f43f5e',
  RED_EXPIRED: '#dc2626',
  SOLD_OUT: '#64748b',
};

export function OverviewPage({
  analytics,
  timeseries,
  batches,
  currency,
  onNavigate,
  onAddToCart,
}: OverviewPageProps) {
  const chart = useChartTheme();

  const kpis = [
    {
      label: 'Total Products',
      value: analytics?.total_products ?? 0,
      icon: Package,
      tone: 'text-slate-700 dark:text-slate-200',
    },
    {
      label: 'Active Batches',
      value: analytics?.active_batches ?? 0,
      icon: Layers,
      tone: 'text-blue-600 dark:text-blue-400',
    },
    {
      label: 'Available Units',
      value: analytics?.available_units ?? 0,
      icon: Boxes,
      tone: 'text-emerald-600 dark:text-emerald-400',
    },
    {
      label: 'Expiring Batches',
      value: analytics?.expiring_batches ?? 0,
      icon: AlertTriangle,
      tone: 'text-amber-600 dark:text-amber-400',
    },
    {
      label: 'Safety-Hold Batches',
      value: analytics?.safety_hold_batches ?? 0,
      icon: ShieldAlert,
      tone: 'text-rose-600 dark:text-rose-400',
    },
    {
      label: 'Expired Inventory',
      value: `${analytics?.expired_units ?? 0} units`,
      icon: XCircle,
      tone: 'text-red-600 dark:text-red-400',
    },
    {
      label: 'Revenue',
      value: `${currency}${(analytics?.revenue ?? 0).toFixed(2)}`,
      icon: IndianRupee,
      tone: 'text-slate-900 dark:text-white',
    },
    {
      label: 'Contribution Profit',
      value: `${currency}${(analytics?.contribution_profit ?? 0).toFixed(2)}`,
      icon: TrendingUp,
      tone: 'text-emerald-600 dark:text-emerald-400',
    },
    {
      label: 'Customer Savings',
      value: `${currency}${(analytics?.customer_savings ?? 0).toFixed(2)}`,
      icon: Sparkles,
      tone: 'text-blue-600 dark:text-blue-400',
    },
    {
      label: 'Waste Cost',
      value: `${currency}${(analytics?.estimated_wastage_cost ?? 0).toFixed(2)}`,
      icon: Trash2,
      tone: 'text-rose-600 dark:text-rose-400',
    },
  ];

  const attentionBatches = batches
    .filter((b) => ['EXPIRY_WARNING', 'SAFETY_HOLD', 'EXPIRED'].includes(b.eligibility_status))
    .slice(0, 6);

  return (
    <div className="space-y-6">
      {/* 10 Real MongoDB-Backed KPIs */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {kpi.label}
                </span>
                <Icon className={`h-4 w-4 ${kpi.tone}`} />
              </div>
              <div className={`mt-2 text-xl font-bold tracking-tight ${kpi.tone}`}>{kpi.value}</div>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                Revenue &amp; Contribution Profit Trend
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Daily realized checkout totals from MongoDB
              </p>
            </div>
          </div>
          <div className="h-64 w-full">
            {timeseries.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={timeseries}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chart.gridStroke} />
                  <XAxis dataKey="date" stroke={chart.axisStroke} fontSize={11} />
                  <YAxis stroke={chart.axisStroke} fontSize={11} />
                  <Tooltip contentStyle={chart.tooltipStyle} />
                  <Legend wrapperStyle={chart.legendStyle} />
                  <Area
                    type="monotone"
                    dataKey="revenue"
                    name={`Revenue (${currency})`}
                    stroke="#2563eb"
                    fill="#3b82f6"
                    fillOpacity={0.18}
                  />
                  <Area
                    type="monotone"
                    dataKey="contribution_profit"
                    name={`Contribution Profit (${currency})`}
                    stroke="#10b981"
                    fill="#10b981"
                    fillOpacity={0.22}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500 dark:text-slate-400">
                No sales timeseries recorded yet. Complete a POS checkout to see live trends.
              </div>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                Expiry Risk Distribution (Units)
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Live safety classification across all inventory batches
              </p>
            </div>
            <button
              onClick={() => onNavigate('radar')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
            >
              Open Radar <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="h-64 w-full">
            {analytics?.expiry_risk_distribution?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.expiry_risk_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chart.gridStroke} />
                  <XAxis dataKey="label" stroke={chart.axisStroke} fontSize={11} />
                  <YAxis stroke={chart.axisStroke} fontSize={11} />
                  <Tooltip contentStyle={chart.tooltipStyle} />
                  <Bar dataKey="units" name="Inventory Units" radius={[6, 6, 0, 0]}>
                    {analytics.expiry_risk_distribution.map((entry) => (
                      <Cell key={entry.key} fill={RISK_COLORS[entry.key] || '#3b82f6'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No batch inventory available.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Attention Table */}
      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Safety-Hold &amp; Expiring Inventory
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Items inside the safety window are automatically blocked from POS sale
            </p>
          </div>
          <button
            onClick={() => onNavigate('radar')}
            className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
          >
            View All in Expiry Radar <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Remaining Shelf Life</th>
                <th className="px-4 py-3">Stock</th>
                <th className="px-4 py-3">Eligibility</th>
                <th className="px-4 py-3">Recommended Discount</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {attentionBatches.map((b) => (
                <tr key={b.batch_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {b.product?.name}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {b.product?.sku} &bull; {b.product?.category}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{b.batch_code}</td>
                  <td className="px-4 py-3 text-xs font-medium">{b.remaining_shelf_life_text}</td>
                  <td className="px-4 py-3 text-xs">{b.current_qty} units</td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      eligibilityStatus={b.eligibility_status}
                      statusLabel={b.status_label}
                    />
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold">
                    {b.is_sellable ? `${b.recommended_discount_pct}% OFF` : 'Blocked (N/A)'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {b.is_sellable ? (
                      <button
                        onClick={() => {
                          onNavigate('pos');
                          onAddToCart(b);
                        }}
                        className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-blue-700"
                      >
                        <ShoppingCart className="h-3.5 w-3.5" />
                        Sell in POS
                      </button>
                    ) : (
                      <button
                        onClick={() => onNavigate('radar')}
                        className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                      >
                        Inspect
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {attentionBatches.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-xs text-slate-500">
                    All active batches have healthy shelf life (&gt;48 hours remaining).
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
