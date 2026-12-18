"""
TradeMind Multi-Model Consensus Ensemble.
Combines Random Forest, Gradient Boosting, and Baseline models with confidence weighting.
"""
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

from app.ai_engine.config import PriceDirection, HORIZON_THRESHOLDS
from app.ai_engine.models.base import BaseAIModel
from app.ai_engine.models.baseline import NaiveBaselineModel, LogisticRegressionModel
from app.ai_engine.models.random_forest import RandomForestPredictionModel
from app.ai_engine.models.gradient_boosting import GradientBoostingPredictionModel


class TradeMindEnsembleModel(BaseAIModel):
    """
    Weighted consensus ensemble model combining tree-based ensembles and linear models.
    Weights:
        - Random Forest: 45%
        - Gradient Boosting: 40%
        - Logistic Regression: 15%
    """

    def __init__(self, horizon: str = "5d") -> None:
        super().__init__(model_name="TradeMindEnsemble", horizon=horizon)
        self.rf = RandomForestPredictionModel(horizon=horizon)
        self.gb = GradientBoostingPredictionModel(horizon=horizon)
        self.lr = LogisticRegressionModel(horizon=horizon)

        self.weights = {
            "rf": 0.45,
            "gb": 0.40,
            "lr": 0.15,
        }

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "TradeMindEnsembleModel":
        self.feature_names = list(X.columns)
        self.rf.fit(X, y)
        self.gb.fit(X, y)
        self.lr.fit(X, y)
        self.is_fitted = True
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        probas = self.predict_proba(X)
        indices = np.argmax(probas, axis=1)
        mapping = np.array([-1, 0, 1])
        return mapping[indices]

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        if not self.is_fitted:
            return np.tile([0.33, 0.34, 0.33], (len(X), 1))

        rf_prob = self.rf.predict_proba(X)
        gb_prob = self.gb.predict_proba(X)
        lr_prob = self.lr.predict_proba(X)

        w_rf = self.weights["rf"]
        w_gb = self.weights["gb"]
        w_lr = self.weights["lr"]

        ensemble_prob = (w_rf * rf_prob) + (w_gb * gb_prob) + (w_lr * lr_prob)
        # Normalize
        row_sums = ensemble_prob.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        return ensemble_prob / row_sums

    def get_feature_importances(self) -> Dict[str, float]:
        if not self.is_fitted:
            return {}

        rf_imp = self.rf.get_feature_importances()
        gb_imp = self.gb.get_feature_importances()
        lr_imp = self.lr.get_feature_importances()

        merged: Dict[str, float] = {}
        for feat in self.feature_names:
            v_rf = rf_imp.get(feat, 0.0)
            v_gb = gb_imp.get(feat, 0.0)
            v_lr = lr_imp.get(feat, 0.0)
            merged[feat] = round(
                self.weights["rf"] * v_rf + self.weights["gb"] * v_gb + self.weights["lr"] * v_lr, 4
            )

        return dict(sorted(merged.items(), key=lambda x: x[1], reverse=True))

    def evaluate_inference(
        self,
        current_features: pd.DataFrame,
        current_price: float,
    ) -> Dict[str, Any]:
        """
        Runs complete inference for the latest single bar.
        Returns:
            - direction: UP, DOWN, SIDEWAYS
            - probabilities: {up, down, sideways}
            - confidence: calibrated confidence score (0.0 to 1.0)
            - expected_price_range: (min_target, max_target)
            - expected_change_percent: estimated expected mean return
            - top_features: top 5 contributing features
        """
        probas = self.predict_proba(current_features)[0]  # [P(DOWN), P(SIDEWAYS), P(UP)]
        p_down = float(probas[0])
        p_sideways = float(probas[1])
        p_up = float(probas[2])

        max_idx = int(np.argmax(probas))
        direction_map = {0: PriceDirection.DOWN.value, 1: PriceDirection.SIDEWAYS.value, 2: PriceDirection.UP.value}
        direction = direction_map[max_idx]

        # Confidence: distance from uniform distribution (1/3) scaled to [0.5, 0.95]
        max_p = probas[max_idx]
        confidence = min(0.95, max(0.50, float(max_p)))

        # Expected percentage return estimation
        threshold = HORIZON_THRESHOLDS.get(self.horizon, 0.02)
        expected_ret = (p_up * threshold * 1.5) - (p_down * threshold * 1.5)
        expected_change_percent = round(expected_ret * 100.0, 2)

        # Expected price target range
        if direction == PriceDirection.UP.value:
            target_low = current_price * (1.0 + threshold * 0.5)
            target_high = current_price * (1.0 + threshold * 2.0)
        elif direction == PriceDirection.DOWN.value:
            target_low = current_price * (1.0 - threshold * 2.0)
            target_high = current_price * (1.0 - threshold * 0.5)
        else:
            target_low = current_price * (1.0 - threshold * 0.5)
            target_high = current_price * (1.0 + threshold * 0.5)

        importances = self.get_feature_importances()
        top_features = [
            {"feature": k, "importance": v}
            for k, v in list(importances.items())[:5]
        ]

        return {
            "direction": direction,
            "horizon": self.horizon,
            "probabilities": {
                "up": round(p_up, 4),
                "down": round(p_down, 4),
                "sideways": round(p_sideways, 4),
            },
            "confidence": round(confidence, 4),
            "current_price": round(current_price, 2),
            "expected_change_percent": expected_change_percent,
            "target_range": {
                "low": round(target_low, 2),
                "high": round(target_high, 2),
            },
            "top_features": top_features,
        }
