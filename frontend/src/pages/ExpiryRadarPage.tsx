import { useEffect, useState, useCallback } from 'react';
import {
  Radar,
  Clock,
  Eye,
  History,
  ArrowLeftRight,
  ShieldAlert,
  ShoppingCart,
  Trash2,
  X,
  RefreshCw,
} from 'lucide-react';
import type { Batch, BatchHistoryResponse, PricingRecommendation, Product } from '../types';
import { api } from '../api';
import { StatusBadge } from '../components/StatusBadge';
import { CustomerPriceCard } from '../components/CustomerPriceCard';

interface ExpiryRadarPageProps {
  products: Product[];
  currency: string;
  globalSearch: string;
  onAddToCart: (batch: Batch) => void;
  onNavigatePos: () => void;
  onRefreshParent: () => Promise<void>;
}

export function ExpiryRadarPage({
  products,
  currency,
  globalSearch,
  onAddToCart,
  onNavigatePos,
  onRefreshParent,
}: ExpiryRadarPageProps) {
  const [radarBatches, setRadarBatches] = useState<Batch[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [productId, setProductId] = useState<string>('');
  const [category, setCategory] = useState<string>('');
  const [riskLevel, setRiskLevel] = useState<string>('');
  const [saleEligibility, setSaleEligibility] = useState<string>('');
  const [maxHours, setMaxHours] = useState<string>('');
  const [expiryDate, setExpiryDate] = useState<string>('');
  const [search, setSearch] = useState<string>('');

  // Inspector Modal
  const [inspectBatch, setInspectBatch] = useState<Batch | null>(null);
  const [inspectTab, setInspectTab] = useState<'details' | 'pricing' | 'history' | 'movements'>('details');
  const [inspectPricing, setInspectPricing] = useState<PricingRecommendation | null>(null);
  const [inspectHistory, setInspectHistory] = useState<BatchHistoryResponse | null>(null);
  const [inspectLoading, setInspectLoading] = useState(false);

  const categories = Array.from(new Set(products.map((p) => p.category))).sort();

  const loadRadar = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getExpiryRadar({
        product_id: productId ? Number(productId) : undefined,
        category: category || undefined,
        risk_level: riskLevel || undefined,
        sale_eligibility: saleEligibility || undefined,
        max_hours: maxHours ? Number(maxHours) : undefined,
        expiry_date: expiryDate || undefined,
        search: (search || globalSearch).trim() || undefined,
      });
      setRadarBatches(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load Expiry Radar');
    } finally {
      setLoading(false);
    }
  }, [productId, category, riskLevel, saleEligibility, maxHours, expiryDate, search, globalSearch]);

  useEffect(() => {
    loadRadar();
    const timer = setInterval(loadRadar, 60000);
    return () => clearInterval(timer);
  }, [loadRadar]);

  const openInspector = async (
    batch: Batch,
    tab: 'details' | 'pricing' | 'history' | 'movements'
  ) => {
    setInspectBatch(batch);
    setInspectTab(tab);
    setInspectLoading(true);
    try {
      const [pr, hist] = await Promise.all([
        api.getPriceRecommendation(batch.batch_id, tab === 'pricing'),
        api.getBatchHistory(batch.batch_id),
      ]);
      setInspectPricing(pr);
      setInspectHistory(hist);
    } catch {
      setInspectPricing(null);
      setInspectHistory(null);
    } finally {
      setInspectLoading(false);
    }
  };

  const handleDiscard = async (b: Batch) => {
    if (!confirm(`Record ${b.current_qty} units of ${b.batch_code} as discarded waste?`)) return;
    try {
      await api.discardBatchWaste(
        b.batch_id,
        b.eligibility_status === 'EXPIRED' ? 'Expired stock disposal' : 'Safety-hold disposal'
      );
      await loadRadar();
      await onRefreshParent();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Discard failed');
    }
  };

  return (
    <div className="space-y-4">
      {/* Safety Legend Banner */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-600 dark:bg-blue-950/50 dark:text-blue-400">
              <Radar className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                Safety-First Expiry Radar
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Real-time Remaining Shelf Life = Expiry Timestamp &minus; Current Time. Auto-refreshes every 60s.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300">
              GREEN: Normal Sale (&gt;48h)
            </span>
            <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 font-semibold text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
              AMBER: Expiring Soon (24–48h)
            </span>
            <span className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-1 font-semibold text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300">
              RED: Safety Hold (&le;24h) / Expired / Blocked
            </span>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-2 gap-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-3 lg:grid-cols-7">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search SKU / batch..."
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <select
          value={productId}
          onChange={(e) => setProductId(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Products</option>
          {products.map((p) => (
            <option key={p.product_id} value={p.product_id}>
              {p.name}
            </option>
          ))}
        </select>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select
          value={riskLevel}
          onChange={(e) => setRiskLevel(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Risk Levels</option>
          <option value="GREEN">GREEN (Normal)</option>
          <option value="AMBER">AMBER (Warning)</option>
          <option value="RED">RED (Blocked / Hold)</option>
        </select>
        <select
          value={saleEligibility}
          onChange={(e) => setSaleEligibility(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Eligibility</option>
          <option value="ELIGIBLE">Eligible for Sale</option>
          <option value="BLOCKED">Blocked from Sale</option>
          <option value="EXPIRY_WARNING">Expiring Soon</option>
          <option value="SAFETY_HOLD">Safety Hold</option>
          <option value="EXPIRED">Expired</option>
          <option value="SOLD_OUT">Sold Out</option>
        </select>
        <input
          type="number"
          min="0"
          value={maxHours}
          onChange={(e) => setMaxHours(e.target.value)}
          placeholder="Max hours left"
          className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
        <div className="flex gap-1.5">
          <input
            type="date"
            value={expiryDate}
            onChange={(e) => setExpiryDate(e.target.value)}
            className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
          <button
            onClick={loadRadar}
            className="rounded-lg border border-slate-200 px-2 py-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            title="Refresh Radar"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Radar Table */}
      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">Product &amp; SKU</th>
                <th className="px-4 py-3">Batch</th>
                <th className="px-4 py-3">Expiry Date &amp; Time</th>
                <th className="px-4 py-3">Remaining Shelf Life</th>
                <th className="px-4 py-3">Qty</th>
                <th className="px-4 py-3">Cost / Price</th>
                <th className="px-4 py-3">AI Discount</th>
                <th className="px-4 py-3">Eligibility</th>
                <th className="px-4 py-3">Exposure</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {radarBatches.map((b) => (
                <tr key={b.batch_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {b.product?.name}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      <span className="font-mono">{b.product?.sku}</span> &bull; {b.product?.category}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">{b.batch_code}</td>
                  <td className="px-4 py-3 text-xs">
                    <div>
                      {b.expiry_date} {b.expiry_time ? b.expiry_time.slice(0, 5) : ''}
                    </div>
                    <div className="text-[11px] text-slate-400">{b.store_timezone}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-1.5 text-xs font-semibold">
                      <Clock className="h-3.5 w-3.5 text-slate-400" />
                      <span>{b.remaining_shelf_life_text}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold">{b.current_qty}</td>
                  <td className="px-4 py-3 text-xs">
                    <div>
                      {currency}
                      {b.product?.cost_price.toFixed(2)} /{' '}
                      <strong>
                        {currency}
                        {b.product?.base_price.toFixed(2)}
                      </strong>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold">
                    {b.is_sellable ? (
                      <span className="text-blue-600 dark:text-blue-400">
                        {b.recommended_discount_pct}% OFF
                      </span>
                    ) : (
                      <span className="text-rose-600 dark:text-rose-400">Blocked</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge
                      eligibilityStatus={b.eligibility_status}
                      statusLabel={b.status_label}
                    />
                  </td>
                  <td className="px-4 py-3 text-xs font-medium">
                    {currency}
                    {b.inventory_exposure_cost.toFixed(2)}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      <button
                        onClick={() => openInspector(b, 'details')}
                        className="rounded border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        title="Batch details & restriction reason"
                      >
                        <Eye className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => openInspector(b, 'pricing')}
                        className="rounded border border-slate-200 p-1.5 text-blue-600 hover:bg-blue-50 dark:border-slate-700 dark:text-blue-400 dark:hover:bg-slate-800"
                        title="View pricing decision"
                      >
                        <ShieldAlert className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => openInspector(b, 'history')}
                        className="rounded border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        title="View expiry history"
                      >
                        <History className="h-3.5 w-3.5" />
                      </button>
                      <button
                        onClick={() => openInspector(b, 'movements')}
                        className="rounded border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        title="View stock movement"
                      >
                        <ArrowLeftRight className="h-3.5 w-3.5" />
                      </button>
                      {b.is_sellable ? (
                        <button
                          onClick={() => {
                            onNavigatePos();
                            onAddToCart(b);
                          }}
                          className="rounded bg-blue-600 p-1.5 text-white hover:bg-blue-700"
                          title="Add to POS Cart"
                        >
                          <ShoppingCart className="h-3.5 w-3.5" />
                        </button>
                      ) : b.current_qty > 0 ? (
                        <button
                          onClick={() => handleDiscard(b)}
                          className="rounded bg-rose-600 p-1.5 text-white hover:bg-rose-700"
                          title="Discard unsafe/expired waste"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
              {radarBatches.length === 0 && (
                <tr>
                  <td colSpan={10} className="px-4 py-8 text-center text-xs text-slate-500">
                    No batches match the selected Expiry Radar filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Inspector Modal */}
      {inspectBatch && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="flex max-h-[88vh] w-full max-w-2xl flex-col rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-700 dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  {inspectBatch.product?.name} &bull;{' '}
                  <span className="font-mono text-xs">{inspectBatch.batch_code}</span>
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {inspectBatch.remaining_shelf_life_text}
                </p>
              </div>
              <button
                onClick={() => setInspectBatch(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex gap-2 border-b border-slate-200 px-5 py-2 text-xs font-semibold dark:border-slate-800">
              {(
                [
                  ['details', 'Batch & Safety'],
                  ['pricing', 'Pricing Decision'],
                  ['history', 'Expiry History'],
                  ['movements', 'Stock Movement'],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  onClick={() => setInspectTab(key)}
                  className={`rounded-lg px-3 py-1.5 ${
                    inspectTab === key
                      ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                      : 'text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-y-auto p-5 text-sm">
              {inspectLoading ? (
                <div className="py-8 text-center text-xs text-slate-500">Loading batch audit data...</div>
              ) : (
                <>
                  {inspectTab === 'details' && (
                    <div className="space-y-4">
                      <div className="flex items-center justify-between">
                        <StatusBadge
                          eligibilityStatus={inspectBatch.eligibility_status}
                          statusLabel={inspectBatch.status_label}
                        />
                        <span className="text-xs text-slate-500">
                          Precision: {inspectBatch.expiry_precision}
                        </span>
                      </div>

                      {inspectBatch.restriction_reason && (
                        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200">
                          <strong>Sale Restriction Reason:</strong> {inspectBatch.restriction_reason}
                        </div>
                      )}

                      <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
                        <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                          <div className="text-slate-500">SKU</div>
                          <div className="mt-1 font-mono font-semibold">{inspectBatch.product?.sku}</div>
                        </div>
                        <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                          <div className="text-slate-500">Available / Initial</div>
                          <div className="mt-1 font-semibold">
                            {inspectBatch.current_qty} / {inspectBatch.initial_qty} units
                          </div>
                        </div>
                        <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                          <div className="text-slate-500">Inventory Exposure</div>
                          <div className="mt-1 font-semibold">
                            {currency}
                            {inspectBatch.inventory_exposure_cost.toFixed(2)}
                          </div>
                        </div>
                        <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                          <div className="text-slate-500">Expiry Timestamp</div>
                          <div className="mt-1 font-semibold">
                            {inspectBatch.expiry_timestamp
                              ? new Date(inspectBatch.expiry_timestamp).toLocaleString()
                              : inspectBatch.expiry_date}
                          </div>
                        </div>
                        <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                          <div className="text-slate-500">Cost / Regular Price</div>
                          <div className="mt-1 font-semibold">
                            {currency}
                            {inspectBatch.product?.cost_price.toFixed(2)} / {currency}
                            {inspectBatch.product?.base_price.toFixed(2)}
                          </div>
                        </div>
                        <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800">
                          <div className="text-slate-500">Store Timezone</div>
                          <div className="mt-1 font-semibold">{inspectBatch.store_timezone}</div>
                        </div>
                      </div>
                    </div>
                  )}

                  {inspectTab === 'pricing' && inspectPricing && (
                    <CustomerPriceCard pricing={inspectPricing} currency={currency} />
                  )}

                  {inspectTab === 'history' && (
                    <div className="space-y-2">
                      {inspectHistory?.expiry_events?.length ? (
                        inspectHistory.expiry_events.map((ev, idx) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
                          >
                            <div>
                              <div className="font-semibold">{ev.event_type}</div>
                              <div className="text-slate-500">{ev.shelf_life_note}</div>
                            </div>
                            <div className="text-right text-slate-500">
                              <div>{ev.affected_qty} units</div>
                              <div>{new Date(ev.recorded_at).toLocaleString()}</div>
                            </div>
                          </div>
                        ))
                      ) : (
                        <p className="py-6 text-center text-xs text-slate-500">
                          No expiry threshold transition events recorded yet for this batch.
                        </p>
                      )}
                    </div>
                  )}

                  {inspectTab === 'movements' && (
                    <div className="space-y-2">
                      {inspectHistory?.stock_movements?.length ? (
                        inspectHistory.stock_movements.map((mv, idx) => (
                          <div
                            key={idx}
                            className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
                          >
                            <div>
                              <div className="font-semibold">{mv.movement_type}</div>
                              <div className="text-slate-500">{mv.note}</div>
                            </div>
                            <div className="text-right">
                              <div
                                className={`font-bold ${
                                  mv.qty_delta >= 0
                                    ? 'text-emerald-600 dark:text-emerald-400'
                                    : 'text-rose-600 dark:text-rose-400'
                                }`}
                              >
                                {mv.qty_delta >= 0 ? `+${mv.qty_delta}` : mv.qty_delta} units
                              </div>
                              <div className="text-slate-500">
                                {mv.qty_before} &rarr; {mv.qty_after}
                              </div>
                            </div>
                          </div>
                        ))
                      ) : (
                        <p className="py-6 text-center text-xs text-slate-500">
                          No stock movement entries recorded yet.
                        </p>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
