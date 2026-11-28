"""Aggregated API v1 Router."""
from fastapi import APIRouter
from backend.app.api.v1.endpoints import health, assets, market, jobs, forecasts, verification, stakes, vault

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(assets.router, prefix="/assets", tags=["Assets"])
api_router.include_router(market.router, prefix="/market", tags=["Market Data"])
api_router.include_router(jobs.router, prefix="/forecasts", tags=["Forecast Jobs"])
api_router.include_router(forecasts.router, prefix="/forecasts", tags=["Forecasts"])
api_router.include_router(verification.router, prefix="/verify", tags=["Verification"])
api_router.include_router(stakes.router, prefix="/staking", tags=["Staking"])
api_router.include_router(vault.router, prefix="/vault", tags=["Vault"])
