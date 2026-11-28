"""CoinGecko response caching: 60s TTL and stale-on-429 fallback."""
from datetime import datetime, timedelta, timezone

import pytest

from backend.app.services import market_data_service as mds
from backend.app.services.market_data_service import MarketDataService


@pytest.fixture(autouse=True)
def clean_caches():
    mds._HTTP_RESPONSE_CACHE.clear()
    mds._CACHE_LOCKS.clear()
    mds._OHLCV_CACHE.clear()
    yield
    mds._HTTP_RESPONSE_CACHE.clear()
    mds._CACHE_LOCKS.clear()
    mds._OHLCV_CACHE.clear()


class FakeResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


class FakeAsyncClient:
    """Records GET calls and returns queued responses."""

    calls = []

    def __init__(self, timeout=None):
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def get(self, url, params=None, headers=None):
        FakeAsyncClient.calls.append((url, dict(params or {})))
        return FakeAsyncClient.responses.pop(0)


@pytest.fixture
def fake_http(monkeypatch):
    FakeAsyncClient.calls = []
    FakeAsyncClient.responses = []
    monkeypatch.setattr(mds.httpx, "AsyncClient", FakeAsyncClient)
    return FakeAsyncClient


@pytest.mark.asyncio
async def test_simple_price_is_cached_for_ttl(fake_http):
    fake_http.responses = [
        FakeResponse(200, {"bitcoin": {"usd": 100.0, "usd_24h_change": 1.5}}),
    ]
    params = {"ids": "bitcoin", "vs_currencies": "usd", "include_24hr_change": "true"}

    first, stale, rate_limited = await MarketDataService.fetch_simple_prices(params)
    second, stale2, rate_limited2 = await MarketDataService.fetch_simple_prices(params)

    assert first == second == {"bitcoin": {"usd": 100.0, "usd_24h_change": 1.5}}
    assert (stale, rate_limited) == (False, False)
    assert (stale2, rate_limited2) == (False, False)
    assert len(fake_http.calls) == 1


@pytest.mark.asyncio
async def test_simple_price_serves_stale_cache_on_429(fake_http):
    params = {"ids": "bitcoin", "vs_currencies": "usd"}
    fake_http.responses = [FakeResponse(200, {"bitcoin": {"usd": 100.0}})]

    await MarketDataService.fetch_simple_prices(params)

    key = mds._cache_key("/simple/price", params)
    cached_value = mds._HTTP_RESPONSE_CACHE[key][1]
    mds._HTTP_RESPONSE_CACHE[key] = (
        datetime.now(timezone.utc) - timedelta(seconds=120),
        cached_value,
    )
    fake_http.responses = [FakeResponse(429, {"error": "rate limit"}, "rate limit")]

    data, stale, rate_limited = await MarketDataService.fetch_simple_prices(params)

    assert data == {"bitcoin": {"usd": 100.0}}
    assert stale is True
    assert rate_limited is True
    assert len(fake_http.calls) == 2


@pytest.mark.asyncio
async def test_ohlcv_serves_stale_bars_on_429(fake_http):
    bars = [
        [1_700_000_000_000, 100.0, 102.0, 99.0, 101.0],
        [1_700_000_030_000, 101.0, 103.0, 100.0, 102.0],
        [1_700_000_060_000, 102.0, 104.0, 101.0, 103.0],
    ]
    fake_http.responses = [FakeResponse(200, bars)]

    fresh_df = await MarketDataService.fetch_ohlcv("bitcoin", days=14)
    assert len(fresh_df) == 3

    key = mds._cache_key("/coins/bitcoin/ohlc", {"vs_currency": "usd", "days": "14"})
    cached_value = mds._HTTP_RESPONSE_CACHE[key][1]
    mds._HTTP_RESPONSE_CACHE[key] = (
        datetime.now(timezone.utc) - timedelta(seconds=120),
        cached_value,
    )
    mds._OHLCV_CACHE["bitcoin"] = (
        datetime.now(timezone.utc) - timedelta(seconds=120),
        fresh_df,
    )
    fake_http.responses = [FakeResponse(429, {"error": "rate limit"}, "rate limit")]

    stale_df = await MarketDataService.fetch_ohlcv("bitcoin", days=14)

    assert len(stale_df) == 3
    assert stale_df["close"].tolist() == fresh_df["close"].tolist()
    assert len(fake_http.calls) == 2
