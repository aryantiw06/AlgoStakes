"""Asset Schemas."""
from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime


class AssetBase(BaseModel):
    id: str
    symbol: str
    name: str
    is_active: bool = True


class AssetResponse(AssetBase):
    current_price: Optional[float] = None
    change_24h_pct: Optional[float] = None
    last_updated: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
