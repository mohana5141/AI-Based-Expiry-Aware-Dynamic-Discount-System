import { useEffect, useState } from 'react';
import { Receipt, Search } from 'lucide-react';
import type { SaleReceipt } from '../types';
import { api } from '../api';

interface SalesHistoryPageProps {
  currency: string;
  globalSearch: string;
}

export function SalesHistoryPage({ currency, globalSearch }: SalesHistoryPageProps) {
  const [sales, setSales] = useState<SaleReceipt[]>([]);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(false);

  const loadSales = async () => {
    try {
      setLoading(true);
      const data = await api.getSales(100, startDate || undefined, endDate || undefined);
      setSales(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSales();
  }, [startDate, endDate]);

  const effectiveSearch = (search || globalSearch).trim().toLowerCase();
  const filtered = sales.filter((s) => {
    if (!effectiveSearch) return true;
    return (
      s.sale_code.toLowerCase().includes(effectiveSearch) ||
      s.items.some((it) => it.product_name.toLowerCase().includes(effectiveSearch))
    );
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search receipt ID or product..."
              className="rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-9 pr-3 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <span className="text-xs text-slate-400">to</span>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
        </div>
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <Receipt className="h-4 w-4" />
          <span>{loading ? 'Loading...' : `${filtered.length} transactions`}</span>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">Transaction ID</th>
                <th className="px-4 py-3">Date &amp; Time</th>
                <th className="px-4 py-3">Line Items &amp; Discounts</th>
                <th className="px-4 py-3">Customer Savings</th>
                <th className="px-4 py-3">Paid</th>
                <th className="px-4 py-3">Contribution Profit</th>
                <th className="px-4 py-3">Payment</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filtered.map((s) => (
                <tr key={s.sale_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3 font-mono text-xs font-semibold">{s.sale_code}</td>
                  <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-400">
                    {new Date(s.sold_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <ul className="space-y-1">
                      {s.items.map((it) => (
                        <li key={it.item_id}>
                          <strong>{it.quantity}x</strong> {it.product_name} @ {currency}
                          {it.final_unit_price.toFixed(2)}{' '}
                          <span className="text-blue-600 dark:text-blue-400">
                            (-{it.discount_pct}%)
                          </span>
                        </li>
                      ))}
                    </ul>
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-blue-600 dark:text-blue-400">
                    {currency}
                    {s.total_customer_savings.toFixed(2)}
                  </td>
                  <td className="px-4 py-3 text-xs font-bold">
                    {currency}
                    {s.total_amount.toFixed(2)}
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                    +{currency}
                    {s.total_profit.toFixed(2)}
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold dark:bg-slate-800">
                      {s.payment_method}
                    </span>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-xs text-slate-500">
                    No transactions recorded for the selected filters.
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
