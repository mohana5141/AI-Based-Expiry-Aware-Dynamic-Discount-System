from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import List, Optional, Any, Dict
from datetime import date, datetime
from app.models.entities import BatchStatus


# ----------------- Product Schemas -----------------
class ProductBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=200, json_schema_extra={"example": "Organic Whole Milk 1L"})
    sku: str = Field(..., min_length=3, max_length=50, json_schema_extra={"example": "MLK-ORG-001"})
    category: str = Field(..., min_length=2, max_length=100, json_schema_extra={"example": "Dairy"})
    base_price: float = Field(..., gt=0, json_schema_extra={"example": 120.0})
    cost_price: float = Field(..., gt=0, json_schema_extra={"example": 75.0})
    market_reference_price: Optional[float] = Field(None, gt=0)
    is_active: bool = True

    @field_validator("cost_price")
    @classmethod
    def validate_cost_price(cls, v, info):
        base_price = info.data.get("base_price")
        if base_price is not None and v > base_price:
            raise ValueError("cost_price cannot be greater than base_price")
        return v


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    sku: Optional[str] = None
    category: Optional[str] = None
    base_price: Optional[float] = Field(None, gt=0)
    cost_price: Optional[float] = Field(None, gt=0)
    market_reference_price: Optional[float] = Field(None, gt=0)
    is_active: Optional[bool] = None


class ProductResponse(ProductBase):
    model_config = ConfigDict(from_attributes=True)
    product_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None


# ----------------- Batch Schemas -----------------
class BatchBase(BaseModel):
    product_id: int
    batch_code: str = Field(..., min_length=2, max_length=50, json_schema_extra={"example": "BCH-2026-001"})
    initial_qty: int = Field(..., gt=0, json_schema_extra={"example": 50})
    current_qty: int = Field(..., ge=0, json_schema_extra={"example": 50})
    manufacturing_date: Optional[date] = None
    expiry_date: date
    expiry_time: Optional[str] = None
    expiry_timestamp: Optional[datetime] = None
    expiry_precision: str = "DATE_ONLY"
    store_timezone: str = "Asia/Kolkata"
    current_discount_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    status: BatchStatus = BatchStatus.ACTIVE

    @field_validator("current_qty")
    @classmethod
    def validate_qty(cls, v, info):
        init_qty = info.data.get("initial_qty")
        if init_qty is not None and v > init_qty:
            raise ValueError("current_qty cannot exceed initial_qty")
        return v


class BatchCreate(BaseModel):
    product_id: int
    batch_code: str
    initial_qty: int = Field(..., gt=0)
    current_qty: Optional[int] = None
    manufacturing_date: Optional[date] = None
    expiry_date: date
    expiry_time: Optional[str] = None
    expiry_timestamp: Optional[datetime] = None
    store_timezone: Optional[str] = None

    @field_validator("current_qty")
    @classmethod
    def default_current_qty(cls, v, info):
        if v is None and "initial_qty" in info.data:
            return info.data["initial_qty"]
        return v


class BatchUpdate(BaseModel):
    current_qty: Optional[int] = Field(None, ge=0)
    current_discount_pct: Optional[float] = Field(None, ge=0.0, le=100.0)
    status: Optional[BatchStatus] = None
    expiry_date: Optional[date] = None
    expiry_time: Optional[str] = None
    expiry_timestamp: Optional[datetime] = None


class BatchDiscardRequest(BaseModel):
    reason: str = "Expired or safety-hold removal"
    discard_qty: Optional[int] = Field(None, gt=0)


class BatchResponse(BatchBase):
    model_config = ConfigDict(from_attributes=True)
    batch_id: int
    days_until_expiry: int
    remaining_hours: float
    remaining_shelf_life_text: str
    urgency_band: str
    risk_level: str
    eligibility_status: str
    status_label: str
    is_sellable: bool
    restriction_reason: Optional[str] = None
    recommended_discount_pct: float = 0.0
    inventory_exposure_cost: float = 0.0
    created_at: datetime
    product: Optional[ProductResponse] = None


# ----------------- Pricing Schemas -----------------
class PricingRecommendation(BaseModel):
    batch_id: int
    product_id: int
    product_name: str
    sku: str
    category: str
    batch_code: str = "N/A"
    days_until_expiry: int
    remaining_hours: float = 0.0
    remaining_shelf_life_text: str = ""
    urgency_band: str
    risk_level: str = "GREEN"
    eligibility_status: str = "NORMAL_SALE"
    status_label: str = "Normal Sale"
    stock_level: int
    base_price: float
    regular_price: float
    market_reference_price: Optional[float] = None
    cost_price: float
    recommended_discount_pct: float
    discount_amount: float = 0.0
    final_unit_price: Optional[float] = None
    customer_savings: float = 0.0
    market_savings: Optional[float] = None
    policy_type: str
    policy_version: str
    explanation: str
    safety_restriction: Optional[str] = None
    is_sellable: bool
    is_blocked: bool = False
    state_key: str = "N/A"


# ----------------- POS Checkout Schemas -----------------
class CartItemInput(BaseModel):
    batch_id: int
    quantity: int = Field(..., gt=0, json_schema_extra={"example": 2})


class CartValidateRequest(BaseModel):
    items: List[CartItemInput] = Field(default_factory=list)


class CheckoutRequest(BaseModel):
    items: List[CartItemInput] = Field(..., min_length=1)
    payment_method: str = "CASH"
    idempotency_key: Optional[str] = None


class SaleItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    item_id: int
    batch_id: int
    batch_code: Optional[str] = None
    product_name: str
    sku: Optional[str] = None
    quantity: int
    base_unit_price: float
    discount_pct: float
    discount_amount: float = 0.0
    final_unit_price: float
    unit_cost: float
    line_regular_total: float = 0.0
    line_savings: float = 0.0
    line_total: float
    line_profit: float
    policy_type: Optional[str] = None
    policy_version: Optional[str] = None


class SaleReceiptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    sale_id: int
    sale_code: str
    total_regular_amount: float = 0.0
    total_customer_savings: float = 0.0
    total_amount: float
    total_cost: float
    total_profit: float
    total_items: int
    payment_method: str
    sold_at: datetime
    items: List[SaleItemResponse]


# ----------------- Analytics & AI Schemas -----------------
class AnalyticsSummary(BaseModel):
    total_products: int = 0
    active_batches: int = 0
    available_units: int = 0
    current_inventory_units: int
    expiring_batches: int = 0
    expiring_soon_units: int
    safety_hold_batches: int = 0
    safety_blocked_units: int = 0
    expired_batches: int = 0
    expired_units: int
    discarded_units: int = 0
    sales_count: int
    units_sold: int
    revenue: float
    cogs: float = 0.0
    contribution_profit: float = 0.0
    gross_profit: float
    customer_savings: float = 0.0
    total_discount_given: float
    avg_discount_pct: float = 0.0
    actual_waste_cost: float = 0.0
    expired_inventory_cost: float = 0.0
    estimated_wastage_cost: float
    inventory_exposure_cost: float = 0.0
    sell_through_rate_pct: float = 0.0
    expiry_risk_distribution: List[Dict[str, Any]] = Field(default_factory=list)


class TimeseriesPoint(BaseModel):
    date: str
    revenue: float
    profit: float
    contribution_profit: float = 0.0
    customer_savings: float = 0.0
    waste_cost: float = 0.0
    units_sold: int
    waste_units: int = 0


class CategorySales(BaseModel):
    category: str
    revenue: float
    profit: float = 0.0
    units: int


class DiscountDistributionItem(BaseModel):
    discount_pct: float
    count: int
    revenue: float


class AIStatusResponse(BaseModel):
    model_loaded: bool
    policy_type: str
    policy_version: str
    state_count: int
    allowed_actions: List[float]
    model_path: str
    last_trained: Optional[str] = None
    training_summary: Dict[str, Any] = Field(default_factory=dict)


class TrainRequest(BaseModel):
    episodes: int = Field(1000, ge=100, le=20000)
    learning_rate: float = Field(0.1, gt=0.0, le=1.0)
    discount_factor: float = Field(0.95, gt=0.0, le=1.0)
    epsilon: float = Field(0.2, ge=0.0, le=1.0)
    epsilon_decay: float = Field(0.995, gt=0.0, le=1.0)
    seed: int = 42


class SimulationComparisonResponse(BaseModel):
    simulation_episodes: int
    comparison_seed: int
    scenarios_evaluated: int
    simulation_disclaimer: str
    rl_agent: dict
    baseline_rule: dict
    waste_reduction_pct: float
    relative_profit_improvement_pct: float
    summary_verdict: str


# ----------------- Settings & Health Schemas -----------------
class HealthResponse(BaseModel):
    status: str
    service: str
    database_connected: bool
    database_name: str
    database_provider: str
    environment_type: str
    database_ping_ms: float
    supports_transactions: bool = False
    model_loaded: bool
    model_version: str
    timestamp: str


class SettingsItem(BaseModel):
    key: str
    value: Any
    description: Optional[str] = None
    updated_at: Optional[str] = None


class AppearanceSettingsUpdate(BaseModel):
    theme: str = Field(..., pattern="^(light|dark)$")


class PolicySettingsUpdate(BaseModel):
    store_timezone: Optional[str] = None
    currency_symbol: Optional[str] = None
    expiry_warning_hours: Optional[float] = Field(None, ge=1.0, le=720.0)
    safety_blocking_hours: Optional[float] = Field(None, ge=0.0, le=240.0)
    default_date_only_expiry_time: Optional[str] = None
    category_safety_policies: Optional[Dict[str, Dict[str, float]]] = None
    max_permitted_discount_pct: Optional[float] = Field(None, ge=0.0, le=90.0)
    min_permitted_selling_price: Optional[float] = Field(None, ge=0.0)
    cost_floor_enforced: Optional[bool] = None
    theme: Optional[str] = Field(None, pattern="^(light|dark)$")


class SystemInfoResponse(BaseModel):
    database: Dict[str, Any]
    counts: Dict[str, int]
    model: Dict[str, Any]
    system_time: str
