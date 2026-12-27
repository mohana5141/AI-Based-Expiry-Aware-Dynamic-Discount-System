import time
import logging
from typing import Dict, Any, Optional
from pymongo import MongoClient, ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from app.core.config import settings

logger = logging.getLogger("uvicorn")


class MongoDBManager:
    _instance: Optional["MongoDBManager"] = None
    _client: Optional[MongoClient] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(MongoDBManager, cls).__new__(cls)
            cls._instance._init_client()
        return cls._instance

    def _init_client(self):
        try:
            self._client = MongoClient(
                settings.MONGODB_URL,
                serverSelectionTimeoutMS=2500,
                connectTimeoutMS=2500,
                socketTimeoutMS=5000,
                maxPoolSize=50,
                minPoolSize=5,
                retryWrites=True,
            )
        except Exception as e:
            logger.error(f"Failed to initialize MongoClient: {e}")
            self._client = None

    @property
    def client(self) -> Optional[MongoClient]:
        if self._client is None:
            self._init_client()
        return self._client

    def get_database(self):
        if self.client is None:
            raise ConnectionFailure("MongoDB client is not initialized.")
        return self.client[settings.MONGODB_DATABASE]

    def check_connection(self) -> Dict[str, Any]:
        """Validates connection and returns health telemetry without leaking credentials."""
        start = time.perf_counter()
        try:
            if self.client is None:
                return {
                    "connected": False,
                    "database": settings.MONGODB_DATABASE,
                    "environment": settings.environment_type,
                    "error": "MongoClient initialization failed",
                    "ping_ms": 0.0,
                    "version": "unknown",
                    "supports_transactions": False,
                }

            server_info = self.client.server_info()
            duration_ms = round((time.perf_counter() - start) * 1000, 2)

            supports_tx = False
            try:
                ismaster = self.client.admin.command("ismaster")
                supports_tx = bool(ismaster.get("setName") or ismaster.get("msg") == "isdbgrid")
            except Exception:
                supports_tx = False

            return {
                "connected": True,
                "database": settings.MONGODB_DATABASE,
                "environment": settings.environment_type,
                "error": None,
                "ping_ms": duration_ms,
                "version": server_info.get("version", "unknown"),
                "supports_transactions": supports_tx,
            }
        except (ConnectionFailure, ServerSelectionTimeoutError):
            return {
                "connected": False,
                "database": settings.MONGODB_DATABASE,
                "environment": settings.environment_type,
                "error": "MongoDB server unreachable or timed out",
                "ping_ms": round((time.perf_counter() - start) * 1000, 2),
                "version": "unknown",
                "supports_transactions": False,
            }
        except Exception as e:
            return {
                "connected": False,
                "database": settings.MONGODB_DATABASE,
                "environment": settings.environment_type,
                "error": str(e),
                "ping_ms": round((time.perf_counter() - start) * 1000, 2),
                "version": "unknown",
                "supports_transactions": False,
            }

    def init_indexes(self):
        """Initializes required MongoDB collections, indexes, and constraints."""
        try:
            db = self.get_database()

            # 1. products collection
            products_col = db["products"]
            products_col.create_index([("sku", ASCENDING)], unique=True, name="idx_product_sku_unique")
            products_col.create_index([("product_id", ASCENDING)], unique=True, name="idx_product_id_unique")
            products_col.create_index([("category", ASCENDING)], name="idx_product_category")
            products_col.create_index([("is_active", ASCENDING)], name="idx_product_active")
            products_col.create_index([("name", ASCENDING)], name="idx_product_name")

            # 2. batches collection
            batches_col = db["batches"]
            batches_col.create_index([("batch_id", ASCENDING)], unique=True, name="idx_batch_id_unique")
            batches_col.create_index([("product_id", ASCENDING)], name="idx_batch_product_id")
            batches_col.create_index([("batch_code", ASCENDING)], name="idx_batch_code")
            batches_col.create_index([("status", ASCENDING)], name="idx_batch_status")
            batches_col.create_index([("expiry_date", ASCENDING)], name="idx_batch_expiry")
            batches_col.create_index([("expiry_timestamp", ASCENDING)], name="idx_batch_expiry_ts")

            # 3. sales collection
            sales_col = db["sales"]
            sales_col.create_index([("sale_id", ASCENDING)], unique=True, name="idx_sale_id_unique")
            sales_col.create_index([("sale_code", ASCENDING)], unique=True, name="idx_sale_code_unique")
            sales_col.create_index([("sold_at", DESCENDING)], name="idx_sale_sold_at")
            sales_col.create_index(
                [("idempotency_key", ASCENDING)],
                unique=True,
                sparse=True,
                name="idx_sale_idempotency_unique",
            )

            # 4. sale_items collection
            sale_items_col = db["sale_items"]
            sale_items_col.create_index([("item_id", ASCENDING)], unique=True, name="idx_item_id_unique")
            sale_items_col.create_index([("sale_id", ASCENDING)], name="idx_item_sale_id")
            sale_items_col.create_index([("batch_id", ASCENDING)], name="idx_item_batch_id")

            # 5. rl_decision_logs collection
            logs_col = db["rl_decision_logs"]
            logs_col.create_index([("batch_id", ASCENDING)], name="idx_log_batch_id")
            logs_col.create_index([("timestamp", DESCENDING)], name="idx_log_timestamp")

            # 6. waste_records collection
            waste_col = db["waste_records"]
            waste_col.create_index([("waste_id", ASCENDING)], unique=True, sparse=True, name="idx_waste_id_unique")
            waste_col.create_index([("batch_id", ASCENDING)], name="idx_waste_batch_id")
            waste_col.create_index([("created_at", DESCENDING)], name="idx_waste_created_at")

            # 7. expiry_events collection (prevent duplicate events per batch + event_type + date)
            expiry_col = db["expiry_events"]
            try:
                expiry_col.drop_index("idx_expiry_event_unique")
            except Exception:
                pass
            expiry_col.create_index(
                [("batch_id", ASCENDING), ("event_type", ASCENDING), ("event_date", ASCENDING)],
                unique=True,
                name="idx_expiry_event_type_unique",
            )
            expiry_col.create_index([("recorded_at", DESCENDING)], name="idx_expiry_recorded_at")

            # 8. model_metadata collection
            model_col = db["model_metadata"]
            model_col.create_index([("version", ASCENDING)], name="idx_model_version")
            model_col.create_index([("trained_at", DESCENDING)], name="idx_model_trained_at")

            # 9. application_settings collection (primary settings store)
            app_settings_col = db["application_settings"]
            app_settings_col.create_index([("key", ASCENDING)], unique=True, name="idx_app_settings_key_unique")

            # 10. stock_movements collection (audit trail for batch stock changes)
            movements_col = db["stock_movements"]
            movements_col.create_index([("batch_id", ASCENDING)], name="idx_movement_batch_id")
            movements_col.create_index([("timestamp", DESCENDING)], name="idx_movement_timestamp")

            logger.info("MongoDB collections and indexes successfully initialized.")
        except Exception as e:
            logger.warning(f"Could not initialize MongoDB indexes (Server may be starting or offline): {e}")

    def get_next_sequence(self, name: str) -> int:
        """Generates atomic incrementing integer sequence for document IDs."""
        db = self.get_database()
        counter = db["counters"].find_one_and_update(
            {"_id": name},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(counter["seq"])

    def set_sequence_value(self, name: str, value: int):
        """Sets sequence counter to at least value if higher."""
        db = self.get_database()
        db["counters"].update_one(
            {"_id": name},
            {"$max": {"seq": value}},
            upsert=True,
        )


mongo_manager = MongoDBManager()


def get_mongo_db():
    return mongo_manager.get_database()
