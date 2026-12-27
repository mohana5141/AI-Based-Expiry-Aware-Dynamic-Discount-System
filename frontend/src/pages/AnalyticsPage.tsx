import { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { Calendar } from 'lucide-react';
import type {
  AnalyticsSummary,
  CategorySales,
  DiscountDistributionItem,
  ExpiryAnalyticsResponse,
  TimeseriesPoint,
} from '../types';
import { api } from '../api';
import { useChartTheme } from '../hooks/useChartTheme';

interface AnalyticsPageProps {
  currency: string;
}

const PIE_COLORS = ['#10b981', '#f59e0b', '#f43f5e', '#dc2626', '#64748b'];

export function AnalyticsPage({ currency }: AnalyticsPageProps) {
  const chart = useChartTheme();
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const [overview, setOverview] = useState<AnalyticsSummary | null>(null);
  const [timeseries, setTimeseries] = useState<TimeseriesPoint[]>([]);
  const [categories, setCategories] = useState<CategorySales[]>([]);
  const [discounts, setDiscounts] = useState<DiscountDistributionItem[]>([]);
  const [expiryData, setExpiryData] = useState<ExpiryAnalyticsResponse | null>(null);

  useEffect(() => {
    const load = async () => {
      const [ov, ts, cats, discs, exp] = await Promise.all([
        api.getAnalyticsOverview(startDate || undefined, endDate || undefined),
        api.getAnalyticsTimeseries(startDate || undefined, endDate || undefined),
        api.getAnalyticsCategories(startDate || undefined, endDate || undefined),
        api.getAnalyticsDiscounts(startDate || undefined, endDate || undefined),
        api.getAnalyticsExpiry(),
      ]);
      setOverview(ov);
      setTimeseries(ts);
      setCategories(cats);
      setDiscounts(discs);
      setExpiryData(exp);
    };
    load();
  }, [startDate, endDate]);

  return (
    <div className="space-y-6">
      {/* Date Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-700 dark:text-slate-300">
          <Calendar className="h-4 w-4 text-blue-600 dark:text-blue-400" />
          <span>Date Range Filter</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
          />
          <span className="text-slate-400">to</span>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
          />
          {(startDate || endDate) && (
            <button
              onClick={() => {
                setStartDate('');
                setEndDate('');
              }}
              className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Financial Metrics Clarified */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Revenue (Paid)</div>
          <div className="mt-1 text-lg font-bold">
            {currency}
            {(overview?.revenue ?? 0).toFixed(2)}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Contribution Profit</div>
          <div className="mt-1 text-lg font-bold text-emerald-600 dark:text-emerald-400">
            {currency}
            {(overview?.contribution_profit ?? 0).toFixed(2)}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Customer Savings</div>
          <div className="mt-1 text-lg font-bold text-blue-600 dark:text-blue-400">
            {currency}
            {(overview?.customer_savings ?? 0).toFixed(2)}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Avg Discount</div>
          <div className="mt-1 text-lg font-bold">{overview?.avg_discount_pct ?? 0}%</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Actual Waste Cost</div>
          <div className="mt-1 text-lg font-bold text-rose-600 dark:text-rose-400">
            {currency}
            {(overview?.actual_waste_cost ?? 0).toFixed(2)}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Sell-Through Rate</div>
          <div className="mt-1 text-lg font-bold">{overview?.sell_through_rate_pct ?? 0}%</div>
        </div>
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-1 text-sm font-bold">Revenue, Contribution Profit &amp; Waste Cost</h3>
          <p className="mb-4 text-xs text-slate-500">
            Contribution Profit = Revenue &minus; Cost of Goods Sold
          </p>
          <div className="h-64 w-full">
            {timeseries.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={timeseries}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chart.gridStroke} />
                  <XAxis dataKey="date" stroke={chart.axisStroke} fontSize={11} />
                  <YAxis stroke={chart.axisStroke} fontSize={11} />
                  <Tooltip contentStyle={chart.tooltipStyle} />
                  <Legend wrapperStyle={chart.legendStyle} />
                  <Line type="monotone" dataKey="revenue" name="Revenue" stroke="#2563eb" strokeWidth={2} />
                  <Line
                    type="monotone"
                    dataKey="contribution_profit"
                    name="Contribution Profit"
                    stroke="#10b981"
                    strokeWidth={2}
                  />
                  <Line
                    type="monotone"
                    dataKey="waste_cost"
                    name="Actual Waste Cost"
                    stroke="#f43f5e"
                    strokeWidth={2}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No transactions in selected date window.
              </div>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-1 text-sm font-bold">Units Sold vs Discarded Waste Units</h3>
          <p className="mb-4 text-xs text-slate-500">Daily unit throughput vs waste</p>
          <div className="h-64 w-full">
            {timeseries.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={timeseries}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chart.gridStroke} />
                  <XAxis dataKey="date" stroke={chart.axisStroke} fontSize={11} />
                  <YAxis stroke={chart.axisStroke} fontSize={11} />
                  <Tooltip contentStyle={chart.tooltipStyle} />
                  <Legend wrapperStyle={chart.legendStyle} />
                  <Bar dataKey="units_sold" name="Units Sold" fill="#2563eb" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="waste_units" name="Waste Units" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No unit movement recorded in selected window.
              </div>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-1 text-sm font-bold">Discount Tier Distribution</h3>
          <p className="mb-4 text-xs text-slate-500">Units sold across RL &amp; baseline discount tiers</p>
          <div className="h-64 w-full">
            {discounts.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={discounts.map((d) => ({ ...d, tier: `${d.discount_pct}%` }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chart.gridStroke} />
                  <XAxis dataKey="tier" stroke={chart.axisStroke} fontSize={11} />
                  <YAxis stroke={chart.axisStroke} fontSize={11} />
                  <Tooltip contentStyle={chart.tooltipStyle} />
                  <Legend wrapperStyle={chart.legendStyle} />
                  <Bar dataKey="count" name="Units Sold" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No discounted sales yet.
              </div>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-1 text-sm font-bold">Expiry Risk Distribution (Batches)</h3>
          <p className="mb-4 text-xs text-slate-500">
            Inventory Exposure at Risk: {currency}
            {(overview?.inventory_exposure_cost ?? 0).toFixed(2)}
          </p>
          <div className="h-64 w-full">
            {expiryData?.risk_distribution?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={expiryData.risk_distribution}
                    dataKey="batches"
                    nameKey="label"
                    cx="50%"
                    cy="50%"
                    outerRadius={85}
                    label
                  >
                    {expiryData.risk_distribution.map((entry, idx) => (
                      <Cell key={entry.key} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={chart.tooltipStyle} />
                  <Legend wrapperStyle={chart.legendStyle} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No batch distribution data.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Category Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h3 className="mb-3 text-sm font-bold">Category Revenue &amp; Contribution Profit</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
              <tr>
                <th className="py-2">Category</th>
                <th className="py-2">Units Sold</th>
                <th className="py-2">Revenue</th>
                <th className="py-2">Contribution Profit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {categories.map((c) => (
                <tr key={c.category}>
                  <td className="py-2 font-semibold">{c.category}</td>
                  <td className="py-2">{c.units}</td>
                  <td className="py-2">
                    {currency}
                    {c.revenue.toFixed(2)}
                  </td>
                  <td className="py-2 font-semibold text-emerald-600 dark:text-emerald-400">
                    {currency}
                    {c.profit.toFixed(2)}
                  </td>
                </tr>
              ))}
              {categories.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-6 text-center text-slate-500">
                    No category sales in selected date range.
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
