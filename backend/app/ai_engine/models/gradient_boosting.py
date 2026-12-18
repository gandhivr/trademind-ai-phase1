"""
Gradient Boosting Classifier for Directional Stock Movement Prediction.
Optimized for tabular financial features with early stopping and regularization.
"""
from typing import Dict, List, Optional
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance

from app.ai_engine.models.base import BaseAIModel


class GradientBoostingPredictionModel(BaseAIModel):
    """
    Histogram-based Gradient Boosting model.
    Fast, robust to missing values and monotonic transformations of financial metrics.
    """

    def __init__(
        self,
        horizon: str = "5d",
        max_iter: int = 100,
        max_depth: int = 4,
        learning_rate: float = 0.05,
    ) -> None:
        super().__init__(model_name="GradientBoosting", horizon=horizon)
        self.max_iter = max_iter
        self.max_depth = max_depth
        self.learning_rate = learning_rate

        self.clf = HistGradientBoostingClassifier(
            max_iter=self.max_iter,
            max_depth=self.max_depth,
            learning_rate=self.learning_rate,
            random_state=42,
            early_stopping=True,
            validation_fraction=0.15,
            n_iter_no_change=10,
        )
        self._cached_importances: Dict[str, float] = {}

    def fit(self, X: pd.DataFrame, y: pd.Series, compute_importances: bool = True) -> "GradientBoostingPredictionModel":
        self.feature_names = list(X.columns)
        clean_mask = ~y.isna()
        X_clean = X.loc[clean_mask]
        y_clean = y.loc[clean_mask].astype(int)

        # Disable internal stratified split in early stopping if sample size is small or any class has < 2 members
        class_counts = y_clean.value_counts()
        if len(class_counts) < 2 or (len(class_counts) > 0 and class_counts.min() < 2) or len(X_clean) < 60:
            self.clf.set_params(early_stopping=False)
        else:
            self.clf.set_params(early_stopping=True)

        self.clf.fit(X_clean, y_clean)
        self.is_fitted = True

        if compute_importances:
            # Compute fast permutation importances on training subset for explainability
            try:
                sample_size = min(200, len(X_clean))
                perm = permutation_importance(
                    self.clf,
                    X_clean.iloc[:sample_size],
                    y_clean.iloc[:sample_size],
                    n_repeats=3,
                    random_state=42,
                )
                raw_imp = np.clip(perm.importances_mean, 0, None)
                total = raw_imp.sum() if raw_imp.sum() > 0 else 1.0
                norm_imp = raw_imp / total
                self._cached_importances = {
                    name: round(float(imp), 4)
                    for name, imp in sorted(zip(self.feature_names, norm_imp), key=lambda x: x[1], reverse=True)
                }
            except Exception:
                self._cached_importances = {f: round(1.0 / len(self.feature_names), 4) for f in self.feature_names}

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
        raw_probs = self.clf.predict_proba(X_feat)
        classes = list(self.clf.classes_)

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
        return self._cached_importances
