"""TradeMind Unified Verdict Engine.

Combines the outputs of every existing engine into ONE explainable verdict per stock:

    1. AI Model          - StackingConsensus prediction (probabilities + calibrated confidence)
    2. Technical Charts  - trend / momentum / volume factors (existing signal generator)
    3. Price History     - risk-adjusted 1M/3M/6M/1Y momentum + 52-week position
    4. Strategy Backtest - how the AI_CONSENSUS strategy has actually performed on this stock
                           over the last year, and whether it is positioned LONG right now
    5. News Sentiment    - recency-weighted sentiment of real recent headlines
    6. Market Regime     - NIFTY 50 trend / volatility backdrop
    7. Fundamentals      - valuation, profitability, growth, leverage, analyst consensus

This module does NOT modify any core model, indicator or backtest logic: it only reads
their results. It is a pure function (no I/O) so it is fully unit-testable.

Scoring
  * Each component produces a score in [-100, +100] and a confidence in [0, 1].
  * Missing components (e.g. no news) are skipped and the remaining weights re-normalised.
  * Final score = sum(w_i * c_i * s_i) / sum(w_i * c_i)
  * Overall confidence blends data coverage, component confidence and agreement between
    components (strong disagreement => lower confidence => verdict pulled toward HOLD).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional

import pandas as pd

COMPONENT_WEIGHTS: Dict[str, float] = {
    "ai_model": 0.18,
    "technical": 0.20,
    "price_history": 0.12,
    "news": 0.12,
    "backtest": 0.08,
    "market": 0.08,
    "fundamentals": 0.22,  # valuation, quality, growth, analyst consensus
}

COMPONENT_LABELS: Dict[str, str] = {
    "ai_model": "AI Prediction Model",
    "technical": "Technical Chart Signals",
    "price_history": "Historical Price Trend",
    "news": "News Sentiment",
    "backtest": "Strategy Backtest Track Record",
    "market": "Market Regime (NIFTY 50)",
    "fundamentals": "Fundamentals & Analyst View",
}

VERDICT_THRESHOLDS = [  # (min score, verdict) - deliberately conservative
    (45.0, "STRONG_BUY"),
    (15.0, "BUY"),
    (-15.0, "HOLD"),
    (-45.0, "SELL"),
]

MIN_CANDLES_FOR_VERDICT = 30
DISCLAIMER = (
    "Research-grade decision support only - not investment advice. Verdicts are produced "
    "by statistical models on historical data and public headlines, can be wrong, and do "
    "not account for your personal financial situation. Always do your own research and "
    "use a stop-loss."
)


def _clamp(v: float, lo: float = -100.0, hi: float = 100.0) -> float:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return 0.0
    return max(lo, min(hi, float(v)))


@dataclass
class ComponentResult:
    key: str
    score: Optional[float]  # None => unavailable
    confidence: float
    summary: str
    details: Dict[str, Any] = field(default_factory=dict)
    signals: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "label": COMPONENT_LABELS[self.key],
            "available": self.score is not None,
            "score": round(self.score, 1) if self.score is not None else None,
            "confidence": round(self.confidence, 2),
            "weight": COMPONENT_WEIGHTS[self.key],
            "stance": _stance(self.score),
            "summary": self.summary,
            "signals": self.signals,
            "details": self.details,
        }


def _stance(score: Optional[float]) -> str:
    if score is None:
        return "UNAVAILABLE"
    if score >= 15:
        return "BULLISH"
    if score <= -15:
        return "BEARISH"
    return "NEUTRAL"


# --------------------------------------------------------------------------- components
def score_ai_model(analysis: Optional[Dict[str, Any]]) -> ComponentResult:
    pred = (analysis or {}).get("prediction")
    if not pred or not pred.get("probabilities"):
        msg = (analysis or {}).get("message") or "AI model prediction unavailable (insufficient history)."
        return ComponentResult("ai_model", None, 0.0, msg)
    probs = pred["probabilities"]
    p_up = float(probs.get("up", 0.0))
    p_down = float(probs.get("down", 0.0))
    p_side = float(probs.get("sideways", 0.0))
    conf = float(pred.get("confidence", 0.5))
    status = str((analysis or {}).get("status", ""))
    # Directional edge scaled to +/-100 and tempered by calibrated confidence.
    score = _clamp((p_up - p_down) * 100.0 * (0.6 + 0.8 * conf))
    reliability_penalty = {
        "LOW_RELIABILITY": 0.5, "MODEL_DISAGREEMENT": 0.5, "HIGH_VOLATILITY": 0.7,
        "LOW_CONFIDENCE": 0.7, "INSUFFICIENT_DATA": 0.3,
    }.get(status, 1.0)
    comp_conf = max(0.05, min(1.0, conf * reliability_penalty))
    direction = pred.get("direction", "SIDEWAYS")
    summary = (
        f"Model predicts {direction} over {pred.get('horizon', (analysis or {}).get('horizon', '5d'))} "
        f"(up {p_up:.0%} / down {p_down:.0%} / sideways {p_side:.0%}, confidence {conf:.0%})."
    )
    if reliability_penalty < 1.0:
        summary += f" Reliability flag: {status.replace('_', ' ').lower()}."
    signals = []
    exp = pred.get("expected_change_percent")
    if exp is not None:
        signals.append(f"Expected move {float(exp):+.2f}%")
    return ComponentResult(
        "ai_model", score, comp_conf, summary,
        details={"direction": direction, "probabilities": probs, "confidence": conf, "status": status,
                 "expected_change_percent": exp, "target_range": pred.get("target_range")},
        signals=signals,
    )


def score_technical(signal_data: Optional[Dict[str, Any]], indicators: Optional[Dict[str, Any]]) -> ComponentResult:
    if not signal_data:
        return ComponentResult("technical", None, 0.0, "Technical indicators unavailable.")
    trend = float(signal_data.get("trend_score", 0.0))
    mom = float(signal_data.get("momentum_score", 0.0))
    vol = float(signal_data.get("volume_score", 0.0))
    # AI factor is excluded here (it is its own component) -> max |trend+mom+vol| = 75.
    score = _clamp((trend + mom + vol) / 75.0 * 100.0)
    ind = indicators or {}
    rsi = (ind.get("momentum") or {}).get("rsi_14")
    adx = (ind.get("trend") or {}).get("adx")
    signals = list(signal_data.get("key_drivers") or [])
    if rsi is not None:
        if rsi >= 75:
            signals.append(f"RSI {rsi:.0f}: overbought - pullback risk")
        elif rsi <= 25:
            signals.append(f"RSI {rsi:.0f}: oversold - rebound potential")
    # Trend-strength (ADX) drives how much to trust chart signals.
    conf = 0.55
    if adx is not None:
        conf = 0.45 + min(0.45, float(adx) / 60.0)
    summary = (
        f"Trend {trend:+.0f}/30, momentum {mom:+.0f}/30, volume & structure {vol:+.0f}/15"
        + (f"; ADX {adx:.0f} ({'strong' if adx >= 25 else 'weak'} trend)." if adx is not None else ".")
    )
    return ComponentResult(
        "technical", score, conf, summary,
        details={"trend_score": trend, "momentum_score": mom, "volume_score": vol,
                 "rsi_14": rsi, "adx": adx, "signal": signal_data.get("signal")},
        signals=signals[:5],
    )


def _period_return(closes: pd.Series, bars: int) -> Optional[float]:
    if len(closes) <= bars:
        return None
    past = float(closes.iloc[-bars - 1])
    return (float(closes.iloc[-1]) / past - 1.0) * 100.0 if past > 0 else None


def compute_price_history_stats(df: Optional[pd.DataFrame]) -> Dict[str, Any]:
    if df is None or df.empty or "close" not in df:
        return {}
    closes = df["close"].astype(float).reset_index(drop=True)
    highs = df["high"].astype(float).reset_index(drop=True) if "high" in df else closes
    lows = df["low"].astype(float).reset_index(drop=True) if "low" in df else closes
    last = float(closes.iloc[-1])
    window = min(252, len(closes))
    hi52 = float(highs.iloc[-window:].max())
    lo52 = float(lows.iloc[-window:].min())
    rets = closes.pct_change().dropna()
    ann_vol = float(rets.iloc[-window:].std() * math.sqrt(252) * 100.0) if len(rets) > 5 else None
    roll_max = closes.iloc[-window:].cummax()
    max_dd = float(((closes.iloc[-window:] - roll_max) / roll_max).min() * 100.0)
    sma200 = float(closes.iloc[-200:].mean()) if len(closes) >= 200 else None
    return {
        "bars": int(len(closes)),
        "last_close": round(last, 2),
        "return_1m_pct": _period_return(closes, 21),
        "return_3m_pct": _period_return(closes, 63),
        "return_6m_pct": _period_return(closes, 126),
        "return_1y_pct": _period_return(closes, 252),
        "high_52w": round(hi52, 2),
        "low_52w": round(lo52, 2),
        "position_in_52w_range_pct": round((last - lo52) / (hi52 - lo52) * 100.0, 1) if hi52 > lo52 else None,
        "pct_from_52w_high": round((last / hi52 - 1.0) * 100.0, 2) if hi52 > 0 else None,
        "annualized_volatility_pct": round(ann_vol, 2) if ann_vol is not None else None,
        "max_drawdown_1y_pct": round(max_dd, 2),
        "sma_200": round(sma200, 2) if sma200 else None,
        "above_sma_200": (last > sma200) if sma200 else None,
    }


def score_price_history(stats: Dict[str, Any]) -> ComponentResult:
    if not stats or stats.get("bars", 0) < MIN_CANDLES_FOR_VERDICT:
        return ComponentResult("price_history", None, 0.0, "Not enough price history.")
    parts = [(stats.get("return_1m_pct"), 0.2), (stats.get("return_3m_pct"), 0.3),
             (stats.get("return_6m_pct"), 0.3), (stats.get("return_1y_pct"), 0.2)]
    avail = [(r, w) for r, w in parts if r is not None]
    w_sum = sum(w for _, w in avail) or 1.0
    momentum = sum(r * w for r, w in avail) / w_sum  # weighted % return
    vol = stats.get("annualized_volatility_pct") or 30.0
    # Risk-adjusted momentum: a +20% move at 20% vol is stronger evidence than at 60% vol.
    score = _clamp(momentum / max(vol, 10.0) * 120.0)
    signals: List[str] = []
    pos = stats.get("position_in_52w_range_pct")
    if pos is not None:
        if pos >= 85:
            score = _clamp(score + 8)
            signals.append(f"Trading near 52-week high ({pos:.0f}% of range)")
        elif pos <= 15:
            score = _clamp(score - 8)
            signals.append(f"Trading near 52-week low ({pos:.0f}% of range)")
    if stats.get("above_sma_200") is True:
        score = _clamp(score + 7)
        signals.append("Price above 200-day average (long-term uptrend)")
    elif stats.get("above_sma_200") is False:
        score = _clamp(score - 7)
        signals.append("Price below 200-day average (long-term downtrend)")
    conf = min(1.0, 0.4 + 0.6 * (stats["bars"] / 252.0))
    def fmt(v):
        return f"{v:+.1f}%" if v is not None else "n/a"
    summary = (
        f"Returns 1M {fmt(stats.get('return_1m_pct'))}, 3M {fmt(stats.get('return_3m_pct'))}, "
        f"6M {fmt(stats.get('return_6m_pct'))}, 1Y {fmt(stats.get('return_1y_pct'))}; "
        f"volatility {vol:.0f}%/yr."
    )
    return ComponentResult("price_history", score, conf, summary, details=stats, signals=signals)


def score_backtest(bt: Optional[Dict[str, Any]]) -> ComponentResult:
    if not bt or not bt.get("success"):
        return ComponentResult("backtest", None, 0.0, "Backtest unavailable (insufficient history).")
    m = bt.get("metrics") or {}
    trades = bt.get("trades") or []
    n = int(m.get("total_trades", len(trades)) or 0)
    win = float(m.get("win_rate_percent", 0.0) or 0.0)
    pf = float(m.get("profit_factor", 0.0) or 0.0)
    strat_ret = float(m.get("total_return_percent", 0.0) or 0.0)
    bh_ret = m.get("buy_and_hold_return_percent")
    bh_ret = float(bh_ret) if bh_ret is not None else None
    in_position = bool(trades) and trades[-1].get("exit_reason") == "END_OF_DATA"
    if n == 0:
        return ComponentResult(
            "backtest", 0.0, 0.2, "AI_CONSENSUS strategy took no trades in the last year.",
            details={"total_trades": 0},
        )
    # Reliability of the strategy on THIS stock, 0..1 (win-rate, profit factor, sample size).
    rel = 0.5 * _clamp((win - 40.0) / 30.0, 0.0, 1.0) + 0.5 * _clamp((min(pf, 3.0) - 0.8) / 1.5, 0.0, 1.0)
    rel *= min(1.0, n / 6.0)
    # Direction: the strategy's CURRENT stance (long vs flat), trusted in proportion to its record.
    score = (70.0 if in_position else -35.0) * rel
    if strat_ret < 0:
        score -= 10.0  # strategy lost money here: dampen any bullish read
    score = _clamp(score)
    summary = (
        f"AI_CONSENSUS strategy: {n} trades, win rate {win:.0f}%, profit factor {pf:.2f}, "
        f"return {strat_ret:+.1f}% (after Indian costs)"
        + (f" vs buy & hold {bh_ret:+.1f}%" if bh_ret is not None else "")
        + f". Currently {'IN a long position' if in_position else 'flat (no position)'}."
    )
    return ComponentResult(
        "backtest", score, max(0.15, rel), summary,
        details={"total_trades": n, "win_rate_percent": win, "profit_factor": pf,
                 "strategy_return_percent": strat_ret, "buy_and_hold_return_percent": bh_ret,
                 "max_drawdown_percent": m.get("max_drawdown_percent"),
                 "currently_in_position": in_position, "reliability": round(rel, 2)},
    )


def score_news(news: Optional[Dict[str, Any]]) -> ComponentResult:
    if not news or news.get("status") not in ("AVAILABLE", "NO_RECENT_NEWS"):
        return ComponentResult("news", None, 0.0, "News feed unavailable.")
    count = int(news.get("article_count", 0))
    if count == 0:
        return ComponentResult("news", 0.0, 0.1, "No company-specific news in the last two weeks.",
                               details={"article_count": 0})
    s = float(news.get("sentiment_score", 0.0))
    score = _clamp(s * 100.0)
    conf = min(0.9, 0.2 + 0.07 * count)
    c = news.get("counts", {})
    summary = (
        f"{count} recent headlines: {c.get('bullish', 0)} bullish, {c.get('bearish', 0)} bearish, "
        f"{c.get('neutral', 0)} neutral (recency-weighted sentiment {s:+.2f})."
    )
    top = [a["title"] for a in (news.get("articles") or []) if a.get("sentiment") != "NEUTRAL"][:3]
    return ComponentResult("news", score, conf, summary,
                           details={"article_count": count, "counts": c, "sentiment_score": s},
                           signals=top)


def score_market(regime: Optional[Dict[str, Any]]) -> ComponentResult:
    if not regime or regime.get("regime") in (None, "UNKNOWN"):
        return ComponentResult("market", None, 0.0, "Market regime unavailable.")
    trend = regime.get("trend_direction", "NEUTRAL")
    vol_state = regime.get("volatility_state", "NORMAL")
    base = {"BULLISH": 60.0, "BEARISH": -60.0}.get(trend, 0.0)
    if vol_state == "HIGH":
        base -= 15.0
    conf = float(regime.get("confidence", 0.5) or 0.5)
    summary = (
        f"NIFTY 50 regime: {str(regime.get('regime', '')).replace('_', ' ').lower()}, "
        f"trend {trend.lower()}, volatility {vol_state.lower()}."
    )
    return ComponentResult("market", _clamp(base), conf, summary,
                           details={"regime": regime.get("regime"), "trend_direction": trend,
                                    "volatility_state": vol_state})


def score_fundamentals(f: Optional[Dict[str, Any]]) -> ComponentResult:
    """Analyst-style read of valuation, quality, growth, leverage and consensus. Missing data is skipped."""
    if not f or f.get("status") != "AVAILABLE":
        return ComponentResult("fundamentals", None, 0.0, "Fundamentals feed unavailable.")

    parts: List[tuple] = []  # (score, label)
    signals: List[str] = []

    def add(score: float, text: str) -> None:
        parts.append(score)
        signals.append(text)

    pe = f.get("pe_trailing") or f.get("pe_forward")
    if pe is not None:
        if pe <= 0:
            add(-60, f"Negative earnings (P/E {pe:.1f})")
        elif pe < 12:
            add(55, f"Cheap valuation (P/E {pe:.1f})")
        elif pe < 25:
            add(15, f"Reasonable valuation (P/E {pe:.1f})")
        elif pe < 40:
            add(-25, f"Rich valuation (P/E {pe:.1f})")
        else:
            add(-55, f"Very expensive (P/E {pe:.1f})")
    roe = f.get("return_on_equity")
    if roe is not None:
        add(_clamp((roe * 100 - 10) * 5, -60, 70), f"Return on equity {roe * 100:.1f}%")
    margin = f.get("profit_margin")
    if margin is not None:
        add(_clamp((margin * 100 - 8) * 4, -60, 60), f"Net profit margin {margin * 100:.1f}%")
    growth = f.get("earnings_growth") if f.get("earnings_growth") is not None else f.get("revenue_growth")
    if growth is not None:
        add(_clamp(growth * 100 * 2.5, -70, 70), f"Growth {growth * 100:+.1f}% year over year")
    de = f.get("debt_to_equity")
    if de is not None:  # Yahoo reports percent, e.g. 45 = 0.45x
        add(55 if de < 30 else 20 if de < 80 else -20 if de < 150 else -55, f"Debt-to-equity {de:.0f}%")
    mean = f.get("analyst_rating_mean")
    n_an = f.get("analyst_count") or 0
    if mean is not None and n_an >= 3:
        add(_clamp((3.0 - mean) * 50, -100, 100), f"Analyst consensus {str(f.get('analyst_rating_key') or '').replace('_', ' ')} ({n_an:.0f} analysts)")
    up = f.get("analyst_target_upside_pct")
    if up is not None and n_an >= 3:
        add(_clamp(up * 2.5, -70, 70), f"Analyst target implies {up:+.1f}% from price")

    if not parts:
        return ComponentResult("fundamentals", None, 0.0, "Fundamentals data incomplete.")
    score = sum(parts) / len(parts)
    conf = min(0.85, 0.25 + 0.08 * len(parts))
    summary = f"{len(parts)} fundamental checks; average analyst-style score {score:+.0f}."
    if f.get("next_earnings_date"):
        summary += f" Next earnings: {f['next_earnings_date']}."
    return ComponentResult("fundamentals", _clamp(score), conf, summary,
                           details={k: f.get(k) for k in (
                               "pe_trailing", "pe_forward", "price_to_book", "return_on_equity", "profit_margin",
                               "revenue_growth", "earnings_growth", "debt_to_equity", "analyst_rating_mean",
                               "analyst_count", "analyst_target_mean", "analyst_target_upside_pct",
                               "next_earnings_date", "market_cap")},
                           signals=signals[:5])


# --------------------------------------------------------------------------- aggregation
def _verdict_from_score(score: float) -> str:
    for threshold, label in VERDICT_THRESHOLDS:
        if score >= threshold:
            return label
    return "STRONG_SELL"


def build_verdict(
    *,
    symbol: str,
    exchange: str,
    company_name: Optional[str],
    quote: Optional[Dict[str, Any]],
    analysis: Optional[Dict[str, Any]],
    history_df: Optional[pd.DataFrame],
    backtest: Optional[Dict[str, Any]],
    news: Optional[Dict[str, Any]],
    market_regime: Optional[Dict[str, Any]],
    horizon: str = "5d",
    fundamentals: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    stats = compute_price_history_stats(history_df)
    components = [
        score_ai_model(analysis),
        score_technical((analysis or {}).get("signal_data"), (analysis or {}).get("indicators")),
        score_price_history(stats),
        score_news(news),
        score_backtest(backtest),
        score_market(market_regime),
        score_fundamentals(fundamentals),
    ]

    has_price = bool(quote and quote.get("last_price") and float(quote["last_price"]) > 0)
    bars = stats.get("bars", 0) if stats else 0
    generated_at = datetime.now(timezone.utc).isoformat()
    comp_dicts = [c.to_dict() for c in components]

    base = {
        "symbol": symbol,
        "exchange": exchange,
        "company_name": company_name,
        "horizon": horizon,
        "generated_at": generated_at,
        "price": quote,
        "components": comp_dicts,
        "price_history": stats,
        "news": news,
        "disclaimer": DISCLAIMER,
    }

    if bars < MIN_CANDLES_FOR_VERDICT:
        return {
            **base,
            "status": "INSUFFICIENT_DATA",
            "verdict": "NO_VERDICT",
            "score": None,
            "confidence": 0,
            "headline": (
                f"Not enough genuine market data for {symbol} to form a reliable verdict "
                f"({bars} daily bars available, {MIN_CANDLES_FOR_VERDICT} required)."
            ),
            "reasons_for": [],
            "reasons_against": [],
            "conflicts": [],
            "risk_plan": None,
        }

    avail = [c for c in components if c.score is not None]
    num = sum(COMPONENT_WEIGHTS[c.key] * c.confidence * c.score for c in avail)
    den = sum(COMPONENT_WEIGHTS[c.key] * c.confidence for c in avail)
    raw_score = num / den if den > 0 else 0.0

    # Agreement: weighted dispersion of component scores around the final score.
    if len(avail) >= 2 and den > 0:
        var = sum(COMPONENT_WEIGHTS[c.key] * c.confidence * (c.score - raw_score) ** 2 for c in avail) / den
        agreement = max(0.0, 1.0 - math.sqrt(var) / 100.0)
    else:
        agreement = 0.5
    coverage = sum(COMPONENT_WEIGHTS[c.key] for c in avail)  # 0..1
    avg_conf = (sum(COMPONENT_WEIGHTS[c.key] * c.confidence for c in avail) / coverage) if coverage else 0.0
    confidence = 100.0 * (0.4 * agreement + 0.35 * avg_conf + 0.25 * coverage)
    if not has_price:
        confidence *= 0.7

    # Low conviction pulls the final score toward neutral (HOLD) rather than overstating it.
    final_score = _clamp(raw_score * (0.5 + 0.5 * min(1.0, confidence / 70.0)))
    verdict = _verdict_from_score(final_score)

    contributions = sorted(
        ((c, COMPONENT_WEIGHTS[c.key] * c.confidence * c.score / den if den else 0.0) for c in avail),
        key=lambda x: x[1],
    )
    reasons_for = [
        {"component": COMPONENT_LABELS[c.key], "impact": round(v, 1), "text": c.summary, "signals": c.signals}
        for c, v in reversed(contributions) if v > 1.0
    ][:4]
    reasons_against = [
        {"component": COMPONENT_LABELS[c.key], "impact": round(v, 1), "text": c.summary, "signals": c.signals}
        for c, v in contributions if v < -1.0
    ][:4]
    bullish = [COMPONENT_LABELS[c.key] for c in avail if c.score >= 15]
    bearish = [COMPONENT_LABELS[c.key] for c in avail if c.score <= -15]
    conflicts = []
    if bullish and bearish:
        conflicts.append(f"Bullish: {', '.join(bullish)}  vs  Bearish: {', '.join(bearish)}")

    risk = (analysis or {}).get("risk") or {}
    risk_plan = None
    if risk:
        risk_plan = {
            "risk_level": risk.get("risk_level"),
            "reference_price": risk.get("current_price"),
            "suggested_stop_loss": risk.get("suggested_stop_loss"),
            "target_1": risk.get("target_1"),
            "target_2": risk.get("target_2"),
            "risk_reward_ratio": risk.get("risk_reward_ratio"),
            "var_95_percent_1d": risk.get("var_95_percent_1d"),
            "note": "Levels are ATR-based and computed for the direction the AI model predicts.",
        }

    verdict_text = verdict.replace("_", " ")
    headline = (
        f"{verdict_text} - {symbol} scores {final_score:+.0f}/100 with {confidence:.0f}% confidence "
        f"across {len(avail)} of {len(components)} evidence sources."
    )
    if not has_price:
        headline += " (Live price unavailable - based on last available market data.)"

    return {
        **base,
        "status": "AVAILABLE",
        "verdict": verdict,
        "score": round(final_score, 1),
        "raw_score": round(raw_score, 1),
        "confidence": round(confidence, 0),
        "agreement": round(agreement, 2),
        "coverage": round(coverage, 2),
        "headline": headline,
        "reasons_for": reasons_for,
        "reasons_against": reasons_against,
        "conflicts": conflicts,
        "risk_plan": risk_plan,
    }
