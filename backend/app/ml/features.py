"""Leakage-Free Feature Engineering for Financial Time-Series."""
import numpy as np
import pandas as pd
from typing import Tuple, List


class FeatureEngineeringService:
    """
    Constructs normalized, stationary feature vectors from OHLCV and indicator data.
    Strictly prevents lookahead leakage: all features use exclusively past information.
    """

    FEATURE_NAMES: List[str] = [
        "log_return_1",
        "log_return_3",
        "log_return_6",
        "rolling_vol_12",
        "rsi_14_norm",
        "macd_hist_norm",
        "bb_pct_b",
        "bb_width",
        "atr_norm",
        "volume_zscore",
    ]

    @classmethod
    def compute_features(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        Extracts engineered features from an OHLCV DataFrame.
        Assumes df is sorted chronologically ascending.
        """
        df = df.copy()
        close = df["close"]
        volume = df["volume"]

        # 1. Lagged Log Returns: ln(Close_t / Close_{t-k})
        df["log_return_1"] = np.log(close / close.shift(1))
        df["log_return_3"] = np.log(close / close.shift(3))
        df["log_return_6"] = np.log(close / close.shift(6))

        # 2. Rolling Realized Volatility
        df["rolling_vol_12"] = df["log_return_1"].rolling(window=12).std()

        # 3. Normalized RSI (shifted to [-1.0, 1.0])
        df["rsi_14_norm"] = (df["rsi_14"] - 50.0) / 50.0

        # 4. Normalized MACD Histogram (percentage of close price)
        df["macd_hist_norm"] = (df["macd_hist"] / close.replace(0, np.nan)) * 100.0

        # 5. Bollinger %B: (Close - Lower) / (Upper - Lower)
        bb_range = (df["bb_upper"] - df["bb_lower"]).replace(0, np.nan)
        df["bb_pct_b"] = (close - df["bb_lower"]) / bb_range
        df["bb_width"] = df["bb_width"]

        # 6. Normalized ATR
        df["atr_norm"] = (df["atr_14"] / close.replace(0, np.nan)) * 100.0

        # 7. Volume Rolling Z-Score (over past 24 periods)
        vol_mean = volume.rolling(window=24).mean()
        vol_std = volume.rolling(window=24).std().replace(0, np.nan)
        df["volume_zscore"] = ((volume - vol_mean) / vol_std).clip(-3.0, 3.0)

        return df

    @classmethod
    def generate_targets(
        cls, df: pd.DataFrame, horizon: int = 6, threshold_pct: float = 0.75
    ) -> pd.Series:
        """
        Generates 3-Class Target based on future forward return over `horizon` periods:
        - 0 = BEARISH  (forward return < -threshold_pct)
        - 1 = NEUTRAL  (-threshold_pct <= forward return <= threshold_pct)
        - 2 = BULLISH  (forward return > threshold_pct)
        """
        close = df["close"]
        forward_return = ((close.shift(-horizon) - close) / close) * 100.0

        targets = pd.Series(1, index=df.index)  # Default NEUTRAL
        targets[forward_return > threshold_pct] = 2  # BULLISH
        targets[forward_return < -threshold_pct] = 0  # BEARISH

        return targets

    @classmethod
    def prepare_dataset(
        cls, df: pd.DataFrame, horizon: int = 6, threshold_pct: float = 0.75
    ) -> Tuple[pd.DataFrame, pd.Series]:
        """Prepares aligned (X, y) datasets, dropping NaN warmup rows."""
        featured_df = cls.compute_features(df)
        y = cls.generate_targets(df, horizon=horizon, threshold_pct=threshold_pct)

        X = featured_df[cls.FEATURE_NAMES]

        # Drop warmup rows and future-horizon rows where y is unknown
        valid_mask = ~(X.isna().any(axis=1) | y.isna() | df["close"].shift(-horizon).isna())
        return X[valid_mask].copy(), y[valid_mask].astype(int).copy()
