"""
Orchestration Service for AI Predictions, Indicators, and Signals.
Connects data loader, indicators, ML ensemble, confidence, risk, and explainability.
Strictly returns INSUFFICIENT_DATA or UNAVAILABLE rather than fabricating predictions.
"""
from typing import Dict, Any, Optional
import pandas as pd
import numpy as np

from app.ai_engine.config import (
    PredictionHorizon,
    PredictionStatus,
    MIN_CANDLES_FOR_PREDICTION,
    MIN_CANDLES_FOR_INDICATORS,
)
from app.ai_engine.data_quality import validate_candle_data, sanitize_candle_data
from app.ai_engine.indicators import compute_all_indicators
from app.ai_engine.market_regime import detect_market_regime
from app.ai_engine.feature_engineering import extract_features, create_target_labels
from app.ai_engine.models.ensemble import TradeMindEnsembleModel
from app.ai_engine.models.stacking import StackingConsensusModel
from app.ai_engine.confidence import calculate_calibrated_confidence
from app.ai_engine.risk_engine import calculate_risk_metrics
from app.ai_engine.signal_generator import generate_research_signal
from app.ai_engine.explainability import generate_explanation


class AIPredictionService:
    """
    Core AI prediction and analysis engine service.
    """

    @classmethod
    def analyze_stock(
        cls,
        symbol: str,
        exchange: str,
        candles_df: pd.DataFrame,
        horizon: str = "5d",
        benchmark_df: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """
        Executes complete quantitative analysis and AI prediction pipeline.
        """
        cleaned_df = sanitize_candle_data(candles_df)
        quality = validate_candle_data(cleaned_df)

        if not quality.can_compute_indicators:
            return {
                "symbol": symbol,
                "exchange": exchange,
                "status": PredictionStatus.INSUFFICIENT_DATA.value,
                "message": f"Insufficient historical candles for technical analysis: have {len(cleaned_df)}, require {MIN_CANDLES_FOR_INDICATORS}.",
                "quality_report": {
                    "candle_count": quality.candle_count,
                    "issues": quality.issues,
                },
                "indicators": {},
                "regime": {},
                "prediction": None,
                "risk": {},
                "signal": {},
                "explainability": {},
            }

        # 1. Compute Full Technical Indicators Suite
        indicators = compute_all_indicators(cleaned_df)

        # 2. Detect Market Regime
        regime_data = detect_market_regime(cleaned_df)

        current_price = float(cleaned_df["close"].iloc[-1])

        # 3. Check sufficiency for Machine Learning Prediction
        if not quality.can_predict:
            # We can return technical indicators and regime, but prediction status is INSUFFICIENT_DATA
            risk_metrics = calculate_risk_metrics(current_price, indicators, closes=cleaned_df["close"])
            return {
                "symbol": symbol,
                "exchange": exchange,
                "status": PredictionStatus.INSUFFICIENT_DATA.value,
                "message": f"Historical data sufficient for indicators but insufficient for machine learning model (have {len(cleaned_df)}, require {MIN_CANDLES_FOR_PREDICTION}).",
                "current_price": current_price,
                "indicators": indicators,
                "regime": regime_data,
                "prediction": None,
                "risk": risk_metrics,
                "signal": {},
                "explainability": {},
            }

        # 4. Feature Extraction & Model Inference
        features_df = extract_features(cleaned_df, benchmark_df=benchmark_df)
        current_feat = features_df.iloc[[-1]]

        # Fit Stacking Meta-Learner on historical out-of-fold predictions
        ensemble = StackingConsensusModel(horizon=horizon)
        _, labels = create_target_labels(cleaned_df, horizon=horizon)
        labeled_mask = ~labels.isna()

        if labeled_mask.sum() >= 35:
            ensemble.fit_out_of_fold(features_df.loc[labeled_mask], labels.loc[labeled_mask])
        elif labeled_mask.sum() >= 20:
            ensemble.fit(features_df.loc[labeled_mask], labels.loc[labeled_mask])
        else:
            ensemble.fit(features_df, pd.Series(0, index=features_df.index))

        inference = ensemble.evaluate_inference_with_safety(
            current_features=current_feat,
            current_price=current_price,
            volatility_state=regime_data.get("volatility_state", "NORMAL"),
            candle_count=len(cleaned_df),
        )

        # 5. Calibrated Confidence & Status
        calibrated_conf, pred_status = calculate_calibrated_confidence(
            probabilities=inference["probabilities"],
            candle_count=len(cleaned_df),
            regime_confidence=regime_data.get("confidence", 0.7),
            volatility_state=regime_data.get("volatility_state", "NORMAL"),
        )
        # Use reliability status from stacking safety evaluation if lower
        if inference.get("reliability_status") in ("LOW_RELIABILITY", "MODEL_DISAGREEMENT", "HIGH_VOLATILITY"):
            pred_status = inference["reliability_status"]
            calibrated_conf = min(calibrated_conf, inference.get("confidence", calibrated_conf))
        
        inference["confidence"] = calibrated_conf

        # 6. Quantitative Risk Engine
        risk_metrics = calculate_risk_metrics(
            current_price=current_price,
            indicators=indicators,
            closes=cleaned_df["close"],
            direction=inference["direction"],
        )

        # 7. Multi-Factor Signal Generator
        signal_data = generate_research_signal(
            symbol=symbol,
            exchange=exchange,
            current_price=current_price,
            indicators=indicators,
            ml_prediction=inference,
            regime_data=regime_data,
        )

        # 8. Explainability & Attribution
        explanation = generate_explanation(
            symbol=symbol,
            direction=inference.get("direction", "SIDEWAYS"),
            confidence=calibrated_conf,
            indicators=indicators,
            top_features=inference.get("top_features", []),
            current_price=current_price,
        )

        return {
            "symbol": symbol,
            "exchange": exchange,
            "status": pred_status,
            "current_price": current_price,
            "horizon": horizon,
            "indicators": indicators,
            "regime": regime_data,
            "prediction": inference,
            "risk": risk_metrics,
            "signal_data": signal_data,
            "explainability": explanation,
            "candle_count": len(cleaned_df),
        }
