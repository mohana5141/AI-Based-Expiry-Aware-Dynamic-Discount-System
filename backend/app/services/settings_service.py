from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from app.db.mongodb import mongo_manager

DEFAULT_SETTINGS: Dict[str, Dict[str, Any]] = {
    "store_timezone": {
        "value": "Asia/Kolkata",
        "description": "Store timezone used for expiry timestamp evaluation (IANA name)",
    },
    "currency_symbol": {
        "value": "₹",
        "description": "Display currency symbol for prices and analytics",
    },
    "expiry_warning_hours": {
        "value": 48.0,
        "description": "Hours remaining threshold below which a product enters Expiry Warning (AMBER)",
    },
    "safety_blocking_hours": {
        "value": 24.0,
        "description": "Final safety window in hours where products are blocked from sale (SAFETY HOLD)",
    },
    "default_date_only_expiry_time": {
        "value": "23:59:59",
        "description": "Time-of-day convention when only an expiry calendar date is supplied",
    },
    "category_safety_policies": {
        "value": {
            "Seafood": {"warning_hours": 60.0, "safety_blocking_hours": 36.0},
            "Meat & Poultry": {"warning_hours": 54.0, "safety_blocking_hours": 30.0},
        },
        "description": "Category-specific stricter expiry warning and safety hold thresholds (hours)",
    },
    "allowed_discount_actions": {
        "value": [0, 15, 30, 50, 75],
        "description": "Permitted discrete discount tiers (%)",
    },
    "max_permitted_discount_pct": {
        "value": 75.0,
        "description": "Maximum allowed discount percentage across all pricing policies",
    },
    "min_permitted_selling_price": {
        "value": 1.0,
        "description": "Absolute minimum permitted selling price floor",
    },
    "cost_floor_enforced": {
        "value": True,
        "description": "Prevent selling price from dropping below product cost price",
    },
    "theme": {
        "value": "light",
        "description": "Preferred UI color theme (light or dark)",
    },
}


class SettingsService:
    """Manages persistent application configuration in MongoDB `application_settings`."""

    COLLECTION = "application_settings"
    LEGACY_COLLECTION = "settings"

    @classmethod
    def ensure_defaults(cls, db=None) -> Dict[str, Any]:
        if db is None:
            db = mongo_manager.get_database()

        col = db[cls.COLLECTION]
        existing_docs = {doc["key"]: doc for doc in col.find({})}

        # One-time gentle migration from legacy `settings` collection if present
        if not existing_docs and cls.LEGACY_COLLECTION in db.list_collection_names():
            for legacy in db[cls.LEGACY_COLLECTION].find({}):
                key = legacy.get("key")
                if key in DEFAULT_SETTINGS:
                    col.update_one(
                        {"key": key},
                        {
                            "$setOnInsert": {
                                "key": key,
                                "value": legacy.get("value"),
                                "description": legacy.get("description") or DEFAULT_SETTINGS[key]["description"],
                                "updated_at": datetime.now(timezone.utc).isoformat(),
                            }
                        },
                        upsert=True,
                    )
            existing_docs = {doc["key"]: doc for doc in col.find({})}

        for key, meta in DEFAULT_SETTINGS.items():
            if key not in existing_docs:
                col.update_one(
                    {"key": key},
                    {
                        "$setOnInsert": {
                            "key": key,
                            "value": meta["value"],
                            "description": meta["description"],
                            "updated_at": datetime.now(timezone.utc).isoformat(),
                        }
                    },
                    upsert=True,
                )

        return cls.get_all_map(db)

    @classmethod
    def get_all_map(cls, db=None) -> Dict[str, Any]:
        if db is None:
            db = mongo_manager.get_database()
        docs = list(db[cls.COLLECTION].find({}))
        result = {k: v["value"] for k, v in DEFAULT_SETTINGS.items()}
        for doc in docs:
            if doc.get("key"):
                result[doc["key"]] = doc.get("value")
        return result

    @classmethod
    def get_all_items(cls, db=None) -> List[Dict[str, Any]]:
        if db is None:
            db = mongo_manager.get_database()
        cls.ensure_defaults(db)
        docs = list(db[cls.COLLECTION].find({}).sort("key", 1))
        return [
            {
                "key": d["key"],
                "value": d["value"],
                "description": d.get("description") or DEFAULT_SETTINGS.get(d["key"], {}).get("description"),
                "updated_at": d.get("updated_at"),
            }
            for d in docs
        ]

    @classmethod
    def get_typed_config(cls, db=None) -> Dict[str, Any]:
        """Returns complete validated configuration dictionary."""
        try:
            raw = cls.ensure_defaults(db)
        except Exception:
            raw = {k: v["value"] for k, v in DEFAULT_SETTINGS.items()}

        warning_h = float(raw.get("expiry_warning_hours", 48.0))
        blocking_h = float(raw.get("safety_blocking_hours", 24.0))
        if warning_h < blocking_h:
            warning_h = blocking_h

        return {
            "store_timezone": str(raw.get("store_timezone", "Asia/Kolkata")),
            "currency_symbol": str(raw.get("currency_symbol", "₹")),
            "expiry_warning_hours": warning_h,
            "safety_blocking_hours": max(0.0, blocking_h),
            "default_date_only_expiry_time": str(raw.get("default_date_only_expiry_time", "23:59:59")),
            "category_safety_policies": raw.get("category_safety_policies") or {},
            "allowed_discount_actions": raw.get("allowed_discount_actions") or [0, 15, 30, 50, 75],
            "max_permitted_discount_pct": min(90.0, max(0.0, float(raw.get("max_permitted_discount_pct", 75.0)))),
            "min_permitted_selling_price": max(0.0, float(raw.get("min_permitted_selling_price", 1.0))),
            "cost_floor_enforced": bool(raw.get("cost_floor_enforced", True)),
            "theme": str(raw.get("theme", "light")),
        }

    @classmethod
    def update_settings(cls, updates: Dict[str, Any], db=None) -> Dict[str, Any]:
        if db is None:
            db = mongo_manager.get_database()
        cls.ensure_defaults(db)
        now_iso = datetime.now(timezone.utc).isoformat()
        col = db[cls.COLLECTION]

        for key, value in updates.items():
            if value is None:
                continue
            desc = DEFAULT_SETTINGS.get(key, {}).get("description", "Application setting")
            col.update_one(
                {"key": key},
                {"$set": {"key": key, "value": value, "description": desc, "updated_at": now_iso}},
                upsert=True,
            )

        return cls.get_typed_config(db)


settings_service = SettingsService()
