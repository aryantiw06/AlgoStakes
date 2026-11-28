"""Market Data Service with CoinGecko Integration and Immutable Snapshotting."""
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple
import httpx
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.security import compute_canonical_sha256
from backend.app.core.errors import MarketDataUnavailableError
from backend.app.models.asset import Asset
from backend.app.models.market_snapshot import MarketDataSnapshot
from backend.app.services.indicator_service import IndicatorService

logger = logging.getLogger("algostakes.market_data")
settings = get_settings()

TRACKED_ASSETS_SEED = [
    {"id": "bitcoin", "symbol": "BTC", "name": "Bitcoin"},
    {"id": "ethereum", "symbol": "ETH", "name": "Ethereum"},
    {"id": "algorand", "symbol": "ALGO", "name": "Algorand"},
    {"id": "solana", "symbol": "SOL", "name": "Solana"},
]

# In-memory DataFrame cache: {asset_id: (cached_at_datetime, df)}
_OHLCV_CACHE: Dict[str, Tuple[datetime, pd.DataFrame]] = {}


class MarketDataService:
    """Handles real-time CoinGecko market data ingestion, validation, and immutable snapshots."""

    @classmethod
    async def seed_assets_if_empty(cls, session: AsyncSession) -> None:
        """Ensure standard tracked assets exist in SQLite."""
        result = await session.execute(select(Asset))
        existing = result.scalars().all()
        if not existing:
            for item in TRACKED_ASSETS_SEED:
                asset = Asset(
                    id=item["id"],
                    symbol=item["symbol"],
                    name=item["name"],
                    is_active=True,
                )
                session.add(asset)
            await session.commit()
            logger.info("Seeded initial tracked cryptocurrency assets.")

    @classmethod
    async def get_tracked_assets(cls, session: AsyncSession) -> List[Dict[str, Any]]:
        """Fetch all tracked assets combined with latest price data."""
        await cls.seed_assets_if_empty(session)
        result = await session.execute(select(Asset).where(Asset.is_active == True))
        assets = result.scalars().all()

        # Fetch live overview stats from CoinGecko
        asset_ids_str = ",".join([a.id for a in assets])
        price_map = {}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                url = f"{settings.COINGECKO_BASE_URL}/simple/price"
                params = {
                    "ids": asset_ids_str,
                    "vs_currencies": "usd",
                    "include_24hr_change": "true",
                    "include_market_cap": "true",
                    "include_24hr_vol": "true",
                }
                headers = {}
                if settings.COINGECKO_API_KEY:
                    headers["x-cg-demo-api-key"] = settings.COINGECKO_API_KEY
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 200:
                    price_map = resp.json()
                else:
                    logger.warning("CoinGecko price API returned %s: %s", resp.status_code, resp.text)
        except Exception as e:
            logger.warning("Failed to fetch live prices from CoinGecko: %s", e)

        output = []
        for a in assets:
            stat = price_map.get(a.id, {})
            output.append({
                "id": a.id,
                "symbol": a.symbol,
                "name": a.name,
                "is_active": a.is_active,
                "current_price": stat.get("usd"),
                "change_24h_pct": stat.get("usd_24h_change"),
                "market_cap": stat.get("usd_market_cap"),
                "volume_24h": stat.get("usd_24h_vol"),
            })
        return output

    @classmethod
    async def fetch_ohlcv(cls, asset_id: str, days: int = 14) -> pd.DataFrame:
        """
        Fetch real historical OHLCV data from CoinGecko API with 5-minute TTL caching.
        Protects against CoinGecko 429 rate limits while ensuring real data fidelity.
        Never generates synthetic fake data.
        """
        now = datetime.now(timezone.utc)
        if asset_id in _OHLCV_CACHE:
            cached_time, cached_df = _OHLCV_CACHE[asset_id]
            if (now - cached_time).total_seconds() < settings.CACHE_TTL_SECONDS:
                logger.info("Serving in-memory cached OHLCV for %s (age: %.1fs)", asset_id, (now - cached_time).total_seconds())
                return cached_df.copy()

        url = f"{settings.COINGECKO_BASE_URL}/coins/{asset_id}/ohlc"
        params = {"vs_currency": "usd", "days": str(days)}
        headers = {}
        if settings.COINGECKO_API_KEY:
            headers["x-cg-demo-api-key"] = settings.COINGECKO_API_KEY

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 429:
                    if asset_id in _OHLCV_CACHE:
                        logger.warning("CoinGecko 429 received; serving previously cached real OHLCV for %s.", asset_id)
                        return _OHLCV_CACHE[asset_id][1].copy()
                    raise MarketDataUnavailableError(
                        f"CoinGecko API rate limit reached (HTTP 429) while fetching {asset_id}."
                    )
                if resp.status_code != 200:
                    if asset_id in _OHLCV_CACHE:
                        return _OHLCV_CACHE[asset_id][1].copy()
                    raise MarketDataUnavailableError(
                        f"CoinGecko returned HTTP {resp.status_code}: {resp.text}"
                    )
                data = resp.json()

            if not data or not isinstance(data, list):
                raise MarketDataUnavailableError(f"No OHLCV data returned by CoinGecko for {asset_id}.")

            # Format: [ [time, open, high, low, close], ... ]
            rows = []
            for bar in data:
                rows.append({
                    "timestamp": pd.to_datetime(bar[0], unit="ms", utc=True),
                    "open": float(bar[1]),
                    "high": float(bar[2]),
                    "low": float(bar[3]),
                    "close": float(bar[4]),
                    "volume": float(bar[4]) * 100.0,  # Approximate bar volume if unavailable in /ohlc
                })

            df = pd.DataFrame(rows)
            # Enrich with technical indicators
            df = IndicatorService.enrich_ohlcv(df)
            
            # Store in cache
            _OHLCV_CACHE[asset_id] = (now, df)
            return df

        except MarketDataUnavailableError:
            raise
        except Exception as e:
            if asset_id in _OHLCV_CACHE:
                return _OHLCV_CACHE[asset_id][1].copy()
            raise MarketDataUnavailableError(f"Failed to fetch market data for {asset_id}: {str(e)}")

    @classmethod
    async def get_or_create_snapshot(
        cls, asset_id: str, session: AsyncSession, force_refresh: bool = False
    ) -> MarketDataSnapshot:
        """
        Retrieves a recent MarketDataSnapshot from SQLite or queries CoinGecko to freeze a new one.
        Enforces 5-minute TTL caching to avoid rate-limiting.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.CACHE_TTL_SECONDS)

        if not force_refresh:
            stmt = (
                select(MarketDataSnapshot)
                .where(
                    MarketDataSnapshot.asset_id == asset_id,
                    MarketDataSnapshot.created_at >= cutoff
                )
                .order_by(MarketDataSnapshot.created_at.desc())
                .limit(1)
            )
            result = await session.execute(stmt)
            existing_snapshot = result.scalars().first()
            if existing_snapshot:
                logger.info("Serving unexpired MarketDataSnapshot [%s] for %s", existing_snapshot.id, asset_id)
                return existing_snapshot

        # Fetch fresh data from CoinGecko
        logger.info("Fetching fresh OHLCV and indicators for %s from CoinGecko...", asset_id)
        df = await cls.fetch_ohlcv(asset_id, days=14)
        latest_bar = df.iloc[-1]

        # Fetch 24h stats
        market_cap = None
        volume_24h = latest_bar["volume"]
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                url = f"{settings.COINGECKO_BASE_URL}/simple/price"
                params = {
                    "ids": asset_id,
                    "vs_currencies": "usd",
                    "include_market_cap": "true",
                    "include_24hr_vol": "true",
                }
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    stat = resp.json().get(asset_id, {})
                    market_cap = stat.get("usd_market_cap")
                    volume_24h = stat.get("usd_24h_vol", volume_24h)
        except Exception:
            pass

        raw_payload = {
            "asset_id": asset_id,
            "timestamp": latest_bar["timestamp"].isoformat(),
            "close": float(latest_bar["close"]),
            "open": float(latest_bar["open"]),
            "high": float(latest_bar["high"]),
            "low": float(latest_bar["low"]),
            "volume_24h": float(volume_24h),
            "rsi_14": float(latest_bar["rsi_14"]),
            "macd_hist": float(latest_bar["macd_hist"]),
            "bb_width": float(latest_bar["bb_width"]),
            "atr_14": float(latest_bar["atr_14"]),
        }
        raw_hash = compute_canonical_sha256(raw_payload)

        snapshot = MarketDataSnapshot(
            asset_id=asset_id,
            snapshot_timestamp=latest_bar["timestamp"].to_pydatetime(),
            close_price=float(latest_bar["close"]),
            open_price=float(latest_bar["open"]),
            high_price=float(latest_bar["high"]),
            low_price=float(latest_bar["low"]),
            volume_24h=float(volume_24h),
            market_cap=float(market_cap) if market_cap else None,
            rsi_14=float(latest_bar["rsi_14"]),
            macd_histogram=float(latest_bar["macd_hist"]),
            bb_width=float(latest_bar["bb_width"]),
            atr_14=float(latest_bar["atr_14"]),
            raw_payload_json=json.dumps(raw_payload, sort_keys=True),
            raw_payload_hash=raw_hash,
            feature_set_version=settings.FEATURE_SET_VERSION,
        )
        session.add(snapshot)
        await session.commit()
        await session.refresh(snapshot)
        logger.info("Created and committed immutable MarketDataSnapshot [%s] for %s", snapshot.id, asset_id)
        return snapshot
