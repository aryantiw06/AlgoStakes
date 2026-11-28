"""Forecast Job Schemas."""
from pydantic import BaseModel
from typing import Optional
from enum import Enum
from backend.app.core.timeutil import UtcDateTime


class JobStatusEnum(str, Enum):
    PENDING = "PENDING"
    INGESTING = "INGESTING"
    COMPUTING = "COMPUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class CreateJobRequest(BaseModel):
    asset_id: str = "bitcoin"
    horizon_hours: int = 24


class JobStatusResponse(BaseModel):
    job_id: str
    asset_id: str
    horizon_hours: int
    status: JobStatusEnum
    progress_pct: int
    current_step: str
    poll_url: str
    forecast_id: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    created_at: UtcDateTime
    completed_at: Optional[UtcDateTime] = None
