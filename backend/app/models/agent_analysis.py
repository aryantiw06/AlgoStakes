"""Agent Analysis ORM Model."""
import uuid
from datetime import datetime
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base
from backend.app.core.timeutil import utc_now_naive


class AgentAnalysis(Base):
    __tablename__ = "agent_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    forecast_id: Mapped[str] = mapped_column(String(36), ForeignKey("forecasts.id", ondelete="CASCADE"), nullable=False)
    agent_role: Mapped[str] = mapped_column(String(50), nullable=False)  # TECHNICAL, MACRO, RISK, CONTRARIAN
    stance_score: Mapped[float] = mapped_column(Float, nullable=False)  # -1.0 to 1.0
    
    prob_bullish: Mapped[float] = mapped_column(Float, nullable=False)
    prob_neutral: Mapped[float] = mapped_column(Float, nullable=False)
    prob_bearish: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    
    thesis: Mapped[str] = mapped_column(Text, nullable=False)
    key_evidence_json: Mapped[str] = mapped_column(Text, nullable=False)  # List of EvidenceItem dicts
    identified_risks_json: Mapped[str] = mapped_column(Text, nullable=False)  # List of strings
    
    prompt_version: Mapped[str] = mapped_column(String(50), default="v1.0")
    execution_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)

    forecast = relationship("Forecast", back_populates="agent_analyses")
