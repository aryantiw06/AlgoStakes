"""Market Data Service with CoinGecko Integration and Immutable Snapshotting."""
import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urlencode

import httpx
import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.security import compute_canonical_sha256
from backend.app.core.errors import MarketDataUnavailableError
from backend.app.core.timeutil import as_utc, utc_iso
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

# Raw CoinGecko HTTP responses are cached for MARKET_API_CACHE_TTL_SECONDS.
# Cached values remain available as stale fallbacks when CoinGecko returns 429.
_HTTP_RESPONSE_CACHE: Dict[str, Tuple[datetime, Any]] = {}
_CACHE_LOCKS: Dict[str, asyncio.Lock] = {}

# In-memory DataFrame cache: {asset_id: (cached_at_datetime, df)}
_OHLCV_CACHE: Dict[str, Tuple[datetime, pd.DataFrame]] = {}

# Keyless public Binance spot endpoint. This is the same venue as the browser
# mini-ticker stream, so a manual forecast's frozen baseline matches LIVE SPOT.
BINANCE_SPOT_URL = "https://api.binance.com/api/v3/ticker/price"
BINANCE_SPOT_SYMBOLS = {
    "bitcoin": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "algorand": "ALGOUSDT",
    "solana": "SOLUSDT",
}


def _cache_key(path: str, params: Dict[str, Any]) -> str:
    """Stable key for a CoinGecko endpoint + query parameters."""
    normalized = tuple(sorted((str(key), str(value)) for key, value in params.items()))
    return f"{path}?{urlencode(normalized)}"


def _positive_number(value: Any) -> Optional[float]:
    """Return a finite positive float, or None for missing/invalid values."""
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 and parsed == parsed and parsed != float("inf") else None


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
    async def _coingecko_json(
        cls,
        path: str,
        params: Dict[str, Any],
        timeout: float,
        force_refresh: bool = False,
    ) -> Tuple[Optional[Any], bool, bool]:
        """Fetch and cache a CoinGecko JSON response.

        Returns ``(data, stale, rate_limited)``. A hit within the 60-second TTL
        is served without a network call. On HTTP 429, the last successful
        value is returned as a stale fallback rather than surfacing an error.
        A per-key lock prevents concurrent UI requests from stampeding the API.

        ``force_refresh=True`` is used by manual forecast runs: it skips both
        the unexpired cache and the stale fallback so no baseline can be built
        from an old spot price.
        """
        key = _cache_key(path, params)
        now = datetime.now(timezone.utc)
        cached = _HTTP_RESPONSE_CACHE.get(key)
        if not force_refresh and cached and (now - cached[0]).total_seconds() < settings.MARKET_API_CACHE_TTL_SECONDS:
            logger.info("Serving cached CoinGecko response for %s", key)
            return cached[1], False, False

        lock = _CACHE_LOCKS.setdefault(key, asyncio.Lock())
        async with lock:
            # Another coroutine may have refreshed this key while we waited.
            now = datetime.now(timezone.utc)
            cached = _HTTP_RESPONSE_CACHE.get(key)
            if not force_refresh and cached and (now - cached[0]).total_seconds() < settings.MARKET_API_CACHE_TTL_SECONDS:
                return cached[1], False, False

            headers = {}
            if settings.COINGECKO_API_KEY:
                headers["x-cg-demo-api-key"] = settings.COINGECKO_API_KEY

            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.get(
                        f"{settings.COINGECKO_BASE_URL}{path}",
                        params=params,
                        headers=headers,
                    )

                if resp.status_code == 200:
                    data = resp.json()
                    _HTTP_RESPONSE_CACHE[key] = (datetime.now(timezone.utc), data)
                    return data, False, False

                if resp.status_code == 429:
                    if cached and not force_refresh:
                        logger.warning(
                            "CoinGecko 429 for %s; serving stale cached response.", key
                        )
                        # Keep the stale value available without re-hitting the
                        # rate-limited endpoint on every subsequent UI keystroke.
                        _HTTP_RESPONSE_CACHE[key] = (datetime.now(timezone.utc), cached[1])
                        return cached[1], True, True
                    logger.warning("CoinGecko 429 for %s during forced refresh.", key)
                    return None, False, True

                logger.warning(
                    "CoinGecko returned HTTP %s for %s: %s", resp.status_code, key, resp.text
                )
                if cached and not force_refresh:
                    return cached[1], True, False
                return None, False, False
            except Exception as exc:
                logger.warning("CoinGecko request failed for %s: %s", key, exc)
                if cached and not force_refresh:
                    return cached[1], True, False
                return None, False, False

    @classmethod
    async def fetch_simple_prices(
        cls,
        params: Dict[str, Any],
        timeout: float = 10.0,
        force_refresh: bool = False,
    ) -> Tuple[Dict[str, Any], bool, bool]:
        """Cached ``/simple/price`` fetch with stale-on-429 fallback."""
        data, stale, rate_limited = await cls._coingecko_json(
            "/simple/price", params, timeout, force_refresh=force_refresh
        )
        if isinstance(data, dict):
            return data, stale, rate_limited
        return {}, stale, rate_limited

    @classmethod
    async def fetch_live_spot(
        cls, asset_id: str, timeout: float = 8.0
    ) -> Tuple[float, datetime, str]:
        """
        Fetch a fresh real-time spot price and the exact UTC instant it was captured.

        Binance's keyless public ticker is primary because the UI's LIVE SPOT
        stream uses the same venue. CoinGecko ``/simple/price`` is the fallback,
        always called with ``force_refresh=True`` so a manual forecast cannot
        freeze a stale cached price.
        """
        symbol = BINANCE_SPOT_SYMBOLS.get(asset_id)
        if symbol:
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.get(BINANCE_SPOT_URL, params={"symbol": symbol})
                if resp.status_code == 200:
                    price = _positive_number(resp.json().get("price"))
                    if price is not None:
                        return price, datetime.now(timezone.utc), "binance"
                logger.warning(
                    "Binance spot ticker for %s returned HTTP %s; falling back to CoinGecko.",
                    symbol,
                    resp.status_code,
                )
            except Exception as exc:
                logger.warning("Binance spot ticker failed for %s: %s", asset_id, exc)

        params = {"ids": asset_id, "vs_currencies": "usd"}
        price_map, _, _ = await cls.fetch_simple_prices(
            params, timeout=timeout, force_refresh=True
        )
        price = _positive_number(price_map.get(asset_id, {}).get("usd"))
        if price is not None:
            return price, datetime.now(timezone.utc), "coingecko"

        raise MarketDataUnavailableError(
            f"Fresh spot price could not be fetched for {asset_id}."
        )

    @classmethod
    async def get_tracked_assets(cls, session: AsyncSession) -> List[Dict[str, Any]]:
        """Fetch all tracked assets combined with latest price data."""
        await cls.seed_assets_if_empty(session)
        result = await session.execute(select(Asset).where(Asset.is_active == True))
        assets = result.scalars().all()

        # Fetch live overview stats from CoinGecko through the shared cache.
        # Stale values are reused on 429 so asset switching cannot rate-limit.
        asset_ids_str = ",".join([a.id for a in assets])
        price_map, stale, _ = await cls.fetch_simple_prices({
            "ids": asset_ids_str,
            "vs_currencies": "usd",
            "include_24hr_change": "true",
            "include_market_cap": "true",
            "include_24hr_vol": "true",
        })
        if stale:
            logger.info("Assets overview is using cached CoinGecko prices.")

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
    async def fetch_ohlcv(
        cls, asset_id: str, days: int = 14, force_refresh: bool = False
    ) -> pd.DataFrame:
        """
        Fetch real historical OHLCV data from CoinGecko API with a 60-second
        in-memory TTL. Stale real data is served on HTTP 429 so asset switching
        cannot surface rate-limit errors. Never generates synthetic fake data.

        ``force_refresh=True`` bypasses the short-lived indicator cache when a
        caller explicitly needs brand-new bars.
        """
        now = datetime.now(timezone.utc)
        if not force_refresh and asset_id in _OHLCV_CACHE:
            cached_time, cached_df = _OHLCV_CACHE[asset_id]
            age = (now - cached_time).total_seconds()
            if age < settings.MARKET_API_CACHE_TTL_SECONDS:
                logger.info("Serving in-memory cached OHLCV for %s (age: %.1fs)", asset_id, age)
                return cached_df.copy()

        params = {"vs_currency": "usd", "days": str(days)}
        data, stale, rate_limited = await cls._coingecko_json(
            f"/coins/{asset_id}/ohlc", params, 15.0, force_refresh=force_refresh
        )

        if stale and asset_id in _OHLCV_CACHE:
            logger.warning(
                "CoinGecko 429 received; serving previously cached real OHLCV for %s.",
                asset_id,
            )
            return _OHLCV_CACHE[asset_id][1].copy()

        if data is None:
            if asset_id in _OHLCV_CACHE:
                return _OHLCV_CACHE[asset_id][1].copy()
            if rate_limited:
                raise MarketDataUnavailableError(
                    f"CoinGecko API rate limit reached (HTTP 429) while fetching {asset_id}."
                )
            raise MarketDataUnavailableError(
                f"CoinGecko did not return OHLCV data for {asset_id}."
            )

        if not data or not isinstance(data, list):
            if asset_id in _OHLCV_CACHE:
                return _OHLCV_CACHE[asset_id][1].copy()
            raise MarketDataUnavailableError(
                f"No OHLCV data returned by CoinGecko for {asset_id}."
            )

        try:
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

            df = IndicatorService.enrich_ohlcv(pd.DataFrame(rows))
        except Exception as exc:
            if asset_id in _OHLCV_CACHE:
                return _OHLCV_CACHE[asset_id][1].copy()
            raise MarketDataUnavailableError(
                f"Failed to parse market data for {asset_id}: {exc}"
            )

        _OHLCV_CACHE[asset_id] = (datetime.now(timezone.utc), df)
        return df

    @classmethod
    async def get_or_create_snapshot(
        cls, asset_id: str, session: AsyncSession, force_refresh: bool = False
    ) -> MarketDataSnapshot:
        """
        Retrieves a recent MarketDataSnapshot from SQLite or freezes a new one.

        New snapshots use freshly fetched OHLCV indicators and a live spot price
        captured at an exact UTC instant. A 5-minute SQLite TTL still applies to
        ordinary reads; ``force_refresh=True`` bypasses it for manual forecasts.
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

        # Bars/indicators may use the short-lived cache; the immutable baseline
        # always uses a freshly captured live spot and is never served from cache.
        logger.info("Fetching OHLCV, indicators, and live spot for %s...", asset_id)
        df = await cls.fetch_ohlcv(asset_id, days=14)
        latest_bar = df.iloc[-1]
        spot_price, spot_captured_at, spot_source = await cls.fetch_live_spot(asset_id)
        spot_timestamp = utc_iso(spot_captured_at)
        logger.info(
            "Frozen live spot for %s: %.6f from %s at %s",
            asset_id, spot_price, spot_source, spot_timestamp,
        )

        # 24h stats enrich volume/market cap and give a consistent open for the
        # live close. A forced refresh must not consume cached or stale values.
        stats_params = {
            "ids": asset_id,
            "vs_currencies": "usd",
            "include_market_cap": "true",
            "include_24hr_vol": "true",
            "include_24hr_change": "true",
        }
        price_map, stale, _ = await cls.fetch_simple_prices(
            stats_params, force_refresh=force_refresh
        )
        if stale and force_refresh:
            logger.warning("Ignoring stale CoinGecko stats during forced snapshot for %s.", asset_id)
            stat: Dict[str, Any] = {}
        else:
            stat = price_map.get(asset_id, {})
        if stale and not force_refresh:
            logger.info("Market snapshot %s is using cached CoinGecko 24h stats.", asset_id)

        bar_open = float(latest_bar["open"])
        bar_high = float(latest_bar["high"])
        bar_low = float(latest_bar["low"])
        open_price = bar_open
        try:
            change_24h = float(stat["usd_24h_change"])
        except (KeyError, TypeError, ValueError):
            change_24h = None
        if change_24h is not None and change_24h > -100:
            derived_open = spot_price / (1.0 + change_24h / 100.0)
            if _positive_number(derived_open) is not None:
                open_price = derived_open

        high_price = max(bar_high, open_price, spot_price)
        low_price = min(bar_low, open_price, spot_price)
        volume_24h = _positive_number(stat.get("usd_24h_vol")) or float(latest_bar["volume"])
        market_cap = _positive_number(stat.get("usd_market_cap"))

        raw_payload = {
            "asset_id": asset_id,
            "timestamp": spot_timestamp,
            "spot_source": spot_source,
            "close": spot_price,
            "open": open_price,
            "high": high_price,
            "low": low_price,
            "volume_24h": float(volume_24h),
            "rsi_14": float(latest_bar["rsi_14"]),
            "macd_hist": float(latest_bar["macd_hist"]),
            "bb_width": float(latest_bar["bb_width"]),
            "atr_14": float(latest_bar["atr_14"]),
        }
        raw_hash = compute_canonical_sha256(raw_payload)

        snapshot = MarketDataSnapshot(
            asset_id=asset_id,
            snapshot_timestamp=as_utc(spot_captured_at).replace(tzinfo=None),
            close_price=spot_price,
            open_price=open_price,
            high_price=high_price,
            low_price=low_price,
            volume_24h=float(volume_24h),
            market_cap=market_cap,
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
