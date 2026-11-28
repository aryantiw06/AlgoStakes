"""Assets API Endpoint."""
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.schemas.common import ResponseEnvelope
from backend.app.schemas.asset import AssetResponse
from backend.app.services.market_data_service import MarketDataService

router = APIRouter()


@router.get("", response_model=ResponseEnvelope[List[AssetResponse]])
async def list_assets(session: AsyncSession = Depends(get_db)):
    """List tracked cryptocurrency assets with live prices."""
    assets = await MarketDataService.get_tracked_assets(session)
    return ResponseEnvelope(success=True, data=assets)
