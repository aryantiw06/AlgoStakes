"""Unit tests for IndicatorService mathematical correctness."""
import pandas as pd
import numpy as np
from backend.app.services.indicator_service import IndicatorService


def test_rsi_calculation():
    # Constant series should have neutral RSI (50.0)
    prices = pd.Series([100.0] * 30)
    rsi = IndicatorService.calculate_rsi(prices, period=14)
    assert len(rsi) == 30
    assert 49.0 <= rsi.iloc[-1] <= 51.0

    # Strictly increasing series should approach 100
    increasing = pd.Series([100.0 + i * 2.0 for i in range(30)])
    rsi_inc = IndicatorService.calculate_rsi(increasing, period=14)
    assert rsi_inc.iloc[-1] > 90.0

    # Strictly decreasing series should approach 0
    decreasing = pd.Series([200.0 - i * 2.0 for i in range(30)])
    rsi_dec = IndicatorService.calculate_rsi(decreasing, period=14)
    assert rsi_dec.iloc[-1] < 10.0


def test_macd_calculation():
    prices = pd.Series([100.0 + np.sin(i / 3.0) * 10.0 for i in range(50)])
    macd = IndicatorService.calculate_macd(prices, fast=12, slow=26, signal=9)
    assert "macd_line" in macd
    assert "macd_signal" in macd
    assert "macd_hist" in macd
    assert len(macd["macd_line"]) == 50
    # Difference identity
    diff = (macd["macd_line"] - macd["macd_signal"]) - macd["macd_hist"]
    assert np.allclose(diff.fillna(0.0), 0.0)


def test_bollinger_bands():
    prices = pd.Series([100.0 + i for i in range(30)])
    bb = IndicatorService.calculate_bollinger_bands(prices, period=20, num_std=2.0)
    assert "bb_upper" in bb
    assert "bb_middle" in bb
    assert "bb_lower" in bb
    assert (bb["bb_upper"] >= bb["bb_middle"]).all()
    assert (bb["bb_middle"] >= bb["bb_lower"]).all()


def test_atr_calculation():
    high = pd.Series([105.0] * 30)
    low = pd.Series([95.0] * 30)
    close = pd.Series([100.0] * 30)
    atr = IndicatorService.calculate_atr(high, low, close, period=14)
    assert len(atr) == 30
    # Constant range of 10 should produce ATR around 10
    assert np.isclose(atr.iloc[-1], 10.0, atol=0.5)
