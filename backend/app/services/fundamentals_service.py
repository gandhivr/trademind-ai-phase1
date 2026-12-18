"""Company fundamentals + analyst consensus (what a research analyst checks besides the chart).

Source: Yahoo Finance quoteSummary (needs a session cookie + crumb). Every value is returned as
received; anything missing stays None. Nothing is ever estimated or invented: if the source is
unreachable the status is UNAVAILABLE and the verdict simply leaves this evidence out.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Dict, Optional

import httpx

from app.core.redis import cache_service

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
}
MODULES = "financialData,defaultKeyStatistics,summaryDetail,calendarEvents,price"
CACHE_TTL_SECONDS = 12 * 3600

_session_lock = asyncio.Lock()
_crumb: Optional[str] = None
_cookies: Optional[httpx.Cookies] = None
_crumb_at: float = 0.0
_last_crumb_debug: str = ""


def _raw(node: Any) -> Optional[float]:
    """Yahoo wraps numbers as {"raw": 1.2, "fmt": "1.2"}."""
    if isinstance(node, dict):
        node = node.get("raw")
    if isinstance(node, (int, float)) and node == node and abs(node) != float("inf"):
        return float(node)
    return None


async def _ensure_crumb(client: httpx.AsyncClient, force: bool = False) -> Optional[str]:
    global _crumb, _cookies, _crumb_at
    async with _session_lock:
        if not force and _crumb and _cookies is not None and time.time() - _crumb_at < 3600:
            client.cookies = _cookies
            return _crumb
        global _last_crumb_debug
        steps = []
        # Try a few known ways to obtain a session cookie + crumb (Yahoo changes these often).
        for cookie_url in ("https://fc.yahoo.com", "https://finance.yahoo.com/quote/TCS.NS", "https://www.yahoo.com"):
            for crumb_host in ("query1", "query2"):
                try:
                    cr = await client.get(cookie_url, headers=HEADERS)
                    r = await client.get(f"https://{crumb_host}.finance.yahoo.com/v1/test/getcrumb", headers=HEADERS)
                    steps.append(f"{cookie_url.split('//')[1][:18]}:{cr.status_code}/{crumb_host}:{r.status_code}")
                    if r.status_code == 200 and r.text and "<" not in r.text and len(r.text) < 64:
                        _crumb, _cookies, _crumb_at = r.text.strip(), client.cookies, time.time()
                        _last_crumb_debug = ";".join(steps)
                        return _crumb
                except Exception as exc:
                    steps.append(f"{cookie_url.split('//')[1][:18]}:err_{type(exc).__name__}")
        _last_crumb_debug = ";".join(steps)
        return None


def _ticker(exchange: str, symbol: str) -> str:
    s = symbol.upper().replace(".NS", "").replace(".BO", "")
    return f"{s}.BO" if exchange.upper() == "BSE" else f"{s}.NS"


def parse_summary(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Pure parser (unit-testable): quoteSummary JSON -> flat metrics dict."""
    result = (((payload or {}).get("quoteSummary") or {}).get("result") or [None])[0]
    if not result:
        return {"status": "UNAVAILABLE"}
    fin = result.get("financialData") or {}
    ks = result.get("defaultKeyStatistics") or {}
    sd = result.get("summaryDetail") or {}
    cal = result.get("calendarEvents") or {}
    price = result.get("price") or {}

    earnings_dates = (cal.get("earnings") or {}).get("earningsDate") or []
    next_earnings = None
    if earnings_dates:
        ts = _raw(earnings_dates[0])
        if ts:
            next_earnings = time.strftime("%Y-%m-%d", time.gmtime(ts))

    current = _raw(fin.get("currentPrice")) or _raw(price.get("regularMarketPrice"))
    target = _raw(fin.get("targetMeanPrice"))
    out = {
        "status": "AVAILABLE",
        "market_cap": _raw(price.get("marketCap")) or _raw(sd.get("marketCap")),
        "pe_trailing": _raw(sd.get("trailingPE")),
        "pe_forward": _raw(sd.get("forwardPE")) or _raw(ks.get("forwardPE")),
        "price_to_book": _raw(ks.get("priceToBook")),
        "peg_ratio": _raw(ks.get("pegRatio")),
        "dividend_yield": _raw(sd.get("dividendYield")),
        "beta": _raw(sd.get("beta")) or _raw(ks.get("beta")),
        "profit_margin": _raw(fin.get("profitMargins")) or _raw(ks.get("profitMargins")),
        "operating_margin": _raw(fin.get("operatingMargins")),
        "return_on_equity": _raw(fin.get("returnOnEquity")),
        "revenue_growth": _raw(fin.get("revenueGrowth")),
        "earnings_growth": _raw(fin.get("earningsGrowth")),
        "debt_to_equity": _raw(fin.get("debtToEquity")),
        "current_ratio": _raw(fin.get("currentRatio")),
        "analyst_rating_mean": _raw(fin.get("recommendationMean")),  # 1 = strong buy ... 5 = strong sell
        "analyst_rating_key": fin.get("recommendationKey"),
        "analyst_count": _raw(fin.get("numberOfAnalystOpinions")),
        "analyst_target_mean": target,
        "analyst_target_upside_pct": round((target / current - 1) * 100, 1) if target and current else None,
        "week52_high": _raw(sd.get("fiftyTwoWeekHigh")),
        "week52_low": _raw(sd.get("fiftyTwoWeekLow")),
        "next_earnings_date": next_earnings,
    }
    if all(v is None for k, v in out.items() if k not in ("status", "analyst_rating_key")):
        return {"status": "UNAVAILABLE"}
    return out


SNAPSHOT_URL = "https://raw.githubusercontent.com/gandhivr/trademind-ai-phase1/fundamentals-data/fundamentals.json"
_SNAPSHOT: Dict[str, Any] = {"ts": 0.0, "data": None}


async def _snapshot_lookup(ex: str, sym: str) -> Optional[Dict[str, Any]]:
    """Daily snapshot published by the GitHub Action (Yahoo blocks Render's IP)."""
    now = time.time()
    if _SNAPSHOT["data"] is None or now - _SNAPSHOT["ts"] > 6 * 3600:
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
                r = await client.get(SNAPSHOT_URL)
            if r.status_code == 200:
                _SNAPSHOT["data"] = r.json()
                _SNAPSHOT["ts"] = now
        except Exception as exc:
            logger.info("Fundamentals snapshot fetch failed: %s", exc)
            _SNAPSHOT["ts"] = now - 5.5 * 3600  # retry in ~30 min
    snap = _SNAPSHOT["data"] or {}
    stocks = snap.get("stocks") or {}
    item = stocks.get(f"{ex}:{sym}") or stocks.get(sym)
    if item and item.get("status") == "AVAILABLE":
        out = dict(item)
        out["as_of"] = snap.get("generated_at")
        return out
    return None


async def get_fundamentals(exchange: str, symbol: str) -> Dict[str, Any]:
    ex, sym = exchange.upper(), symbol.upper()
    key = f"fundamentals:{ex}:{sym}"
    cached = await cache_service.get(key)
    if cached:
        try:
            return json.loads(cached)
        except Exception:
            pass

    snap = await _snapshot_lookup(ex, sym)
    if snap:
        snap.update({"symbol": sym, "exchange": ex, "source": "Yahoo Finance (daily snapshot)", "reason": "snapshot"})
        try:
            await cache_service.set(key, json.dumps(snap), CACHE_TTL_SECONDS)
        except Exception:
            pass
        return snap

    data: Dict[str, Any] = {"status": "UNAVAILABLE"}
    reason = "unknown"
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True) as client:
            for attempt in (0, 1):
                crumb = await _ensure_crumb(client, force=attempt == 1)
                if not crumb:
                    reason = f"crumb_unavailable [{_last_crumb_debug}]"
                    continue
                url = (
                    f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{_ticker(ex, sym)}"
                    f"?modules={MODULES}&crumb={crumb}"
                )
                r = await client.get(url, headers=HEADERS)
                if r.status_code == 200:
                    data = parse_summary(r.json())
                    reason = "ok" if data["status"] == "AVAILABLE" else "no_data_for_symbol"
                    break
                reason = f"http_{r.status_code}"
                if r.status_code not in (401, 403):
                    break
    except Exception as exc:
        reason = f"error_{type(exc).__name__}"
        logger.info("Fundamentals fetch failed for %s:%s: %s", ex, sym, exc)

    data.update({"symbol": sym, "exchange": ex, "source": "Yahoo Finance", "reason": reason})
    # Cache failures briefly so a blocked source is not hammered.
    try:
        await cache_service.set(key, json.dumps(data), CACHE_TTL_SECONDS if data["status"] == "AVAILABLE" else 600)
    except Exception:
        pass
    return data
