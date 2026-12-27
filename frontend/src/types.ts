export type NavTab =
  | 'overview'
  | 'products'
  | 'inventory'
  | 'radar'
  | 'pos'
  | 'sales'
  | 'decisions'
  | 'rl'
  | 'analytics'
  | 'settings';

export interface Product {
  product_id: number;
  name: string;
  sku: string;
  category: string;
  base_price: number;
  cost_price: number;
  market_reference_price?: number | null;
  is_active: boolean;
  created_at: string;
  updated_at?: string | null;
}

export interface Batch {
  batch_id: number;
  product_id: number;
  batch_code: string;
  initial_qty: number;
  current_qty: number;
  manufacturing_date?: string | null;
  expiry_date: string;
  expiry_time?: string | null;
  expiry_timestamp?: string | null;
  expiry_precision: 'DATE_ONLY' | 'EXACT_TIMESTAMP' | string;
  store_timezone: string;
  current_discount_pct: number;
  status: 'ACTIVE' | 'EXPIRED' | 'SOLD_OUT' | 'DISCARDED';
  days_until_expiry: number;
  remaining_hours: number;
  remaining_shelf_life_text: string;
  urgency_band: 'CRITICAL' | 'WARNING' | 'NORMAL' | 'EXPIRED';
  risk_level: 'GREEN' | 'AMBER' | 'RED';
  eligibility_status:
    | 'NORMAL_SALE'
    | 'EXPIRY_WARNING'
    | 'SAFETY_HOLD'
    | 'EXPIRED'
    | 'SOLD_OUT'
    | 'DISCARDED'
    | 'INACTIVE_PRODUCT'
    | string;
  status_label: string;
  is_sellable: boolean;
  restriction_reason?: string | null;
  recommended_discount_pct: number;
  inventory_exposure_cost: number;
  created_at: string;
  product?: Product | null;
}

export interface PricingRecommendation {
  batch_id: number;
  product_id: number;
  product_name: string;
  sku: string;
  category: string;
  batch_code: string;
  days_until_expiry: number;
  remaining_hours: number;
  remaining_shelf_life_text: string;
  urgency_band: string;
  risk_level: 'GREEN' | 'AMBER' | 'RED' | string;
  eligibility_status: string;
  status_label: string;
  stock_level: number;
  base_price: number;
  regular_price: number;
  market_reference_price?: number | null;
  cost_price: number;
  recommended_discount_pct: number;
  discount_amount: number;
  final_unit_price: number | null;
  customer_savings: number;
  market_savings?: number | null;
  policy_type: string;
  policy_version: string;
  explanation: string;
  safety_restriction?: string | null;
  is_sellable: boolean;
  is_blocked: boolean;
  state_key: string;
}

export interface CartItem {
  batch: Batch;
  pricing: PricingRecommendation;
  quantity: number;
}

export interface ValidatedCartItem {
  batch_id: number;
  product_id: number;
  product_name: string;
  sku: string;
  batch_code: string;
  quantity: number;
  available_qty: number;
  regular_unit_price: number;
  recommended_discount_pct: number;
  discount_amount_per_unit: number;
  final_unit_price: number;
  line_regular_total: number;
  line_savings: number;
  line_total: number;
  remaining_shelf_life_text: string;
  eligibility_status: string;
  policy_type: string;
  policy_version: string;
  explanation: string;
}

export interface InvalidCartItem {
  batch_id: number;
  product_name: string;
  batch_code: string;
  requested_qty: number;
  available_qty?: number;
  reason: string;
  eligibility_status: string;
}

export interface CartValidationResponse {
  is_valid: boolean;
  has_invalid_items: boolean;
  valid_items: ValidatedCartItem[];
  invalid_items: InvalidCartItem[];
  regular_subtotal: number;
  total_customer_savings: number;
  final_payable_amount: number;
  validated_at: string;
}

export interface SaleItem {
  item_id: number;
  batch_id: number;
  batch_code?: string | null;
  product_name: string;
  sku?: string | null;
  quantity: number;
  base_unit_price: number;
  discount_pct: number;
  discount_amount: number;
  final_unit_price: number;
  unit_cost: number;
  line_regular_total: number;
  line_savings: number;
  line_total: number;
  line_profit: number;
  policy_type?: string | null;
  policy_version?: string | null;
}

export interface SaleReceipt {
  sale_id: number;
  sale_code: string;
  total_regular_amount: number;
  total_customer_savings: number;
  total_amount: number;
  total_cost: number;
  total_profit: number;
  total_items: number;
  payment_method: string;
  sold_at: string;
  items: SaleItem[];
}

export interface RiskDistributionItem {
  key: string;
  label: string;
  batches: number;
  units: number;
}

export interface AnalyticsSummary {
  total_products: number;
  active_batches: number;
  available_units: number;
  current_inventory_units: number;
  expiring_batches: number;
  expiring_soon_units: number;
  safety_hold_batches: number;
  safety_blocked_units: number;
  expired_batches: number;
  expired_units: number;
  discarded_units: number;
  sales_count: number;
  units_sold: number;
  revenue: number;
  cogs: number;
  contribution_profit: number;
  gross_profit: number;
  customer_savings: number;
  total_discount_given: number;
  avg_discount_pct: number;
  actual_waste_cost: number;
  expired_inventory_cost: number;
  estimated_wastage_cost: number;
  inventory_exposure_cost: number;
  sell_through_rate_pct: number;
  expiry_risk_distribution: RiskDistributionItem[];
}

export interface TimeseriesPoint {
  date: string;
  revenue: number;
  profit: number;
  contribution_profit: number;
  customer_savings: number;
  waste_cost: number;
  units_sold: number;
  waste_units: number;
}

export interface CategorySales {
  category: string;
  revenue: number;
  profit: number;
  units: number;
}

export interface DiscountDistributionItem {
  discount_pct: number;
  count: number;
  revenue: number;
}

export interface ExpiryAnalyticsResponse {
  summary: Record<string, number>;
  risk_distribution: RiskDistributionItem[];
  recent_waste_records: Array<{
    waste_id: number;
    batch_id: number;
    batch_code: string;
    product_name: string;
    category: string;
    discarded_qty: number;
    unit_cost: number;
    waste_cost: number;
    reason: string;
    created_at: string;
  }>;
  recent_expiry_events: Array<{
    batch_id: number;
    batch_code: string;
    product_name: string;
    event_type: string;
    event_date: string;
    shelf_life_note: string;
    affected_qty: number;
    recorded_at: string;
  }>;
}

export interface AIStatus {
  model_loaded: boolean;
  policy_type: string;
  policy_version: string;
  state_count: number;
  allowed_actions: number[];
  model_path: string;
  last_trained: string | null;
  training_summary?: Record<string, unknown>;
}

export interface PolicyMetrics {
  policy: string;
  simulation_label: string;
  episodes: number;
  total_revenue: number;
  total_cogs: number;
  contribution_profit: number;
  total_profit: number;
  total_customer_savings: number;
  total_units_sold: number;
  total_initial_units: number;
  sell_through_rate_pct: number;
  total_wastage_units: number;
  safety_blocked_units: number;
  total_wastage_cost: number;
  avg_discount_pct: number;
  wastage_rate_pct: number;
}

export interface SimulationComparison {
  simulation_episodes: number;
  comparison_seed: number;
  scenarios_evaluated: number;
  simulation_disclaimer: string;
  rl_agent: PolicyMetrics;
  baseline_rule: PolicyMetrics;
  waste_reduction_pct: number;
  relative_profit_improvement_pct: number;
  summary_verdict: string;
}

export interface RLPerformanceResponse {
  status: AIStatus;
  comparison: SimulationComparison;
  q_table: Array<{
    state: string;
    q_values: number[];
    best_discount_pct: number;
  }>;
  metadata_history: Array<{
    version: string;
    episodes: number;
    learning_rate: number;
    discount_factor: number;
    final_epsilon: number;
    states_learned: number;
    avg_reward_last_50: number;
    trained_at: string;
  }>;
}

export interface PricingDecisionLog {
  log_id: number;
  batch_id: number;
  product_id?: number;
  product_name?: string;
  sku?: string;
  batch_code?: string;
  days_to_expiry: number;
  remaining_hours?: number;
  eligibility_status?: string;
  stock_level: number;
  demand_scenario: string;
  state_key: string;
  recommended_discount_pct: number;
  base_price: number;
  cost_price: number;
  final_price: number | null;
  customer_savings?: number;
  policy_type: string;
  policy_version: string;
  explanation: string;
  safety_restriction?: string | null;
  timestamp: string;
}

export interface BatchHistoryResponse {
  batch: Batch;
  expiry_events: Array<{
    event_type: string;
    event_date: string;
    shelf_life_note: string;
    affected_qty: number;
    recorded_at: string;
  }>;
  pricing_decisions: PricingDecisionLog[];
  stock_movements: Array<{
    movement_type: string;
    qty_delta: number;
    qty_before: number;
    qty_after: number;
    note: string;
    reference_id?: string;
    timestamp: string;
  }>;
  waste_records: Array<{
    waste_id: number;
    discarded_qty: number;
    waste_cost: number;
    reason: string;
    created_at: string;
  }>;
}

export interface PolicySettingsConfig {
  store_timezone: string;
  currency_symbol: string;
  expiry_warning_hours: number;
  safety_blocking_hours: number;
  default_date_only_expiry_time: string;
  category_safety_policies: Record<string, { warning_hours: number; safety_blocking_hours: number }>;
  allowed_discount_actions: number[];
  max_permitted_discount_pct: number;
  min_permitted_selling_price: number;
  cost_floor_enforced: boolean;
  theme: 'light' | 'dark' | string;
}

export interface NotificationAlert {
  batch_id: number;
  batch_code: string;
  product_name: string;
  category: string;
  current_qty: number;
  risk_level: 'RED' | 'AMBER' | 'GREEN';
  eligibility_status: string;
  status_label: string;
  remaining_shelf_life_text: string;
  remaining_hours: number;
  message: string;
}

export interface HealthInfo {
  status: string;
  service: string;
  database_connected: boolean;
  database_name: string;
  database_provider: string;
  environment_type: string;
  database_ping_ms: number;
  supports_transactions: boolean;
  model_loaded: boolean;
  model_version: string;
  timestamp: string;
}

export interface SystemInfo {
  database: {
    connected: boolean;
    database: string;
    environment: string;
    error: string | null;
    ping_ms: number;
    version: string;
    supports_transactions: boolean;
  };
  counts: Record<string, number>;
  model: {
    loaded: boolean;
    version: string;
    state_count: number;
    actions: number[];
  };
  system_time: string;
}
