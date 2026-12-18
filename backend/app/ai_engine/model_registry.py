"""
Model Registry for TradeMind AI Phase 5.
Manages disk persistence of trained models, version tagging, and dynamic loading.
"""
from pathlib import Path
from typing import Optional, Dict, Any
import joblib
import logging

from app.ai_engine.models.base import BaseAIModel

logger = logging.getLogger(__name__)

MODELS_DIR = Path(__file__).resolve().parent / "saved_models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


class ModelRegistry:
    """Handles serialization, versioning, and cache loading of AI models."""

    @staticmethod
    def get_model_path(model_name: str, horizon: str, version: str) -> Path:
        sanitized = f"{model_name.lower()}_{horizon}_{version}.joblib"
        return MODELS_DIR / sanitized

    @classmethod
    def save_model(
        cls,
        model: BaseAIModel,
        version: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Saves fitted model and its metadata dictionary to disk."""
        path = cls.get_model_path(model.model_name, model.horizon, version)
        payload = {
            "model": model,
            "version": version,
            "horizon": model.horizon,
            "model_name": model.model_name,
            "feature_names": model.feature_names,
            "metadata": metadata or {},
        }
        joblib.dump(payload, path)
        logger.info("Saved model artifact to %s", path)
        return str(path)

    @classmethod
    def load_model(cls, model_name: str, horizon: str, version: str) -> Optional[BaseAIModel]:
        """Loads fitted model from disk artifact."""
        path = cls.get_model_path(model_name, horizon, version)
        if not path.exists():
            return None
        try:
            payload = joblib.load(path)
            return payload.get("model")
        except Exception as e:
            logger.error("Failed to load model from %s: %s", path, e)
            return None
