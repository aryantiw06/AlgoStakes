"""FastAPI Application Main Entrypoint."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from backend.app.core.config import get_settings, parse_cors_origins
from backend.app.core.database import engine, Base
from backend.app.core.errors import AlgoStakesException
from backend.app.api.v1.router import api_router
from backend.app.models import (
    Asset, MarketDataSnapshot, ForecastJob, Forecast,
    AgentAnalysis, BlockchainRecord, ForecastEvaluation,
    WalletConnection, UserStake, RewardClaim, StakingTransaction,
)

settings = get_settings()
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("algostakes")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle hook for startup and shutdown."""
    logger.info("Initializing AlgoStakes database schema...")
    async with engine.begin() as conn:
        # Create all tables if they don't exist
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database initialized successfully.")
    yield
    logger.info("Shutting down AlgoStakes backend.")
    await engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="2.0.0",
    description="Multi-Agent Financial Market Forecasting with Cryptographic Algorand Testnet Verification",
    lifespan=lifespan
)

# CORS Middleware configuration. Production origins come from the
# comma-separated CORS_ORIGINS environment variable so the Vercel frontend can
# call the Render backend without a wildcard/credentials conflict.
CORS_ORIGINS = parse_cors_origins(settings.CORS_ORIGINS) or [
    "http://localhost:3000",
    "http://localhost:3001",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials="*" not in CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AlgoStakesException)
async def domain_exception_handler(request: Request, exc: AlgoStakesException):
    """Handle custom typed domain exceptions with standard error envelope."""
    return JSONResponse(
        status_code=400,
        content={
            "success": False,
            "data": None,
            "error": exc.message,
            "error_code": exc.code,
            "meta": {"version": "v2.0.0"}
        }
    )


# Include API v1 Router
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/")
def root():
    return {
        "service": "AlgoStakes API",
        "version": "2.0.0",
        "status": "online",
        "docs_url": "/docs"
    }
