"""
Model Training Pipeline for TradeMind AI Phase 5.
Trains, validates with walk-forward CV, and saves models to registry.
"""
from datetime import datetime
from typing import Dict, Any, Optional
import pandas as pd

from app.ai_engine.config import MIN_CANDLES_FOR_TRAINING
from app.ai_engine.data_quality import validate_candle_data, sanitize_candle_data
from app.ai_engine.feature_engineering import extract_features, create_target_labels
from app.ai_engine.models import (
    NaiveBaselineModel,
    LogisticRegressionModel,
    RandomForestPredictionModel,
    GradientBoostingPredictionModel,
    TradeMindEnsembleModel,
)
from app.ai_engine.model_evaluation import perform_walk_forward_cv, compute_evaluation_metrics
from app.ai_engine.model_registry import ModelRegistry


def train_model_pipeline(
    candles_df: pd.DataFrame,
    horizon: str = "5d",
    model_type: str = "ENSEMBLE",
    version: str = "1.0.0",
    benchmark_df: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """
    Executes end-to-end model training:
    1. Validates and sanitizes historical candle data.
    2. Extracts normalized features without lookahead.
    3. Generates target forward labels.
    4. Evaluates model with purged walk-forward cross-validation.
    5. Fits final production model on full available training set.
    6. Persists artifact in registry.
    """
    cleaned_df = sanitize_candle_data(candles_df)
    report = validate_candle_data(cleaned_df)
    if not report.can_train:
        return {
            "success": False,
            "error": f"Insufficient data for training: have {len(cleaned_df)}, require {MIN_CANDLES_FOR_TRAINING} bars.",
            "issues": report.issues,
        }

    # Extract features & labels
    X = extract_features(cleaned_df, benchmark_df=benchmark_df)
    forward_returns, y = create_target_labels(cleaned_df, horizon=horizon)

    # Factory for candidate model
    def get_model():
        m_type = model_type.upper()
        if m_type == "RANDOM_FOREST":
            return RandomForestPredictionModel(horizon=horizon)
        elif m_type == "GRADIENT_BOOSTING":
            return GradientBoostingPredictionModel(horizon=horizon)
        elif m_type == "LOGISTIC_REGRESSION":
            return LogisticRegressionModel(horizon=horizon)
        elif m_type == "BASELINE":
            return NaiveBaselineModel(horizon=horizon)
        else:
            return TradeMindEnsembleModel(horizon=horizon)

    # 1. Walk-Forward Cross Validation
    cv_results = perform_walk_forward_cv(
        model_factory=get_model,
        X=X,
        y=y,
        actual_returns=forward_returns,
        horizon=horizon,
        n_splits=3,
    )

    # 2. Final Fit on all labeled data
    clean_mask = ~y.isna()
    final_model = get_model()
    final_model.fit(X.loc[clean_mask], y.loc[clean_mask])

    # 3. Save Artifact
    artifact_path = ModelRegistry.save_model(
        model=final_model,
        version=version,
        metadata={
            "trained_at": datetime.utcnow().isoformat(),
            "horizon": horizon,
            "candle_count": len(cleaned_df),
            "cv_metrics": cv_results,
        },
    )

    return {
        "success": True,
        "model_name": final_model.model_name,
        "model_type": model_type,
        "horizon": horizon,
        "version": version,
        "artifact_path": artifact_path,
        "feature_count": len(final_model.feature_names),
        "cv_results": cv_results,
        "feature_importances": final_model.get_feature_importances(),
    }
