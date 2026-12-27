import pytest
from datetime import date, timedelta, datetime, timezone
from fastapi.testclient import TestClient
import mongomock

from app.core.config import settings
from app.db.mongodb import mongo_manager
from app.main import app
from app.core.expiry import (
    calculate_days_until_expiry,
    get_expiry_urgency_band,
    format_remaining_shelf_life,
)
from app.rl.agent import QLearningAgent

mock_client = mongomock.MongoClient()

COLLECTIONS_TO_RESET = [
    "products",
    "batches",
    "sales",
    "sale_items",
    "rl_decision_logs",
    "waste_records",
    "expiry_events",
    "stock_movements",
    "application_settings",
    "model_metadata",
    "counters",
    "settings",
]


@pytest.fixture(autouse=True)
def setup_mock_db(monkeypatch):
    monkeypatch.setattr(mongo_manager, "_client", mock_client)
    db = mock_client[settings.MONGODB_DATABASE]

    for col in COLLECTIONS_TO_RESET:
        db[col].drop()

    yield db

    for col in COLLECTIONS_TO_RESET:
        db[col].drop()


client = TestClient(app)


# 1. Days-to-expiry calculation, urgency bands & human-readable shelf life
def test_expiry_date_calculation():
    today = date.today()
    assert calculate_days_until_expiry(today + timedelta(days=5), today) == 5
    assert calculate_days_until_expiry(today, today) == 0
    assert calculate_days_until_expiry(today - timedelta(days=2), today) == -2

    assert get_expiry_urgency_band(-1) == "EXPIRED"
    assert get_expiry_urgency_band(0) == "CRITICAL"
    assert get_expiry_urgency_band(2) == "CRITICAL"
    assert get_expiry_urgency_band(4) == "WARNING"
    assert get_expiry_urgency_band(7) == "NORMAL"

    # Under 24 hours must display hours and minutes, never "1 day remaining"
    txt_sub_24 = format_remaining_shelf_life(4 * 3600 + 35 * 60)
    assert "4 hours 35 minutes remaining" == txt_sub_24
    assert "day" not in txt_sub_24.lower()

    txt_23h = format_remaining_shelf_life(23 * 3600)
    assert txt_23h == "23 hours remaining"

    txt_exp = format_remaining_shelf_life(-2 * 3600)
    assert txt_exp == "Expired 2 hours ago"


# 2. Product and batch creation & duplicate SKU rejection
def test_product_and_batch_creation():
    prod_payload = {
        "name": "Greek Artisan Yogurt 500g",
        "sku": "YGT-TEST-001",
        "category": "Dairy",
        "base_price": 120.00,
        "cost_price": 70.00,
        "market_reference_price": 140.00,
        "is_active": True,
    }
    res_p = client.post("/api/products", json=prod_payload)
    assert res_p.status_code == 201
    prod_data = res_p.json()
    assert prod_data["sku"] == "YGT-TEST-001"
    assert prod_data["product_id"] > 0

    # Duplicate SKU must fail
    res_dup = client.post("/api/products", json=prod_payload)
    assert res_dup.status_code == 400
    assert "already exists" in res_dup.json()["detail"]

    batch_payload = {
        "product_id": prod_data["product_id"],
        "batch_code": "BCH-YGT-T1",
        "initial_qty": 20,
        "current_qty": 20,
        "expiry_date": (date.today() + timedelta(days=3)).isoformat(),
    }
    res_b = client.post("/api/batches", json=batch_payload)
    assert res_b.status_code == 201
    batch_data = res_b.json()
    assert batch_data["days_until_expiry"] == 3
    assert batch_data["urgency_band"] == "WARNING"
    assert batch_data["is_sellable"] is True


# 3. Stock deduction and expired batch rejection
def test_checkout_validation_and_stock_deduction():
    p_res = client.post("/api/products", json={
        "name": "Organic Milk 1L",
        "sku": "MLK-TEST-001",
        "category": "Dairy",
        "base_price": 100.00,
        "cost_price": 60.00,
    })
    p_id = p_res.json()["product_id"]

    # Eligible batch with 3 days left (>48h) and stock = 5
    exp_ok = datetime.now(timezone.utc) + timedelta(days=3)
    b_val_res = client.post("/api/batches", json={
        "product_id": p_id,
        "batch_code": "BCH-MLK-VAL",
        "initial_qty": 5,
        "current_qty": 5,
        "expiry_date": exp_ok.date().isoformat(),
        "expiry_timestamp": exp_ok.isoformat(),
    })
    b_val_id = b_val_res.json()["batch_id"]

    # Expired batch
    exp_past = datetime.now(timezone.utc) - timedelta(hours=4)
    b_exp_res = client.post("/api/batches", json={
        "product_id": p_id,
        "batch_code": "BCH-MLK-EXP",
        "initial_qty": 10,
        "current_qty": 10,
        "expiry_date": exp_past.date().isoformat(),
        "expiry_timestamp": exp_past.isoformat(),
    })
    b_exp_id = b_exp_res.json()["batch_id"]

    # Oversell rejected
    res_over = client.post("/api/checkout", json={"items": [{"batch_id": b_val_id, "quantity": 10}]})
    assert res_over.status_code == 400
    assert "Insufficient inventory" in res_over.json()["detail"]

    # Expired batch rejected
    res_exp = client.post("/api/checkout", json={"items": [{"batch_id": b_exp_id, "quantity": 1}]})
    assert res_exp.status_code == 400
    assert "expired" in res_exp.json()["detail"].lower()

    # Successful checkout with idempotency key
    res_ok = client.post(
        "/api/v1/pos/checkout",
        json={
            "items": [{"batch_id": b_val_id, "quantity": 3}],
            "payment_method": "CARD",
            "idempotency_key": "idem-test-001",
        },
    )
    assert res_ok.status_code == 200
    data = res_ok.json()
    assert data["total_items"] == 3
    assert data["items"][0]["quantity"] == 3

    # Replay same idempotency_key must NOT deduct stock a second time
    res_replay = client.post(
        "/api/v1/pos/checkout",
        json={
            "items": [{"batch_id": b_val_id, "quantity": 3}],
            "payment_method": "CARD",
            "idempotency_key": "idem-test-001",
        },
    )
    assert res_replay.status_code == 200
    assert res_replay.json()["sale_code"] == data["sale_code"]

    b_check = client.get(f"/api/batches/{b_val_id}").json()
    assert b_check["current_qty"] == 2


# 4. Price floor enforcement
def test_price_floor_enforcement():
    p_res = client.post("/api/products", json={
        "name": "Luxury Caviar 50g",
        "sku": "CVR-TEST-001",
        "category": "Gourmet",
        "base_price": 100.00,
        "cost_price": 90.00,
    })
    p_id = p_res.json()["product_id"]

    exp_ts = datetime.now(timezone.utc) + timedelta(hours=36)
    b_res = client.post("/api/batches", json={
        "product_id": p_id,
        "batch_code": "BCH-CVR-01",
        "initial_qty": 10,
        "current_qty": 10,
        "expiry_date": exp_ts.date().isoformat(),
        "expiry_timestamp": exp_ts.isoformat(),
    })
    b_id = b_res.json()["batch_id"]

    pricing_res = client.get(f"/api/v1/pricing/batches/{b_id}").json()
    assert pricing_res["is_sellable"] is True
    assert pricing_res["final_unit_price"] >= 90.00
    assert pricing_res["recommended_discount_pct"] <= 10.0


# 5. Q-learning agent reproducibility with fixed seed
def test_q_learning_agent_reproducibility():
    agent1 = QLearningAgent(seed=42)
    agent2 = QLearningAgent(seed=42)
    state = (1, 1, 1)

    actions1 = [agent1.choose_action(state, explore=True) for _ in range(20)]
    actions2 = [agent2.choose_action(state, explore=True) for _ in range(20)]
    assert actions1 == actions2


# 6. MongoDB Health Check Endpoint
def test_database_health_check():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["database_provider"] == "MongoDB"
    assert "database_name" in data
    assert "environment_type" in data
    assert "model_loaded" in data


# 7. Independent 24h safety-hold blocking & category-specific stricter windows
def test_safety_hold_and_category_policy_blocking():
    dairy_p = client.post("/api/products", json={
        "name": "Fresh Curd 400g",
        "sku": "CRD-SAFE-01",
        "category": "Dairy",
        "base_price": 60.00,
        "cost_price": 35.00,
    }).json()

    seafood_p = client.post("/api/products", json={
        "name": "Fresh Prawns 250g",
        "sku": "PRW-SAFE-01",
        "category": "Seafood",
        "base_price": 300.00,
        "cost_price": 200.00,
    }).json()

    # Dairy batch at 10 hours -> inside 24h safety window -> SAFETY_HOLD
    hold_ts = datetime.now(timezone.utc) + timedelta(hours=10)
    b_hold = client.post("/api/v1/batches", json={
        "product_id": dairy_p["product_id"],
        "batch_code": "BCH-CRD-HOLD",
        "initial_qty": 12,
        "expiry_date": hold_ts.date().isoformat(),
        "expiry_timestamp": hold_ts.isoformat(),
    }).json()

    assert b_hold["eligibility_status"] == "SAFETY_HOLD"
    assert b_hold["is_sellable"] is False

    # Pricing endpoint must return blocked decision with no purchasable price
    pr_hold = client.get(f"/api/v1/pricing/batches/{b_hold['batch_id']}").json()
    assert pr_hold["is_blocked"] is True
    assert pr_hold["is_sellable"] is False
    assert pr_hold["final_unit_price"] is None
    assert pr_hold["policy_type"] == "SAFETY_BLOCKED"

    # Seafood batch at 30 hours -> Seafood default stricter safety window is 36h -> SAFETY_HOLD
    sea_ts = datetime.now(timezone.utc) + timedelta(hours=30)
    b_sea = client.post("/api/v1/batches", json={
        "product_id": seafood_p["product_id"],
        "batch_code": "BCH-PRW-HOLD",
        "initial_qty": 8,
        "expiry_date": sea_ts.date().isoformat(),
        "expiry_timestamp": sea_ts.isoformat(),
    }).json()
    assert b_sea["eligibility_status"] == "SAFETY_HOLD"
    assert b_sea["is_sellable"] is False

    # Cart validation & checkout must reject safety-hold items
    val_res = client.post("/api/v1/pos/cart/validate", json={
        "items": [{"batch_id": b_hold["batch_id"], "quantity": 1}]
    }).json()
    assert val_res["is_valid"] is False
    assert val_res["has_invalid_items"] is True
    assert val_res["invalid_items"][0]["eligibility_status"] == "SAFETY_HOLD"

    chk_res = client.post("/api/v1/pos/checkout", json={
        "items": [{"batch_id": b_hold["batch_id"], "quantity": 1}]
    })
    assert chk_res.status_code == 400
    assert "Safety Hold" in chk_res.json()["detail"]


# 8. Waste discard, Expiry Radar idempotency & settings persistence
def test_waste_discard_radar_and_settings():
    p = client.post("/api/v1/products", json={
        "name": "Artisan Bread",
        "sku": "BRD-WST-01",
        "category": "Bakery",
        "base_price": 100.00,
        "cost_price": 50.00,
    }).json()

    past_ts = datetime.now(timezone.utc) - timedelta(hours=3)
    b = client.post("/api/v1/batches", json={
        "product_id": p["product_id"],
        "batch_code": "BCH-BRD-EXP",
        "initial_qty": 6,
        "expiry_date": past_ts.date().isoformat(),
        "expiry_timestamp": past_ts.isoformat(),
    }).json()

    # Repeated radar calls must not create duplicate expiry events
    client.get("/api/v1/expiry/radar")
    client.get("/api/v1/expiry/radar")
    hist = client.get(f"/api/v1/batches/{b['batch_id']}/history").json()
    assert len(hist["expiry_events"]) == 1

    # Discard waste
    w_res = client.post(f"/api/v1/batches/{b['batch_id']}/discard", json={
        "reason": "Expired bakery stock"
    })
    assert w_res.status_code == 200
    assert w_res.json()["waste_cost"] == 300.00

    ov = client.get("/api/v1/analytics/overview").json()
    assert ov["actual_waste_cost"] == 300.00
    assert ov["discarded_units"] == 6

    # Settings persistence
    upd = client.patch("/api/v1/settings", json={"expiry_warning_hours": 54.0, "safety_blocking_hours": 24.0})
    assert upd.status_code == 200
    assert upd.json()["expiry_warning_hours"] == 54.0
