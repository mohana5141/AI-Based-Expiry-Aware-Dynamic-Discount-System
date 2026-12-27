import React, { useState } from 'react';
import {
  LayoutDashboard,
  Tag,
  Package,
  Radar,
  ShoppingCart,
  Receipt,
  Scale,
  BrainCircuit,
  BarChart3,
  Settings,
  Sun,
  Moon,
  Database,
  Bell,
  Search,
  RefreshCw,
  Menu,
  X,
  ShieldCheck,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import type { HealthInfo, NavTab, NotificationAlert } from '../types';
import { StatusBadge } from './StatusBadge';

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  globalSearch: string;
  onGlobalSearchChange: (val: string) => void;
  health: HealthInfo | null;
  notifications: NotificationAlert[];
  loading: boolean;
  onRefresh: () => void;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'products', label: 'Products', icon: Tag },
  { id: 'inventory', label: 'Inventory', icon: Package },
  { id: 'radar', label: 'Expiry Radar', icon: Radar },
  { id: 'pos', label: 'POS Checkout', icon: ShoppingCart },
  { id: 'sales', label: 'Sales History', icon: Receipt },
  { id: 'decisions', label: 'Pricing Decisions', icon: Scale },
  { id: 'rl', label: 'RL Performance', icon: BrainCircuit },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'settings', label: 'Settings', icon: Settings },
];

const TAB_TITLES: Record<NavTab, { title: string; subtitle: string }> = {
  overview: { title: 'Executive Overview', subtitle: 'Real-time safety-first retail inventory & pricing telemetry' },
  products: { title: 'Product Catalog', subtitle: 'Manage SKUs, regular store pricing, cost floors & market benchmarks' },
  inventory: { title: 'Batch Inventory', subtitle: 'Track shelf-life timestamps, stock quantities & waste write-offs' },
  radar: { title: 'Expiry Radar', subtitle: 'Real-time shelf-life risk monitoring & safety-hold enforcement' },
  pos: { title: 'POS Checkout', subtitle: 'Safety-verified barcode scan, live AI discounting & transparent receipts' },
  sales: { title: 'Sales History', subtitle: 'Audited transaction log with customer savings & contribution profit' },
  decisions: { title: 'Pricing Decisions', subtitle: 'Explainable RL & safety-gate decision audit trail' },
  rl: { title: 'RL Performance', subtitle: '36-state Q-Learning policy metrics & synthetic benchmark vs baseline' },
  analytics: { title: 'Retail Analytics', subtitle: 'Revenue, contribution profit, customer savings & waste analytics' },
  settings: { title: 'Settings & Safety Policy', subtitle: 'Configure expiry windows, category rules, pricing floors & theme' },
};

export function Layout({
  activeTab,
  onSelectTab,
  globalSearch,
  onGlobalSearchChange,
  health,
  notifications,
  loading,
  onRefresh,
  children,
}: LayoutProps) {
  const { theme, toggleTheme } = useTheme();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const urgentCount = notifications.filter(
    (n) => n.eligibility_status === 'SAFETY_HOLD' || n.eligibility_status === 'EXPIRED'
  ).length;

  const meta = TAB_TITLES[activeTab];

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Mobile Sidebar Backdrop */}
      {mobileNavOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 lg:hidden"
          onClick={() => setMobileNavOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform duration-200 dark:border-slate-800 dark:bg-slate-900 lg:static lg:translate-x-0 ${
          mobileNavOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
                SmartRetail AI
              </div>
              <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                Safety-First Pricing
              </div>
            </div>
          </div>
          <button
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 lg:hidden"
            onClick={() => setMobileNavOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  onSelectTab(item.id);
                  setMobileNavOpen(false);
                }}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100'
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </span>
                {item.id === 'radar' && urgentCount > 0 && (
                  <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-bold text-rose-700 dark:bg-rose-950 dark:text-rose-300">
                    {urgentCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-4 text-xs dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
            <span className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.database_connected ? 'bg-emerald-500' : 'bg-rose-500'
                }`}
              />
              MongoDB {health?.environment_type || 'Local'}
            </span>
            <span className="font-mono text-[11px]">
              {health ? `${health.database_ping_ms}ms` : '--'}
            </span>
          </div>
          <div className="mt-2 flex items-center justify-between text-slate-600 dark:text-slate-400">
            <span className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.model_loaded ? 'bg-blue-500' : 'bg-amber-500'
                }`}
              />
              RL Policy
            </span>
            <span className="font-mono text-[11px]">
              {health?.model_loaded ? health.model_version : 'Fallback'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
                onClick={() => setMobileNavOpen(true)}
                aria-label="Open navigation"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <h1 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white sm:text-xl">
                  {meta.title}
                </h1>
                <p className="hidden text-xs text-slate-500 dark:text-slate-400 sm:block">
                  {meta.subtitle}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2 sm:gap-3">
              {/* Global Search */}
              <div className="relative hidden md:block">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={globalSearch}
                  onChange={(e) => onGlobalSearchChange(e.target.value)}
                  placeholder="Search SKU, product, batch..."
                  className="w-56 rounded-lg border border-slate-200 bg-slate-50 py-1.5 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                />
              </div>

              {/* Database Status Pill */}
              <div
                className={`hidden items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium sm:flex ${
                  health?.database_connected
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/70 dark:bg-emerald-950/40 dark:text-emerald-300'
                    : 'border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-300'
                }`}
                title={
                  health?.database_connected
                    ? `Connected to ${health.database_name} (${health.environment_type})`
                    : 'MongoDB Disconnected'
                }
              >
                <Database className="h-3.5 w-3.5" />
                <span>{health?.database_connected ? 'MongoDB' : 'DB Offline'}</span>
              </div>

              {/* Notifications Dropdown */}
              <div className="relative">
                <button
                  onClick={() => setNotifOpen((prev) => !prev)}
                  className="relative rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                  aria-label="Safety and expiry notifications"
                >
                  <Bell className="h-4 w-4" />
                  {notifications.length > 0 && (
                    <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
                      {notifications.length}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-lg dark:border-slate-700 dark:bg-slate-900 sm:w-96">
                    <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
                      <span className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                        Safety & Expiry Alerts ({notifications.length})
                      </span>
                      <button
                        className="text-xs font-medium text-blue-600 hover:underline dark:text-blue-400"
                        onClick={() => {
                          setNotifOpen(false);
                          onSelectTab('radar');
                        }}
                      >
                        Open Radar
                      </button>
                    </div>
                    <div className="max-h-72 space-y-2 overflow-y-auto">
                      {notifications.length === 0 ? (
                        <p className="py-4 text-center text-xs text-slate-500">
                          No urgent safety holds or expiring batches.
                        </p>
                      ) : (
                        notifications.slice(0, 8).map((n) => (
                          <button
                            key={n.batch_id}
                            onClick={() => {
                              setNotifOpen(false);
                              onSelectTab('radar');
                            }}
                            className="w-full rounded-lg border border-slate-100 bg-slate-50/70 p-2.5 text-left hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-800/50 dark:hover:bg-slate-800"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                                {n.product_name}
                              </span>
                              <StatusBadge
                                eligibilityStatus={n.eligibility_status}
                                statusLabel={n.status_label}
                                compact
                              />
                            </div>
                            <p className="mt-1 text-[11px] text-slate-600 dark:text-slate-400">
                              {n.batch_code} &bull; {n.current_qty} units &bull; {n.remaining_shelf_life_text}
                            </p>
                          </button>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Theme Toggle */}
              <button
                onClick={toggleTheme}
                className="rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
                title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Mode`}
              >
                {theme === 'dark' ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
              </button>

              {/* Refresh Button */}
              <button
                onClick={onRefresh}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                <span className="hidden sm:inline">{loading ? 'Syncing' : 'Refresh'}</span>
              </button>
            </div>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
