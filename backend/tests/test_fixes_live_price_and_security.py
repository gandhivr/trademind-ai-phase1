"""Regression tests for the security fixes, live-price integrity fixes, backtest look-ahead
fix and the Unified Verdict Engine."""
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest
from httpx import AsyncClient

from app.ai_engine.backtesting.engine import BacktestEngine
from app.ai_engine.verdict_engine import build_verdict, score_news, score_ai_model
from app.services.market_data.calendar import IST
from app.services.market_data.providers.live_exchange_provider import LiveExchangeProvider
from app.services.news_service import NewsService, clean_company_name, score_headline


# ----------------------------------------------------------------- security
@pytest.mark.asyncio
async def test_password_reset_never_returns_token(client: AsyncClient):
    for email in ("admin@trademind.ai", "nobody-here@example.com"):
        resp = await client.post("/api/v1/auth/password-reset-request", json={"email": email})
        assert resp.status_code == 200
        body = resp.json()
        assert "token" not in str(body.get("detail") or "").lower()
        assert "ey" not in str(body.get("detail") or "")  # no JWT in the body
    # Same response for existing and non-existing accounts (no enumeration)
    a = await client.post("/api/v1/auth/password-reset-request", json={"email": "admin@trademind.ai"})
    b = await client.post("/api/v1/auth/password-reset-request", json={"email": "nobody-here@example.com"})
    assert a.json() == b.json()


def test_production_refuses_public_secret_key():
    from app.core.config import Settings, _DEV_SECRET_KEY

    with pytest.raises(Exception):
        Settings(ENVIRONMENT="production", SECRET_KEY=_DEV_SECRET_KEY, _env_file=None)
    with pytest.raises(Exception):
        Settings(ENVIRONMENT="production", SECRET_KEY="short", _env_file=None)
    ok = Settings(ENVIRONMENT="production", SECRET_KEY="x" * 48, _env_file=None)
    assert ok.SECRET_KEY == "x" * 48


def test_cors_never_falls_back_to_wildcard():
    from app.core.config import Settings

    s = Settings(CORS_ORIGINS="http://a.com, http://b.com", _env_file=None)
    assert s.CORS_ORIGINS == ["http://a.com", "http://b.com"]


# ----------------------------------------------------------- live price integrity
class _FakeResp:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, resp):
        self.resp = resp
        self.urls = []

    async def get(self, url, params=None):
        self.urls.append(url)
        return self.resp


def test_provider_never_fabricates_prices_on_failure():
    provider = LiveExchangeProvider()
    client = _FakeClient(_FakeResp(404))
    q = asyncio.run(provider._get_quote_with_client(client, "NSE", "DELISTEDXYZ"))
    assert q is None  # previously: synthetic sandbox price labelled LIVE


def test_provider_rejects_zero_price_and_uses_exchange_time():
    provider = LiveExchangeProvider()
    zero = {"chart": {"result": [{"meta": {"regularMarketPrice": 0.0}}]}}
    assert asyncio.run(provider._get_quote_with_client(_FakeClient(_FakeResp(200, zero)), "BSE", "536035")) is None

    trade_time = int((datetime.now(IST) - timedelta(minutes=10)).timestamp())
    ok = {"chart": {"result": [{"meta": {
        "regularMarketPrice": 3359.1, "chartPreviousClose": 3399.0, "regularMarketTime": trade_time,
    }}]}}
    q = asyncio.run(provider._get_quote_with_client(_FakeClient(_FakeResp(200, ok)), "NSE", "M&M"))
    assert q["last_price"] == Decimal("3359.10")
    assert q["change"] == Decimal("-39.90")
    assert int(q["timestamp"].timestamp()) == trade_time  # real trade time, not "now"
    assert q["bid_price"] is None and q["ask_price"] is None  # not fabricated


def test_provider_rejects_frozen_prices_but_keeps_thinly_traded_ones():
    """The feed's raw BSE scrip-code tickers froze on 2024-07-24 and kept returning those
    prices; a last trade over a year old must not be shown as a current price. A stock that
    simply hasn't traded for ~40 days keeps its genuine (dated) last price."""
    provider = LiveExchangeProvider()

    def meta(days_ago):
        ts = int((datetime.now(IST) - timedelta(days=days_ago)).timestamp())
        return {"chart": {"result": [{"meta": {"regularMarketPrice": 2505.3, "regularMarketTime": ts}}]}}

    frozen = asyncio.run(provider._get_quote_with_client(_FakeClient(_FakeResp(200, meta(868))), "BSE", "502216"))
    assert frozen is None
    illiquid = asyncio.run(provider._get_quote_with_client(_FakeClient(_FakeResp(200, meta(40))), "NSE", "ELCIDIN"))
    assert illiquid is not None and illiquid["last_price"] == Decimal("2505.30")
    # No trade time at all (BSE bonds): unknown age -> never stamped "now" and shown.
    no_time = {"chart": {"result": [{"meta": {"regularMarketPrice": 1111.0, "regularMarketTime": 0}}]}}
    assert asyncio.run(provider._get_quote_with_client(_FakeClient(_FakeResp(200, no_time)), "BSE", "961833")) is None


@pytest.mark.asyncio
async def test_db_fallback_never_resurfaces_year_old_quote(db_session):
    """A stored copy of a frozen price must not come back through the DB fallback."""
    from app.models.market_data import MarketQuote
    from app.models.stock import Stock
    from app.services.market_data.service import MarketDataService

    stock = Stock(symbol="502216", name="BOMBAY POTTERIES", exchange="BSE", is_active=True)
    db_session.add(stock)
    await db_session.flush()
    for days, price in ((868, "2505.30"),):
        db_session.add(MarketQuote(
            stock_id=stock.id, exchange="BSE", symbol="502216", provider="LIVE_EXCHANGE",
            last_price=Decimal(price), timestamp=datetime.now(IST) - timedelta(days=days),
            received_at=datetime.now(IST), data_status="HISTORICAL",
        ))
    await db_session.commit()

    class NoFeed:
        provider_name = "LIVE_EXCHANGE"

        async def get_quote(self, ex, sym):
            return None

    service = MarketDataService(db=db_session, provider=NoFeed())
    assert await service.get_quote("BSE", "502216") is None


def test_bse_master_security_ids_are_loaded(tmp_path):
    from app.services.stock_master.bse_adapter import BseMasterAdapter

    csv_file = tmp_path / "bse.csv"
    csv_file.write_text(
        "Security Code,Security Id,Security Name,Status,Group,Face Value,ISIN No,Industry,Instrument\n"
        "531119,ceenik,CEENIK EXPORTS (INDIA),Active,B,10,,Diversified,Equity\n"
        "500325,RELIANCE,RELIANCE INDUSTRIES,Active,A,10,INE002A01018,Diversified,Equity\n"
        "999999,123456,NUMERIC ID ONLY,Active,B,10,,Diversified,Equity\n",
        encoding="utf-8",
    )
    ids = BseMasterAdapter.load_security_ids(str(csv_file))
    assert ids == {"531119": "CEENIK", "500325": "RELIANCE"}  # numeric ids are not tickers
    assert BseMasterAdapter.load_security_ids(str(tmp_path / "missing.csv")) == {}


def test_bse_only_company_is_priced_by_its_bse_security_id(monkeypatch):
    """BSE-only companies have no ISIN, so no NSE symbol to borrow. The feed knows them only by
    their BSE Security Id (CEENIK.BO); the bare scrip code (531119.BO) is 404 or frozen in 2024."""
    monkeypatch.setattr(LiveExchangeProvider, "_bse_security_ids", {"599991": "ZZBSEONLY"})
    provider = LiveExchangeProvider()
    assert provider._format_ticker("BSE", "599991") == "ZZBSEONLY.BO"
    assert provider._format_ticker("BSE", "532540") == "TCS.BO"  # ISIN-matched path unchanged
    assert provider._format_ticker("BSE", "599992") == "599992.BO"  # unknown code: no guess


def test_bse_only_company_never_borrows_an_nse_chart(monkeypatch):
    """Thin BSE history falls back to the NSE chart only for the same company (same ISIN). A
    BSE-only Security Id may collide with an unrelated NSE symbol, so it must never borrow one."""
    monkeypatch.setattr(LiveExchangeProvider, "_bse_security_ids", {"599991": "ZZBSEONLY"})
    provider = LiveExchangeProvider()
    requested = []

    async def fake_fetch(client, ticker, params, retries=2):
        requested.append(ticker)
        return None

    monkeypatch.setattr(provider, "_fetch_chart", fake_fetch)
    now = datetime.now(IST)
    asyncio.run(provider.get_historical_candles("BSE", "599991", "1d", now - timedelta(days=30), now))
    assert requested == ["ZZBSEONLY.BO"]

    requested.clear()
    asyncio.run(provider.get_historical_candles("BSE", "532540", "1d", now - timedelta(days=30), now))
    assert requested == ["TCS.BO", "TCS.NS"]  # same-ISIN twin still used


def test_ticker_url_encodes_ampersand():
    provider = LiveExchangeProvider()
    assert provider._chart_url("M&M.NS").endswith("/M%26M.NS")
    assert provider._chart_url("^NSEI").endswith("/^NSEI")


@pytest.mark.asyncio
async def test_stock_search_has_no_seeded_prices(client: AsyncClient, monkeypatch):
    """When the live feed has no price, search must return last_price=None (N/A), never demo/seed prices."""
    from app.services.market_data.price_book import price_book
    import app.services.market_data.providers.live_exchange_provider as lep

    async def no_quotes(self, symbols):
        return {}

    price_book.clear()
    monkeypatch.setattr(lep.LiveExchangeProvider, "get_quotes", no_quotes)
    resp = await client.get("/api/v1/stocks/search?q=RELIANCE")
    assert resp.status_code == 200
    for item in resp.json()["data"]:
        assert item["last_price"] is None
        assert item["price_status"] == "UNAVAILABLE"


# ----------------------------------------------------------- backtest look-ahead
def test_signal_exit_executes_next_bar_open():
    """Exit signals computed on bar i's close must fill at bar i+1's open (not bar i's open)."""
    n = 140
    rng = np.random.default_rng(7)
    closes = 100 * np.cumprod(1 + rng.normal(0.001, 0.02, n))
    opens = np.r_[closes[0], closes[:-1]] * (1 + rng.normal(0, 0.004, n))
    highs = np.maximum(opens, closes) * 1.01
    lows = np.minimum(opens, closes) * 0.99
    df = pd.DataFrame({
        "timestamp": pd.date_range("2025-01-01", periods=n, freq="B"),
        "open": opens, "high": highs, "low": lows, "close": closes, "volume": 1_000_000,
    })
    res = BacktestEngine(strategy_name="EMA_CROSSOVER", stop_loss_pct=None, take_profit_pct=None).run(df)
    assert res["success"]
    from app.ai_engine.indicators import compute_ema

    e9 = compute_ema(df["close"], 9)
    e21 = compute_ema(df["close"], 21)
    cross_down = [
        i for i in range(1, n) if e9.iloc[i - 1] >= e21.iloc[i - 1] and e9.iloc[i] < e21.iloc[i]
    ]
    ts = df["timestamp"].astype(str).tolist()
    signal_exits = [t for t in res["trades"] if t["exit_reason"] == "SIGNAL_EXIT"]
    assert signal_exits, "expected at least one signal exit"
    for t in signal_exits:
        idx = ts.index(t["exit_date"])
        # The bearish crossover is only known at the CLOSE of bar idx-1 ...
        assert (idx - 1) in cross_down, "exit must follow a crossover on the PREVIOUS bar"
        assert idx not in cross_down or (idx - 1) in cross_down
        # ... so the fill is at bar idx's open.
        assert abs(t["exit_price"] - round(float(df["open"].iloc[idx]), 2)) < 0.011
        assert idx > ts.index(t["entry_date"])


# ----------------------------------------------------------------- news
def test_headline_sentiment_lexicon():
    s, pos, _ = score_headline("Cochin Shipyard bags order worth Rs 2,000 crore, shares surge")
    assert s > 0.3 and "bags order" in pos
    s, _, neg = score_headline("Company shares plunge after SEBI probe, auditor resigns")
    assert s < -0.3 and "probe" in neg
    s, _, _ = score_headline("Board meeting scheduled for Friday")
    assert s == 0.0
    s, _, _ = score_headline("Analysts say profit is not likely to surge this quarter")
    assert s <= 0.0  # negated positive
    assert clean_company_name("Reliance Industries Ltd") == "Reliance Industries"


def test_news_relevance_and_recency_weighting():
    from datetime import timezone
    now = datetime.now(timezone.utc)
    items = [
        {"title": "Reliance shares surge to record high", "url": "u1", "source": "A", "published_at": now - timedelta(hours=3)},
        {"title": "Reliance profit falls, shares slump", "url": "u2", "source": "B", "published_at": now - timedelta(days=10)},
        {"title": "Unrelated company wins order", "url": "u3", "source": "C", "published_at": now},
    ]
    res = NewsService._build_result(items, ["RELIANCE", "Reliance Industries", "Reliance"], 25)
    assert res["article_count"] == 2  # unrelated headline filtered out
    assert res["sentiment_score"] > 0  # recent bullish outweighs 10-day-old bearish


# ----------------------------------------------------------------- verdict engine
def _history(n=300, drift=0.001):
    rng = np.random.default_rng(1)
    closes = 500 * np.cumprod(1 + rng.normal(drift, 0.012, n))
    return pd.DataFrame({
        "timestamp": pd.date_range("2025-01-01", periods=n, freq="B"),
        "open": closes, "high": closes * 1.01, "low": closes * 0.99, "close": closes, "volume": 1_000_000,
    })


def _analysis(p_up, p_down, trend, mom):
    return {
        "status": "AVAILABLE",
        "prediction": {"direction": "UP" if p_up > p_down else "DOWN", "horizon": "5d",
                       "probabilities": {"up": p_up, "down": p_down, "sideways": 1 - p_up - p_down},
                       "confidence": 0.7, "expected_change_percent": 1.2},
        "signal_data": {"trend_score": trend, "momentum_score": mom, "volume_score": 5, "key_drivers": []},
        "indicators": {"trend": {"adx": 30}, "momentum": {"rsi_14": 58}},
        "risk": {"risk_level": "MEDIUM", "current_price": 520, "suggested_stop_loss": 500,
                 "target_1": 540, "target_2": 560, "risk_reward_ratio": 1.0},
    }


def test_verdict_bullish_when_evidence_agrees():
    v = build_verdict(
        symbol="X", exchange="NSE", company_name="X Ltd", quote={"last_price": 520},
        analysis=_analysis(0.65, 0.15, 30, 30), history_df=_history(drift=0.002), backtest=None,
        news={"status": "AVAILABLE", "article_count": 8, "sentiment_score": 0.5,
              "counts": {"bullish": 6, "bearish": 1, "neutral": 1}, "articles": []},
        market_regime={"regime": "BULLISH_TREND", "trend_direction": "BULLISH", "volatility_state": "NORMAL", "confidence": 0.8},
    )
    assert v["status"] == "AVAILABLE"
    assert v["verdict"] in ("BUY", "STRONG_BUY")
    assert v["reasons_for"] and v["risk_plan"]["suggested_stop_loss"] == 500


def test_verdict_bearish_when_evidence_agrees():
    v = build_verdict(
        symbol="X", exchange="NSE", company_name="X", quote={"last_price": 400},
        analysis=_analysis(0.1, 0.7, -30, -30), history_df=_history(drift=-0.002), backtest=None,
        news={"status": "AVAILABLE", "article_count": 8, "sentiment_score": -0.6,
              "counts": {"bullish": 0, "bearish": 7, "neutral": 1}, "articles": []},
        market_regime={"regime": "BEARISH_TREND", "trend_direction": "BEARISH", "volatility_state": "HIGH", "confidence": 0.8},
    )
    assert v["verdict"] in ("SELL", "STRONG_SELL")


def test_verdict_conflict_lowers_conviction():
    v = build_verdict(
        symbol="X", exchange="NSE", company_name="X", quote={"last_price": 400},
        analysis=_analysis(0.7, 0.1, 30, 30), history_df=_history(drift=0.0), backtest=None,
        news={"status": "AVAILABLE", "article_count": 10, "sentiment_score": -0.9,
              "counts": {"bullish": 0, "bearish": 9, "neutral": 1}, "articles": []},
        market_regime={"regime": "BEARISH_TREND", "trend_direction": "BEARISH", "volatility_state": "HIGH", "confidence": 0.9},
    )
    assert v["conflicts"], "conflicting sources must be reported"
    assert v["verdict"] != "STRONG_BUY"


def test_verdict_refuses_without_enough_data():
    v = build_verdict(symbol="X", exchange="NSE", company_name=None, quote=None, analysis=None,
                      history_df=_history(n=10), backtest=None, news=None, market_regime=None)
    assert v["status"] == "INSUFFICIENT_DATA" and v["verdict"] == "NO_VERDICT"


def test_component_scores_handle_missing_inputs():
    assert score_ai_model(None).score is None
    assert score_news(None).score is None
    assert score_news({"status": "NO_RECENT_NEWS", "article_count": 0}).score == 0.0
