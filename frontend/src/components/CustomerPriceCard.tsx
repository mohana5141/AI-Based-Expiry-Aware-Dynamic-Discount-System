import { ShieldAlert, Tag } from 'lucide-react';
import type { PricingRecommendation } from '../types';

interface CustomerPriceCardProps {
  pricing: PricingRecommendation;
  currency?: string;
}

export function CustomerPriceCard({ pricing, currency = '₹' }: CustomerPriceCardProps) {
  if (!pricing.is_sellable || pricing.is_blocked || pricing.final_unit_price === null) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50/80 p-4 dark:border-rose-800/70 dark:bg-rose-950/40">
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-rose-600 dark:text-rose-400" />
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-rose-700 dark:text-rose-300">
              NOT AVAILABLE FOR SALE
            </p>
            <p className="mt-1 text-sm text-rose-800 dark:text-rose-200">
              <span className="font-semibold">Reason:</span>{' '}
              {pricing.safety_restriction || pricing.explanation}
            </p>
            <p className="mt-1.5 text-xs text-rose-600 dark:text-rose-400">
              Shelf life: {pricing.remaining_shelf_life_text}
            </p>
          </div>
        </div>
      </div>
    );
  }

  const hasDiscount = pricing.recommended_discount_pct > 0;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-900">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800/70">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Original Price
          </div>
          <div
            className={`mt-0.5 text-base font-bold ${
              hasDiscount
                ? 'text-slate-400 line-through dark:text-slate-500'
                : 'text-slate-900 dark:text-slate-100'
            }`}
          >
            {currency}
            {pricing.regular_price.toFixed(2)}
          </div>
        </div>

        <div className="rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800/70">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Discount
          </div>
          <div className="mt-0.5 flex items-center gap-1 text-base font-bold text-blue-600 dark:text-blue-400">
            <Tag className="h-3.5 w-3.5" />
            <span>{pricing.recommended_discount_pct}% OFF</span>
          </div>
        </div>

        <div className="rounded-lg bg-emerald-50/70 p-2.5 dark:bg-emerald-950/40">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
            You Save
          </div>
          <div className="mt-0.5 text-base font-bold text-emerald-700 dark:text-emerald-300">
            {currency}
            {pricing.customer_savings.toFixed(2)}
          </div>
        </div>

        <div className="rounded-lg bg-blue-50/80 p-2.5 dark:bg-blue-950/40">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-700 dark:text-blue-300">
            Today&apos;s Price
          </div>
          <div className="mt-0.5 text-lg font-extrabold text-blue-700 dark:text-blue-300">
            {currency}
            {pricing.final_unit_price.toFixed(2)}
          </div>
        </div>
      </div>

      {pricing.market_reference_price != null && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 text-xs text-slate-600 dark:border-slate-700 dark:bg-slate-800/50 dark:text-slate-300">
          <span>
            Market Reference Price: <strong>{currency}{pricing.market_reference_price.toFixed(2)}</strong>
          </span>
          <span>
            Regular Store Price: <strong>{currency}{pricing.regular_price.toFixed(2)}</strong>
          </span>
          {pricing.market_savings != null && pricing.market_savings > 0 && (
            <span className="font-semibold text-emerald-700 dark:text-emerald-300">
              Savings vs Market Price: {currency}{pricing.market_savings.toFixed(2)}
            </span>
          )}
        </div>
      )}

      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
        <span>{pricing.explanation}</span>
        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] dark:bg-slate-800">
          {pricing.policy_type} ({pricing.policy_version})
        </span>
      </div>
    </div>
  );
}
