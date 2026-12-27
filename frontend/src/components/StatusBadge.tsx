import {
  CheckCircle2,
  AlertTriangle,
  ShieldAlert,
  XCircle,
  PackageX,
  Ban,
} from 'lucide-react';

interface StatusBadgeProps {
  eligibilityStatus: string;
  statusLabel?: string;
  compact?: boolean;
}

export function StatusBadge({ eligibilityStatus, statusLabel, compact = false }: StatusBadgeProps) {
  const status = eligibilityStatus.toUpperCase();

  let styles =
    'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800/70';
  let Icon = CheckCircle2;
  let label = statusLabel || 'Normal Sale';

  if (status === 'EXPIRY_WARNING') {
    styles =
      'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800/70';
    Icon = AlertTriangle;
    label = statusLabel || 'Expiring Soon';
  } else if (status === 'SAFETY_HOLD') {
    styles =
      'bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800/70';
    Icon = ShieldAlert;
    label = statusLabel || 'Safety Hold';
  } else if (status === 'EXPIRED') {
    styles =
      'bg-red-50 text-red-800 border-red-200 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800/70';
    Icon = XCircle;
    label = statusLabel || 'Expired';
  } else if (status === 'SOLD_OUT') {
    styles =
      'bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';
    Icon = PackageX;
    label = statusLabel || 'Sold Out';
  } else if (status === 'DISCARDED' || status === 'INACTIVE_PRODUCT') {
    styles =
      'bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';
    Icon = Ban;
    label = statusLabel || (status === 'DISCARDED' ? 'Discarded' : 'Inactive');
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${
        compact ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-xs'
      } ${styles}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span>{label}</span>
    </span>
  );
}
