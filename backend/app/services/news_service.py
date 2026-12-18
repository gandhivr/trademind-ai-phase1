"""News Intelligence Service.

Fetches REAL recent news headlines for Indian stocks and the overall market from the public
Google News RSS feed and scores their sentiment with a finance-specific lexicon.

Design notes
  * No API key needed; results are cached (15 min) to stay polite and fast.
  * Only headlines that actually mention the company/symbol are kept (relevance filter).
  * Sentiment is a transparent lexicon score (every headline shows its matched terms), not
    a black box. It is recency-weighted: today's news counts more than last week's.
  * On any network failure the service returns an empty, clearly-labelled result - it never
    fabricates news.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import logging
import math
import re
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

import httpx

from app.core.redis import cache_service

logger = logging.getLogger(__name__)

GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"
NEWS_CACHE_TTL = 15 * 60
NEWS_LOOKBACK_DAYS = 14
HTTP_TIMEOUT = 8.0
# Recency half-life for sentiment weighting (days).
RECENCY_HALF_LIFE_DAYS = 3.0

# --------------------------------------------------------------------------- lexicon
# Multi-word phrases are matched first. Weights reflect typical market impact.
POSITIVE_TERMS: Dict[str, float] = {
    "record high": 2.0, "all-time high": 2.0, "52-week high": 1.5, "beats estimates": 2.0,
    "beat estimates": 2.0, "profit rises": 2.0, "profit jumps": 2.0, "profit surges": 2.0,
    "net profit up": 2.0, "revenue rises": 1.5, "strong results": 2.0, "robust": 1.0,
    "upgrade": 1.5, "upgraded": 1.5, "buy rating": 1.5, "target raised": 1.5,
    "raises target": 1.5, "outperform": 1.5, "overweight": 1.0, "bags order": 2.0,
    "wins order": 2.0, "order win": 2.0, "new order": 1.5, "contract win": 2.0,
    "bonus issue": 1.0, "dividend": 0.8, "buyback": 1.5, "approval": 1.0, "approved": 1.0,
    "expansion": 1.0, "acquires": 0.8, "partnership": 0.8, "surge": 1.5, "surges": 1.5,
    "soar": 1.5, "soars": 1.5, "jump": 1.2, "jumps": 1.2, "rally": 1.2, "rallies": 1.2,
    "gain": 0.8, "gains": 0.8, "rises": 0.8, "climbs": 0.8, "advances": 0.8, "up ": 0.3,
    "bullish": 1.5, "strong demand": 1.5, "growth": 0.8, "margin expansion": 1.5,
    "debt-free": 1.0, "rating upgrade": 2.0, "positive": 0.8, "recovery": 0.8,
}
NEGATIVE_TERMS: Dict[str, float] = {
    "52-week low": 1.5, "misses estimates": 2.0, "missed estimates": 2.0, "profit falls": 2.0,
    "profit drops": 2.0, "profit declines": 2.0, "loss widens": 2.0, "net loss": 1.5,
    "revenue falls": 1.5, "weak results": 2.0, "downgrade": 1.5, "downgraded": 1.5,
    "sell rating": 1.5, "target cut": 1.5, "cuts target": 1.5, "underperform": 1.5,
    "underweight": 1.0, "probe": 1.5, "raid": 2.0, "fraud": 2.5, "scam": 2.5,
    "penalty": 1.5, "fine": 0.8, "lawsuit": 1.5, "default": 2.0, "resigns": 1.2,
    "resignation": 1.2, "pledge": 1.0, "insolvency": 2.5, "bankruptcy": 2.5,
    "plunge": 1.8, "plunges": 1.8, "crash": 2.0, "crashes": 2.0, "slump": 1.5,
    "slumps": 1.5, "tumble": 1.5, "tumbles": 1.5, "sink": 1.2, "sinks": 1.2, "falls": 0.8,
    "fall": 0.8, "drops": 0.8, "declines": 0.8, "slips": 0.6, "down ": 0.3, "bearish": 1.5,
    "weak": 0.8, "concern": 0.8, "concerns": 0.8, "warning": 1.0, "selloff": 1.5,
    "sell-off": 1.5, "margin pressure": 1.5, "rating downgrade": 2.0, "negative": 0.8,
    "sebi notice": 1.5, "show cause": 1.5, "outflow": 0.8,
}
NEGATIONS = ("not ", "no ", "fails to ", "unlikely to ", "despite ")

_COMPANY_SUFFIXES = re.compile(
    r"\b(limited|ltd\.?|ltd|inc\.?|corporation|corp\.?|company|co\.?|the|india|\(.*?\))\b",
    re.IGNORECASE,
)


def clean_company_name(name: str) -> str:
    """'Reliance Industries Ltd' -> 'Reliance Industries'."""
    cleaned = _COMPANY_SUFFIXES.sub(" ", name or "")
    cleaned = re.sub(r"[^A-Za-z0-9&\-\. ]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def score_headline(text: str) -> Tuple[float, List[str], List[str]]:
    """Returns (score in [-1, 1], positive matches, negative matches)."""
    t = f" {text.lower()} "
    pos_hits: List[str] = []
    neg_hits: List[str] = []
    pos = 0.0
    neg = 0.0
    consumed = t
    for lexicon, is_pos in ((POSITIVE_TERMS, True), (NEGATIVE_TERMS, False)):
        for term in sorted(lexicon, key=len, reverse=True):
            idx = consumed.find(term)
            if idx < 0:
                continue
            window = consumed[max(0, idx - 14): idx]
            negated = any(n in window for n in NEGATIONS)
            weight = lexicon[term]
            # A negated positive counts as (weaker) negative and vice versa.
            if is_pos != negated:
                pos += weight if not negated else weight * 0.6
                pos_hits.append(term.strip())
            else:
                neg += weight if not negated else weight * 0.6
                neg_hits.append(term.strip())
            consumed = consumed.replace(term, " " * len(term))  # avoid double counting
    total = pos + neg
    if total == 0:
        return 0.0, [], []
    # Net polarity, damped for single weak words.
    polarity = (pos - neg) / total
    strength = min(1.0, total / 2.5)
    return round(polarity * strength, 3), pos_hits, neg_hits


def _label(score: float) -> str:
    if score >= 0.15:
        return "BULLISH"
    if score <= -0.15:
        return "BEARISH"
    return "NEUTRAL"


class NewsService:
    """Real news fetch + transparent sentiment scoring."""

    @staticmethod
    async def _fetch_rss(query: str) -> List[Dict[str, Any]]:
        params = {"q": f"{query} when:{NEWS_LOOKBACK_DAYS}d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}
        headers = {"User-Agent": "Mozilla/5.0 (compatible; TradeMindAI/1.0)"}
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT, headers=headers, follow_redirects=True) as client:
            resp = await client.get(GOOGLE_NEWS_RSS, params=params)
            resp.raise_for_status()
        root = ET.fromstring(resp.text)
        items: List[Dict[str, Any]] = []
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            if not title:
                continue
            src_el = it.find("source")
            source = (src_el.text or "").strip() if src_el is not None and src_el.text else ""
            # Google appends " - Source" to titles; strip it for scoring/display.
            if source and title.endswith(f" - {source}"):
                title = title[: -len(f" - {source}")].strip()
            published: Optional[datetime] = None
            pub_raw = it.findtext("pubDate")
            if pub_raw:
                try:
                    published = parsedate_to_datetime(pub_raw)
                    if published.tzinfo is None:
                        published = published.replace(tzinfo=timezone.utc)
                except (TypeError, ValueError):
                    published = None
            items.append({
                "title": title,
                "url": it.findtext("link") or "",
                "source": source or "Unknown",
                "published_at": published,
            })
        return items

    @staticmethod
    def _build_result(items: List[Dict[str, Any]], relevance_terms: List[str], limit: int) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        terms = [t.lower() for t in relevance_terms if t and len(t) >= 2]
        seen = set()
        articles: List[Dict[str, Any]] = []
        for it in items:
            title = it["title"]
            low = title.lower()
            if terms and not any(re.search(rf"\b{re.escape(t)}\b", low) for t in terms):
                continue  # not about this company
            key = hashlib.md5(re.sub(r"\W+", "", low)[:80].encode()).hexdigest()
            if key in seen:
                continue  # duplicate syndicated headline
            seen.add(key)
            score, pos_hits, neg_hits = score_headline(title)
            pub = it.get("published_at")
            age_days = max(0.0, (now - pub).total_seconds() / 86400.0) if pub else NEWS_LOOKBACK_DAYS
            articles.append({
                "title": title,
                "url": it["url"],
                "source": it["source"],
                "published_at": pub.isoformat() if pub else None,
                "age_days": round(age_days, 2),
                "sentiment": _label(score),
                "sentiment_score": score,
                "matched_positive": pos_hits,
                "matched_negative": neg_hits,
            })
        articles.sort(key=lambda a: a["age_days"])
        articles = articles[: max(limit, 1)]

        # Recency-weighted aggregate over headlines that carry an opinion.
        num = 0.0
        den = 0.0
        for a in articles:
            w = math.pow(0.5, a["age_days"] / RECENCY_HALF_LIFE_DAYS)
            if a["sentiment_score"] != 0:
                num += w * a["sentiment_score"]
                den += w
        aggregate = (num / den) if den > 0 else 0.0
        counts = {
            "bullish": sum(1 for a in articles if a["sentiment"] == "BULLISH"),
            "bearish": sum(1 for a in articles if a["sentiment"] == "BEARISH"),
            "neutral": sum(1 for a in articles if a["sentiment"] == "NEUTRAL"),
        }
        return {
            "status": "AVAILABLE" if articles else "NO_RECENT_NEWS",
            "article_count": len(articles),
            "sentiment_score": round(aggregate, 3),  # -1 .. +1
            "sentiment": _label(aggregate),
            "counts": counts,
            "articles": articles,
            "lookback_days": NEWS_LOOKBACK_DAYS,
            "source": "Google News RSS (public headlines); sentiment = TradeMind finance lexicon",
            "fetched_at": now.isoformat(),
        }

    @classmethod
    async def get_stock_news(
        cls, symbol: str, company_name: Optional[str] = None, limit: int = 25
    ) -> Dict[str, Any]:
        sym = symbol.upper().strip()
        cname = clean_company_name(company_name or "")
        cache_key = f"news:stock:{sym}:{cname.lower()}"
        cached = await cache_service.get(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                pass

        query_name = f'"{cname}"' if cname else sym
        query = f"{query_name} share OR stock OR {sym}"
        relevance = [sym] if not sym.isdigit() else []
        if cname:
            relevance.append(cname)
            first = cname.split(" ")[0]
            if len(first) >= 4:
                relevance.append(first)
        try:
            items = await cls._fetch_rss(query)
            result = cls._build_result(items, relevance, limit)
        except Exception as e:
            logger.info("News fetch failed for %s: %s", sym, e)
            return {
                "status": "UNAVAILABLE",
                "article_count": 0,
                "sentiment_score": 0.0,
                "sentiment": "NEUTRAL",
                "counts": {"bullish": 0, "bearish": 0, "neutral": 0},
                "articles": [],
                "lookback_days": NEWS_LOOKBACK_DAYS,
                "source": "Google News RSS",
                "error": "News feed unreachable",
            }
        result.update({"symbol": sym, "company_name": cname or None})
        await cache_service.set(cache_key, json.dumps(result, default=str), NEWS_CACHE_TTL)
        return result

    @classmethod
    async def get_market_news(cls, limit: int = 40) -> Dict[str, Any]:
        cache_key = "news:market:india"
        cached = await cache_service.get(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                pass
        queries = ["Sensex Nifty stock market", "RBI policy India economy", "NSE BSE stocks results"]
        try:
            batches = await asyncio.gather(*(cls._fetch_rss(q) for q in queries), return_exceptions=True)
            items: List[Dict[str, Any]] = []
            for b in batches:
                if isinstance(b, list):
                    items.extend(b)
            if not items:
                raise RuntimeError("no items")
            result = cls._build_result(items, [], limit)
        except Exception as e:
            logger.info("Market news fetch failed: %s", e)
            return {
                "status": "UNAVAILABLE",
                "article_count": 0,
                "sentiment_score": 0.0,
                "sentiment": "NEUTRAL",
                "counts": {"bullish": 0, "bearish": 0, "neutral": 0},
                "articles": [],
                "error": "News feed unreachable",
            }
        await cache_service.set(cache_key, json.dumps(result, default=str), NEWS_CACHE_TTL)
        return result
