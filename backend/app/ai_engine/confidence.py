"""
Confidence Scoring Engine for TradeMind AI Phase 5.
Calibrates model output confidence based on probability dispersion, data depth, and market volatility.
"""
from typing import Dict, Any, Tuple
import numpy as np

from app.ai_engine.config import PredictionStatus, RiskLevel


def calculate_calibrated_confidence(
    probabilities: Dict[str, float],
    candle_count: int,
    regime_confidence: float = 0.7,
    volatility_state: str = "NORMAL",
) -> Tuple[float, str]:
    """
    Computes a reliable, calibrated confidence score between 0.0 and 1.0.
    Considers:
    1. Maximum probability margin over random chance (33.3%).
    2. Data history depth penalty (below 100 candles penalized).
    3. Volatility environment penalty (high volatility penalizes confidence).
    4. Market regime consistency.

    Returns: (confidence_score, prediction_status)
    """
    p_up = probabilities.get("up", 0.33)
    p_down = probabilities.get("down", 0.33)
    p_side = probabilities.get("sideways", 0.34)

    max_p = max(p_up, p_down, p_side)

    # Base confidence: maps max_p in [0.33, 1.0] to [0.40, 0.95]
    base_conf = 0.40 + (max_p - 0.333) * 0.82
    base_conf = min(0.95, max(0.40, base_conf))

    # History factor
    if candle_count < 60:
        return 0.0, PredictionStatus.INSUFFICIENT_DATA.value
    elif candle_count < 100:
        history_multiplier = 0.85
    elif candle_count < 200:
        history_multiplier = 0.95
    else:
        history_multiplier = 1.0

    # Volatility factor
    if volatility_state == "HIGH":
        vol_multiplier = 0.88
    elif volatility_state == "LOW":
        vol_multiplier = 1.02
    else:
        vol_multiplier = 1.0

    calibrated = base_conf * history_multiplier * vol_multiplier * (0.8 + 0.2 * regime_confidence)
    calibrated = round(min(0.94, max(0.45, calibrated)), 3)

    if calibrated < 0.52:
        status = PredictionStatus.LOW_CONFIDENCE.value
    else:
        status = PredictionStatus.AVAILABLE.value

    return calibrated, status
