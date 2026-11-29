"""Application configuration using Pydantic Settings."""
from functools import lru_cache
from typing import Any, Optional

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL = "sqlite+aiosqlite:///backend/app/storage/database.db"
DEFAULT_SYNC_DATABASE_URL = "sqlite:///backend/app/storage/database.db"
DEFAULT_CORS_ORIGINS = "http://localhost:3000,http://localhost:3001"


def normalize_async_database_url(url: Any) -> str:
    """Return a SQLAlchemy URL usable by the async engine.

    Render-style ``postgres://`` and driver-less ``postgresql://`` URLs are
    normalized to psycopg 3, which supports SQLAlchemy async natively. SQLite
    keeps its ``sqlite+aiosqlite`` driver as the local fallback.
    """
    normalized = str(url or "").strip()
    if normalized.startswith("postgres://"):
        normalized = f"postgresql://{normalized[len('postgres://'):]}"
    for prefix in ("postgresql+psycopg2://", "postgresql+asyncpg://"):
        if normalized.startswith(prefix):
            normalized = f"postgresql+psycopg://{normalized[len(prefix):]}"
            break
    if normalized.startswith("postgresql://"):
        normalized = f"postgresql+psycopg://{normalized[len('postgresql://'):]}"
    return normalized


def normalize_sync_database_url(url: Any) -> str:
    """Return a driver-less PostgreSQL URL for any synchronous tooling."""
    normalized = str(url or "").strip()
    if normalized.startswith("postgres://"):
        normalized = f"postgresql://{normalized[len('postgres://'):]}"
    for prefix in ("postgresql+psycopg://", "postgresql+psycopg2://", "postgresql+asyncpg://"):
        if normalized.startswith(prefix):
            normalized = f"postgresql://{normalized[len(prefix):]}"
            break
    return normalized


def parse_cors_origins(raw: str | None) -> list[str]:
    """Parse the comma-separated CORS origin allowlist from the environment."""
    return [
        origin.strip().rstrip("/")
        for origin in (raw or "").split(",")
        if origin.strip()
    ]


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PROJECT_NAME: str = "AlgoStakes - Multi-Agent Financial Market Forecasting"
    API_V1_PREFIX: str = "/api/v1"

    # AI Configuration
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    # Used immediately after a single short 503 retry so overloaded primary
    # capacity cannot stall the 4-agent consensus pipeline.
    GEMINI_FALLBACK_MODEL: str = "gemini-2.5-flash-lite"
    GEMINI_503_RETRY_MIN_SECONDS: float = 1.0
    GEMINI_503_RETRY_MAX_SECONDS: float = 1.8

    # Market Data (CoinGecko)
    COINGECKO_BASE_URL: str = "https://api.coingecko.com/api/v3"
    COINGECKO_API_KEY: Optional[str] = None
    CACHE_TTL_SECONDS: int = 300  # 5 minutes DB snapshot cache
    # Short TTL for raw CoinGecko HTTP responses (simple/price and ohlc).
    # Prevents rapid UI interactions (vault NAV typing, asset switching) from
    # triggering rate limits; stale entries are still served on HTTP 429.
    MARKET_API_CACHE_TTL_SECONDS: int = 60

    # Blockchain (Algorand Testnet)
    ALGORAND_ALGOD_ADDRESS: str = "https://testnet-api.algonode.cloud"
    ALGORAND_ALGOD_TOKEN: str = ""
    ALGORAND_INDEXER_ADDRESS: str = "https://testnet-idx.algonode.cloud"
    ALGORAND_INDEXER_TOKEN: str = ""
    ALGORAND_SPONSOR_MNEMONIC: Optional[str] = None
    ALGORAND_TX_FEE_MICROALGOS: int = 1000  # 0.001 ALGO standard fee

    # Database. DATABASE_URL is honored verbatim when it is SQLite, and all
    # common Render/Heroku-style Postgres URLs are normalized below.
    DATABASE_URL: str = DEFAULT_DATABASE_URL
    SYNC_DATABASE_URL: str = DEFAULT_SYNC_DATABASE_URL

    # Cross-origin frontend access (comma-separated in production).
    CORS_ORIGINS: str = DEFAULT_CORS_ORIGINS

    # Governance Versioning
    SCHEMA_VERSION: str = "forecast-canonical-v2.0"
    CANONICAL_RISK_SCHEMA_VERSION: str = "forecast-canonical-v2.1"
    VAULT_RISK_SCHEMA_VERSION: str = "vault-risk-v1.0"
    FEATURE_SET_VERSION: str = "features-ohlcv-indicators-v1.0"
    MODEL_VERSION: str = "ml-ensemble-v1.0.0"

    # Delta-Neutral Adaptive Vault (optional; works undeployed by default)
    VAULT_APP_ID: int = 0
    VAULT_APP_ADDRESS: str = ""
    VAULT_DEFAULT_NAV_ALGO: float = 100_000.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_async_database_url(cls, value: Any) -> str:
        return normalize_async_database_url(value)

    @field_validator("SYNC_DATABASE_URL", mode="before")
    @classmethod
    def _normalize_sync_database_url(cls, value: Any) -> str:
        return normalize_sync_database_url(value)

    @model_validator(mode="after")
    def _align_sync_database_url(self) -> "Settings":
        if (
            self.SYNC_DATABASE_URL == DEFAULT_SYNC_DATABASE_URL
            and self.DATABASE_URL.startswith("postgresql")
        ):
            self.SYNC_DATABASE_URL = normalize_sync_database_url(self.DATABASE_URL)
        return self


@lru_cache()
def get_settings() -> Settings:
    return Settings()
