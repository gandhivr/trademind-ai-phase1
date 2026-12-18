"""Fast, compute-free market signal feed built only from analyses already in the cache.

The background warmer keeps the analyses of the main stocks fresh (analysis_warmer.py). This module
never triggers model training, so it answers instantly and is safe for list pages (Screener,
Scanner, Swing). Stocks that are not warmed yet are simply left out - nothing is invented.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from app.core.redis import cache_service


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def signal_label(direction: str, confidence_pct: float) -> str:
    """Evidence-based label. 'Strong' needs >=55% confidence (the level that tested best)."""
    if direction == "UP":
        return "Strong Buy" if confidence_pct >= 55 else "Buy" if confidence_pct >= 45 else "Neutral"
    if direction == "DOWN":
        return "Strong Sell" if confidence_pct >= 55 else "Sell" if confidence_pct >= 45 else "Neutral"
    return "Neutral"


def reliability_tier(confidence_pct: float) -> str:
    return "HIGH" if confidence_pct >= 55 else "MEDIUM" if confidence_pct >= 45 else "LOW"


def build_signal(a: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    pred = a.get("prediction")
    if not pred:
        return None
    ind = a.get("indicators") or {}
    trend, mom, vol, volu, struct = (ind.get(k) or {} for k in ("trend", "momentum", "volatility", "volume", "structure"))
    price = _num(a.get("current_price")) or _num(pred.get("current_price"))
    conf = round((_num(pred.get("confidence")) or 0) * 100)
    direction = pred.get("direction", "SIDEWAYS")
    rsi, rvol, adx = _num(mom.get("rsi_14")), _num(volu.get("rvol")), _num(trend.get("adx"))
    sma20, sma50, macd_hist = _num(trend.get("sma_20")), _num(trend.get("sma_50")), _num(trend.get("macd_hist"))
    resistance = _num(struct.get("nearest_resistance"))

    setups: List[str] = []
    if price and rsi is not None and 55 <= rsi <= 72 and sma20 and price > sma20:
        setups.append("RSI Momentum")
    if struct.get("ema_bullish_cross"):
        setups.append("EMA Bullish Cross")
    if struct.get("golden_cross"):
        setups.append("Golden Cross")
    if rvol is not None and rvol >= 1.5:
        setups.append("Volume Surge")
    if price and resistance and 0 <= (resistance - price) / price <= 0.015:
        setups.append("Near Resistance Breakout")
    if price and sma50 and macd_hist is not None and price < sma50 and macd_hist < 0:
        setups.append("Bearish Breakdown")
    if struct.get("death_cross"):
        setups.append("Death Cross")

    risk = a.get("risk") or {}
    return {
        "symbol": a.get("symbol"),
        "exchange": a.get("exchange"),
        "price": price,
        "direction": direction,
        "confidence": conf,
        "signal": signal_label(direction, conf),
        "reliability": reliability_tier(conf),
        "reliability_status": pred.get("reliability_status"),
        "probabilities": pred.get("probabilities"),
        "horizon": a.get("horizon", "5d"),
        "expected_change_percent": pred.get("expected_change_percent"),
        "target_range": pred.get("target_range"),
        "rsi": rsi,
        "rvol": rvol,
        "adx": adx,
        "setups": setups,
        "risk_level": risk.get("risk_level"),
        "stop_loss": risk.get("suggested_stop_loss"),
        "target_1": risk.get("target_1"),
        "target_2": risk.get("target_2"),
        "risk_reward": risk.get("risk_reward_ratio"),
        "atr_percent": risk.get("atr_percent"),
        "as_of": a.get("timestamp"),
    }


async def get_cached_signals(universe, horizon: str = "5d") -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for ex, sym in universe:
        try:
            raw = await cache_service.get(f"ai:analysis:{ex}:{sym}:{horizon}")
            if not raw:
                continue
            a = json.loads(raw)
            sig = build_signal(a)
            if sig:
                out.append(sig)
        except Exception:
            continue
    return out
