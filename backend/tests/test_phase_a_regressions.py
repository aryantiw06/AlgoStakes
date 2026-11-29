"""Regression coverage for the Phase A audit fixes."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from backend.app.core.timeutil import utc_iso
from backend.app.schemas.blockchain import ForecastVerificationResponse, VerificationCheckStatus
from backend.app.services.blockchain_service import BlockchainService
from backend.app.services.staking_service import calculate_reward_microalgos


def test_canonical_sha256_is_stable_and_field_order_independent():
    payload = {
        "asset": "bitcoin",
        "baseline_price": "123.45",
        "direction": "NEUTRAL",
        "horizon_hours": 24,
        "model_version": "ml-ensemble-v1.0.0",
        "prob_bearish": "0.3000",
        "prob_bullish": "0.3000",
        "prob_neutral": "0.4000",
        "schema_version": "forecast-canonical-v2.0",
        "target_timestamp": "2026-01-01T00:00:00+00:00",
    }
    data, canonical_a, hash_a = BlockchainService.build_canonical_payload({
        "asset_id": "bitcoin",
        "baseline_price": 123.45,
        "direction": "NEUTRAL",
        "horizon_hours": 24,
        "prob_bearish": 0.3,
        "prob_bullish": 0.3,
        "prob_neutral": 0.4,
        "target_timestamp": "2026-01-01T00:00:00+00:00",
    })
    _, canonical_b, hash_b = BlockchainService.build_canonical_payload({
        "asset_id": "bitcoin",
        "baseline_price": 123.45,
        "direction": "NEUTRAL",
        "horizon_hours": 24,
        "prob_bearish": 0.3,
        "prob_bullish": 0.3,
        "prob_neutral": 0.4,
        "target_timestamp": "2026-01-01T00:00:00+00:00",
    })
    assert canonical_a == canonical_b
    assert hash_a == hash_b
    assert json.loads(canonical_a) == payload


def test_canonical_payload_v21_commits_risk_fields():
    risk = {
        "rho": 0.7225, "q": 0.4046, "delta_max_bps": 361, "gross_bps": 2312,
        "staking_bps": 4335, "hedge_ratio": 1.0, "hedge_notional_algo": 43350.0,
        "delta_net_bps": 0, "net_delta_within_tolerance": True,
        "directional_halted": False, "rebalance_required": False,
        "sigma_realized_daily": 0.02, "sigma_target_daily": 0.02,
        "beta_algo": 1.0, "staking_apy_bps": 1400, "risk_schema_version": "vault-risk-v1.0",
    }
    payload, canonical, digest = BlockchainService.build_canonical_payload({
        "asset_id": "bitcoin", "baseline_price": 1.0, "direction": "NEUTRAL",
        "horizon_hours": 24, "prob_bullish": 0.3, "prob_neutral": 0.4,
        "prob_bearish": 0.3, "target_timestamp": "2026-01-01T00:00:00+00:00",
        "vault_risk": risk, "hedge": {"venue": "simulated-perps-basis-v1"},
    })
    assert payload["schema_version"] == "forecast-canonical-v2.1"
    assert payload["rho"] == "0.72250000"
    assert payload["q"] == "0.40460000"
    assert payload["hedge_venue"] == "simulated-perps-basis-v1"
    assert len(json.loads(canonical)) == 32
    assert len(digest) == 64


def test_utc_iso_serializes_naive_and_aware_datetimes_as_z():
    assert utc_iso(datetime(2026, 1, 1, 12, 30)) == "2026-01-01T12:30:00Z"
    assert utc_iso(datetime(2026, 1, 1, 12, 30, tzinfo=timezone.utc)) == "2026-01-01T12:30:00Z"


def test_verification_response_exposes_strict_status():
    response = ForecastVerificationResponse(
        forecast_id="test",
        verified=False,
        checks=VerificationCheckStatus(
            local_canonical_hash_match=False,
            onchain_note_hash_match=False,
            timestamp_precedes_target=True,
        ),
        canonical_sha256="0" * 64,
        canonical_payload="{}",
        verification_status="CANONICAL_MISMATCH",
        error_details="payload differs",
    )
    dumped = response.model_dump(mode="json")
    assert dumped["verified"] is False
    assert dumped["verification_status"] == "CANONICAL_MISMATCH"
    assert dumped["error_details"] == "payload differs"


def test_staking_reward_matches_contract_integer_math():
    assert calculate_reward_microalgos(1_000_000, 1400, 31_536_000) == 140_000
    assert calculate_reward_microalgos(1_000_000, 1400, 15_768_000) == 70_000
    assert calculate_reward_microalgos(1_000_000, 1400, 0) == 0


def test_group_txid_and_timeout_regressions_are_wired():
    root = Path(__file__).resolve().parents[2]
    staking_panel = (root / "frontend/src/components/staking/StakingPanel.tsx").read_text()
    service = (root / "frontend/src/services/algorandStaking.ts").read_text()
    client = (root / "frontend/src/api/client.ts").read_text()
    endpoints = (root / "frontend/src/api/endpoints.ts").read_text()
    staking_api = (root / "frontend/src/api/staking.ts").read_text()
    app_source = (root / "frontend/src/App.tsx").read_text()

    assert "appCallTxn.txID()" in staking_panel
    assert "submitSignedTxns(signedStake, appCallTxn.txID())" in staking_panel
    assert "preferredTxId || response.txid" in service
    assert "API_TIMEOUT_MS = 30_000" in client
    assert "LONG_API_TIMEOUT_MS = 120_000" in client
    assert "longRequestClient.post('/forecasts/jobs'" in endpoints
    assert "longRequestClient.get(`/forecasts/jobs/${jobId}`)" in endpoints
    assert "longRequestClient.post('/staking/assistant'" in staking_api
    assert "still running" in app_source


def test_completed_job_stops_polling_before_final_forecast_fetch():
    root = Path(__file__).resolve().parents[2]
    app_source = (root / "frontend/src/App.tsx").read_text()
    endpoints = (root / "frontend/src/api/endpoints.ts").read_text()

    # Cleanup happens before the final await so a setActiveJob re-render cannot
    # cancel the forecast fetch via effect cleanup.
    assert "clearJobPolling(jobId)" in app_source
    assert "pollTimeoutRef" in app_source
    assert "getLatestForecast(jobAssetId)" in app_source
    assert "String(updated.status).toUpperCase()" in app_source
    assert "longRequestClient.get(`/forecasts/${forecastId}`)" in endpoints
    assert "function unwrapForecast" in endpoints


def test_asset_switch_race_guard_is_wired():
    root = Path(__file__).resolve().parents[2]
    app = (root / "frontend/src/App.tsx").read_text()
    assert "requestGeneration" in app
    assert "selectedAssetIdRef" in app
    assert "getForecastHistory(10, assetId)" in app


def test_vault_nav_input_is_debounced():
    root = Path(__file__).resolve().parents[2]
    panel = (root / "frontend/src/components/vault/VaultPanel.tsx").read_text()
    assert "debouncedNavInput" in panel
    assert "setTimeout(() => setDebouncedNavInput(navInput), 400)" in panel
    assert "navAlgo: numeric(debouncedNavInput)" in panel
