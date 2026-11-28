"""Quantitative Machine Learning Inference Service."""
import logging
from typing import Dict, Any, Tuple
import pandas as pd
from backend.app.ml.features import FeatureEngineeringService
from backend.app.ml.pipeline import QuantitativePipeline

logger = logging.getLogger("algostakes.ml.inference")


class MLInferenceService:
    """Coordinates feature extraction, model fitting, and 3-class probabilistic inference."""

    @classmethod
    def run_inference(cls, ohlcv_df: pd.DataFrame) -> Tuple[Dict[str, float], Dict[str, Any]]:
        """
        Runs complete quantitative forecasting workflow on enriched OHLCV bars.
        Returns:
            distribution: {"bullish": float, "neutral": float, "bearish": float}
            metadata: {"metrics": dict, "top_signals": list}
        """
        pipeline = QuantitativePipeline()
        eval_metrics = pipeline.train_and_evaluate(ohlcv_df)

        # Compute features for latest row
        featured_df = FeatureEngineeringService.compute_features(ohlcv_df)
        latest_X = featured_df[FeatureEngineeringService.FEATURE_NAMES].iloc[[-1]]

        distribution, signals = pipeline.predict_distribution(latest_X)

        metadata = {
            "model_type": "RandomForest_Calibrated_WalkForward",
            "walk_forward_accuracy": eval_metrics["walk_forward_accuracy"],
            "feature_importance": eval_metrics["feature_importance"][:4],
            "top_signals": signals["top_signals"],
        }

        return distribution, metadata
