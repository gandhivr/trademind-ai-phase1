"""
Market Regime Detection Engine for TradeMind AI Phase 5.
Identifies whether market/stock is in Bullish Trend, Bearish Trend, Sideways, High Volatility, or Low Volatility.
"""
from typing import Dict, Any, Optional
import numpy as np
import pandas as pd

from app.ai_engine.config import MarketRegimeType
from app.ai_engine.indicators import (
    compute_sma,
    compute_ema,
    compute_adx,
    compute_atr,
    compute_bollinger_bands,
    compute_historical_volatility,
    compute_rsi,
)


def detect_market_regime(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Evaluates historical candle structure to classify market condition.
    Returns regime type, confidence, underlying indicators, and research bias.
    """
    if df is None or len(df) < 30:
        return {
            "regime": MarketRegimeType.UNKNOWN.value,
            "confidence": 0.0,
            "trend_direction": "NEUTRAL",
            "volatility_state": "NORMAL",
            "adx": None,
            "rsi": None,
            "description": "Insufficient candle data to classify market regime (minimum 30 bars required).",
            "recommendation_bias": "Wait for more trading data before deploying regime-specific models.",
        }

    close = df["close"]
    high = df["high"]
    low = df["low"]

    curr_close = float(close.iloc[-1])

    # 1. Moving Averages
    sma_20 = compute_sma(close, 20).iloc[-1]
    sma_50 = compute_sma(close, 50).iloc[-1] if len(close) >= 50 else sma_20
    sma_200 = compute_sma(close, 200).iloc[-1] if len(close) >= 200 else sma_50

    # 2. Indicators
    adx_series, plus_di_series, minus_di_series = compute_adx(high, low, close, 14)
    adx = float(adx_series.iloc[-1]) if not pd.isna(adx_series.iloc[-1]) else 18.0
    plus_di = float(plus_di_series.iloc[-1]) if not pd.isna(plus_di_series.iloc[-1]) else 20.0
    minus_di = float(minus_di_series.iloc[-1]) if not pd.isna(minus_di_series.iloc[-1]) else 20.0

    rsi_series = compute_rsi(close, 14)
    rsi = float(rsi_series.iloc[-1]) if not pd.isna(rsi_series.iloc[-1]) else 50.0

    _, _, _, bb_width_series, _ = compute_bollinger_bands(close, 20)
    bb_width = float(bb_width_series.iloc[-1]) if not pd.isna(bb_width_series.iloc[-1]) else 0.05
    bb_width_hist = bb_width_series.dropna()
    bb_pct_rank = float((bb_width_hist < bb_width).mean()) if len(bb_width_hist) > 10 else 0.5

    atr_series = compute_atr(high, low, close, 14)
    atr = float(atr_series.iloc[-1]) if not pd.isna(atr_series.iloc[-1]) else 0.0
    atr_pct = (atr / curr_close) if curr_close > 0 else 0.0

    hist_vol = float(compute_historical_volatility(close, 20).iloc[-1]) if len(close) >= 20 else 0.20

    # 3. Volatility State
    if bb_pct_rank >= 0.80 or atr_pct >= 0.035 or hist_vol >= 0.40:
        volatility_state = "HIGH"
    elif bb_pct_rank <= 0.20 or atr_pct <= 0.012:
        volatility_state = "LOW"
    else:
        volatility_state = "NORMAL"

    # 4. Trend Evaluation
    is_bullish_ma = (curr_close >= sma_20) and (sma_20 >= sma_50)
    is_bearish_ma = (curr_close <= sma_20) and (sma_20 <= sma_50)

    # 5. Regime Classification Logic
    if volatility_state == "HIGH" and adx < 25:
        regime = MarketRegimeType.HIGH_VOLATILITY
        trend_direction = "NEUTRAL"
        confidence = 0.72
        description = f"High volatility regime (ATR {atr_pct*100:.1f}%, BB Width rank {bb_pct_rank*100:.0f}th percentile) with turbulent, non-directional swings."
        bias = "Caution advised. Consider reducing position sizing or hedging swing exposures."

    elif volatility_state == "LOW" and adx < 20:
        regime = MarketRegimeType.LOW_VOLATILITY
        trend_direction = "NEUTRAL"
        confidence = 0.75
        description = "Low volatility compression / consolidation (Bollinger squeeze). Volatility breakout expected soon."
        bias = "Prepare for directional breakout setups once price clears consolidation bounds."

    elif adx >= 22 and is_bullish_ma and plus_di > minus_di and rsi >= 50:
        regime = MarketRegimeType.BULLISH_TREND
        trend_direction = "BULLISH"
        confidence = min(0.92, 0.60 + (adx / 100.0) * 0.4)
        description = f"Strong bullish trending regime (ADX {adx:.1f}, RSI {rsi:.1f}, Price > 20 SMA > 50 SMA)."
        bias = "Favor trend-following pullback buys and momentum breakouts."

    elif adx >= 22 and is_bearish_ma and minus_di > plus_di and rsi <= 50:
        regime = MarketRegimeType.BEARISH_TREND
        trend_direction = "BEARISH"
        confidence = min(0.92, 0.60 + (adx / 100.0) * 0.4)
        description = f"Strong bearish trending regime (ADX {adx:.1f}, RSI {rsi:.1f}, Price < 20 SMA < 50 SMA)."
        bias = "Exercise risk protection; favor short-term defensive strategies or short setups if applicable."

    else:
        regime = MarketRegimeType.SIDEWAYS
        trend_direction = "NEUTRAL"
        confidence = 0.68
        description = f"Range-bound sideways market (ADX {adx:.1f}, RSI {rsi:.1f}). No dominant directional trend."
        bias = "Favor mean-reversion strategies buying support and taking profits near resistance."

    return {
        "regime": regime.value,
        "confidence": round(confidence, 2),
        "trend_direction": trend_direction,
        "volatility_state": volatility_state,
        "adx": round(adx, 2),
        "rsi": round(rsi, 2),
        "atr_percent": round(atr_pct * 100.0, 2),
        "historical_volatility": round(hist_vol * 100.0, 2),
        "description": description,
        "recommendation_bias": bias,
    }
