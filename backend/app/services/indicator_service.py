"""Vectorized Technical Indicator Calculation Service using Pandas and NumPy."""
import numpy as np
import pandas as pd
from typing import Dict, Any


class IndicatorService:
    """Computes deterministic financial technical indicators for OHLCV bars."""

    @staticmethod
    def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
        """
        Relative Strength Index (RSI) using Wilder's Exponential Smoothing.
        Bounded between 0.0 and 100.0.
        """
        delta = series.diff()
        gain = delta.clip(lower=0.0)
        loss = -delta.clip(upper=0.0)

        # First average
        avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

        # Handle division by zero edge cases:
        # If avg_loss == 0 and avg_gain > 0: RSI is 100
        # If avg_gain == 0 and avg_loss > 0: RSI is 0
        # If both == 0: RSI is 50
        rs = np.where(
            avg_loss == 0,
            np.where(avg_gain == 0, 1.0, np.inf),
            avg_gain / avg_loss
        )
        rsi = np.where(
            np.isinf(rs),
            100.0,
            100.0 - (100.0 / (1.0 + rs))
        )
        return pd.Series(rsi, index=series.index).fillna(50.0)

    @staticmethod
    def calculate_macd(
        series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> Dict[str, pd.Series]:
        """Moving Average Convergence Divergence (MACD)."""
        ema_fast = series.ewm(span=fast, adjust=False).mean()
        ema_slow = series.ewm(span=slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        macd_signal = macd_line.ewm(span=signal, adjust=False).mean()
        macd_hist = macd_line - macd_signal
        return {
            "macd_line": macd_line,
            "macd_signal": macd_signal,
            "macd_hist": macd_hist,
        }

    @staticmethod
    def calculate_bollinger_bands(
        series: pd.Series, period: int = 20, num_std: float = 2.0
    ) -> Dict[str, pd.Series]:
        """Bollinger Bands: Upper, Middle (SMA), Lower, and Bandwidth."""
        middle = series.rolling(window=period).mean()
        std = series.rolling(window=period).std()
        upper = middle + (std * num_std)
        lower = middle - (std * num_std)
        width = (upper - lower) / middle.replace(0, np.nan)
        return {
            "bb_upper": upper.bfill(),
            "bb_middle": middle.bfill(),
            "bb_lower": lower.bfill(),
            "bb_width": width.fillna(0.0),
        }

    @staticmethod
    def calculate_ema(series: pd.Series, period: int) -> pd.Series:
        """Exponential Moving Average."""
        return series.ewm(span=period, adjust=False).mean()

    @staticmethod
    def calculate_atr(
        high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14
    ) -> pd.Series:
        """Average True Range (ATR) measuring market volatility."""
        prev_close = close.shift(1)
        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = true_range.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
        return atr.bfill()

    @classmethod
    def enrich_ohlcv(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        Takes a DataFrame containing ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        and appends all calculated technical indicator columns.
        """
        df = df.sort_values("timestamp").reset_index(drop=True)
        close = df["close"]
        high = df["high"]
        low = df["low"]

        df["rsi_14"] = cls.calculate_rsi(close, period=14)

        macd = cls.calculate_macd(close, fast=12, slow=26, signal=9)
        df["macd_line"] = macd["macd_line"]
        df["macd_signal"] = macd["macd_signal"]
        df["macd_hist"] = macd["macd_hist"]

        bb = cls.calculate_bollinger_bands(close, period=20, num_std=2.0)
        df["bb_upper"] = bb["bb_upper"]
        df["bb_middle"] = bb["bb_middle"]
        df["bb_lower"] = bb["bb_lower"]
        df["bb_width"] = bb["bb_width"]

        df["ema_20"] = cls.calculate_ema(close, period=20)
        df["ema_50"] = cls.calculate_ema(close, period=50)
        df["atr_14"] = cls.calculate_atr(high, low, close, period=14)

        return df
