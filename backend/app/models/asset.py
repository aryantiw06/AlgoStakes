"""Asset ORM Model."""
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.core.database import Base
from backend.app.core.timeutil import utc_now_naive


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)  # e.g. "bitcoin", "algorand"
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)

    # Relationships
    snapshots = relationship("MarketDataSnapshot", back_populates="asset", cascade="all, delete-orphan")
    jobs = relationship("ForecastJob", back_populates="asset", cascade="all, delete-orphan")
    forecasts = relationship("Forecast", back_populates="asset", cascade="all, delete-orphan")
