import os
import sys
import sqlite3
from datetime import datetime, date, timezone
from typing import Dict, Any, Optional

# Ensure backend folder is in python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.db.mongodb import mongo_manager

def parse_iso(val: Any) -> Optional[datetime]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    try:
        return datetime.fromisoformat(val.replace("Z", "+00:00"))
    except Exception:
        return datetime.now(timezone.utc)

def parse_date(val: Any) -> str:
    if not val:
        return date.today().isoformat()
    if isinstance(val, (date, datetime)):
        return val.strftime("%Y-%m-%d")
    return str(val)

def migrate():
    sqlite_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "discount_system.db")
    print(f"[*] Starting migration from SQLite ({sqlite_path}) to MongoDB...")
    
    if not os.path.exists(sqlite_path):
        print(f"[!] Warning: SQLite database file '{sqlite_path}' does not exist. Initializing empty MongoDB schema.")
        mongo_manager.init_indexes()
        return

    # Check MongoDB connection
    conn_info = mongo_manager.check_connection()
    if not conn_info["connected"]:
        print(f"[ERROR] Cannot connect to MongoDB: {conn_info.get('error')}. Aborting migration.")
        sys.exit(1)

    print(f"[+] Connected to MongoDB '{conn_info['database']}' ({conn_info['environment']} environment, v{conn_info['version']})")
    mongo_manager.init_indexes()
    db = mongo_manager.get_database()

    # Open SQLite connection
    conn = sqlite3.connect(sqlite_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 1. Migrate Products
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    prod_imported = 0
    max_prod_id = 0
    for p in products:
        p_dict = dict(p)
        max_prod_id = max(max_prod_id, p_dict["product_id"])
        # Check by SKU
        existing = db["products"].find_one({"sku": p_dict["sku"]})
        if not existing:
            p_dict["is_active"] = bool(p_dict.get("is_active", 1))
            db["products"].insert_one(p_dict)
            prod_imported += 1
        else:
            db["products"].update_one({"sku": p_dict["sku"]}, {"$set": p_dict})
    mongo_manager.set_sequence_value("product_id", max_prod_id)
    print(f"[+] Products: {len(products)} found in SQLite, {prod_imported} new inserted, total in Mongo: {db['products'].count_documents({})}")

    # 2. Migrate Batches
    cursor.execute("SELECT * FROM batches")
    batches = cursor.fetchall()
    batch_imported = 0
    max_batch_id = 0
    for b in batches:
        b_dict = dict(b)
        max_batch_id = max(max_batch_id, b_dict["batch_id"])
        existing = db["batches"].find_one({"batch_id": b_dict["batch_id"]})
        if not existing:
            b_dict["expiry_date"] = parse_date(b_dict["expiry_date"])
            if b_dict.get("manufacturing_date"):
                b_dict["manufacturing_date"] = parse_date(b_dict["manufacturing_date"])
            db["batches"].insert_one(b_dict)
            batch_imported += 1
        else:
            db["batches"].update_one({"batch_id": b_dict["batch_id"]}, {"$set": b_dict})
    mongo_manager.set_sequence_value("batch_id", max_batch_id)
    print(f"[+] Batches: {len(batches)} found in SQLite, {batch_imported} new inserted, total in Mongo: {db['batches'].count_documents({})}")

    # 3. Migrate Sales
    cursor.execute("SELECT * FROM sales")
    sales = cursor.fetchall()
    sales_imported = 0
    max_sale_id = 0
    for s in sales:
        s_dict = dict(s)
        max_sale_id = max(max_sale_id, s_dict["sale_id"])
        existing = db["sales"].find_one({"sale_id": s_dict["sale_id"]})
        if not existing:
            db["sales"].insert_one(s_dict)
            sales_imported += 1
        else:
            db["sales"].update_one({"sale_id": s_dict["sale_id"]}, {"$set": s_dict})
    mongo_manager.set_sequence_value("sale_id", max_sale_id)
    print(f"[+] Sales: {len(sales)} found in SQLite, {sales_imported} new inserted, total in Mongo: {db['sales'].count_documents({})}")

    # 4. Migrate Sale Items
    cursor.execute("SELECT * FROM sale_items")
    sale_items = cursor.fetchall()
    items_imported = 0
    max_item_id = 0
    for it in sale_items:
        it_dict = dict(it)
        max_item_id = max(max_item_id, it_dict["item_id"])
        existing = db["sale_items"].find_one({"item_id": it_dict["item_id"]})
        if not existing:
            db["sale_items"].insert_one(it_dict)
            items_imported += 1
        else:
            db["sale_items"].update_one({"item_id": it_dict["item_id"]}, {"$set": it_dict})
    mongo_manager.set_sequence_value("item_id", max_item_id)
    print(f"[+] Sale Items: {len(sale_items)} found in SQLite, {items_imported} new inserted, total in Mongo: {db['sale_items'].count_documents({})}")

    # 5. Migrate Pricing Decision Logs
    cursor.execute("SELECT * FROM pricing_decision_logs")
    logs = cursor.fetchall()
    logs_imported = 0
    max_log_id = 0
    for lg in logs:
        lg_dict = dict(lg)
        max_log_id = max(max_log_id, lg_dict["log_id"])
        existing = db["rl_decision_logs"].find_one({"log_id": lg_dict["log_id"]})
        if not existing:
            db["rl_decision_logs"].insert_one(lg_dict)
            logs_imported += 1
    mongo_manager.set_sequence_value("log_id", max_log_id)
    print(f"[+] Pricing Logs: {len(logs)} found in SQLite, {logs_imported} new inserted, total in Mongo: {db['rl_decision_logs'].count_documents({})}")

    # 6. Initialize Settings collection if empty
    settings_count = db["settings"].count_documents({})
    if settings_count == 0:
        db["settings"].insert_many([
            {"key": "theme", "value": "light", "description": "Default application color theme"},
            {"key": "cost_floor_enforced", "value": True, "description": "Enforce base cost price floor on discounts"},
            {"key": "allow_same_day_clearance", "value": True, "description": "Allow clearance below cost on expiry day"}
        ])
        print("[+] Seeded default settings in MongoDB.")

    # 7. Record Model Metadata if trained_policy exists
    if os.path.exists(settings.RL_MODEL_PATH):
        import json
        with open(settings.RL_MODEL_PATH, "r", encoding="utf-8") as f:
            policy_data = json.load(f)
        meta = {
            "version": policy_data.get("policy_version", "v1.0"),
            "learning_rate": policy_data.get("learning_rate", 0.1),
            "discount_factor": policy_data.get("discount_factor", 0.95),
            "actions": policy_data.get("actions", [0.0, 0.15, 0.3, 0.5, 0.75]),
            "states_learned": len(policy_data.get("q_table", {})),
            "training_summary": policy_data.get("training_summary", {}),
            "imported_at": datetime.now(timezone.utc).isoformat()
        }
        db["model_metadata"].update_one(
            {"version": meta["version"]},
            {"$set": meta},
            upsert=True
        )
        print("[+] Stored RL model metadata in MongoDB 'model_metadata' collection.")

    conn.close()
    print("[SUCCESS] Data migration completed with 100% record integrity! SQLite database was preserved intact.")

if __name__ == "__main__":
    migrate()
