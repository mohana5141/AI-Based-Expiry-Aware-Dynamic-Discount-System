import React, { useMemo, useState } from 'react';
import {
  Barcode,
  Search,
  ShoppingCart,
  ShieldAlert,
  Trash2,
  Plus,
  Minus,
  CheckCircle2,
  CreditCard,
  AlertTriangle,
  X,
} from 'lucide-react';
import type {
  Batch,
  CartItem,
  CartValidationResponse,
  PricingRecommendation,
  SaleReceipt,
} from '../types';
import { api } from '../api';
import { StatusBadge } from '../components/StatusBadge';
import { CustomerPriceCard } from '../components/CustomerPriceCard';

interface PosCheckoutPageProps {
  batches: Batch[];
  cart: CartItem[];
  setCart: React.Dispatch<React.SetStateAction<CartItem[]>>;
  currency: string;
  onAddToCart: (batch: Batch) => Promise<void>;
  onCheckoutComplete: () => Promise<void>;
}

export function PosCheckoutPage({
  batches,
  cart,
  setCart,
  currency,
  onAddToCart,
  onCheckoutComplete,
}: PosCheckoutPageProps) {
  const [search, setSearch] = useState('');
  const [barcodeInput, setBarcodeInput] = useState('');
  const [scanAlert, setScanAlert] = useState<{ type: 'error' | 'info'; message: string } | null>(
    null
  );
  const [paymentMethod, setPaymentMethod] = useState<'CASH' | 'CARD' | 'UPI'>('CARD');
  const [posLoading, setPosLoading] = useState(false);
  const [cartValidation, setCartValidation] = useState<CartValidationResponse | null>(null);
  const [lastReceipt, setLastReceipt] = useState<SaleReceipt | null>(null);
  const [previewPricing, setPreviewPricing] = useState<PricingRecommendation | null>(null);

  const filteredBatches = useMemo(() => {
    const q = search.trim().toLowerCase();
    return batches.filter((b) => {
      if (b.status === 'SOLD_OUT' || b.status === 'DISCARDED') return false;
      if (!q) return true;
      return (
        b.batch_code.toLowerCase().includes(q) ||
        (b.product?.name.toLowerCase().includes(q) ?? false) ||
        (b.product?.sku.toLowerCase().includes(q) ?? false)
      );
    });
  }, [batches, search]);

  const handleBarcodeScan = async (e: React.FormEvent) => {
    e.preventDefault();
    const code = barcodeInput.trim().toLowerCase();
    if (!code) return;
    setScanAlert(null);

    const match = batches.find(
      (b) =>
        b.batch_code.toLowerCase() === code ||
        (b.product?.sku.toLowerCase() === code && b.is_sellable)
    ) || batches.find((b) => b.product?.sku.toLowerCase() === code);

    if (!match) {
      setScanAlert({ type: 'error', message: `No batch or SKU matched barcode '${barcodeInput.trim()}'.` });
      return;
    }

    if (!match.is_sellable) {
      setScanAlert({
        type: 'error',
        message: `BLOCKED FROM SALE (${match.status_label}): ${match.product?.name} [${match.batch_code}] — ${
          match.restriction_reason || match.remaining_shelf_life_text
        }`,
      });
      return;
    }

    await onAddToCart(match);
    setBarcodeInput('');
    setScanAlert({
      type: 'info',
      message: `Scanned and added ${match.product?.name} (${match.batch_code}) to cart.`,
    });
  };

  const handlePreviewPrice = async (b: Batch) => {
    try {
      const pr = await api.getPriceRecommendation(b.batch_id, false);
      setPreviewPricing(pr);
    } catch (err: unknown) {
      setScanAlert({
        type: 'error',
        message: err instanceof Error ? err.message : 'Unable to fetch pricing',
      });
    }
  };

  const handleUpdateQty = (batchId: number, delta: number) => {
    setCart((prev) =>
      prev
        .map((item) => {
          if (item.batch.batch_id !== batchId) return item;
          const next = item.quantity + delta;
          if (next > item.batch.current_qty) {
            setScanAlert({
              type: 'error',
              message: `Maximum available stock for ${item.batch.batch_code} is ${item.batch.current_qty}.`,
            });
            return item;
          }
          return { ...item, quantity: next };
        })
        .filter((item) => item.quantity > 0)
    );
    setCartValidation(null);
  };

  const handleValidateCart = async (): Promise<CartValidationResponse | null> => {
    if (cart.length === 0) return null;
    try {
      setPosLoading(true);
      const res = await api.validateCart(
        cart.map((c) => ({ batch_id: c.batch.batch_id, quantity: c.quantity }))
      );
      setCartValidation(res);

      // Sync invalidated items out of active cart if any became ineligible
      if (res.has_invalid_items) {
        const validIds = new Set(res.valid_items.map((v) => v.batch_id));
        setCart((prev) => prev.filter((item) => validIds.has(item.batch.batch_id)));
      }
      return res;
    } catch (err: unknown) {
      setScanAlert({
        type: 'error',
        message: err instanceof Error ? err.message : 'Cart validation failed',
      });
      return null;
    } finally {
      setPosLoading(false);
    }
  };

  const handleCheckout = async () => {
    if (cart.length === 0) return;
    setScanAlert(null);

    const validation = await handleValidateCart();
    if (!validation) return;
    if (validation.has_invalid_items) {
      setScanAlert({
        type: 'error',
        message:
          'Some items in your cart became ineligible or changed stock and were removed. Please review the updated cart before completing checkout.',
      });
      return;
    }

    try {
      setPosLoading(true);
      const idempotencyKey = `pos-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const receipt = await api.checkout(
        cart.map((i) => ({ batch_id: i.batch.batch_id, quantity: i.quantity })),
        paymentMethod,
        idempotencyKey
      );
      setLastReceipt(receipt);
      setCart([]);
      setCartValidation(null);
      await onCheckoutComplete();
    } catch (err: unknown) {
      setScanAlert({
        type: 'error',
        message: err instanceof Error ? err.message : 'Checkout rejected by backend safety guard',
      });
    } finally {
      setPosLoading(false);
    }
  };

  const cartRegular = cart.reduce(
    (sum, it) => sum + it.pricing.regular_price * it.quantity,
    0
  );
  const cartFinal = cart.reduce(
    (sum, it) => sum + (it.pricing.final_unit_price ?? it.pricing.regular_price) * it.quantity,
    0
  );
  const cartSavings = Math.max(0, cartRegular - cartFinal);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left: Catalog & Barcode Scanner */}
      <div className="space-y-4 lg:col-span-7 xl:col-span-8">
        <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 sm:grid-cols-2">
          <form onSubmit={handleBarcodeScan} className="flex gap-2">
            <div className="relative flex-1">
              <Barcode className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={barcodeInput}
                onChange={(e) => setBarcodeInput(e.target.value)}
                placeholder="Scan barcode (SKU or Batch Code)..."
                className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs font-mono dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-blue-600 dark:hover:bg-blue-700"
            >
              Scan
            </button>
          </form>

          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search products, SKU, or batch code..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
        </div>

        {scanAlert && (
          <div
            className={`flex items-start gap-2 rounded-xl border px-4 py-3 text-xs ${
              scanAlert.type === 'error'
                ? 'border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200'
                : 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200'
            }`}
          >
            {scanAlert.type === 'error' ? (
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <span className="flex-1">{scanAlert.message}</span>
            <button onClick={() => setScanAlert(null)}>
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {filteredBatches.map((b) => {
            const regularPrice = b.product?.base_price ?? 0;
            const discPct = b.recommended_discount_pct;
            const discAmt = Number(((regularPrice * discPct) / 100).toFixed(2));
            const finalPrice = Number((regularPrice - discAmt).toFixed(2));

            return (
              <div
                key={b.batch_id}
                className={`flex flex-col justify-between rounded-xl border p-4 ${
                  b.is_sellable
                    ? 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
                    : 'border-rose-200 bg-rose-50/40 dark:border-rose-900/60 dark:bg-rose-950/20'
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <StatusBadge
                      eligibilityStatus={b.eligibility_status}
                      statusLabel={b.status_label}
                      compact
                    />
                    <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                      {b.current_qty} left
                    </span>
                  </div>

                  <h3 className="mt-2.5 text-sm font-bold text-slate-900 dark:text-white">
                    {b.product?.name}
                  </h3>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                    {b.product?.sku} &bull; {b.batch_code}
                  </div>
                  <div className="mt-1 text-xs font-medium text-slate-600 dark:text-slate-300">
                    {b.remaining_shelf_life_text}
                  </div>

                  {b.is_sellable ? (
                    <div className="mt-3 rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-800/70">
                      <div className="flex items-baseline justify-between">
                        <span className="text-slate-500">Original Price</span>
                        <span className={discPct > 0 ? 'text-slate-400 line-through' : 'font-semibold'}>
                          {currency}
                          {regularPrice.toFixed(2)}
                        </span>
                      </div>
                      {discPct > 0 && (
                        <>
                          <div className="mt-1 flex items-baseline justify-between text-blue-600 dark:text-blue-400">
                            <span>Discount ({discPct}% OFF)</span>
                            <span className="font-semibold">
                              You Save {currency}
                              {discAmt.toFixed(2)}
                            </span>
                          </div>
                        </>
                      )}
                      <div className="mt-1.5 flex items-baseline justify-between border-t border-slate-200 pt-1.5 dark:border-slate-700">
                        <span className="font-semibold text-slate-700 dark:text-slate-200">
                          Today&apos;s Price
                        </span>
                        <span className="text-base font-extrabold text-blue-700 dark:text-blue-300">
                          {currency}
                          {finalPrice.toFixed(2)}
                        </span>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-800 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-200">
                      <div className="font-bold uppercase tracking-wider">NOT AVAILABLE FOR SALE</div>
                      <p className="mt-1 text-[11px]">
                        {b.restriction_reason || 'Blocked by safety policy.'}
                      </p>
                    </div>
                  )}
                </div>

                <div className="mt-3 flex gap-2">
                  <button
                    onClick={() => handlePreviewPrice(b)}
                    className="rounded-lg border border-slate-200 px-2.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                  >
                    Breakdown
                  </button>
                  {b.is_sellable && (
                    <button
                      onClick={() => onAddToCart(b)}
                      disabled={posLoading}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                    >
                      <ShoppingCart className="h-3.5 w-3.5" />
                      Add to Cart
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Right: Register Cart */}
      <div className="lg:col-span-5 xl:col-span-4">
        <div className="sticky top-20 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">POS Register Cart</h2>
            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
              {cart.reduce((s, i) => s + i.quantity, 0)} items
            </span>
          </div>

          {cartValidation?.has_invalid_items && (
            <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
              <div className="flex items-center gap-1.5 font-bold">
                <AlertTriangle className="h-4 w-4" />
                Cart Updated for Safety
              </div>
              <ul className="mt-1 list-disc pl-4 space-y-0.5">
                {cartValidation.invalid_items.map((inv) => (
                  <li key={inv.batch_id}>
                    {inv.product_name} ({inv.batch_code}): {inv.reason}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="mt-3 max-h-80 space-y-2.5 overflow-y-auto">
            {cart.map((item) => {
              const unitFinal = item.pricing.final_unit_price ?? item.pricing.regular_price;
              return (
                <div
                  key={item.batch.batch_id}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-800/50"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold text-slate-900 dark:text-white">
                        {item.pricing.product_name}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {item.batch.batch_code} &bull; {item.pricing.remaining_shelf_life_text}
                      </div>
                    </div>
                    <button
                      onClick={() => handleUpdateQty(item.batch.batch_id, -item.quantity)}
                      className="text-slate-400 hover:text-rose-600"
                      title="Remove item"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <div className="mt-2 flex items-center justify-between text-xs">
                    <div>
                      <span className="text-slate-500">
                        {currency}
                        {item.pricing.regular_price.toFixed(2)}
                      </span>
                      {item.pricing.recommended_discount_pct > 0 && (
                        <span className="ml-1.5 font-semibold text-blue-600 dark:text-blue-400">
                          -{item.pricing.recommended_discount_pct}%
                        </span>
                      )}{' '}
                      &rarr;{' '}
                      <strong>
                        {currency}
                        {unitFinal.toFixed(2)}
                      </strong>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => handleUpdateQty(item.batch.batch_id, -1)}
                        className="rounded border border-slate-200 bg-white p-1 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900"
                      >
                        <Minus className="h-3 w-3" />
                      </button>
                      <span className="w-5 text-center font-bold">{item.quantity}</span>
                      <button
                        onClick={() => handleUpdateQty(item.batch.batch_id, 1)}
                        className="rounded border border-slate-200 bg-white p-1 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900"
                      >
                        <Plus className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}

            {cart.length === 0 && (
              <div className="py-10 text-center text-xs text-slate-500">
                Cart is empty. Scan a barcode or add an eligible batch.
              </div>
            )}
          </div>

          {/* Totals & Payment */}
          <div className="mt-4 space-y-2 border-t border-slate-200 pt-4 text-xs dark:border-slate-800">
            <div className="flex justify-between text-slate-600 dark:text-slate-400">
              <span>Regular Subtotal</span>
              <span>
                {currency}
                {cartRegular.toFixed(2)}
              </span>
            </div>
            <div className="flex justify-between font-semibold text-emerald-600 dark:text-emerald-400">
              <span>Customer Discount Savings</span>
              <span>
                -{currency}
                {cartSavings.toFixed(2)}
              </span>
            </div>
            <div className="flex justify-between border-t border-slate-200 pt-2 text-base font-extrabold text-slate-900 dark:border-slate-800 dark:text-white">
              <span>Final Payable</span>
              <span>
                {currency}
                {cartFinal.toFixed(2)}
              </span>
            </div>

            <div className="pt-2">
              <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Payment Method
              </label>
              <div className="grid grid-cols-3 gap-2">
                {(['CARD', 'CASH', 'UPI'] as const).map((pm) => (
                  <button
                    key={pm}
                    type="button"
                    onClick={() => setPaymentMethod(pm)}
                    className={`rounded-lg border py-1.5 text-xs font-semibold ${
                      paymentMethod === pm
                        ? 'border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                        : 'border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300'
                    }`}
                  >
                    {pm}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={handleValidateCart}
                disabled={cart.length === 0 || posLoading}
                className="rounded-lg border border-slate-200 px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-40 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                Verify Cart
              </button>
              <button
                type="button"
                onClick={handleCheckout}
                disabled={cart.length === 0 || posLoading}
                className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-40"
              >
                <CreditCard className="h-4 w-4" />
                {posLoading ? 'Validating & Paying...' : `Checkout (${paymentMethod})`}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Pricing Breakdown Modal */}
      {previewPricing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-xl rounded-xl border border-slate-200 bg-white p-5 shadow-xl dark:border-slate-700 dark:bg-slate-900">
            <div className="mb-3 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  {previewPricing.product_name} ({previewPricing.batch_code})
                </h3>
                <p className="text-xs text-slate-500">
                  SKU: {previewPricing.sku} &bull; {previewPricing.remaining_shelf_life_text}
                </p>
              </div>
              <button
                onClick={() => setPreviewPricing(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <CustomerPriceCard pricing={previewPricing} currency={currency} />
          </div>
        </div>
      )}

      {/* Receipt Modal */}
      {lastReceipt && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-700 dark:bg-slate-900">
            <div className="flex items-start justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
              <div>
                <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-5 w-5" />
                  <h3 className="text-base font-bold">Checkout Receipt</h3>
                </div>
                <p className="mt-1 font-mono text-xs text-slate-500">
                  {lastReceipt.sale_code} &bull; {new Date(lastReceipt.sold_at).toLocaleString()}
                </p>
              </div>
              <button
                onClick={() => setLastReceipt(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-2.5 text-xs">
              {lastReceipt.items.map((it) => (
                <div
                  key={it.item_id}
                  className="flex items-start justify-between border-b border-slate-100 pb-2 dark:border-slate-800"
                >
                  <div>
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {it.quantity}x {it.product_name}
                    </div>
                    <div className="text-slate-500">
                      Regular: {currency}
                      {it.base_unit_price.toFixed(2)} | Discount: {it.discount_pct}% (-{currency}
                      {it.discount_amount.toFixed(2)}) | Final: {currency}
                      {it.final_unit_price.toFixed(2)}/ea
                    </div>
                  </div>
                  <div className="text-right font-bold text-slate-900 dark:text-white">
                    {currency}
                    {it.line_total.toFixed(2)}
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-4 space-y-1.5 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800">
              <div className="flex justify-between text-slate-500">
                <span>Regular Total</span>
                <span>
                  {currency}
                  {lastReceipt.total_regular_amount.toFixed(2)}
                </span>
              </div>
              <div className="flex justify-between font-bold text-emerald-600 dark:text-emerald-400">
                <span>Total Customer Savings</span>
                <span>
                  {currency}
                  {lastReceipt.total_customer_savings.toFixed(2)}
                </span>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-1.5 text-sm font-extrabold text-slate-900 dark:border-slate-700 dark:text-white">
                <span>Total Paid ({lastReceipt.payment_method})</span>
                <span>
                  {currency}
                  {lastReceipt.total_amount.toFixed(2)}
                </span>
              </div>
            </div>

            <button
              onClick={() => setLastReceipt(null)}
              className="mt-4 w-full rounded-lg bg-blue-600 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              Done
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
