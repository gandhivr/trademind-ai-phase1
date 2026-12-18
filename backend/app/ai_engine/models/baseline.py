"""
Baseline quantitative models: Naive Persistence and Logistic Regression.
Provides reliable benchmark comparison for machine-learning ensembles.
"""
from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from app.ai_engine.models.base import BaseAIModel


class NaiveBaselineModel(BaseAIModel):
    """
    Naive baseline model that predicts direction based on recent return momentum.
    If 5-day return > 0.015 -> UP, < -0.015 -> DOWN, else SIDEWAYS.
    Used to benchmark ML models against a zero-intelligence or simple momentum heuristic.
    """

    def __init__(self, horizon: str = "5d") -> None:
        super().__init__(model_name="NaiveBaseline", horizon=horizon)
        self.class_priors = np.array([0.30, 0.40, 0.30])  # [DOWN, SIDEWAYS, UP]

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "NaiveBaselineModel":
        self.feature_names = list(X.columns)
        valid = y.dropna()
        if len(valid) > 0:
            down_ratio = float((valid == -1).mean())
            side_ratio = float((valid == 0).mean())
            up_ratio = float((valid == 1).mean())
            self.class_priors = np.array([down_ratio, side_ratio, up_ratio])
        self.is_fitted = True
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        probas = self.predict_proba(X)
        indices = np.argmax(probas, axis=1)
        mapping = np.array([-1, 0, 1])
        return mapping[indices]

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        n = len(X)
        if "return_5d" in X.columns:
            r5 = X["return_5d"].values
            probas = np.zeros((n, 3))
            for i, r in enumerate(r5):
                if r > 0.02:
                    probas[i] = [0.15, 0.30, 0.55]
                elif r < -0.02:
                    probas[i] = [0.55, 0.30, 0.15]
                else:
                    probas[i] = [0.25, 0.50, 0.25]
            return probas
        return np.tile(self.class_priors, (n, 1))

    def get_feature_importances(self) -> Dict[str, float]:
        return {"return_5d": 1.0}


class LogisticRegressionModel(BaseAIModel):
    """
    Multinomial Logistic Regression with L2 regularization and feature standardization.
    """

    def __init__(self, horizon: str = "5d", C: float = 0.5) -> None:
        super().__init__(model_name="LogisticRegression", horizon=horizon)
        self.C = C
        self.scaler = StandardScaler()
        self.clf = LogisticRegression(
            C=self.C,
            max_iter=500,
            random_state=42,
            solver="lbfgs",
        )
        self.feature_names: List[str] = []

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "LogisticRegressionModel":
        self.feature_names = list(X.columns)
        # Ensure classes -1, 0, 1 are aligned
        X_scaled = self.scaler.fit_transform(X)
        self.clf.fit(X_scaled, y)
        self.is_fitted = True
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if not self.is_fitted:
            return np.zeros(len(X))
        X_scaled = self.scaler.transform(X[self.feature_names])
        return self.clf.predict(X_scaled)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        if not self.is_fitted:
            return np.tile([0.33, 0.34, 0.33], (len(X), 1))
        X_scaled = self.scaler.transform(X[self.feature_names])
        raw_probs = self.clf.predict_proba(X_scaled)

        # Align with [-1, 0, 1] classes
        clf_classes = list(self.clf.classes_)
        aligned = np.zeros((len(X), 3))
        for target_idx, cls_label in enumerate([-1, 0, 1]):
            if cls_label in clf_classes:
                aligned[:, target_idx] = raw_probs[:, clf_classes.index(cls_label)]
            else:
                aligned[:, target_idx] = 0.05

        # Normalize rows to sum to 1.0
        row_sums = aligned.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        return aligned / row_sums

    def get_feature_importances(self) -> Dict[str, float]:
        if not self.is_fitted:
            return {}
        # Mean absolute coefficient across classes
        mean_coef = np.abs(self.clf.coef_).mean(axis=0)
        total = mean_coef.sum() if mean_coef.sum() > 0 else 1.0
        normalized = mean_coef / total
        return {
            name: round(float(imp), 4)
            for name, imp in sorted(zip(self.feature_names, normalized), key=lambda x: x[1], reverse=True)
        }
