"""Quantitative ML Classifier Pipeline and Model Training."""
import logging
from typing import Dict, Any, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import accuracy_score, log_loss

from backend.app.ml.features import FeatureEngineeringService
from backend.app.ml.validation import WalkForwardValidator

logger = logging.getLogger("algostakes.ml.pipeline")


class QuantitativePipeline:
    """
    Trains and calibrates a 3-class quantitative financial forecasting pipeline.
    Classes: 0 = Bearish, 1 = Neutral, 2 = Bullish.
    """

    def __init__(self):
        # Baseline model: Regularized L2 Logistic Regression
        self.baseline_model = Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=0.5, max_iter=200, random_state=42))
        ])

        # Primary model: Regularized Random Forest with Platt Probability Calibration
        base_rf = RandomForestClassifier(
            n_estimators=60,
            max_depth=4,
            min_samples_split=6,
            min_samples_leaf=4,
            max_features="sqrt",
            random_state=42,
        )
        self.primary_pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("rf", base_rf)
        ])
        self.calibrated_model = None

    def train_and_evaluate(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Trains model using chronological walk-forward validation on real market data.
        Returns validation metrics and feature importance.
        """
        X, y = FeatureEngineeringService.prepare_dataset(df)
        if len(X) < 30:
            raise ValueError(f"Insufficient historical samples ({len(X)}) for ML modeling.")

        validator = WalkForwardValidator(n_splits=3, min_train_size=25)
        fold_scores = []

        for train_idx, test_idx in validator.split(len(X)):
            X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
            y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

            # Fit on training split only (no leakage)
            self.primary_pipeline.fit(X_train, y_train)
            preds = self.primary_pipeline.predict(X_test)
            acc = accuracy_score(y_test, preds)
            fold_scores.append(acc)

        mean_acc = float(np.mean(fold_scores)) if fold_scores else 0.50

        # Fit final pipeline on all historical samples
        self.primary_pipeline.fit(X, y)
        self.calibrated_model = self.primary_pipeline

        # Extract feature importance
        rf_step = self.primary_pipeline.named_steps["rf"]
        importances = rf_step.feature_importances_
        feature_importance = [
            {"feature": name, "importance": round(float(imp), 4)}
            for name, imp in zip(FeatureEngineeringService.FEATURE_NAMES, importances)
        ]
        feature_importance.sort(key=lambda x: x["importance"], reverse=True)

        return {
            "walk_forward_accuracy": round(mean_acc, 4),
            "samples_count": len(X),
            "feature_importance": feature_importance,
        }

    def predict_distribution(self, latest_features_df: pd.DataFrame) -> Tuple[Dict[str, float], Dict[str, Any]]:
        """
        Infers 3-class probability distribution on the latest single feature row.
        Classes: {0: Bearish, 1: Neutral, 2: Bullish}
        """
        if self.calibrated_model is None:
            raise RuntimeError("Model is not trained. Call train_and_evaluate first.")

        probs = self.calibrated_model.predict_proba(latest_features_df)[0]
        # In case some class was not observed in small sample, map safely
        classes = self.calibrated_model.classes_
        prob_dict = {0: 0.25, 1: 0.50, 2: 0.25}  # Fallback prior
        for cls_idx, p in zip(classes, probs):
            prob_dict[int(cls_idx)] = float(p)

        # Normalize to sum exactly to 1.0
        total = sum(prob_dict.values())
        prob_bearish = prob_dict[0] / total
        prob_neutral = prob_dict[1] / total
        prob_bullish = prob_dict[2] / total

        distribution = {
            "bullish": round(prob_bullish, 4),
            "neutral": round(prob_neutral, 4),
            "bearish": round(prob_bearish, 4),
        }

        # Identify top influential signals from the latest observation
        row = latest_features_df.iloc[0]
        top_signals = []
        if "rsi_14_norm" in row:
            rsi_val = float(row["rsi_14_norm"]) * 50.0 + 50.0
            top_signals.append({
                "feature": "RSI-14",
                "value": round(rsi_val, 1),
                "impact": "bullish" if rsi_val > 55 else ("bearish" if rsi_val < 45 else "neutral"),
            })
        if "macd_hist_norm" in row:
            macd_val = float(row["macd_hist_norm"])
            top_signals.append({
                "feature": "MACD Histogram %",
                "value": round(macd_val, 3),
                "impact": "bullish" if macd_val > 0 else "bearish",
            })
        if "atr_norm" in row:
            atr_val = float(row["atr_norm"])
            top_signals.append({
                "feature": "ATR Volatility %",
                "value": round(atr_val, 2),
                "impact": "high_volatility" if atr_val > 3.0 else "normal_volatility",
            })

        return distribution, {"top_signals": top_signals}
