"""Application configuration using Pydantic Settings."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    PROJECT_NAME: str = "AlgoStakes - Multi-Agent Financial Market Forecasting"
    API_V1_PREFIX: str = "/api/v1"

    # AI Configuration
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # Market Data (CoinGecko)
    COINGECKO_BASE_URL: str = "https://api.coingecko.com/api/v3"
    COINGECKO_API_KEY: Optional[str] = None
    CACHE_TTL_SECONDS: int = 300  # 5 minutes in-memory / db cache

    # Blockchain (Algorand Testnet)
    ALGORAND_ALGOD_ADDRESS: str = "https://testnet-api.algonode.cloud"
    ALGORAND_ALGOD_TOKEN: str = ""
    ALGORAND_INDEXER_ADDRESS: str = "https://testnet-idx.algonode.cloud"
    ALGORAND_INDEXER_TOKEN: str = ""
    ALGORAND_SPONSOR_MNEMONIC: Optional[str] = None
    ALGORAND_TX_FEE_MICROALGOS: int = 1000  # 0.001 ALGO standard fee

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///backend/app/storage/database.db"
    SYNC_DATABASE_URL: str = "sqlite:///backend/app/storage/database.db"

    # Governance Versioning
    SCHEMA_VERSION: str = "forecast-canonical-v2.0"
    FEATURE_SET_VERSION: str = "features-ohlcv-indicators-v1.0"
    MODEL_VERSION: str = "ml-ensemble-v1.0.0"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
