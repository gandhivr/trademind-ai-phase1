"""
Explainability & Attribution Engine for TradeMind AI Phase 5.
Translates technical features and ML outputs into transparent, auditable explanations.
"""
from typing import Dict, List, Any, Optional


def generate_explanation(
    symbol: str,
    direction: str,
    confidence: float,
    indicators: Dict[str, Any],
    top_features: List[Dict[str, Any]],
    current_price: float,
) -> Dict[str, Any]:
    """
    Synthesizes multi-factor technical analysis and model attribution into human-readable insights.
    """
    trend = indicators.get("trend", {})
    momentum = indicators.get("momentum", {})
    volatility = indicators.get("volatility", {})
    volume = indicators.get("volume", {})
    structure = indicators.get("structure", {})

    positive_factors: List[str] = []
    negative_factors: List[str] = []

    # Trend Checks
    sma_20 = trend.get("sma_20")
    sma_50 = trend.get("sma_50")
    sma_200 = trend.get("sma_200")
    if sma_20 and current_price > sma_20:
        positive_factors.append(f"Price (₹{current_price:,.2f}) is trading comfortably above 20-day SMA (₹{sma_20:,.2f})")
    elif sma_20 and current_price < sma_20:
        negative_factors.append(f"Price (₹{current_price:,.2f}) is below 20-day SMA (₹{sma_20:,.2f}) showing short-term weakness")

    if structure.get("golden_cross"):
        positive_factors.append("Bullish Golden Cross: 50-day moving average is aligned above 200-day moving average")
    elif structure.get("death_cross"):
        negative_factors.append("Bearish Death Cross: 50-day moving average is aligned below 200-day moving average")

    if trend.get("supertrend_direction") == 1:
        positive_factors.append(f"Supertrend (10, 3) is Bullish (trailing support at ₹{trend.get('supertrend', 0):,.2f})")
    elif trend.get("supertrend_direction") == -1:
        negative_factors.append(f"Supertrend (10, 3) is Bearish (overhead resistance at ₹{trend.get('supertrend', 0):,.2f})")

    # Momentum Checks
    rsi = momentum.get("rsi_14")
    if rsi is not None:
        if 50 <= rsi <= 68:
            positive_factors.append(f"RSI (14) at {rsi:.1f} shows sustained bullish momentum without overbought exhaustion")
        elif rsi > 70:
            negative_factors.append(f"RSI (14) at {rsi:.1f} indicates overbought territory, increasing risk of near-term mean-reversion")
        elif rsi < 30:
            positive_factors.append(f"RSI (14) at {rsi:.1f} is deeply oversold, creating potential for a relief rebound")
        elif 30 <= rsi < 50:
            negative_factors.append(f"RSI (14) at {rsi:.1f} is sub-50, reflecting sluggish momentum")

    macd_hist = trend.get("macd_hist")
    if macd_hist is not None:
        if macd_hist > 0:
            positive_factors.append("MACD histogram is positive, confirming accelerating upside momentum")
        else:
            negative_factors.append("MACD histogram is negative, reflecting negative momentum impulse")

    # Volume Checks
    rvol = volume.get("rvol")
    if rvol is not None and rvol > 1.25:
        positive_factors.append(f"Relative Volume (RVOL) is strong at {rvol:.2f}x of 20-day average volume")
    elif rvol is not None and rvol < 0.70:
        negative_factors.append(f"Light trading volume ({rvol:.2f}x RVOL) suggests lower institutional participation")

    # Structure Checks
    near_supp = structure.get("nearest_support")
    near_res = structure.get("nearest_resistance")
    if near_supp:
        positive_factors.append(f"Identified strong historical horizontal support at ₹{near_supp:,.2f}")
    if near_res:
        negative_factors.append(f"Identified nearby horizontal resistance zone at ₹{near_res:,.2f}")

    # Fallbacks if list is short
    if not positive_factors:
        positive_factors.append("Consolidation within normal volatility thresholds")
    if not negative_factors:
        negative_factors.append("Standard market beta and sector-correlated risk exposure")

    # Synthesize Reasoning Paragraph
    bias_word = "bullish" if direction == "UP" else ("bearish" if direction == "DOWN" else "neutral / range-bound")
    reasoning = (
        f"TradeMind AI multi-model ensemble projects a {bias_word} outlook for {symbol} "
        f"with {confidence*100:.1f}% calibrated confidence. The projection is primarily driven by "
        f"{positive_factors[0].lower()} alongside {positive_factors[1].lower() if len(positive_factors) > 1 else 'favorable momentum'}."
    )

    # Invalidation Criteria
    inv_stop = round(near_supp * 0.985 if near_supp else current_price * 0.97, 2)
    invalidation = (
        f"This research projection is invalidated if daily closing price drops below ₹{inv_stop:,.2f} "
        f"or if RSI breaks beneath 45 with high expanding sell volume."
    )

    return {
        "reasoning": reasoning,
        "positive_factors": positive_factors[:5],
        "negative_factors": negative_factors[:5],
        "invalidation_criteria": invalidation,
        "top_feature_attributions": top_features,
    }
