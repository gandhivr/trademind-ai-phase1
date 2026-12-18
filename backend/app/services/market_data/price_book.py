"""Live Price Book - single source of truth for "what is this stock's price right now".

Every genuine, validated quote produced by ``MarketDataService`` is recorded here. Code
that needs a price synchronously (portfolio valuation, stock list metrics, alerts) reads
from the book instead of the seeded ``demo_ltp`` column, which is a static demo value and
was the root cause of stocks showing wrong prices.

``ensure_prices`` lets an async caller pre-load live prices for a set of instruments
(e.g. all holdings of a portfolio) before doing synchronous valuation.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import logging
import time
from typing import Dict, Iterable, Optional, Tuple

logger = logging.getLogger(__name__)

# A price older than this is re-fetched by ensure_prices (it is still returned by get()
# as a "last known genuine price" if the live feed is down).
FRESH_SECONDS = 30.0
ENSURE_TIMEOUT_SECONDS = 8.0


@dataclass
class PriceEntry:
    last_price: Decimal
    previous_close: Optional[Decimal]
    change: Optional[Decimal]
    change_percent: Optional[Decimal]
    data_status: str
    provider: str
    timestamp: datetime
    recorded_at: float  # monotonic-ish wall clock (time.time())

    @property
    def age_seconds(self) -> float:
        return time.time() - self.recorded_at


class _LivePriceBook:
    def __init__(self) -> None:
        self._prices: Dict[Tuple[str, str], PriceEntry] = {}

    @staticmethod
    def _key(exchange: str, symbol: str) -> Tuple[str, str]:
        return (exchange.upper().strip(), symbol.upper().strip())

    def record(self, quote) -> None:
        """Record a validated QuoteResponse. DEMO quotes (explicit SANDBOX mode only) keep
        their DEMO label so the UI can mark them as synthetic."""
        try:
            if quote is None or quote.data_status == "UNAVAILABLE":
                return
            if quote.last_price is None or Decimal(str(quote.last_price)) <= 0:
                return
            self._prices[self._key(quote.exchange, quote.symbol)] = PriceEntry(
                last_price=Decimal(str(quote.last_price)),
                previous_close=quote.previous_close,
                change=quote.change,
                change_percent=quote.change_percent,
                data_status=quote.data_status,
                provider=quote.provider,
                timestamp=quote.timestamp,
                recorded_at=time.time(),
            )
        except Exception as e:  # pragma: no cover - never break the quote path
            logger.debug("PriceBook record failed: %s", e)

    def get(self, exchange: str, symbol: str) -> Optional[PriceEntry]:
        return self._prices.get(self._key(exchange, symbol))

    def get_price(self, exchange: str, symbol: str) -> Optional[Decimal]:
        entry = self.get(exchange, symbol)
        return entry.last_price if entry else None

    def clear(self) -> None:
        self._prices.clear()

    async def ensure_prices(self, db, pairs: Iterable[Tuple[str, str]]) -> None:
        """Fetch live quotes for (exchange, symbol) pairs that are missing or stale."""
        wanted = []
        seen = set()
        for ex, sym in pairs:
            if not ex or not sym:
                continue
            key = self._key(ex, sym)
            if key in seen:
                continue
            seen.add(key)
            entry = self._prices.get(key)
            if entry is None or entry.age_seconds > FRESH_SECONDS:
                wanted.append(f"{key[0]}:{key[1]}")
        if not wanted:
            return

        # Local import to avoid a circular import (service -> price_book).
        from app.services.market_data.service import MarketDataService

        try:
            service = MarketDataService(db=db)
            await asyncio.wait_for(service.get_quotes(wanted), timeout=ENSURE_TIMEOUT_SECONDS)
        except Exception as e:
            # Live feed slow/down: callers fall back to last known genuine price or N/A.
            logger.info("PriceBook.ensure_prices could not refresh %d symbols: %s", len(wanted), e)


price_book = _LivePriceBook()
