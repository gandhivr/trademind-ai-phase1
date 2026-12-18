"""
Base Model Interface for TradeMind AI Phase 5.
Defines common contract for training, inference, probability calibration, and explainability.
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd


class BaseAIModel(ABC):
    """Abstract base class for all quantitative AI models."""

    def __init__(self, model_name: str, horizon: str = "5d") -> None:
        self.model_name = model_name
        self.horizon = horizon
        self.is_fitted = False
        self.feature_names: List[str] = []
        self.classes_: np.ndarray = np.array([-1, 0, 1])  # [-1: DOWN, 0: SIDEWAYS, 1: UP]

    @abstractmethod
    def fit(self, X: pd.DataFrame, y: pd.Series) -> "BaseAIModel":
        """Trains the model on feature matrix X and target y."""
        pass

    @abstractmethod
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Returns predicted class labels (-1, 0, 1)."""
        pass

    @abstractmethod
    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        """
        Returns array of shape (N, 3) where columns correspond to:
        [P(DOWN), P(SIDEWAYS), P(UP)].
        Probabilities must be calibrated and sum to 1.0.
        """
        pass

    @abstractmethod
    def get_feature_importances(self) -> Dict[str, float]:
        """Returns dictionary of feature names to importance scores."""
        pass
