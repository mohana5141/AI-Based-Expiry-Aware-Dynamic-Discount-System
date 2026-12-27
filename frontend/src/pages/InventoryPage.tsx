import React, { useMemo, useState } from 'react';
import { Plus, Search, Trash2, X } from 'lucide-react';
import type { Batch, Product } from '../types';
import { api } from '../api';
import { StatusBadge } from '../components/StatusBadge';

interface InventoryPageProps {
  batches: Batch[];
  products: Product[];
  currency: string;
  globalSearch: string;
  onRefresh: () => Promise<void>;
}

export function InventoryPage({
  batches,
  products,
  currency,
  globalSearch,
  onRefresh,
}: InventoryPageProps) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [showModal, setShowModal] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    product_id: products[0]?.product_id || 1,
    batch_code: '',
    initial_qty: 20,
    manufacturing_date: new Date().toISOString().split('T')[0],
    expiry_date: new Date(Date.now() + 3 * 86400000).toISOString().split('T')[0],
    expiry_time: '20:00',
  });

  const effectiveSearch = (search || globalSearch).trim().toLowerCase();

  const filtered = useMemo(() => {
    return batches.filter((b) => {
      const matchSearch =
        !effectiveSearch ||
        b.batch_code.toLowerCase().includes(effectiveSearch) ||
        (b.product?.name.toLowerCase().includes(effectiveSearch) ?? false) ||
        (b.product?.sku.toLowerCase().includes(effectiveSearch) ?? false);
      const matchStatus = !statusFilter || b.eligibility_status === statusFilter || b.status === statusFilter;
      return matchSearch && matchStatus;
    });
  }, [batches, effectiveSearch, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  const handleCreateBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      setSaving(true);
      await api.createBatch({
        product_id: Number(form.product_id),
        batch_code: form.batch_code.trim(),
        initial_qty: Number(form.initial_qty),
        current_qty: Number(form.initial_qty),
        manufacturing_date: form.manufacturing_date || undefined,
        expiry_date: form.expiry_date,
        expiry_time: form.expiry_time ? `${form.expiry_time}:00` : undefined,
      });
      setShowModal(false);
      setForm({
        ...form,
        batch_code: '',
      });
      await onRefresh();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to create batch');
    } finally {
      setSaving(false);
    }
  };

  const handleDiscard = async (b: Batch) => {
    if (!confirm(`Discard ${b.current_qty} remaining units from batch ${b.batch_code} as waste?`)) {
      return;
    }
    try {
      await api.discardBatchWaste(
        b.batch_id,
        b.eligibility_status === 'EXPIRED' ? 'Expired stock disposal' : 'Safety-hold removal'
      );
      await onRefresh();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Failed to record waste discard');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search batch code, product, SKU..."
              className="rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="">All Statuses</option>
            <option value="NORMAL_SALE">Normal Sale</option>
            <option value="EXPIRY_WARNING">Expiring Soon</option>
            <option value="SAFETY_HOLD">Safety Hold</option>
            <option value="EXPIRED">Expired</option>
            <option value="SOLD_OUT">Sold Out</option>
            <option value="DISCARDED">Discarded</option>
          </select>
        </div>

        <button
          onClick={() => {
            setForm((prev) => ({ ...prev, product_id: products[0]?.product_id || prev.product_id }));
            setShowModal(true);
          }}
          className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
        >
          <Plus className="h-4 w-4" />
          Register Delivery Batch
        </button>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Stock</th>
                <th className="px-4 py-3">Expiry Timestamp</th>
                <th className="px-4 py-3">Remaining Shelf Life</th>
                <th className="px-4 py-3">Exposure</th>
                <th className="px-4 py-3">Eligibility</th>
                <th className="px-4 py-3 text-right">Waste Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {paged.map((b) => (
                <tr key={b.batch_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="font-mono text-xs font-semibold">{b.batch_code}</div>
                    <div className="text-[11px] text-slate-500">#{b.batch_id}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {b.product?.name}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {b.product?.sku} &bull; {b.product?.category}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <strong>{b.current_qty}</strong> / {b.initial_qty}
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div>
                      {b.expiry_date} {b.expiry_time ? `(${b.expiry_time.slice(0, 5)})` : ''}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {b.expiry_precision === 'EXACT_TIMESTAMP' ? 'Exact time' : 'Date-only convention'}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs font-medium">{b.remaining_shelf_life_text}</td>
                  <td className="px-4 py-3 text-xs">
                    {currency}
                    {b.inventory_exposure_cost.toFixed(2)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      eligibilityStatus={b.eligibility_status}
                      statusLabel={b.status_label}
                    />
                  </td>
                  <td className="px-4 py-3 text-right">
                    {b.current_qty > 0 &&
                    (b.eligibility_status === 'EXPIRED' || b.eligibility_status === 'SAFETY_HOLD') ? (
                      <button
                        onClick={() => handleDiscard(b)}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Discard
                      </button>
                    ) : (
                      <span className="text-xs text-slate-400">—</span>
                    )}
                  </td>
                </tr>
              ))}
              {paged.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-xs text-slate-500">
                    No inventory batches match your filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <span>
            Showing {paged.length} of {filtered.length} batches
          </span>
          <div className="flex items-center gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded border border-slate-200 px-2.5 py-1 disabled:opacity-40 dark:border-slate-700"
            >
              Prev
            </button>
            <span>
              Page {page} / {totalPages}
            </span>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded border border-slate-200 px-2.5 py-1 disabled:opacity-40 dark:border-slate-700"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-700 dark:bg-slate-900">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Register Inbound Perishable Batch
              </h3>
              <button
                onClick={() => setShowModal(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {error && (
              <div className="mb-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300">
                {error}
              </div>
            )}

            <form onSubmit={handleCreateBatch} className="space-y-3 text-sm">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Product
                </label>
                <select
                  value={form.product_id}
                  onChange={(e) => setForm({ ...form, product_id: Number(e.target.value) })}
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                >
                  {products.map((p) => (
                    <option key={p.product_id} value={p.product_id}>
                      {p.name} ({p.sku})
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Batch Code
                  </label>
                  <input
                    required
                    placeholder="BCH-2026-01"
                    value={form.batch_code}
                    onChange={(e) => setForm({ ...form, batch_code: e.target.value })}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Initial Quantity
                  </label>
                  <input
                    type="number"
                    min="1"
                    required
                    value={form.initial_qty}
                    onChange={(e) => setForm({ ...form, initial_qty: Number(e.target.value) })}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Expiry Date
                  </label>
                  <input
                    type="date"
                    required
                    value={form.expiry_date}
                    onChange={(e) => setForm({ ...form, expiry_date: e.target.value })}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Expiry Time (Optional)
                  </label>
                  <input
                    type="time"
                    value={form.expiry_time}
                    onChange={(e) => setForm({ ...form, expiry_time: e.target.value })}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Manufacturing Date (Optional)
                </label>
                <input
                  type="date"
                  value={form.manufacturing_date}
                  onChange={(e) => setForm({ ...form, manufacturing_date: e.target.value })}
                  className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {saving ? 'Saving...' : 'Save Batch'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
