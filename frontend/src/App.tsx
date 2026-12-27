import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import type {
  AnalyticsSummary,
  Batch,
  CartItem,
  HealthInfo,
  NavTab,
  NotificationAlert,
  Product,
  TimeseriesPoint,
} from './types';
import { Layout } from './components/Layout';
import { OverviewPage } from './pages/OverviewPage';
import { ProductsPage } from './pages/ProductsPage';
import { InventoryPage } from './pages/InventoryPage';
import { ExpiryRadarPage } from './pages/ExpiryRadarPage';
import { PosCheckoutPage } from './pages/PosCheckoutPage';
import { SalesHistoryPage } from './pages/SalesHistoryPage';
import { PricingDecisionsPage } from './pages/PricingDecisionsPage';
import { RlPerformancePage } from './pages/RlPerformancePage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('overview');
  const [globalSearch, setGlobalSearch] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [currency, setCurrency] = useState<string>('₹');
  const [products, setProducts] = useState<Product[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);
  const [timeseries, setTimeseries] = useState<TimeseriesPoint[]>([]);
  const [notifications, setNotifications] = useState<NotificationAlert[]>([]);
  const [cart, setCart] = useState<CartItem[]>([]);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMsg(null);
      const [h, cfg, p, b, an, ts, notifs] = await Promise.all([
        api.getHealth().catch(() => null),
        api.getSettingsConfig().catch(() => null),
        api.getProducts().catch(() => []),
        api.getBatches().catch(() => []),
        api.getAnalyticsOverview().catch(() => null),
        api.getAnalyticsTimeseries().catch(() => []),
        api.getNotifications().catch(() => []),
      ]);

      setHealth(h);
      if (cfg?.currency_symbol) setCurrency(cfg.currency_symbol);
      setProducts(p);
      setBatches(b);
      setAnalytics(an);
      setTimeseries(ts);
      setNotifications(notifs);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load application data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAddToCart = async (batch: Batch) => {
    if (!batch.is_sellable) {
      setErrorMsg(
        `Cannot add ${batch.product?.name || batch.batch_code}: ${
          batch.restriction_reason || 'Blocked from sale by safety policy.'
        }`
      );
      return;
    }
    try {
      const pricing = await api.getPriceRecommendation(batch.batch_id, false);
      if (!pricing.is_sellable || pricing.final_unit_price === null) {
        setErrorMsg(pricing.safety_restriction || 'Item is not eligible for sale.');
        return;
      }

      setCart((prev) => {
        const existing = prev.find((item) => item.batch.batch_id === batch.batch_id);
        if (existing) {
          if (existing.quantity >= batch.current_qty) {
            setErrorMsg(`Cannot exceed available stock (${batch.current_qty}) for ${batch.batch_code}.`);
            return prev;
          }
          return prev.map((item) =>
            item.batch.batch_id === batch.batch_id
              ? { ...item, quantity: item.quantity + 1, pricing }
              : item
          );
        }
        return [...prev, { batch, pricing, quantity: 1 }];
      });
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Pricing check failed');
    }
  };

  return (
    <Layout
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      globalSearch={globalSearch}
      onGlobalSearchChange={setGlobalSearch}
      health={health}
      notifications={notifications}
      loading={loading}
      onRefresh={loadData}
    >
      {errorMsg && (
        <div className="mb-4 flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200">
          <span>{errorMsg}</span>
          <button
            onClick={() => setErrorMsg(null)}
            className="ml-4 font-bold hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {activeTab === 'overview' && (
        <OverviewPage
          analytics={analytics}
          timeseries={timeseries}
          batches={batches}
          currency={currency}
          onNavigate={setActiveTab}
          onAddToCart={handleAddToCart}
        />
      )}

      {activeTab === 'products' && (
        <ProductsPage
          products={products}
          currency={currency}
          globalSearch={globalSearch}
          onRefresh={loadData}
        />
      )}

      {activeTab === 'inventory' && (
        <InventoryPage
          batches={batches}
          products={products}
          currency={currency}
          globalSearch={globalSearch}
          onRefresh={loadData}
        />
      )}

      {activeTab === 'radar' && (
        <ExpiryRadarPage
          products={products}
          currency={currency}
          globalSearch={globalSearch}
          onAddToCart={handleAddToCart}
          onNavigatePos={() => setActiveTab('pos')}
          onRefreshParent={loadData}
        />
      )}

      {activeTab === 'pos' && (
        <PosCheckoutPage
          batches={batches}
          cart={cart}
          setCart={setCart}
          currency={currency}
          onAddToCart={handleAddToCart}
          onCheckoutComplete={loadData}
        />
      )}

      {activeTab === 'sales' && (
        <SalesHistoryPage currency={currency} globalSearch={globalSearch} />
      )}

      {activeTab === 'decisions' && (
        <PricingDecisionsPage currency={currency} globalSearch={globalSearch} />
      )}

      {activeTab === 'rl' && <RlPerformancePage currency={currency} />}

      {activeTab === 'analytics' && <AnalyticsPage currency={currency} />}

      {activeTab === 'settings' && <SettingsPage onConfigUpdated={loadData} />}
    </Layout>
  );
}

export default App;
