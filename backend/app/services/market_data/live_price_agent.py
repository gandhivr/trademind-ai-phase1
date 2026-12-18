"""Live Price Agent - the single, always-on owner of "what does this stock trade at right now".

Why it exists
-------------
Before the agent, every HTTP request fetched prices from the exchange feed on demand. With
several pages/widgets/users open that meant many duplicate feed calls; the feed then throttled
us, and the batch endpoint answered "UNAVAILABLE" (shown as N/A) for every stock even though a
perfectly good price had been fetched seconds earlier. Pages that used the single-quote
endpoint kept working, pages using the batch endpoint did not -> "works in some places only".

What it does
------------
* Tracks interest: every symbol any page/user asks for (expires after HOT_TTL of no interest),
  plus pinned symbols: the major indices and every symbol in a watchlist, portfolio or alert.
* Sweeps the feed ONCE for all of them on a market-aware cadence (fast while NSE/BSE is open,
  slow when closed), regardless of how many clients are connected.
* Validates every tick before accepting it:
    - must be a genuine positive price (provider + quality engine rules),
    - out-of-order ticks (older exchange timestamp than what we hold) are ignored,
    - a jump of more than MAX_JUMP_PCT vs the last accepted price is held until the next sweep
      confirms it (protects against a bad print / wrong-instrument response).
* Keeps the LAST GOOD price when the feed hiccups - re-labelled honestly (DELAYED during market
  hours, HISTORICAL when closed) - instead of replacing it with N/A.
* Backs off exponentially when a whole sweep fails (feed throttling / outage).
* Pushes changed ticks to Server-Sent-Event subscribers (``/market/stream``).

It never fabricates a price. No price -> no tick -> the UI shows N/A.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
import logging
import time
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from app.services.market_data.calendar import IST, get_market_session, is_market_open, to_ist
from app.services.market_data.price_book import price_book

logger = logging.getLogger(__name__)

Key = Tuple[str, str]  # (EXCHANGE, SYMBOL)

INDEX_KEYS: List[Key] = [("NSE", "NIFTY 50"), ("NSE", "NIFTY BANK"), ("BSE", "SENSEX"), ("NSE", "INDIA VIX")]


def _norm(exchange: str, symbol: str) -> Key:
    return (str(exchange or "NSE").upper().strip(), str(symbol or "").upper().strip())


def key_str(key: Key) -> str:
    return f"{key[0]}:{key[1]}"


def parse_keys(symbols: Iterable[str], default_exchange: str = "NSE") -> List[Key]:
    """'NSE:RELIANCE' / 'RELIANCE' -> [('NSE','RELIANCE')] (deduplicated, order kept)."""
    out: List[Key] = []
    seen: Set[Key] = set()
    for s in symbols:
        s = (s or "").strip()
        if not s:
            continue
        ex, sym = s.split(":", 1) if ":" in s else (default_exchange, s)
        k = _norm(ex, sym)
        if k[1] and k not in seen:
            seen.add(k)
            out.append(k)
    return out


def live_status(ts: Optional[datetime], market_open: Optional[bool] = None) -> str:
    """Honest freshness label from the EXCHANGE trade timestamp (not from when we fetched it)."""
    if market_open is None:
        market_open = is_market_open()
    if not market_open:
        return "HISTORICAL"
    if ts is None:
        return "DELAYED"
    age = (datetime.now(IST) - to_ist(ts)).total_seconds()
    return "LIVE" if age <= LivePriceAgent.LIVE_MAX_AGE_SECONDS else "DELAYED"


@dataclass
class _Subscriber:
    keys: Set[Key]
    queue: "asyncio.Queue[List[Dict[str, Any]]]" = field(default_factory=lambda: asyncio.Queue(maxsize=20))


class LivePriceAgent:
    # Cadence
    OPEN_INTERVAL_SECONDS = 5.0
    CLOSED_INTERVAL_SECONDS = 300.0
    MAX_BACKOFF_SECONDS = 120.0
    # Interest
    HOT_TTL_SECONDS = 300.0
    PIN_REFRESH_SECONDS = 600.0
    MAX_SWEEP_SYMBOLS = 600
    # Validation
    MAX_JUMP_PCT = Decimal("20")
    CONFIRM_TOLERANCE_PCT = Decimal("2")
    LIVE_MAX_AGE_SECONDS = 60.0
    # A sweep result younger than this is served directly by the quote endpoints.
    FRESH_FOR_SERVING_OPEN = 15.0
    FRESH_FOR_SERVING_CLOSED = 600.0

    def __init__(self) -> None:
        self._interest: Dict[Key, float] = {}
        self._pinned: Set[Key] = set(INDEX_KEYS)
        self._pins_loaded_at = 0.0
        self._latest: Dict[Key, Any] = {}  # Key -> QuoteResponse (last accepted genuine tick)
        self._fetched_at: Dict[Key, float] = {}  # Key -> wall time the tick was confirmed by the feed
        self._pending_jump: Dict[Key, Decimal] = {}
        self._inflight: Dict[Key, asyncio.Future] = {}
        self._subscribers: List[_Subscriber] = []
        self._task: Optional[asyncio.Task] = None
        self._wake = asyncio.Event()
        self._stopping = False
        self._consecutive_failures = 0
        self.stats: Dict[str, Any] = {
            "sweeps": 0,
            "last_sweep_at": None,
            "last_sweep_ms": None,
            "last_sweep_symbols": 0,
            "last_sweep_ok": 0,
            "ticks_accepted": 0,
            "ticks_rejected_jump": 0,
            "ticks_ignored_out_of_order": 0,
            "feed_failures": 0,
            "last_error": None,
        }

    # ------------------------------------------------------------------ interest
    def touch(self, keys: Iterable[Key]) -> None:
        """Register interest in symbols (they will be kept live for HOT_TTL_SECONDS)."""
        now = time.time()
        new = False
        for ex, sym in keys:
            k = _norm(ex, sym)
            if not k[1]:
                continue
            if k not in self._interest and k not in self._pinned:
                new = True
            self._interest[k] = now
        if new:
            self._wake.set()

    def tracked_keys(self) -> List[Key]:
        now = time.time()
        for k, t in list(self._interest.items()):
            if now - t > self.HOT_TTL_SECONDS:
                del self._interest[k]
        keys = list(self._pinned) + [k for k in self._interest if k not in self._pinned]
        return keys[: self.MAX_SWEEP_SYMBOLS]

    async def _refresh_pins(self) -> None:
        """Pin every symbol held in a watchlist, portfolio or active alert (kept live always)."""
        if time.time() - self._pins_loaded_at < self.PIN_REFRESH_SECONDS:
            return
        self._pins_loaded_at = time.time()
        pins: Set[Key] = set(INDEX_KEYS)
        try:
            from sqlalchemy import select
            from app.db.session import AsyncSessionLocal
            from app.models.alert import UserAlert
            from app.models.portfolio import Holding
            from app.models.stock import Stock
            from app.models.watchlist import WatchlistItem

            async with AsyncSessionLocal() as db:
                for model in (WatchlistItem, Holding):
                    rows = await db.execute(
                        select(Stock.exchange, Stock.symbol).join(model, model.stock_id == Stock.id).distinct()
                    )
                    pins.update(_norm(ex, sym) for ex, sym in rows.all())
                rows = await db.execute(
                    select(UserAlert.exchange, UserAlert.symbol)
                    .where(UserAlert.status == "ACTIVE", UserAlert.symbol.is_not(None))
                    .distinct()
                )
                pins.update(_norm(ex or "NSE", sym) for ex, sym in rows.all())
        except Exception as e:  # pragma: no cover - pins are an optimisation only
            logger.info("LivePriceAgent could not load pinned symbols: %s", e)
        self._pinned = pins

    # ------------------------------------------------------------------ reading
    def get(self, exchange: str, symbol: str, max_age: Optional[float] = None):
        """Latest accepted genuine quote, re-labelled for freshness. ``max_age`` (seconds since
        the feed last confirmed it) filters out entries that should be re-fetched."""
        k = _norm(exchange, symbol)
        q = self._latest.get(k)
        if q is None:
            return None
        if max_age is not None and time.time() - self._fetched_at.get(k, 0) > max_age:
            return None
        status = live_status(q.timestamp)
        return q if q.data_status == status else q.model_copy(update={"data_status": status})

    def get_fresh(self, exchange: str, symbol: str):
        max_age = self.FRESH_FOR_SERVING_OPEN if is_market_open() else self.FRESH_FOR_SERVING_CLOSED
        return self.get(exchange, symbol, max_age=max_age)

    # ------------------------------------------------------------------ ingest
    def ingest(self, quote, *, from_sweep: bool = False) -> bool:
        """Accept a validated QuoteResponse into the agent. Returns True if it changed the price
        or timestamp (i.e. subscribers should be told)."""
        if quote is None or quote.data_status == "UNAVAILABLE":
            return False
        try:
            price = Decimal(str(quote.last_price))
        except Exception:
            return False
        if price <= 0:
            return False
        k = _norm(quote.exchange, quote.symbol)
        prev = self._latest.get(k)

        if prev is not None:
            # 1. Out-of-order: never replace a newer exchange print with an older one.
            if prev.timestamp and quote.timestamp and to_ist(quote.timestamp) < to_ist(prev.timestamp):
                self.stats["ticks_ignored_out_of_order"] += 1
                self._fetched_at[k] = time.time()  # feed is alive, our tick is still the newest
                return False
            # 2. Jump guard (indices exempt - they cannot be "wrong instrument").
            prev_price = Decimal(str(prev.last_price))
            jump = abs(price - prev_price) / prev_price * 100 if prev_price > 0 else Decimal(0)
            if jump > self.MAX_JUMP_PCT and k not in INDEX_KEYS:
                pending = self._pending_jump.get(k)
                confirmed = pending is not None and abs(price - pending) / pending * 100 <= self.CONFIRM_TOLERANCE_PCT
                if not confirmed:
                    self._pending_jump[k] = price
                    self.stats["ticks_rejected_jump"] += 1
                    logger.warning(
                        "LivePriceAgent holding %s: %.2f -> %.2f (%.1f%% jump) until confirmed",
                        key_str(k), prev_price, price, jump,
                    )
                    return False
        self._pending_jump.pop(k, None)

        changed = (
            prev is None
            or Decimal(str(prev.last_price)) != price
            or prev.timestamp != quote.timestamp
            or prev.data_status != quote.data_status
        )
        self._latest[k] = quote
        self._fetched_at[k] = time.time()
        price_book.record(quote)
        if from_sweep:
            self.stats["ticks_accepted"] += 1
        if changed:
            self._broadcast([quote])
        return changed

    # ------------------------------------------------------------------ coalescing
    async def fetch_coalesced(self, keys: List[Key], fetch) -> Dict[str, Any]:
        """Fetch raw quotes for ``keys`` with ``fetch(list_of_keys)`` while sharing in-flight
        requests: if 40 requests ask for the same new symbol at once, the feed is called ONCE
        and all 40 await that result (previously: 40 feed calls -> throttling -> N/A)."""
        loop = asyncio.get_running_loop()
        mine: List[Key] = []
        waits: Dict[Key, asyncio.Future] = {}
        for k in keys:
            fut = self._inflight.get(k)
            if fut is not None and not fut.done() and fut.get_loop() is loop:
                waits[k] = fut
            else:
                self._inflight[k] = loop.create_future()
                mine.append(k)

        result: Dict[str, Any] = {}
        if mine:
            raw: Dict[str, Any] = {}
            try:
                raw = await fetch(mine) or {}
            except Exception as e:
                logger.info("LivePriceAgent coalesced fetch failed for %d symbols: %s", len(mine), e)
            finally:
                for k in mine:
                    fut = self._inflight.pop(k, None)
                    val = raw.get(key_str(k))
                    if fut is not None and not fut.done():
                        fut.set_result(val)
                    if val:
                        result[key_str(k)] = val
        for k, fut in waits.items():
            try:
                val = await asyncio.shield(fut)
            except Exception:
                val = None
            if val:
                result[key_str(k)] = val
        return result

    # ------------------------------------------------------------------ sweep
    async def sweep(self, keys: Optional[List[Key]] = None) -> Dict[str, int]:
        """Fetch every tracked symbol once from the feed and ingest the validated ticks."""
        from app.services.market_data.factory import get_market_data_provider
        from app.services.market_data.service import MarketDataService

        keys = keys if keys is not None else self.tracked_keys()
        if not keys:
            return {"requested": 0, "ok": 0}
        provider = get_market_data_provider()
        validator = MarketDataService(db=None, provider=provider)  # validation only, no DB use

        t0 = time.time()
        ok = 0
        try:
            raw = await provider.get_quotes(keys)
        except Exception as e:
            raw = {}
            self.stats["last_error"] = f"{type(e).__name__}: {e}"
        for k in keys:
            item = raw.get(key_str(k))
            if not item:
                continue
            # Jump/out-of-order checks run BEFORE the quote reaches the shared price book.
            resp = validator._build_quote_response(k[0], k[1], item, record=False)
            if resp is None:
                continue
            ok += 1
            self.ingest(resp, from_sweep=True)

        self.stats["sweeps"] += 1
        self.stats["last_sweep_at"] = datetime.now(IST).isoformat()
        self.stats["last_sweep_ms"] = int((time.time() - t0) * 1000)
        self.stats["last_sweep_symbols"] = len(keys)
        self.stats["last_sweep_ok"] = ok
        if ok == 0:
            self._consecutive_failures += 1
            self.stats["feed_failures"] += 1
        else:
            self._consecutive_failures = 0
        return {"requested": len(keys), "ok": ok}

    def next_delay(self) -> float:
        base = self.OPEN_INTERVAL_SECONDS if is_market_open() else self.CLOSED_INTERVAL_SECONDS
        # A slow sweep must not be immediately followed by another one.
        last_ms = self.stats.get("last_sweep_ms") or 0
        base = max(base, last_ms / 1000.0 + 1.0)
        if self._consecutive_failures:
            # Back off on a failing feed, but never sweep MORE often than the normal cadence.
            backoff = min(self.MAX_BACKOFF_SECONDS, base * (2 ** min(self._consecutive_failures, 5)))
            base = max(base, backoff)
        return base

    async def _run(self) -> None:
        logger.info("LivePriceAgent started")
        while not self._stopping:
            try:
                await self._refresh_pins()
                await self.sweep()
            except asyncio.CancelledError:
                raise
            except Exception as e:  # never let the agent die
                self.stats["last_error"] = f"{type(e).__name__}: {e}"
                logger.exception("LivePriceAgent sweep failed")
            self._wake.clear()
            try:
                # Sleep until the next sweep, or until a brand-new symbol is requested
                # (new interest is picked up within ~1s instead of waiting a full cycle).
                await asyncio.wait_for(self._wake.wait(), timeout=self.next_delay())
                await asyncio.sleep(1.0)
            except asyncio.TimeoutError:
                pass

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stopping = False
        self._wake = asyncio.Event()
        self._task = asyncio.create_task(self._run(), name="live-price-agent")

    async def stop(self) -> None:
        self._stopping = True
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass
            self._task = None

    @property
    def running(self) -> bool:
        return bool(self._task and not self._task.done())

    # ------------------------------------------------------------------ streaming
    def subscribe(self, keys: Iterable[Key]) -> _Subscriber:
        sub = _Subscriber(keys={_norm(*k) for k in keys})
        self._subscribers.append(sub)
        self.touch(sub.keys)
        return sub

    def unsubscribe(self, sub: _Subscriber) -> None:
        try:
            self._subscribers.remove(sub)
        except ValueError:
            pass

    @staticmethod
    def tick_payload(quote) -> Dict[str, Any]:
        data = quote.model_dump(mode="json")
        data["data_status"] = live_status(quote.timestamp)
        return data

    def _broadcast(self, quotes: List[Any]) -> None:
        if not self._subscribers:
            return
        for sub in list(self._subscribers):
            batch = [self.tick_payload(q) for q in quotes if _norm(q.exchange, q.symbol) in sub.keys]
            if not batch:
                continue
            try:
                sub.queue.put_nowait(batch)
            except asyncio.QueueFull:
                # Slow client: drop its oldest batch, newest prices matter most.
                try:
                    sub.queue.get_nowait()
                    sub.queue.put_nowait(batch)
                except Exception:
                    pass

    # ------------------------------------------------------------------ health
    def status(self) -> Dict[str, Any]:
        open_ = is_market_open()
        now = time.time()
        fresh = delayed = 0
        for k, q in self._latest.items():
            if live_status(q.timestamp, open_) == "LIVE":
                fresh += 1
            else:
                delayed += 1
        return {
            "running": self.running,
            "market_session": get_market_session().value,
            "market_open": open_,
            "sweep_interval_seconds": round(self.next_delay(), 1),
            "consecutive_failures": self._consecutive_failures,
            "tracked_symbols": len(self.tracked_keys()),
            "pinned_symbols": len(self._pinned),
            "streaming_clients": len(self._subscribers),
            "prices_held": len(self._latest),
            "prices_live": fresh,
            "prices_delayed_or_closed": delayed,
            "oldest_confirmation_seconds": int(max((now - t for t in self._fetched_at.values()), default=0)),
            **self.stats,
        }

    def reset(self) -> None:
        """Test helper."""
        self._interest.clear()
        self._latest.clear()
        self._fetched_at.clear()
        self._pending_jump.clear()
        self._inflight.clear()
        self._subscribers.clear()
        self._consecutive_failures = 0
        self._pinned = set(INDEX_KEYS)
        self._pins_loaded_at = 0.0
        for k in ("sweeps", "ticks_accepted", "ticks_rejected_jump", "ticks_ignored_out_of_order", "feed_failures"):
            self.stats[k] = 0


live_price_agent = LivePriceAgent()
