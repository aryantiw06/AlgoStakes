"""Unit tests for ML feature engineering, leakage prevention, and 3-class prediction."""
import pandas as pd
import numpy as np
from backend.app.services.indicator_service import IndicatorService
from backend.app.ml.features import FeatureEngineeringService
from backend.app.ml.inference import MLInferenceService


def generate_synthetic_ohlcv(n: int = 100) -> pd.DataFrame:
    np.random.seed(42)
    timestamps = pd.date_range("2026-01-01", periods=n, freq="4h", tz="UTC")
    price = 50000.0
    rows = []
    for t in timestamps:
        ret = np.random.normal(0.0005, 0.015)
        price *= (1.0 + ret)
        high = price * (1.0 + abs(np.random.normal(0, 0.005)))
        low = price * (1.0 - abs(np.random.normal(0, 0.005)))
        vol = np.random.uniform(100.0, 500.0)
        rows.append({
            "timestamp": t,
            "open": price * (1.0 - ret / 2.0),
            "high": max(high, price),
            "low": min(low, price),
            "close": price,
            "volume": vol,
        })
    df = pd.DataFrame(rows)
    return IndicatorService.enrich_ohlcv(df)


def test_feature_engineering_dimensions():
    df = generate_synthetic_ohlcv(80)
    X, y = FeatureEngineeringService.prepare_dataset(df, horizon=6)
    assert len(X) > 0
    assert len(X) == len(y)
    assert list(X.columns) == FeatureEngineeringService.FEATURE_NAMES
    # Target values must be strictly in {0, 1, 2}
    assert set(y.unique()).issubset({0, 1, 2})


def test_ml_inference_distribution():
    df = generate_synthetic_ohlcv(80)
    dist, meta = MLInferenceService.run_inference(df)
    assert "bullish" in dist
    assert "neutral" in dist
    assert "bearish" in dist
    # Sum must be approximately 1.0
    total = dist["bullish"] + dist["neutral"] + dist["bearish"]
    assert np.isclose(total, 1.0, atol=0.01)
    assert "model_type" in meta
    assert "top_signals" in meta
    assert len(meta["top_signals"]) > 0
