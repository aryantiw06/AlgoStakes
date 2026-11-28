"""Forecast Evaluation ORM Model."""
import uuid
from datetime import datetime
from sqlalchemy import String, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base
from backend.app.core.timeutil import utc_now_naive


class ForecastEvaluation(Base):
    __tablename__ = "forecast_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    forecast_id: Mapped[str] = mapped_column(String(36), ForeignKey("forecasts.id", ondelete="CASCADE"), nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    
    realized_price: Mapped[float] = mapped_column(Float, nullable=False)
    realized_delta_pct: Mapped[float] = mapped_column(Float, nullable=False)
    realized_direction: Mapped[str] = mapped_column(String(30), nullable=False)
    direction_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    absolute_error: Mapped[float] = mapped_column(Float, nullable=False)
    brier_score: Mapped[float] = mapped_column(Float, nullable=False)

    forecast = relationship("Forecast", back_populates="evaluation")
