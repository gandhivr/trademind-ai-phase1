"""
Quantitative Risk Engine for TradeMind AI Phase 5.
Computes ATR-based hypothetical stops, price targets, Value at Risk (VaR), max drawdown, and risk classification.
Decision-support research only; strictly not order execution.
"""
from typing import Dict, Any, Optional
import numpy as np
import pandas as pd

from app.ai_engine.config import RiskLevel


def calculate_risk_metrics(
    current_price: float,
    indicators: Dict[str, Any],
    closes: Optional[pd.Series] = None,
    direction: str = "UP",
) -> Dict[str, Any]:
    """
    Computes research risk metrics for a given asset snapshot.
    """
    vol = indicators.get("volatility", {})
    struct = indicators.get("structure", {})

    atr = vol.get("atr_14") or (current_price * 0.02)
    hist_vol = vol.get("historical_volatility") or 0.25
    nearest_support = struct.get("nearest_support")
    nearest_res = struct.get("nearest_resistance")

    atr_pct = (atr / current_price) if current_price > 0 else 0.02

    # 1. Risk Level Classification
    if hist_vol > 0.40 or atr_pct > 0.035:
        risk_level = RiskLevel.HIGH.value
    elif hist_vol < 0.22 and atr_pct < 0.018:
        risk_level = RiskLevel.LOW.value
    else:
        risk_level = RiskLevel.MEDIUM.value

    # 2. ATR Stops and Target Projections
    if direction == "DOWN":
        # Bearish / Short perspective
        stop_loss = current_price + (1.5 * atr)
        if nearest_res and nearest_res > current_price:
            stop_loss = max(stop_loss, nearest_res * 1.01)
        target_1 = current_price - (1.5 * atr)
        target_2 = current_price - (2.5 * atr)
    else:
        # Bullish / Long perspective
        stop_loss = current_price - (1.5 * atr)
        if nearest_support and nearest_support < current_price:
            stop_loss = min(stop_loss, nearest_support * 0.99)
        target_1 = current_price + (1.5 * atr)
        target_2 = current_price + (2.5 * atr)

    stop_distance = abs(current_price - stop_loss)
    target_distance = abs(target_1 - current_price)
    rr_ratio = round(target_distance / stop_distance, 2) if stop_distance > 0 else 1.5

    # 3. Value at Risk (VaR 95% 1-day)
    # Parametric: 1.645 * daily_std
    daily_vol = hist_vol / np.sqrt(252) if hist_vol > 0 else 0.015
    var_95_pct = round(1.645 * daily_vol * 100.0, 2)
    var_95_inr = round(current_price * (var_95_pct / 100.0), 2)

    # 4. Max Historical Drawdown
    max_drawdown_pct = 0.0
    if closes is not None and len(closes) > 10:
        roll_max = closes.cummax()
        drawdowns = (closes - roll_max) / roll_max
        max_drawdown_pct = round(float(drawdowns.min()) * 100.0, 2)

    return {
        "risk_level": risk_level,
        "current_price": round(current_price, 2),
        "atr_14": round(atr, 2),
        "atr_percent": round(atr_pct * 100.0, 2),
        "suggested_stop_loss": round(stop_loss, 2),
        "target_1": round(target_1, 2),
        "target_2": round(target_2, 2),
        "risk_reward_ratio": rr_ratio,
        "var_95_percent_1d": var_95_pct,
        "var_95_inr_1d": var_95_inr,
        "max_historical_drawdown_pct": max_drawdown_pct,
        "historical_volatility_pct": round(hist_vol * 100.0, 2),
    }
