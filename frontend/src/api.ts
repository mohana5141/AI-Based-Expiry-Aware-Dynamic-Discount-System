import type {
  Product,
  Batch,
  PricingRecommendation,
  CartValidationResponse,
  SaleReceipt,
  AnalyticsSummary,
  TimeseriesPoint,
  CategorySales,
  DiscountDistributionItem,
  ExpiryAnalyticsResponse,
  RLPerformanceResponse,
  PricingDecisionLog,
  BatchHistoryResponse,
  PolicySettingsConfig,
  NotificationAlert,
  HealthInfo,
  SystemInfo,
} from './types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${url}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  });
  if (!res.ok) {
    const errorBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorBody.detail || `Request failed with status ${res.status}`);
  }
  return res.json();
}

export const api = {
  // Health & System
  getHealth: () => fetchJson<HealthInfo>('/health'),
  getSystemInfo: () => fetchJson<SystemInfo>('/system/info'),
  getNotifications: () => fetchJson<NotificationAlert[]>('/notifications'),

  // Products
  getProducts: (search?: string, category?: string) => {
    const params = new URLSearchParams();
    if (search) params.append('search', search);
    if (category) params.append('category', category);
    const qs = params.toString();
    return fetchJson<Product[]>(`/products${qs ? `?${qs}` : ''}`);
  },
  createProduct: (data: Partial<Product>) =>
    fetchJson<Product>('/products', { method: 'POST', body: JSON.stringify(data) }),
  updateProduct: (id: number, data: Partial<Product>) =>
    fetchJson<Product>(`/products/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

  // Batches & Expiry Radar
  getBatches: (status?: string, search?: string) => {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    if (search) params.append('search', search);
    const qs = params.toString();
    return fetchJson<Batch[]>(`/batches${qs ? `?${qs}` : ''}`);
  },
  getExpiryRadar: (filters?: {
    product_id?: number;
    category?: string;
    risk_level?: string;
    sale_eligibility?: string;
    max_hours?: number;
    expiry_date?: string;
    search?: string;
  }) => {
    const params = new URLSearchParams();
    if (filters?.product_id) params.append('product_id', String(filters.product_id));
    if (filters?.category) params.append('category', filters.category);
    if (filters?.risk_level) params.append('risk_level', filters.risk_level);
    if (filters?.sale_eligibility) params.append('sale_eligibility', filters.sale_eligibility);
    if (filters?.max_hours !== undefined && !Number.isNaN(filters.max_hours)) {
      params.append('max_hours', String(filters.max_hours));
    }
    if (filters?.expiry_date) params.append('expiry_date', filters.expiry_date);
    if (filters?.search) params.append('search', filters.search);
    const qs = params.toString();
    return fetchJson<Batch[]>(`/expiry/radar${qs ? `?${qs}` : ''}`);
  },
  createBatch: (data: {
    product_id: number;
    batch_code: string;
    initial_qty: number;
    current_qty?: number;
    manufacturing_date?: string;
    expiry_date: string;
    expiry_time?: string;
  }) => fetchJson<Batch>('/batches', { method: 'POST', body: JSON.stringify(data) }),
  getBatchHistory: (batchId: number) => fetchJson<BatchHistoryResponse>(`/batches/${batchId}/history`),
  discardBatchWaste: (batchId: number, reason: string, discardQty?: number) =>
    fetchJson<Record<string, unknown>>(`/batches/${batchId}/discard`, {
      method: 'POST',
      body: JSON.stringify({ reason, discard_qty: discardQty }),
    }),

  // Pricing
  getPriceRecommendation: (batchId: number, recordLog: boolean = false) =>
    fetchJson<PricingRecommendation>(`/pricing/batches/${batchId}?record_log=${recordLog}`),
  getPricingDecisions: (limit: number = 100, policyType?: string) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (policyType) params.append('policy_type', policyType);
    return fetchJson<PricingDecisionLog[]>(`/pricing/decisions?${params.toString()}`);
  },

  // POS Cart Validation & Checkout
  validateCart: (items: { batch_id: number; quantity: number }[]) =>
    fetchJson<CartValidationResponse>('/pos/cart/validate', {
      method: 'POST',
      body: JSON.stringify({ items }),
    }),
  checkout: (
    items: { batch_id: number; quantity: number }[],
    paymentMethod: string = 'CASH',
    idempotencyKey?: string,
  ) =>
    fetchJson<SaleReceipt>('/pos/checkout', {
      method: 'POST',
      body: JSON.stringify({ items, payment_method: paymentMethod, idempotency_key: idempotencyKey }),
    }),
  getSales: (limit: number = 100, startDate?: string, endDate?: string) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    return fetchJson<SaleReceipt[]>(`/sales?${params.toString()}`);
  },

  // Analytics
  getAnalyticsOverview: (startDate?: string, endDate?: string) => {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    const qs = params.toString();
    return fetchJson<AnalyticsSummary>(`/analytics/overview${qs ? `?${qs}` : ''}`);
  },
  getAnalyticsTimeseries: (startDate?: string, endDate?: string) => {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    const qs = params.toString();
    return fetchJson<TimeseriesPoint[]>(`/analytics/timeseries${qs ? `?${qs}` : ''}`);
  },
  getAnalyticsCategories: (startDate?: string, endDate?: string) => {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    const qs = params.toString();
    return fetchJson<CategorySales[]>(`/analytics/categories${qs ? `?${qs}` : ''}`);
  },
  getAnalyticsDiscounts: (startDate?: string, endDate?: string) => {
    const params = new URLSearchParams();
    if (startDate) params.append('start_date', startDate);
    if (endDate) params.append('end_date', endDate);
    const qs = params.toString();
    return fetchJson<DiscountDistributionItem[]>(`/analytics/discounts${qs ? `?${qs}` : ''}`);
  },
  getAnalyticsExpiry: () => fetchJson<ExpiryAnalyticsResponse>('/analytics/expiry'),

  // RL Performance & Training
  getRLPerformance: (episodes: number = 100, seed: number = 42) =>
    fetchJson<RLPerformanceResponse>(`/rl/performance?episodes=${episodes}&seed=${seed}`),
  trainRLPolicy: (config: {
    episodes: number;
    learning_rate: number;
    discount_factor: number;
    epsilon: number;
  }) =>
    fetchJson<{ status: string; message: string }>('/ai/train', {
      method: 'POST',
      body: JSON.stringify(config),
    }),

  // Settings
  getSettingsConfig: () => fetchJson<PolicySettingsConfig>('/settings/config'),
  updateSettingsConfig: (payload: Partial<PolicySettingsConfig>) =>
    fetchJson<PolicySettingsConfig>('/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  updateAppearance: (theme: 'light' | 'dark') =>
    fetchJson<{ key: string; value: string }>('/settings/appearance', {
      method: 'PATCH',
      body: JSON.stringify({ theme }),
    }),
};
