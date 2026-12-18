"""
Random Forest Classifier for Directional Stock Movement Prediction.
Includes Platt scaling / probability calibration and Gini impurity feature importances.
"""
from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV

from app.ai_engine.models.base import BaseAIModel


class RandomForestPredictionModel(BaseAIModel):
    """
    Random Forest ensemble model configured specifically for financial time series:
    - Constrained tree depth to prevent overfitting noisy financial returns.
    - Calibrated probabilities for true probability estimation.
    - Explainable feature importances.
    """

    def __init__(
        self,
        horizon: str = "5d",
        n_estimators: int = 100,
        max_depth: int = 5,
        min_samples_leaf: int = 5,
    ) -> None:
        super().__init__(model_name="RandomForest", horizon=horizon)
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf

        self.base_rf = RandomForestClassifier(
            n_estimators=self.n_estimators,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            random_state=42,
            n_jobs=1,
            class_weight="balanced",
        )
        self.calibrated_model: Optional[CalibratedClassifierCV] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "RandomForestPredictionModel":
        self.feature_names = list(X.columns)
        clean_mask = ~y.isna()
        X_clean = X.loc[clean_mask]
        y_clean = y.loc[clean_mask].astype(int)

        if len(X_clean) < 30:
            # Fit raw model if sample size is too small for cross-validation calibration
            self.base_rf.fit(X_clean, y_clean)
            self.calibrated_model = None
        else:
            # Fit calibrated model with isotonic or sigmoid calibration
            try:
                self.calibrated_model = CalibratedClassifierCV(
                    estimator=self.base_rf,
                    method="sigmoid",
                    cv=3,
                )
                self.calibrated_model.fit(X_clean, y_clean)
                # Also fit base rf to access feature importances
                self.base_rf.fit(X_clean, y_clean)
            except Exception:
                self.base_rf.fit(X_clean, y_clean)
                self.calibrated_model = None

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

        X_feat = X[self.feature_names]
        active_model = self.calibrated_model if self.calibrated_model is not None else self.base_rf
        raw_probs = active_model.predict_proba(X_feat)
        classes = list(active_model.classes_)

        # Align columns to [-1, 0, 1]
        aligned = np.zeros((len(X), 3))
        for target_idx, cls_label in enumerate([-1, 0, 1]):
            if cls_label in classes:
                aligned[:, target_idx] = raw_probs[:, classes.index(cls_label)]
            else:
                aligned[:, target_idx] = 0.05

        row_sums = aligned.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        return aligned / row_sums

    def get_feature_importances(self) -> Dict[str, float]:
        if not self.is_fitted:
            return {}
        importances = self.base_rf.feature_importances_
        return {
            name: round(float(imp), 4)
            for name, imp in sorted(zip(self.feature_names, importances), key=lambda x: x[1], reverse=True)
        }
