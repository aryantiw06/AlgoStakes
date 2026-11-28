"""Market Data and Technical Indicator Schemas."""
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class MarketBarSchema(BaseModel):
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    rsi_14: Optional[float] = None
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_hist: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    ema_20: Optional[float] = None
    ema_50: Optional[float] = None
    atr_14: Optional[float] = None


class MarketDataSeriesResponse(BaseModel):
    asset_id: str
    symbol: str
    current_price: float
    change_24h_pct: float
    bars_count: int
    bars: List[MarketBarSchema]
