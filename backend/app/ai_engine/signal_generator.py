"""
Multi-Factor Signal Generation Engine for TradeMind AI Phase 5.
Combines technical scores, market regime, and machine learning probabilities.
"""
from datetime import datetime
from typing import Dict, Any, List, Optional

from app.ai_engine.config import SignalType


def generate_research_signal(
    symbol: str,
    exchange: str,
    current_price: float,
    indicators: Dict[str, Any],
    ml_prediction: Dict[str, Any],
    regime_data: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Computes a composite multi-factor score (-100 to +100) and maps to a research Signal.
    Factors:
        - Trend (30 pts)
        - Momentum (30 pts)
        - Volume & Structure (15 pts)
        - AI Model Consensus (25 pts)
    """
    trend = indicators.get("trend", {})
    momentum = indicators.get("momentum", {})
    volume = indicators.get("volume", {})
    structure = indicators.get("structure", {})

    trend_score = 0.0
    mom_score = 0.0
    vol_score = 0.0
    ml_score = 0.0
    key_drivers: List[str] = []

    # 1. Trend Factor (Max +/- 30)
    sma_20 = trend.get("sma_20")
    sma_50 = trend.get("sma_50")
    if sma_20 and current_price > sma_20:
        trend_score += 10.0
    elif sma_20 and current_price < sma_20:
        trend_score -= 10.0

    if sma_50 and current_price > sma_50:
        trend_score += 10.0
    elif sma_50 and current_price < sma_50:
        trend_score -= 10.0

    st_dir = trend.get("supertrend_direction", 0)
    if st_dir == 1:
        trend_score += 10.0
        key_drivers.append("Supertrend Bullish")
    elif st_dir == -1:
        trend_score -= 10.0
        key_drivers.append("Supertrend Bearish")

    # 2. Momentum Factor (Max +/- 30)
    rsi = momentum.get("rsi_14", 50.0)
    if rsi >= 60:
        mom_score += 15.0
        key_drivers.append(f"Strong RSI ({rsi:.1f})")
    elif rsi >= 50:
        mom_score += 8.0
    elif rsi <= 40:
        mom_score -= 15.0
        key_drivers.append(f"Weak RSI ({rsi:.1f})")
    elif rsi < 50:
        mom_score -= 8.0

    macd_hist = trend.get("macd_hist", 0.0)
    if macd_hist and macd_hist > 0:
        mom_score += 15.0
    elif macd_hist and macd_hist < 0:
        mom_score -= 15.0

    # 3. Volume Factor (Max +/- 15)
    rvol = volume.get("rvol", 1.0)
    if rvol and rvol > 1.2:
        vol_score += 10.0
        key_drivers.append(f"Elevated Volume ({rvol:.2f}x RVOL)")
    elif rvol and rvol < 0.6:
        vol_score -= 5.0

    if structure.get("golden_cross"):
        vol_score += 5.0
    elif structure.get("death_cross"):
        vol_score -= 5.0

    # 4. AI Model Consensus Factor (Max +/- 25)
    probs = ml_prediction.get("probabilities", {})
    p_up = probs.get("up", 0.33)
    p_down = probs.get("down", 0.33)
    conf = ml_prediction.get("confidence", 0.5)

    prob_diff = (p_up - p_down)  # Range -1 to +1
    ml_score = prob_diff * conf * 35.0
    ml_score = max(-25.0, min(25.0, ml_score))

    # Total Score
    total_score = round(trend_score + mom_score + vol_score + ml_score, 1)
    total_score = max(-100.0, min(100.0, total_score))

    # Signal Classification
    if total_score >= 55.0:
        signal = SignalType.STRONG_BULLISH.value
    elif total_score >= 20.0:
        signal = SignalType.BULLISH.value
    elif total_score <= -55.0:
        signal = SignalType.STRONG_BEARISH.value
    elif total_score <= -20.0:
        signal = SignalType.BEARISH.value
    else:
        signal = SignalType.NEUTRAL.value

    return {
        "symbol": symbol,
        "exchange": exchange,
        "signal": signal,
        "composite_score": total_score,
        "trend_score": round(trend_score, 1),
        "momentum_score": round(mom_score, 1),
        "volume_score": round(vol_score, 1),
        "ai_model_score": round(ml_score, 1),
        "key_drivers": key_drivers[:4],
        "regime": regime_data.get("regime", "UNKNOWN"),
        "timestamp": datetime.utcnow().isoformat(),
    }
