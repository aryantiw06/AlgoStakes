"""Forecast ORM Model."""
import uuid
from datetime import datetime
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base
from backend.app.core.timeutil import utc_now_naive


class Forecast(Base):
    __tablename__ = "forecasts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_id: Mapped[str] = mapped_column(String(36), nullable=False)
    asset_id: Mapped[str] = mapped_column(String(50), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    snapshot_id: Mapped[str] = mapped_column(String(36), ForeignKey("market_data_snapshots.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    # Exact UTC instant at which the frozen baseline spot was captured.
    # Nullable so pre-existing forecasts remain readable after migration.
    spot_timestamp: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    target_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    horizon_hours: Mapped[int] = mapped_column(Integer, default=24)
    
    baseline_price: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_price: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_delta_pct: Mapped[float] = mapped_column(Float, nullable=False)
    expected_move_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    direction: Mapped[str] = mapped_column(String(30), nullable=False)  # STRONG_BULLISH, BULLISH, NEUTRAL, etc.
    
    # 3-Class Probability Distribution
    prob_bullish: Mapped[float] = mapped_column(Float, nullable=False)
    prob_neutral: Mapped[float] = mapped_column(Float, nullable=False)
    prob_bearish: Mapped[float] = mapped_column(Float, nullable=False)
    
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    agent_disagreement_index: Mapped[float] = mapped_column(Float, nullable=False)
    contrarian_risk_factor: Mapped[float] = mapped_column(Float, nullable=False)
    summary_thesis: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Quantitative ML breakdown JSON
    ml_inference_json: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Governance Versions
    model_version: Mapped[str] = mapped_column(String(50), default="ml-ensemble-v1.0.0")
    schema_version: Mapped[str] = mapped_column(String(50), default="forecast-canonical-v2.0")
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")  # ACTIVE, MATURED, EVALUATED

    # Relationships
    asset = relationship("Asset", back_populates="forecasts")
    snapshot = relationship("MarketDataSnapshot", back_populates="forecasts")
    agent_analyses = relationship("AgentAnalysis", back_populates="forecast", cascade="all, delete-orphan")
    blockchain_record = relationship("BlockchainRecord", back_populates="forecast", uselist=False, cascade="all, delete-orphan")
    evaluation = relationship("ForecastEvaluation", back_populates="forecast", uselist=False, cascade="all, delete-orphan")
