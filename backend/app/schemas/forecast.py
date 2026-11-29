"""Forecast and Consensus Schemas."""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum
from backend.app.core.timeutil import UtcDateTime
from backend.app.schemas.agent import AgentAnalysisOutput


class DirectionEnum(str, Enum):
    STRONG_BULLISH = "STRONG_BULLISH"
    BULLISH = "BULLISH"
    NEUTRAL = "NEUTRAL"
    BEARISH = "BEARISH"
    STRONG_BEARISH = "STRONG_BEARISH"


class ProbabilityDistribution(BaseModel):
    bullish: float = Field(ge=0.0, le=1.0)
    neutral: float = Field(ge=0.0, le=1.0)
    bearish: float = Field(ge=0.0, le=1.0)


class BlockchainVerificationSummary(BaseModel):
    network: str = "algorand-testnet"
    status: str = "PENDING"  # PENDING, CONFIRMED, FAILED
    tx_id: Optional[str] = None
    block_round: Optional[int] = None
    fee_algo: float = 0.001
    canonical_sha256: str
    explorer_url: Optional[str] = None
    failure_reason: Optional[str] = None


class MLInferenceSummary(BaseModel):
    probabilities: ProbabilityDistribution
    calibration_method: str = "isotonic_out_of_fold"
    top_signals: List[Dict[str, Any]] = Field(default_factory=list)


class ForecastResponse(BaseModel):
    forecast_id: str
    asset_id: str
    symbol: str
    created_at: UtcDateTime
    spot_timestamp: Optional[UtcDateTime] = None
    target_timestamp: UtcDateTime
    horizon_hours: int
    baseline_price: float
    predicted_price: float
    predicted_delta_pct: float
    expected_move_pct: float = 0.0
    direction: DirectionEnum
    probabilities: ProbabilityDistribution
    confidence_score: float
    agent_disagreement_index: float
    contrarian_risk_factor: float
    summary_thesis: str
    model_version: str
    schema_version: str
    ml_inference: MLInferenceSummary
    agent_deliberations: List[AgentAnalysisOutput]
    blockchain: BlockchainVerificationSummary
