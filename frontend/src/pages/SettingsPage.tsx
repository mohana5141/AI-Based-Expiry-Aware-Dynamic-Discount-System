import React, { useEffect, useState } from 'react';
import { Save, Sun, Moon, Database, ShieldCheck, CheckCircle2 } from 'lucide-react';
import type { PolicySettingsConfig, SystemInfo } from '../types';
import { api } from '../api';
import { useTheme } from '../context/ThemeContext';

interface SettingsPageProps {
  onConfigUpdated: () => Promise<void>;
}

export function SettingsPage({ onConfigUpdated }: SettingsPageProps) {
  const { theme, setTheme } = useTheme();
  const [config, setConfig] = useState<PolicySettingsConfig | null>(null);
  const [sysInfo, setSysInfo] = useState<SystemInfo | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [newCatName, setNewCatName] = useState('');
  const [newCatWarn, setNewCatWarn] = useState('48');
  const [newCatBlock, setNewCatBlock] = useState('24');

  useEffect(() => {
    Promise.all([api.getSettingsConfig(), api.getSystemInfo()]).then(([cfg, sys]) => {
      setConfig(cfg);
      setSysInfo(sys);
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setErrorMsg(null);
    setSavedMsg(null);
    try {
      setSaving(true);
      const updated = await api.updateSettingsConfig({
        store_timezone: config.store_timezone,
        currency_symbol: config.currency_symbol,
        expiry_warning_hours: Number(config.expiry_warning_hours),
        safety_blocking_hours: Number(config.safety_blocking_hours),
        default_date_only_expiry_time: config.default_date_only_expiry_time,
        category_safety_policies: config.category_safety_policies,
        max_permitted_discount_pct: Number(config.max_permitted_discount_pct),
        min_permitted_selling_price: Number(config.min_permitted_selling_price),
        cost_floor_enforced: config.cost_floor_enforced,
        theme,
      });
      setConfig(updated);
      setSavedMsg('Backend policy settings persisted to MongoDB.');
      await onConfigUpdated();
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  const handleAddCategoryPolicy = () => {
    if (!config || !newCatName.trim()) return;
    setConfig({
      ...config,
      category_safety_policies: {
        ...config.category_safety_policies,
        [newCatName.trim()]: {
          warning_hours: Number(newCatWarn),
          safety_blocking_hours: Number(newCatBlock),
        },
      },
    });
    setNewCatName('');
  };

  if (!config) {
    return <div className="py-10 text-center text-xs text-slate-500">Loading configuration...</div>;
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <form
        onSubmit={handleSave}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900 lg:col-span-8"
      >
        <div className="flex items-center gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
          <ShieldCheck className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <div>
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Safety-First Retail Policy Configuration
            </h2>
            <p className="text-xs text-slate-500">
              All rules are enforced independently by the backend and persisted in MongoDB.
            </p>
          </div>
        </div>

        {savedMsg && (
          <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200">
            <CheckCircle2 className="h-4 w-4" />
            <span>{savedMsg}</span>
          </div>
        )}
        {errorMsg && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200">
            {errorMsg}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-3">
          <div>
            <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">
              Store Timezone (IANA)
            </label>
            <input
              value={config.store_timezone}
              onChange={(e) => setConfig({ ...config, store_timezone: e.target.value })}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">
              Currency Symbol
            </label>
            <input
              value={config.currency_symbol}
              onChange={(e) => setConfig({ ...config, currency_symbol: e.target.value })}
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">
              Date-Only Expiry Time
            </label>
            <input
              value={config.default_date_only_expiry_time}
              onChange={(e) =>
                setConfig({ ...config, default_date_only_expiry_time: e.target.value })
              }
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2">
          <div>
            <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">
              Expiry Warning Window (Hours, AMBER)
            </label>
            <input
              type="number"
              min="1"
              max="720"
              value={config.expiry_warning_hours}
              onChange={(e) =>
                setConfig({ ...config, expiry_warning_hours: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">
              Sale-Blocking Safety Window (Hours, RED Hold)
            </label>
            <input
              type="number"
              min="0"
              max="240"
              value={config.safety_blocking_hours}
              onChange={(e) =>
                setConfig({ ...config, safety_blocking_hours: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-3">
          <div>
            <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">
              Max Permitted Discount (%)
            </label>
            <input
              type="number"
              min="0"
              max="90"
              value={config.max_permitted_discount_pct}
              onChange={(e) =>
                setConfig({ ...config, max_permitted_discount_pct: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block font-semibold text-slate-600 dark:text-slate-300">
              Min Selling Price Floor ({config.currency_symbol})
            </label>
            <input
              type="number"
              step="0.5"
              min="0"
              value={config.min_permitted_selling_price}
              onChange={(e) =>
                setConfig({ ...config, min_permitted_selling_price: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="flex items-end pb-2">
            <label className="flex items-center gap-2 font-semibold text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={config.cost_floor_enforced}
                onChange={(e) =>
                  setConfig({ ...config, cost_floor_enforced: e.target.checked })
                }
              />
              Enforce Product Cost-Price Floor
            </label>
          </div>
        </div>

        {/* Category-specific stricter safety policies */}
        <div className="border-t border-slate-200 pt-4 dark:border-slate-800">
          <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            Category-Specific Stricter Safety Policies
          </h3>
          <div className="space-y-2 text-xs">
            {Object.entries(config.category_safety_policies).map(([cat, vals]) => (
              <div
                key={cat}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 dark:border-slate-800 dark:bg-slate-800/50"
              >
                <span className="font-semibold">{cat}</span>
                <span>
                  Warning: <strong>{vals.warning_hours}h</strong> &bull; Safety Hold:{' '}
                  <strong>{vals.safety_blocking_hours}h</strong>
                </span>
              </div>
            ))}
          </div>

          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            <input
              value={newCatName}
              onChange={(e) => setNewCatName(e.target.value)}
              placeholder="Category name (e.g. Dairy)"
              className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              value={newCatWarn}
              onChange={(e) => setNewCatWarn(e.target.value)}
              placeholder="Warn hrs"
              className="w-24 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="number"
              value={newCatBlock}
              onChange={(e) => setNewCatBlock(e.target.value)}
              placeholder="Block hrs"
              className="w-24 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
            />
            <button
              type="button"
              onClick={handleAddCategoryPolicy}
              className="rounded-lg border border-slate-200 px-3 py-1.5 font-semibold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              Add / Update Rule
            </button>
          </div>
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <Save className="h-4 w-4" />
            {saving ? 'Saving...' : 'Save Settings to MongoDB'}
          </button>
        </div>
      </form>

      {/* Right Column: Appearance & MongoDB Telemetry */}
      <div className="space-y-5 lg:col-span-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Appearance Theme</h3>
          <p className="mt-1 text-xs text-slate-500">
            Instant switch across all tables, modals, and Recharts visualizations.
          </p>
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
            <button
              type="button"
              onClick={() => setTheme('light')}
              className={`flex items-center justify-center gap-2 rounded-lg border py-2.5 font-semibold ${
                theme === 'light'
                  ? 'border-blue-600 bg-blue-50 text-blue-700'
                  : 'border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300'
              }`}
            >
              <Sun className="h-4 w-4" />
              Light Mode
            </button>
            <button
              type="button"
              onClick={() => setTheme('dark')}
              className={`flex items-center justify-center gap-2 rounded-lg border py-2.5 font-semibold ${
                theme === 'dark'
                  ? 'border-blue-600 bg-blue-950/60 text-blue-300'
                  : 'border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300'
              }`}
            >
              <Moon className="h-4 w-4" />
              Dark Mode
            </button>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              MongoDB Persistence Status
            </h3>
          </div>
          {sysInfo ? (
            <div className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-slate-500">Connection</span>
                <strong className={sysInfo.database.connected ? 'text-emerald-600' : 'text-rose-600'}>
                  {sysInfo.database.connected ? 'Connected' : 'Offline'}
                </strong>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Database Name</span>
                <span className="font-mono">{sysInfo.database.database}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Deployment Mode</span>
                <span>{sysInfo.database.environment} (v{sysInfo.database.version})</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Transactions Mode</span>
                <span>
                  {sysInfo.database.supports_transactions
                    ? 'ACID Multi-Doc TX'
                    : 'Standalone Safe Atomic Guard'}
                </span>
              </div>
              <div className="border-t border-slate-200 pt-2 dark:border-slate-800">
                <div className="mb-1.5 font-semibold text-slate-600 dark:text-slate-300">
                  Document Counts
                </div>
                <div className="grid grid-cols-2 gap-1.5 text-[11px]">
                  {Object.entries(sysInfo.counts).map(([col, cnt]) => (
                    <div
                      key={col}
                      className="flex justify-between rounded bg-slate-50 px-2 py-1 dark:bg-slate-800"
                    >
                      <span className="truncate text-slate-500">{col}</span>
                      <span className="font-bold">{cnt}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="py-4 text-xs text-slate-500">Loading database telemetry...</div>
          )}
        </div>
      </div>
    </div>
  );
}
