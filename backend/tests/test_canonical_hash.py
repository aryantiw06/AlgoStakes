"""Unit tests for RFC 8785 deterministic canonical serialization and SHA-256 state hashing."""
from backend.app.core.security import serialize_canonical_json, compute_canonical_sha256, verify_canonical_hash
from backend.app.services.blockchain_service import BlockchainService


def test_canonical_json_sorting():
    # Keys in different order must serialize to the exact same string
    d1 = {"z": 1, "a": 2, "m": {"b": 10, "a": 20}}
    d2 = {"a": 2, "m": {"a": 20, "b": 10}, "z": 1}

    s1 = serialize_canonical_json(d1)
    s2 = serialize_canonical_json(d2)

    assert s1 == s2
    assert s1 == '{"a":2,"m":{"a":20,"b":10},"z":1}'
    assert compute_canonical_sha256(d1) == compute_canonical_sha256(d2)


def test_blockchain_service_canonical_payload_builder():
    sample_forecast = {
        "asset_id": "bitcoin",
        "baseline_price": 60500.25,
        "predicted_price": 62100.50,
        "direction": "BULLISH",
        "prob_bullish": 0.6500,
        "prob_neutral": 0.2500,
        "prob_bearish": 0.1000,
        "horizon_hours": 24,
        "target_timestamp": "2026-11-29T12:00:00Z",
        "model_version": "ml-ensemble-v1.0.0",
        "schema_version": "forecast-canonical-v2.0",
    }

    payload, canonical_str, sha256_hash = BlockchainService.build_canonical_payload(sample_forecast)

    # Must be 64-char hex string
    assert len(sha256_hash) == 64
    assert verify_canonical_hash(payload, sha256_hash) is True
    # Asserts exact formatted strings
    assert '"baseline_price":"60500.25"' in canonical_str
    assert '"direction":"BULLISH"' in canonical_str
    assert '"prob_bullish":"0.6500"' in canonical_str
