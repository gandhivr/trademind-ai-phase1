"""Live Price Agent: shared sweep, tick validation, last-good fallback, live candle overlay."""
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

import app.services.market_data.factory as factory_module
import app.services.market_data.live_price_agent as agent_module
from app.schemas.market_data import CandleResponse, HistoricalCandlesResponse, QuoteResponse
from app.services.market_data.calendar import IST
from app.services.market_data.live_price_agent import LivePriceAgent, live_price_agent
from app.services.market_data.price_book import price_book
from app.services.market_data.service import MarketDataService


class FakeFeed:
    """Stand-in for the exchange feed. ``prices`` maps 'EX:SYM' -> price (None = feed has nothing)."""

    provider_name = "LIVE_EXCHANGE"

    def __init__(self, prices=None, fail=False):
        self.prices = prices or {}
        self.fail = fail
        self.calls = 0

    def _raw(self, ex, sym, price):
        return {
            "exchange": ex, "symbol": sym, "last_price": Decimal(str(price)),
            "previous_close": Decimal("100"), "high_price": Decimal(str(max(price, 100))),
            "low_price": Decimal(str(min(price, 100))), "open_price": Decimal("100"),
            "volume": 1000, "timestamp": datetime.now(IST), "provider": self.provider_name,
        }

    async def get_quotes(self, pairs):
        self.calls += 1
        if self.fail:
            raise RuntimeError("feed throttled")
        out = {}
        for ex, sym in pairs:
            p = self.prices.get(f"{ex}:{sym}")
            if p:
                out[f"{ex}:{sym}"] = self._raw(ex, sym, p)
        return out

    async def get_quote(self, ex, sym):
        if self.fail:
            return None
        p = self.prices.get(f"{ex}:{sym}")
        return self._raw(ex, sym, p) if p else None


def _quote(sym, price, ts=None, ex="NSE"):
    return QuoteResponse(
        symbol=sym, exchange=ex, last_price=Decimal(str(price)), previous_close=Decimal("100"),
        timestamp=ts or datetime.now(IST), data_status="LIVE", provider="LIVE_EXCHANGE",
    )


@pytest.fixture
def market_open(monkeypatch):
    monkeypatch.setattr(agent_module, "is_market_open", lambda *a, **k: True)


@pytest.mark.asyncio
async def test_sweep_is_shared_and_keeps_last_good_price_through_feed_outage(monkeypatch, market_open):
    feed = FakeFeed({"NSE:AGENTA": 250.5, "NSE:AGENTB": 99.1})
    monkeypatch.setattr(factory_module, "get_market_data_provider", lambda: feed)

    res = await live_price_agent.sweep([("NSE", "AGENTA"), ("NSE", "AGENTB")])
    assert res == {"requested": 2, "ok": 2}
    assert feed.calls == 1  # ONE feed call for all symbols
    assert live_price_agent.get("NSE", "AGENTA").last_price == Decimal("250.5")
    assert price_book.get_price("NSE", "AGENTA") == Decimal("250.5")

    # Feed goes down: the agent must keep the last GOOD price, never blank it / show 0.
    feed.fail = True
    res = await live_price_agent.sweep([("NSE", "AGENTA"), ("NSE", "AGENTB")])
    assert res["ok"] == 0
    held = live_price_agent.get("NSE", "AGENTA")
    assert held is not None and held.last_price == Decimal("250.5")
    assert live_price_agent.status()["consecutive_failures"] == 1


@pytest.mark.asyncio
async def test_batch_endpoint_serves_last_good_instead_of_unavailable(market_open):
    """Regression: a feed hiccup used to turn the WHOLE batch into UNAVAILABLE (N/A everywhere)."""
    live_price_agent.ingest(_quote("AGENTC", 512.25))
    live_price_agent._fetched_at[("NSE", "AGENTC")] = 0  # not fresh -> service must re-fetch
    service = MarketDataService(db=None, provider=FakeFeed(fail=True))

    batch = await service.get_quotes(["NSE:AGENTC", "NSE:NEVERPRICED"])
    assert batch.quotes["NSE:AGENTC"].last_price == Decimal("512.25")
    assert batch.quotes["NSE:AGENTC"].data_status in ("LIVE", "DELAYED")
    # A symbol that never had a genuine price is still honestly UNAVAILABLE (no fabrication).
    assert batch.quotes["NSE:NEVERPRICED"].data_status == "UNAVAILABLE"


@pytest.mark.asyncio
async def test_fresh_agent_tick_is_served_without_hitting_the_feed(market_open):
    live_price_agent.ingest(_quote("AGENTD", 77.7))
    feed = FakeFeed({"NSE:AGENTD": 1.0})
    service = MarketDataService(db=None, provider=feed)
    batch = await service.get_quotes(["NSE:AGENTD"])
    assert batch.quotes["NSE:AGENTD"].last_price == Decimal("77.7")
    assert feed.calls == 0


@pytest.mark.asyncio
async def test_concurrent_requests_for_same_symbols_share_one_feed_call(market_open):
    """Regression: 40 widgets/users asking at once used to make 40 feed calls -> throttling."""
    import asyncio

    class SlowFeed(FakeFeed):
        async def get_quotes(self, pairs):
            await asyncio.sleep(0.05)
            return await super().get_quotes(pairs)

    feed = SlowFeed({"NSE:AGENTL": 10.5, "NSE:AGENTM": 20.5})
    service = MarketDataService(db=None, provider=feed)
    results = await asyncio.gather(*(service.get_quotes(["NSE:AGENTL", "NSE:AGENTM"]) for _ in range(40)))
    assert feed.calls == 1
    assert all(r.quotes["NSE:AGENTL"].last_price == Decimal("10.5") for r in results)


def test_unconfirmed_price_jump_is_held_until_confirmed(market_open):
    assert live_price_agent.ingest(_quote("AGENTE", 100))
    # +50% in one tick: held (bad print / wrong instrument protection)
    assert live_price_agent.ingest(_quote("AGENTE", 150)) is False
    assert live_price_agent.get("NSE", "AGENTE").last_price == Decimal("100")
    assert price_book.get_price("NSE", "AGENTE") == Decimal("100")
    # Next sweep confirms the new level (within 2%) -> accepted
    assert live_price_agent.ingest(_quote("AGENTE", 151))
    assert live_price_agent.get("NSE", "AGENTE").last_price == Decimal("151")


def test_indices_are_exempt_from_jump_guard(market_open):
    live_price_agent.ingest(_quote("NIFTY 50", 20000))
    assert live_price_agent.ingest(_quote("NIFTY 50", 26000))


def test_out_of_order_tick_is_ignored(market_open):
    now = datetime.now(IST)
    live_price_agent.ingest(_quote("AGENTF", 200, ts=now))
    assert live_price_agent.ingest(_quote("AGENTF", 190, ts=now - timedelta(minutes=2))) is False
    assert live_price_agent.get("NSE", "AGENTF").last_price == Decimal("200")


def test_zero_or_unavailable_quotes_never_enter_the_agent(market_open):
    assert live_price_agent.ingest(_quote("AGENTG", 0)) is False
    q = _quote("AGENTG", 10).model_copy(update={"data_status": "UNAVAILABLE"})
    assert live_price_agent.ingest(q) is False
    assert live_price_agent.get("NSE", "AGENTG") is None


def test_status_is_relabelled_from_exchange_timestamp(monkeypatch):
    old = datetime.now(IST) - timedelta(minutes=10)
    monkeypatch.setattr(agent_module, "is_market_open", lambda *a, **k: True)
    live_price_agent.ingest(_quote("AGENTH", 50, ts=old))
    assert live_price_agent.get("NSE", "AGENTH").data_status == "DELAYED"
    monkeypatch.setattr(agent_module, "is_market_open", lambda *a, **k: False)
    assert live_price_agent.get("NSE", "AGENTH").data_status == "HISTORICAL"


@pytest.mark.asyncio
async def test_subscribers_only_receive_their_own_symbols(market_open):
    sub = live_price_agent.subscribe([("NSE", "AGENTI")])
    try:
        live_price_agent.ingest(_quote("AGENTJ", 10))
        assert sub.queue.empty()
        live_price_agent.ingest(_quote("AGENTI", 42))
        batch = sub.queue.get_nowait()
        assert [t["symbol"] for t in batch] == ["AGENTI"]
        assert Decimal(str(batch[0]["last_price"])) == Decimal("42")
    finally:
        live_price_agent.unsubscribe(sub)


def test_backoff_on_failing_feed_never_speeds_up_sweeps(monkeypatch):
    agent = LivePriceAgent()
    monkeypatch.setattr(agent_module, "is_market_open", lambda *a, **k: True)
    assert agent.next_delay() == agent.OPEN_INTERVAL_SECONDS
    agent._consecutive_failures = 3
    assert agent.next_delay() == agent.OPEN_INTERVAL_SECONDS * 8
    monkeypatch.setattr(agent_module, "is_market_open", lambda *a, **k: False)
    assert agent.next_delay() >= agent.CLOSED_INTERVAL_SECONDS


def _candles(last_day_offset=0, close=100):
    today = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    bars = []
    for i, d in enumerate([today - timedelta(days=2), today - timedelta(days=1 - last_day_offset)]):
        bars.append(CandleResponse(timestamp=d, open=Decimal("98"), high=Decimal("101"), low=Decimal("97"),
                                   close=Decimal(str(close if i else 99)), volume=10, data_status="HISTORICAL"))
    return HistoricalCandlesResponse(symbol="AGENTK", exchange="NSE", interval="1d", count=2, candles=bars,
                                     data_status="HISTORICAL")


def test_live_price_updates_todays_daily_candle_only(market_open):
    resp = _candles(last_day_offset=1)  # last bar is TODAY
    live_price_agent.ingest(_quote("AGENTK", 103.5))
    out = MarketDataService._overlay_live_bar(resp)
    last = out.candles[-1]
    assert last.close == Decimal("103.5") and last.high == Decimal("103.5") and last.low == Decimal("97")
    assert out.candles[0] == resp.candles[0]  # history untouched

    stale = _candles(last_day_offset=0)  # last bar is YESTERDAY -> nothing patched/appended
    out2 = MarketDataService._overlay_live_bar(stale)
    assert out2.candles == stale.candles
