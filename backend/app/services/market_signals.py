"""Fast, compute-free market signal feed built only from analyses already in the cache.

The background warmer keeps the analyses of the main stocks fresh (analysis_warmer.py). This module
never triggers model training, so it answers instantly and is safe for list pages (Screener,
Scanner, Swing). Stocks that are not warmed yet are simply left out - nothing is invented.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

import httpx

from app.core.redis import cache_service

logger = logging.getLogger(__name__)

SNAPSHOT_URL = "https://raw.githubusercontent.com/gandhivr/trademind-ai-phase1/signals-data/signals.json"
_SNAP: Dict[str, Any] = {"ts": 0.0, "data": {}, "generated_at": None}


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


def _add_bse_code_aliases(data: Dict[str, Dict[str, Any]]) -> None:
    """The app's BSE symbols are scrip codes (500002), the snapshot is keyed by Security Id (ABB)."""
    import csv
    import os

    path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "bse_security_master.csv"))
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                sid, code = (row.get("Security Id") or "").strip(), (row.get("Security Code") or "").strip()
                sig = data.get(f"BSE:{sid}")
                if sig and code:
                    alias = dict(sig)
                    alias["symbol"] = code
                    data[f"BSE:{code}"] = alias
    except Exception as exc:  # pragma: no cover
        logger.info("BSE alias load failed: %s", exc)


async def _load_snapshot() -> Dict[str, Dict[str, Any]]:
    """Daily signals for every NSE stock (and BSE twins), published by the GitHub Action."""
    now = time.time()
    if not _SNAP["data"] or now - _SNAP["ts"] > 3 * 3600:
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
                r = await client.get(SNAPSHOT_URL)
            if r.status_code == 200:
                j = r.json()
                data = j.get("signals", {})
                _add_bse_code_aliases(data)
                _SNAP["data"] = data
                _SNAP["generated_at"] = j.get("generated_at")
                _SNAP["ts"] = now
            else:
                _SNAP["ts"] = now - 3 * 3600 + 600  # retry in 10 min
        except Exception as exc:
            logger.info("Signals snapshot fetch failed: %s", exc)
            _SNAP["ts"] = now - 3 * 3600 + 600
    return _SNAP["data"]


BEARISH_TAGS = ("Bearish Breakdown", "Death Cross")
BULLISH_TAGS = ("EMA Bullish Cross", "Golden Cross", "RSI Momentum")


def normalize_signal(r: Dict[str, Any]) -> Dict[str, Any]:
    """If the model direction contradicts the indicator setups, do not present a confident Buy/Sell."""
    setups = r.get("setups") or []
    d = r.get("direction")
    conflict = (d == "UP" and any(t in setups for t in BEARISH_TAGS)) or (d == "DOWN" and any(t in setups for t in BULLISH_TAGS))
    if conflict:
        r = dict(r)
        r["signal"] = "Neutral"
        r["reliability"] = "LOW"
        r["conflict"] = True
    return r


async def _market_caps() -> Dict[str, float]:
    from app.services import fundamentals_service as fs

    await fs._snapshot_lookup("NSE", "TCS")  # makes sure the fundamentals snapshot is loaded
    stocks = ((fs._SNAPSHOT.get("data") or {}).get("stocks")) or {}
    return {k: v.get("market_cap") for k, v in stocks.items() if v.get("market_cap")}


async def query_signals(
    universe,
    horizon: str = "5d",
    symbols: Optional[List[str]] = None,
    exchange: Optional[str] = None,
    direction: Optional[str] = None,
    min_confidence: int = 0,
    setup: Optional[str] = None,
    sort: str = "confidence",
    limit: int = 60,
    with_setup: bool = False,
    min_market_cap: float = 0,
) -> Dict[str, Any]:
    """Merge the daily all-stock snapshot with fresher live analyses and filter/sort/limit server-side."""
    merged: Dict[str, Dict[str, Any]] = {}
    if horizon == "5d":
        merged.update(await _load_snapshot())
    for sig in await get_cached_signals(universe, horizon):  # fresher where available
        merged[f"{sig['exchange']}:{sig['symbol']}"] = sig

    caps = await _market_caps()
    rows = []
    for key, r in merged.items():
        r = normalize_signal(r)
        mc = caps.get(key) or caps.get(f"NSE:{r.get('symbol')}")
        if mc:
            r = dict(r)
            r["market_cap"] = mc
        rows.append(r)
    total = len(rows)
    if min_market_cap:
        rows = [r for r in rows if (r.get("market_cap") or 0) >= min_market_cap]
    if symbols:
        wanted = {x.upper() for x in symbols}
        rows = [r for r in rows if (r.get("symbol") or "").upper() in wanted]
    if exchange:
        rows = [r for r in rows if (r.get("exchange") or "").upper() == exchange.upper()]
    if direction:
        rows = [r for r in rows if r.get("direction") == direction.upper()]
    if min_confidence:
        rows = [r for r in rows if (r.get("confidence") or 0) >= min_confidence]
    if with_setup:
        rows = [r for r in rows if r.get("setups")]
    if setup:
        rows = [r for r in rows if any(setup.lower() in t.lower() for t in r.get("setups", []))]
    if sort == "rvol":
        rows.sort(key=lambda r: r.get("rvol") or 0, reverse=True)
    else:
        rows.sort(key=lambda r: r.get("confidence") or 0, reverse=True)
    return {"total_analysed": total, "matches": len(rows), "signals": rows[: max(1, min(limit, 500))], "snapshot_generated_at": _SNAP["generated_at"]}
