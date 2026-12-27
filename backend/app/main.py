from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.core.config import settings
from app.db.mongodb import mongo_manager
from app.api.endpoints import api_router
from app.services.pricing_service import pricing_service
from app.services.settings_service import settings_service

logger = logging.getLogger("uvicorn")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        mongo_manager.init_indexes()
        conn = mongo_manager.check_connection()
        if conn["connected"]:
            settings_service.ensure_defaults()
            logger.info(f"Connected to MongoDB '{conn['database']}' ({conn['environment']} mode, v{conn['version']}).")
        else:
            logger.warning(f"MongoDB connection warning: {conn.get('error')}")
    except Exception as e:
        logger.error(f"Error during MongoDB initialization: {e}")

    pricing_service.load_model()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Backend API and Safety-First Q-Learning Reinforcement Learning Engine for Perishable Retail Discounting with MongoDB Persistence.",
    version="2.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount under both /api (existing clients) and /api/v1 (specification routes)
app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(api_router, prefix="/api/v1")


@app.get("/")
def root():
    return {
        "message": "Welcome to AI-Based Expiry-Aware Dynamic Discount System API (MongoDB Edition)",
        "database": "MongoDB",
        "docs": "/docs",
        "health": f"{settings.API_V1_STR}/health",
        "health_v1": "/api/v1/health",
    }
