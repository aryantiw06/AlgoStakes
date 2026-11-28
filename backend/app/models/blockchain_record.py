"""Blockchain Record ORM Model."""
import uuid
from datetime import datetime
from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base
from backend.app.core.timeutil import utc_now_naive


class BlockchainRecord(Base):
    __tablename__ = "blockchain_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    forecast_id: Mapped[str] = mapped_column(String(36), ForeignKey("forecasts.id", ondelete="CASCADE"), nullable=False)
    network: Mapped[str] = mapped_column(String(50), default="algorand-testnet")
    tx_id: Mapped[str] = mapped_column(String(100), nullable=True)
    block_round: Mapped[int] = mapped_column(Integer, nullable=True)
    network_fee_algo: Mapped[float] = mapped_column(Float, default=0.001)
    
    canonical_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_payload: Mapped[str] = mapped_column(Text, nullable=False)
    
    verification_status: Mapped[str] = mapped_column(String(20), default="PENDING")  # PENDING, CONFIRMED, FAILED
    failure_reason: Mapped[str] = mapped_column(Text, nullable=True)
    
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    forecast = relationship("Forecast", back_populates="blockchain_record")
