import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=".env",
        extra="allow",
    )

    PROJECT_NAME: str = "AI-Based Expiry-Aware Dynamic Discount System"
    API_V1_STR: str = "/api"

    # MongoDB Database Configuration
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DATABASE: str = "expiry_discount_db"

    # Legacy/Fallback SQLite URL for migration reference
    DATABASE_URL: str = "sqlite:///./discount_system.db"

    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
    RL_MODEL_PATH: str = os.path.join(os.path.dirname(os.path.dirname(__file__)), "rl", "trained_policy.json")

    @property
    def is_atlas(self) -> bool:
        """Determines if connection string points to MongoDB Atlas cloud."""
        url = self.MONGODB_URL.lower()
        return "mongodb+srv" in url or "mongodb.net" in url

    @property
    def environment_type(self) -> str:
        return "Atlas" if self.is_atlas else "Local"


settings = Settings()
