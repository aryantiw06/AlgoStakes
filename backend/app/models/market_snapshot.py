"""Market Data Snapshot ORM Model."""
import uuid
from datetime import datetime
from sqlalchemy import String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base
from backend.app.core.timeutil import utc_now_naive


class MarketDataSnapshot(Base):
    __tablename__ = "market_data_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    asset_id: Mapped[str] = mapped_column(String(50), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    snapshot_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    close_price: Mapped[float] = mapped_column(Float, nullable=False)
    open_price: Mapped[float] = mapped_column(Float, nullable=False)
    high_price: Mapped[float] = mapped_column(Float, nullable=False)
    low_price: Mapped[float] = mapped_column(Float, nullable=False)
    volume_24h: Mapped[float] = mapped_column(Float, nullable=False)
    market_cap: Mapped[float] = mapped_column(Float, nullable=True)
    
    # Technical Indicators at snapshot point
    rsi_14: Mapped[float] = mapped_column(Float, nullable=True)
    macd_histogram: Mapped[float] = mapped_column(Float, nullable=True)
    bb_width: Mapped[float] = mapped_column(Float, nullable=True)
    atr_14: Mapped[float] = mapped_column(Float, nullable=True)
    
    # Raw JSON provider payload & versioning for complete auditability
    raw_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    raw_payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    feature_set_version: Mapped[str] = mapped_column(String(50), default="features-ohlcv-indicators-v1.0")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)

    asset = relationship("Asset", back_populates="snapshots")
    forecasts = relationship("Forecast", back_populates="snapshot")
