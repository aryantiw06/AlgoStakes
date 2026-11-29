"""Market Data and Technical Indicator Endpoints."""
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.models.asset import Asset
from backend.app.schemas.common import ResponseEnvelope
from backend.app.schemas.market import MarketDataSeriesResponse, MarketBarSchema
from backend.app.services.market_data_service import MarketDataService
from backend.app.core.errors import MarketDataUnavailableError

router = APIRouter()


@router.get("/{asset_id}/bars", response_model=ResponseEnvelope[MarketDataSeriesResponse])
async def get_market_bars(
    asset_id: str,
    days: int = Query(default=14, ge=1, le=90),
    session: AsyncSession = Depends(get_db),
):
    """
    Retrieve historical OHLCV bars enriched with calculated indicators (RSI, MACD, BB, EMA, ATR).
    Real CoinGecko data only — never synthetic data.
    """
    try:
        await MarketDataService.seed_assets_if_empty(session)
        asset = (
            await session.execute(select(Asset).where(Asset.id == asset_id))
        ).scalar_one_or_none()
        display_symbol = asset.symbol if asset else asset_id.upper()[:4]

        df = await MarketDataService.fetch_ohlcv(asset_id=asset_id, days=days)
        latest_close = float(df.iloc[-1]["close"])
        first_close = float(df.iloc[0]["close"])
        change_pct = ((latest_close - first_close) / first_close) * 100.0

        bars = []
        for _, row in df.iterrows():
            bars.append(
                MarketBarSchema(
                    timestamp=row["timestamp"].to_pydatetime(),
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["volume"]),
                    rsi_14=float(row["rsi_14"]) if not row["rsi_14"] != row["rsi_14"] else None,
                    macd_line=float(row["macd_line"]) if not row["macd_line"] != row["macd_line"] else None,
                    macd_signal=float(row["macd_signal"]) if not row["macd_signal"] != row["macd_signal"] else None,
                    macd_hist=float(row["macd_hist"]) if not row["macd_hist"] != row["macd_hist"] else None,
                    bb_upper=float(row["bb_upper"]) if not row["bb_upper"] != row["bb_upper"] else None,
                    bb_middle=float(row["bb_middle"]) if not row["bb_middle"] != row["bb_middle"] else None,
                    bb_lower=float(row["bb_lower"]) if not row["bb_lower"] != row["bb_lower"] else None,
                    ema_20=float(row["ema_20"]) if not row["ema_20"] != row["ema_20"] else None,
                    ema_50=float(row["ema_50"]) if not row["ema_50"] != row["ema_50"] else None,
                    atr_14=float(row["atr_14"]) if not row["atr_14"] != row["atr_14"] else None,
                )
            )

        data = MarketDataSeriesResponse(
            asset_id=asset_id,
            symbol=display_symbol,
            current_price=latest_close,
            change_24h_pct=change_pct,
            bars_count=len(bars),
            bars=bars,
        )
        return ResponseEnvelope(success=True, data=data)

    except MarketDataUnavailableError as e:
        raise HTTPException(status_code=503, detail=e.message)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{asset_id}/snapshot")
async def get_market_snapshot(
    asset_id: str,
    session: AsyncSession = Depends(get_db),
):
    """Retrieve or create the latest immutable MarketDataSnapshot."""
    try:
        snapshot = await MarketDataService.get_or_create_snapshot(asset_id, session)
        return ResponseEnvelope(
            success=True,
            data={
                "snapshot_id": snapshot.id,
                "asset_id": snapshot.asset_id,
                "timestamp": snapshot.snapshot_timestamp.isoformat(),
                "close_price": snapshot.close_price,
                "volume_24h": snapshot.volume_24h,
                "rsi_14": snapshot.rsi_14,
                "macd_histogram": snapshot.macd_histogram,
                "bb_width": snapshot.bb_width,
                "atr_14": snapshot.atr_14,
                "raw_payload_hash": snapshot.raw_payload_hash,
                "feature_set_version": snapshot.feature_set_version,
            },
        )
    except MarketDataUnavailableError as e:
        raise HTTPException(status_code=503, detail=e.message)
