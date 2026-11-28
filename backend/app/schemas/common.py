"""Common Pydantic Schemas and API Response Envelopes."""
from typing import Any, Generic, Optional, TypeVar
from pydantic import BaseModel, Field
from backend.app.core.timeutil import UtcDateTime, utc_now

T = TypeVar("T")


class ResponseMeta(BaseModel):
    version: str = "v2.0.0"
    timestamp: UtcDateTime = Field(default_factory=utc_now)
    processing_time_ms: Optional[int] = None


class ResponseEnvelope(BaseModel, Generic[T]):
    """Standardized top-level API response envelope."""
    success: bool = True
    data: Optional[T] = None
    error: Optional[str] = None
    error_code: Optional[str] = None
    meta: ResponseMeta = Field(default_factory=ResponseMeta)


class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "AlgoStakes Backend"
    version: str = "2.0.0"
    sqlite_wal: bool = True
    algorand_network: str = "algorand-testnet"
