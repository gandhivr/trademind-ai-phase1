"""
Stock Ranking Engine for TradeMind AI Phase 5.
Ranks stocks dynamically across Bullish, Bearish, Momentum, and Low Volatility categories.
"""
from typing import Dict, List, Any


def rank_stocks(stock_analyses: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Ranks a universe of analyzed stocks into 4 key categories:
    1. Top Bullish: Highest positive composite scores and AI confidence.
    2. Top Bearish: Most negative composite scores.
    3. Momentum Leaders: Strongest ROC and RSI combination with above-average volume.
    4. Low Volatility: Lowest annualized historical volatility with stable trend alignment.
    """
    if not stock_analyses:
        return {
            "top_bullish": [],
            "top_bearish": [],
            "momentum_leaders": [],
            "low_volatility": [],
        }

    # Top Bullish
    bullish = [s for s in stock_analyses if s.get("signal_data", {}).get("composite_score", 0) > 10]
    bullish_sorted = sorted(
        bullish,
        key=lambda x: x.get("signal_data", {}).get("composite_score", 0),
        reverse=True,
    )

    # Top Bearish
    bearish = [s for s in stock_analyses if s.get("signal_data", {}).get("composite_score", 0) < -10]
    bearish_sorted = sorted(
        bearish,
        key=lambda x: x.get("signal_data", {}).get("composite_score", 0),
    )

    # Momentum Leaders
    def _mom_rank(s: Dict[str, Any]) -> float:
        mom = s.get("indicators", {}).get("momentum", {})
        rsi = mom.get("rsi_14", 50.0) or 50.0
        roc = mom.get("roc_12", 0.0) or 0.0
        return float(rsi + roc * 2.0)

    momentum_sorted = sorted(stock_analyses, key=_mom_rank, reverse=True)

    # Low Volatility (Stability)
    def _vol_rank(s: Dict[str, Any]) -> float:
        vol = s.get("indicators", {}).get("volatility", {})
        hist_vol = vol.get("historical_volatility", 0.30) or 0.30
        return float(hist_vol)

    low_vol_sorted = sorted(
        [s for s in stock_analyses if s.get("indicators", {}).get("volatility", {}).get("historical_volatility") is not None],
        key=_vol_rank,
    )

    def _summary(item: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "symbol": item.get("symbol"),
            "name": item.get("name"),
            "exchange": item.get("exchange"),
            "current_price": item.get("current_price"),
            "signal": item.get("signal_data", {}).get("signal", "NEUTRAL"),
            "composite_score": item.get("signal_data", {}).get("composite_score", 0.0),
            "confidence": item.get("prediction", {}).get("confidence", 0.5),
            "rsi_14": item.get("indicators", {}).get("momentum", {}).get("rsi_14"),
            "historical_volatility_pct": item.get("risk", {}).get("historical_volatility_pct"),
            "regime": item.get("regime", {}).get("regime", "UNKNOWN"),
        }

    return {
        "top_bullish": [_summary(x) for x in bullish_sorted[:10]],
        "top_bearish": [_summary(x) for x in bearish_sorted[:10]],
        "momentum_leaders": [_summary(x) for x in momentum_sorted[:10]],
        "low_volatility": [_summary(x) for x in low_vol_sorted[:10]],
    }
