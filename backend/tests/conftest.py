"""Test-wide deterministic replacements for live Testnet anchoring.

The production path still writes 0-ALGO note transactions to Algorand Testnet.
Unit/integration tests must not depend on node uptime, faucet funds, or
indexer rate limits; they verify the same canonical-hash contract with an
in-memory anchor that emits an indexer-shaped response.
"""
import base64
from typing import Any, Dict

import httpx
import pytest

from backend.app.services import verification_service
from backend.app.services.blockchain_service import (
    NOTE_PREFIX,
    BlockchainService,
)

_ANCHORS: Dict[str, str] = {}


def _fake_transaction(digest: str) -> Dict[str, Any]:
    note = NOTE_PREFIX + digest.encode("utf-8")
    return {
        "transaction": {
            "note": base64.b64encode(note).decode("ascii"),
            "confirmed-round": 42_000_000,
        }
    }


@pytest.fixture(autouse=True)
def deterministic_onchain_anchor(monkeypatch):
    async def fake_anchor(cls, canonical_sha256: str) -> Dict[str, Any]:
        tx_id = f"DETERMINISTIC-ANCHOR-{canonical_sha256[:16]}"
        _ANCHORS[tx_id] = canonical_sha256
        return {
            "status": "CONFIRMED",
            "tx_id": tx_id,
            "block_round": 42_000_000,
            "fee_algo": 0.001,
            "failure_reason": None,
            "explorer_url": f"https://testnet.explorer.perawallet.app/tx/{tx_id}",
        }

    monkeypatch.setattr(
        BlockchainService, "anchor_forecast_onchain", classmethod(fake_anchor)
    )

    real_async_client = httpx.AsyncClient

    class IndexerAwareAsyncClient(real_async_client):  # type: ignore[misc, valid-type]
        """Delegate everything except indexer transaction lookups."""

        async def get(self, url, *args, **kwargs):
            url_string = str(url)
            if "/v2/transactions/" in url_string:
                tx_id = url_string.rstrip("/").rsplit("/", 1)[-1].split("?")[0]
                digest = _ANCHORS.get(tx_id)
                if digest is None:
                    return httpx.Response(404, json={"error": "unknown test anchor"})
                return httpx.Response(200, json=_fake_transaction(digest))
            return await super().get(url, *args, **kwargs)

    monkeypatch.setattr(verification_service.httpx, "AsyncClient", IndexerAwareAsyncClient)
    _ANCHORS.clear()
    yield
    _ANCHORS.clear()
