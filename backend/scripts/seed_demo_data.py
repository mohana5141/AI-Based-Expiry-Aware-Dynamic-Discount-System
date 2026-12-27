import os
import sys
from datetime import timedelta, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.mongodb import mongo_manager
from app.services.settings_service import settings_service


def seed():
    print("[*] Connecting to MongoDB...")
    conn = mongo_manager.check_connection()
    if not conn["connected"]:
        print(f"[!] Error: Could not connect to MongoDB: {conn.get('error')}")
        sys.exit(1)

    db = mongo_manager.get_database()
    print(f"[+] Connected to MongoDB '{conn['database']}' ({conn['environment']} mode, v{conn['version']})")

    # Initialize indexes and default settings without dropping existing user data
    mongo_manager.init_indexes()
    settings_service.ensure_defaults(db)

    now_utc = datetime.now(timezone.utc)
    now_iso = now_utc.isoformat()

    # Sync sequence counters with any existing documents so IDs never collide
    for col_name, id_field, seq_name in [
        ("products", "product_id", "product_id"),
        ("batches", "batch_id", "batch_id"),
        ("sales", "sale_id", "sale_id"),
        ("sale_items", "item_id", "item_id"),
    ]:
        top = db[col_name].find_one(sort=[(id_field, -1)])
        if top and id_field in top:
            mongo_manager.set_sequence_value(seq_name, int(top[id_field]))

    print("[*] Ensuring demo supermarket products (idempotent, non-destructive)...")
    products_data = [
        {"name": "Organic Whole Milk 1L", "sku": "MLK-ORG-101", "category": "Dairy", "base_price": 100.00, "cost_price": 62.00, "market_reference_price": 120.00},
        {"name": "Greek Artisan Yogurt 500g", "sku": "YGT-GRK-202", "category": "Dairy", "base_price": 160.00, "cost_price": 95.00, "market_reference_price": 185.00},
        {"name": "Fresh Sourdough Bread Loaf", "sku": "BRD-SRD-303", "category": "Bakery", "base_price": 140.00, "cost_price": 65.00, "market_reference_price": None},
        {"name": "Butter Croissant 4-Pack", "sku": "BAK-CRS-404", "category": "Bakery", "base_price": 180.00, "cost_price": 90.00, "market_reference_price": 210.00},
        {"name": "Organic Baby Spinach 250g", "sku": "PRD-SPN-505", "category": "Produce", "base_price": 80.00, "cost_price": 35.00, "market_reference_price": None},
        {"name": "Vine-Ripened Cherry Tomatoes 350g", "sku": "PRD-TOM-606", "category": "Produce", "base_price": 95.00, "cost_price": 45.00, "market_reference_price": 110.00},
        {"name": "Free-Range Chicken Breast 500g", "sku": "MET-CHK-707", "category": "Meat & Poultry", "base_price": 280.00, "cost_price": 175.00, "market_reference_price": 320.00},
        {"name": "Atlantic Salmon Fillet 300g", "sku": "SEA-SAL-808", "category": "Seafood", "base_price": 540.00, "cost_price": 360.00, "market_reference_price": 600.00},
    ]

    products_by_sku = {}
    inserted_products = 0
    for p_info in products_data:
        existing = db["products"].find_one({"sku": p_info["sku"]})
        if existing:
            products_by_sku[p_info["sku"]] = existing
            continue
        p_id = mongo_manager.get_next_sequence("product_id")
        doc = {
            "product_id": p_id,
            "name": p_info["name"],
            "sku": p_info["sku"],
            "category": p_info["category"],
            "base_price": p_info["base_price"],
            "cost_price": p_info["cost_price"],
            "market_reference_price": p_info["market_reference_price"],
            "is_active": True,
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        db["products"].insert_one(doc)
        products_by_sku[p_info["sku"]] = doc
        inserted_products += 1

    print(f"[+] Products ready: {inserted_products} newly inserted, {len(products_data) - inserted_products} preserved.")

    print("[*] Ensuring fresh demo batches across all expiry & safety windows...")
    batches_data = [
        # 30 days remaining (NORMAL_SALE)
        {"sku": "PRD-TOM-606", "batch_code": "BCH-DEMO-30D", "init": 30, "curr": 28, "delta": timedelta(days=30), "mfg_days_ago": 1},
        # 5 days remaining (NORMAL_SALE)
        {"sku": "MLK-ORG-101", "batch_code": "BCH-DEMO-5D", "init": 40, "curr": 32, "delta": timedelta(days=5), "mfg_days_ago": 2},
        # 2 days (40h) remaining (EXPIRY_WARNING)
        {"sku": "BRD-SRD-303", "batch_code": "BCH-DEMO-2D", "init": 20, "curr": 15, "delta": timedelta(hours=40), "mfg_days_ago": 2},
        # ~36h remaining (EXPIRY_WARNING)
        {"sku": "BAK-CRS-404", "batch_code": "BCH-DEMO-36H", "init": 18, "curr": 10, "delta": timedelta(hours=36), "mfg_days_ago": 2},
        # 24h remaining (SAFETY_HOLD boundary)
        {"sku": "YGT-GRK-202", "batch_code": "BCH-DEMO-24H", "init": 15, "curr": 8, "delta": timedelta(hours=23, minutes=50), "mfg_days_ago": 6},
        # 12h remaining (SAFETY_HOLD)
        {"sku": "PRD-SPN-505", "batch_code": "BCH-DEMO-12H", "init": 20, "curr": 7, "delta": timedelta(hours=12), "mfg_days_ago": 4},
        # 1h remaining (SAFETY_HOLD)
        {"sku": "MLK-ORG-101", "batch_code": "BCH-DEMO-1H", "init": 12, "curr": 4, "delta": timedelta(hours=1), "mfg_days_ago": 7},
        # 2m remaining (SAFETY_HOLD)
        {"sku": "BRD-SRD-303", "batch_code": "BCH-DEMO-1M", "init": 8, "curr": 3, "delta": timedelta(minutes=2), "mfg_days_ago": 3},
        # Category-specific stricter window: Seafood at 30h (blocked under 36h Seafood policy)
        {"sku": "SEA-SAL-808", "batch_code": "BCH-DEMO-SEA30H", "init": 10, "curr": 5, "delta": timedelta(hours=30), "mfg_days_ago": 3},
        # Already expired (-5h)
        {"sku": "MET-CHK-707", "batch_code": "BCH-DEMO-EXP", "init": 10, "curr": 4, "delta": timedelta(hours=-5), "mfg_days_ago": 5, "status": "EXPIRED"},
    ]

    inserted_batches = 0
    for b_info in batches_data:
        existing_b = db["batches"].find_one({"batch_code": b_info["batch_code"]})
        if existing_b:
            continue

        p = products_by_sku[b_info["sku"]]
        exp_dt = now_utc + b_info["delta"]
        exp_date_str = exp_dt.date().isoformat()
        exp_time_str = exp_dt.strftime("%H:%M:%S")
        mfg_date = (now_utc.date() - timedelta(days=b_info["mfg_days_ago"])).isoformat()
        batch_status = b_info.get("status", "ACTIVE")

        b_id = mongo_manager.get_next_sequence("batch_id")
        b_doc = {
            "batch_id": b_id,
            "product_id": p["product_id"],
            "batch_code": b_info["batch_code"],
            "initial_qty": b_info["init"],
            "current_qty": b_info["curr"],
            "manufacturing_date": mfg_date,
            "expiry_date": exp_date_str,
            "expiry_time": exp_time_str,
            "expiry_timestamp": exp_dt.isoformat(),
            "expiry_precision": "EXACT_TIMESTAMP",
            "store_timezone": "Asia/Kolkata",
            "current_discount_pct": 0.0,
            "status": batch_status,
            "created_at": now_iso,
        }
        db["batches"].insert_one(b_doc)
        inserted_batches += 1

    print(f"[+] Batches ready: {inserted_batches} newly inserted, {len(batches_data) - inserted_batches} already existed.")
    print("[+] Idempotent demo seeding complete without overwriting existing data!")


if __name__ == "__main__":
    seed()
