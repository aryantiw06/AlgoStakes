"""Manual forecast baselines must use a fresh live spot, never cached prices."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import delete

from backend.app.core.database import AsyncSessionLocal
from backend.app.core.timeutil import utc_now_naive
from backend.app.models.market_snapshot import MarketDataSnapshot
from backend.app.services import market_data_service as mds
from backend.app.services.market_data_service import MarketDataService


OHLCV_BARS = [
    [1_700_000_000_000, 100.0, 102.0, 99.0, 101.0],
    [1_700_000_030_000, 101.0, 103.0, 100.0, 102.0],
    [1_700_000_060_000, 102.0, 104.0, 101.0, 103.0],
]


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
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = ""

    def json(self):
        return self._payload


class FakeAsyncClient:
    calls = []
    responses = []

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
async def test_forced_simple_price_ignores_unexpired_and_stale_cache(fake_http):
    params = {"ids": "bitcoin", "vs_currencies": "usd"}
    fake_http.responses = [FakeResponse(200, {"bitcoin": {"usd": 100.0}})]
    await MarketDataService.fetch_simple_prices(params)

    # An unexpired entry is bypassed by a forced refresh.
    fake_http.responses = [FakeResponse(200, {"bitcoin": {"usd": 200.0}})]
    fresh, stale, rate_limited = await MarketDataService.fetch_simple_prices(
        params, force_refresh=True
    )
    assert fresh == {"bitcoin": {"usd": 200.0}}
    assert (stale, rate_limited) == (False, False)

    # An expired stale entry is also never served on 429 during a forced run.
    key = mds._cache_key("/simple/price", params)
    mds._HTTP_RESPONSE_CACHE[key] = (
        datetime.now(timezone.utc) - timedelta(seconds=120),
        {"bitcoin": {"usd": 200.0}},
    )
    fake_http.responses = [FakeResponse(429)]
    fresh, stale, rate_limited = await MarketDataService.fetch_simple_prices(
        params, force_refresh=True
    )
    assert fresh == {}
    assert stale is False
    assert rate_limited is True
    assert len(fake_http.calls) == 3


@pytest.mark.asyncio
async def test_live_spot_prefers_binance_and_reports_capture_time(fake_http):
    fake_http.responses = [FakeResponse(200, {"symbol": "ETHUSDT", "price": "1644.44"})]
    before = datetime.now(timezone.utc)

    price, captured_at, source = await MarketDataService.fetch_live_spot("ethereum")

    assert price == 1644.44
    assert source == "binance"
    assert before <= captured_at <= datetime.now(timezone.utc)
    assert fake_http.calls[0][0] == mds.BINANCE_SPOT_URL
    assert fake_http.calls[0][1] == {"symbol": "ETHUSDT"}


@pytest.mark.asyncio
async def test_live_spot_falls_back_to_fresh_coingecko(fake_http):
    fake_http.responses = [
        FakeResponse(500),
        FakeResponse(200, {"algorand": {"usd": 0.0781}}),
    ]

    price, _, source = await MarketDataService.fetch_live_spot("algorand")

    assert price == 0.0781
    assert source == "coingecko"
    assert fake_http.calls[1][0].endswith("/simple/price")
    assert fake_http.calls[1][1]["ids"] == "algorand"


@pytest.mark.asyncio
async def test_forced_snapshot_uses_live_spot_and_exact_capture_time(fake_http):
    async with AsyncSessionLocal() as session:
        await MarketDataService.seed_assets_if_empty(session)
        stale = MarketDataSnapshot(
            asset_id="ethereum",
            snapshot_timestamp=utc_now_naive() - timedelta(hours=1),
            close_price=1.0,
            open_price=1.0,
            high_price=1.0,
            low_price=1.0,
            volume_24h=1.0,
            raw_payload_json="{}",
            raw_payload_hash="0" * 64,
        )
        stale.created_at = utc_now_naive() - timedelta(hours=1)
        session.add(stale)
        await session.commit()
        await session.refresh(stale)
        stale_id = stale.id

        fake_http.responses = [
            FakeResponse(200, OHLCV_BARS),
            FakeResponse(200, {"price": "1644.44"}),
            FakeResponse(200, {"ethereum": {
                "usd": 1644.44,
                "usd_24h_change": -1.0,
                "usd_market_cap": 200_000_000_000,
                "usd_24h_vol": 10_000_000_000,
            }}),
        ]

        before = datetime.now(timezone.utc)
        snapshot = await MarketDataService.get_or_create_snapshot(
            "ethereum", session, force_refresh=True
        )

        assert snapshot.id != stale_id
        assert snapshot.close_price == 1644.44
        assert before.replace(tzinfo=None) <= snapshot.snapshot_timestamp <= datetime.now(timezone.utc).replace(tzinfo=None)
        assert '"spot_source": "binance"' in snapshot.raw_payload_json

        await session.execute(
            delete(MarketDataSnapshot).where(
                MarketDataSnapshot.id.in_([stale_id, snapshot.id])
            )
        )
        await session.commit()


def test_frontend_baseline_binds_to_exact_spot_timestamp():
    root = Path(__file__).resolve().parents[2]
    consensus = (root / "frontend/src/components/dashboard/ConsensusCard.tsx").read_text()
    types = (root / "frontend/src/types/forecast.ts").read_text()
    schema = (root / "backend/app/schemas/forecast.py").read_text()

    assert "forecast.spot_timestamp ?? forecast.generated_at ?? forecast.created_at" in consensus
    assert "spot_timestamp?: string" in types
    assert "spot_timestamp: Optional[UtcDateTime] = None" in schema
