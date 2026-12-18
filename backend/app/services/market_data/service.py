"""Market Data Service.

The primary orchestration layer for TradeMind AI Phase 4:
handles caching, quality validation, multi-tier database resolution,
provider communication, candle gap detection, and data persistence.
"""
from datetime import datetime, timedelta
from decimal import Decimal
import json
import logging
from typing import Any, Dict, List, Optional, Tuple
import uuid
from sqlalchemy import case, desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.redis import cache_service
from app.models.market_data import MarketCandle, MarketDataGap, MarketQuote, ProviderInstrument
from app.models.stock import Stock
from app.schemas.market_data import (
    BatchQuotesResponse,
    CandleResponse,
    HistoricalCandlesResponse,
    IndexQuoteResponse,
    MarketStatusResponse,
    QuoteResponse,
)
from app.services.market_data.base import MarketDataProvider
from app.services.market_data.calendar import IST, get_market_status, to_ist
from app.services.market_data.factory import get_market_data_provider
from app.services.market_data.live_price_agent import INDEX_KEYS, live_price_agent
from app.services.market_data.price_book import price_book
from app.services.market_data.providers.live_exchange_provider import MAX_QUOTE_AGE_DAYS
from app.services.market_data.quality import MarketDataQualityEngine

logger = logging.getLogger(__name__)


class MarketDataService:
    """Core market data service orchestrator."""

    def __init__(
        self,
        db: AsyncSession,
        provider: Optional[MarketDataProvider] = None,
    ) -> None:
        self.db = db
        self.provider = provider or get_market_data_provider()

    async def get_quote(self, exchange: str, symbol: str) -> Optional[QuoteResponse]:
        """Fetch quote for a symbol, with Redis caching and quality validation."""
        ex = exchange.upper()
        sym = symbol.upper()

        # 1. The Live Price Agent keeps watched symbols fresh; serve its tick when recent.
        live_price_agent.touch([(ex, sym)])
        fresh = live_price_agent.get_fresh(ex, sym)
        if fresh is not None:
            return fresh

        # 2. Fetch from provider and validate (invalid quotes are treated as missing, never shown)
        raw_quote = await self.provider.get_quote(ex, sym)
        quote_resp = self._build_quote_response(ex, sym, raw_quote, record=False) if raw_quote else None
        if quote_resp is None:
            # Feed hiccup: keep the last GOOD price (honestly re-labelled), never blank it.
            last_good = live_price_agent.get(ex, sym)
            if last_good is not None:
                return last_good
            # Fall back to the most recent GENUINE stored quote (labelled HISTORICAL = stale).
            db_quote = await self._get_latest_db_quote(ex, sym)
            if db_quote:
                return self._quote_to_schema(db_quote, forced_status="HISTORICAL")
            return None

        # 3. Agent applies its tick checks (out-of-order / unconfirmed jump) and shares the tick.
        live_price_agent.ingest(quote_resp)
        served = live_price_agent.get(ex, sym) or quote_resp

        # 4. Persist quote to DB if matching Stock exists
        try:
            await self._persist_quote(served)
        except Exception as e:
            logger.debug("Could not persist quote to DB: %s", e)

        return served

    async def get_quotes(
        self,
        symbols: List[str],
        default_exchange: str = "NSE",
    ) -> BatchQuotesResponse:
        """Fetch quotes in bulk for multiple symbols."""
        parsed_pairs: List[Tuple[str, str]] = []
        for s in symbols:
            if ":" in s:
                parts = s.split(":", 1)
                parsed_pairs.append((parts[0].upper(), parts[1].upper()))
            else:
                parsed_pairs.append((default_exchange.upper(), s.upper()))

        results: Dict[str, QuoteResponse] = {}
        missing: List[Tuple[str, str]] = []

        # 1. Serve fresh ticks held by the Live Price Agent (one shared feed sweep for everyone,
        #    instead of every page/user hitting the feed - which got us throttled).
        live_price_agent.touch(parsed_pairs)
        for ex, sym in parsed_pairs:
            fresh = live_price_agent.get_fresh(ex, sym)
            if fresh is not None:
                results[f"{ex}:{sym}"] = fresh
            else:
                missing.append((ex, sym))

        # 2. Fetch the rest from the provider
        if missing:
            # Concurrent requests for the same symbol share ONE feed call.
            provider_quotes = await live_price_agent.fetch_coalesced(missing, self.provider.get_quotes)
            for (ex, sym) in missing:
                key = f"{ex}:{sym}"
                raw = provider_quotes.get(key)
                resp = self._build_quote_response(ex, sym, raw, record=False) if raw else None
                if resp is not None:
                    live_price_agent.ingest(resp)
                    results[key] = live_price_agent.get(ex, sym) or resp
                    continue
                # Feed hiccup: the LAST GOOD price (re-labelled DELAYED/HISTORICAL) beats N/A.
                # Previously this whole batch came back UNAVAILABLE and every page went blank.
                last_good = live_price_agent.get(ex, sym)
                if last_good is not None:
                    results[key] = last_good
                else:
                    # No genuine price: explicit UNAVAILABLE (last_price=0 must be shown as "N/A")
                    results[key] = QuoteResponse(
                        symbol=sym,
                        exchange=ex,
                        last_price=Decimal("0.00"),
                        timestamp=datetime.now(IST),
                        data_status="UNAVAILABLE",
                        provider=self.provider.provider_name,
                    )

        return BatchQuotesResponse(
            quotes=results,
            count=len(results),
            timestamp=datetime.now(IST),
        )

    async def get_historical_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str = "1d",
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> HistoricalCandlesResponse:
        """Historical/intraday candles; today's daily bar is kept in step with the live price."""
        resp = await self._get_historical_candles_stored(exchange, symbol, interval, from_date, to_date)
        return self._overlay_live_bar(resp)

    @staticmethod
    def _overlay_live_bar(resp: HistoricalCandlesResponse) -> HistoricalCandlesResponse:
        """Update TODAY's daily candle with the Live Price Agent's latest genuine tick.

        Candle history is cached for minutes, so without this the charts, the AI analysis and
        the unified verdict could all be looking at a "today" close that is several minutes
        older than the live price on screen. Only an existing bar for today's date is updated
        (close, and high/low widened if the live price is outside them); nothing is appended
        and no other bar is touched. Model logic is unchanged - it simply sees fresher data.
        """
        if resp.interval != "1d" or not resp.candles:
            return resp
        live = live_price_agent.get(resp.exchange, resp.symbol)
        if live is None or live.timestamp is None:
            return resp
        live_day = to_ist(live.timestamp).date()
        last = resp.candles[-1]
        if to_ist(last.timestamp).date() != live_day:
            return resp
        price = Decimal(str(live.last_price))
        if price <= 0 or price == last.close:
            return resp
        patched = last.model_copy(update={
            "close": price,
            "high": max(last.high, price),
            "low": min(last.low, price),
        })
        return resp.model_copy(update={"candles": [*resp.candles[:-1], patched]})

    async def _get_historical_candles_stored(
        self,
        exchange: str,
        symbol: str,
        interval: str = "1d",
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> HistoricalCandlesResponse:
        """Fetch historical or intraday candles, checking DB first, then provider with caching."""
        ex = exchange.upper()
        sym = symbol.upper()
        now_ist = datetime.now(IST)

        if to_date is None:
            to_date = now_ist
        if from_date is None:
            # Default to 90 days for daily, 5 days for intraday
            if interval in ("1m", "5m", "15m", "30m", "1h"):
                from_date = to_date - timedelta(days=5)
            else:
                from_date = to_date - timedelta(days=90)

        from_date = to_ist(from_date)
        to_date = to_ist(to_date)

        # 1. Serve from DB only if it was refreshed from the provider recently AND covers the
        #    requested window. Previously ANY 10+ stored rows were returned forever, so stale
        #    or partial history was never updated (wrong "current price", 15-bar models, ...).
        db_candles = await self._get_db_candles(ex, sym, interval, from_date, to_date)
        refresh_key = f"candles_fresh:{self.provider.provider_name}:{ex}:{sym}:{interval}"
        recently_refreshed = bool(await cache_service.get(refresh_key))
        if recently_refreshed and self._db_covers_window(db_candles, interval, from_date):
            return self._db_candles_response(sym, ex, interval, db_candles)

        # 2. Fetch from provider
        raw_candles = await self.provider.get_historical_candles(
            exchange=ex,
            symbol=sym,
            interval=interval,
            from_date=from_date,
            to_date=to_date,
        )
        if not raw_candles and db_candles:
            # Provider unavailable: fall back to genuine stored history (never synthetic).
            return self._db_candles_response(sym, ex, interval, db_candles)

        valid_candles: List[CandleResponse] = []
        overall_status = "HISTORICAL"
        if self.provider.provider_name == "SANDBOX":
            overall_status = "DEMO"

        stock = await self._resolve_stock(ex, sym)

        for rc in raw_candles:
            val = MarketDataQualityEngine.validate_candle(
                open_p=Decimal(str(rc["open"])),
                high_p=Decimal(str(rc["high"])),
                low_p=Decimal(str(rc["low"])),
                close_p=Decimal(str(rc["close"])),
                volume=int(rc.get("volume", 0)),
                candle_timestamp=rc["candle_timestamp"],
                interval=interval,
                provider=self.provider.provider_name,
            )
            if val.is_valid:
                valid_candles.append(
                    CandleResponse(
                        timestamp=rc["candle_timestamp"],
                        open=Decimal(str(rc["open"])),
                        high=Decimal(str(rc["high"])),
                        low=Decimal(str(rc["low"])),
                        close=Decimal(str(rc["close"])),
                        volume=int(rc.get("volume", 0)),
                        data_status=val.data_status,
                    )
                )

                # Persist to DB if stock exists
                if stock:
                    await self._persist_candle(
                        stock=stock,
                        interval=interval,
                        candle_data=rc,
                        data_status=val.data_status,
                    )

        if stock and valid_candles:
            try:
                await self.db.commit()
            except Exception as e:
                logger.debug("Error committing candles to DB: %s", e)
                await self.db.rollback()

        if valid_candles:
            await cache_service.set(refresh_key, "1", settings.MARKET_DATA_HISTORICAL_CACHE_TTL)

        return HistoricalCandlesResponse(
            symbol=sym,
            exchange=ex,
            interval=interval,
            count=len(valid_candles),
            candles=valid_candles,
            data_status=overall_status,
        )

    async def get_indices(self) -> List[IndexQuoteResponse]:
        """Fetch quotes for major indices (NIFTY 50, BANK NIFTY, SENSEX, INDIA VIX).

        Served through the Live Price Agent (indices are always pinned there), so index cards
        share the agent's sweep and keep their last good value through a feed hiccup.
        """
        batch = await self.get_quotes([f"{ex}:{name}" for ex, name in INDEX_KEYS])
        responses: List[IndexQuoteResponse] = []
        for ex, name in INDEX_KEYS:
            q = batch.quotes.get(f"{ex}:{name}")
            if q is None or q.data_status == "UNAVAILABLE" or q.last_price is None or q.last_price <= 0:
                continue  # never show a fabricated / zero index value
            responses.append(
                IndexQuoteResponse(
                    name=name,
                    exchange=ex,
                    last_price=q.last_price,
                    change=q.change,
                    change_percent=q.change_percent,
                    high=q.high_price,
                    low=q.low_price,
                    timestamp=q.timestamp,
                    data_status=q.data_status,
                )
            )
        return responses

    async def get_market_status(self) -> MarketStatusResponse:
        """Fetch current market status."""
        raw = await self.provider.get_market_status()
        return MarketStatusResponse(**raw)

    # ------------------------------------------------------------------ helpers
    def _build_quote_response(
        self, ex: str, sym: str, raw: Dict[str, Any], record: bool = True
    ) -> Optional[QuoteResponse]:
        """Validate a raw provider quote. Returns None if it fails validation (never shown)."""
        try:
            last_price = Decimal(str(raw["last_price"]))
        except Exception:
            return None

        def _d(key: str) -> Optional[Decimal]:
            v = raw.get(key)
            return Decimal(str(v)) if v is not None else None

        val = MarketDataQualityEngine.validate_quote(
            last_price=last_price,
            timestamp=raw["timestamp"],
            open_price=_d("open_price"),
            high_price=_d("high_price"),
            low_price=_d("low_price"),
            previous_close=_d("previous_close"),
            volume=raw.get("volume"),
            provider=self.provider.provider_name,
        )
        if not val.is_valid:
            logger.info("Rejected invalid quote for %s:%s: %s", ex, sym, "; ".join(val.errors))
            return None

        norm = val.normalized_data or {}
        resp = QuoteResponse(
            symbol=sym,
            exchange=ex,
            last_price=norm.get("last_price", last_price),
            open_price=norm.get("open_price"),
            high_price=norm.get("high_price"),
            low_price=norm.get("low_price"),
            previous_close=norm.get("previous_close"),
            change=norm.get("change"),
            change_percent=norm.get("change_percent"),
            volume=norm.get("volume"),
            bid_price=_d("bid_price"),
            ask_price=_d("ask_price"),
            timestamp=norm.get("timestamp", raw["timestamp"]),
            data_status=val.data_status,
            provider=self.provider.provider_name,
        )
        if record:
            price_book.record(resp)
        return resp

    @staticmethod
    def _db_covers_window(candles: List[MarketCandle], interval: str, from_date: datetime) -> bool:
        """True if stored candles reach back to (roughly) the start of the requested window."""
        if len(candles) < 10:
            return False
        first_ts = to_ist(candles[0].candle_timestamp)
        slack = timedelta(days=7) if interval in ("1d", "1w", "1M") else timedelta(days=1)
        return first_ts <= from_date + slack

    @staticmethod
    def _db_candles_response(
        sym: str, ex: str, interval: str, db_candles: List[MarketCandle]
    ) -> HistoricalCandlesResponse:
        responses = [
            CandleResponse(
                timestamp=c.candle_timestamp,
                open=c.open,
                high=c.high,
                low=c.low,
                close=c.close,
                volume=c.volume,
                data_status=c.data_status,
            )
            for c in db_candles
        ]
        overall_status = responses[-1].data_status if responses else "HISTORICAL"
        return HistoricalCandlesResponse(
            symbol=sym,
            exchange=ex,
            interval=interval,
            count=len(responses),
            candles=responses,
            data_status=overall_status,
        )

    async def _resolve_stock(self, exchange: str, symbol: str) -> Optional[Stock]:
        ex_upper = exchange.upper()
        sym_upper = symbol.upper()
        stmt = select(Stock).where(
            Stock.exchange == ex_upper,
            or_(
                Stock.symbol == sym_upper,
                Stock.bse_scrip_code == sym_upper,
            )
        )
        # Prefer an exact symbol match; never fail when both a symbol and a scrip-code row match.
        stmt = stmt.order_by(case((Stock.symbol == sym_upper, 0), else_=1))
        res = await self.db.execute(stmt)
        stock = res.scalars().first()
        if stock:
            return stock

        # Cross-exchange ISIN resolution
        alt_stmt = select(Stock).where(
            or_(Stock.symbol == sym_upper, Stock.bse_scrip_code == sym_upper)
        )
        alt_res = await self.db.execute(alt_stmt)
        alt_stock = alt_res.scalars().first()
        if alt_stock and alt_stock.isin:
            target_stmt = select(Stock).where(
                Stock.exchange == ex_upper,
                Stock.isin == alt_stock.isin
            )
            target_res = await self.db.execute(target_stmt)
            return target_res.scalar_one_or_none()
        return None

    async def _get_latest_db_quote(self, exchange: str, symbol: str) -> Optional[MarketQuote]:
        stmt = (
            select(MarketQuote)
            .where(MarketQuote.exchange == exchange.upper(), MarketQuote.symbol == symbol.upper())
            .order_by(desc(MarketQuote.timestamp))
            .limit(1)
        )
        if self.provider.provider_name != "SANDBOX":
            # Never resurface synthetic demo quotes as if they were real prices.
            stmt = stmt.where(MarketQuote.provider != "SANDBOX", MarketQuote.data_status != "DEMO")
        res = await self.db.execute(stmt)
        row = res.scalar_one_or_none()
        # Same rule as the live feed: a last trade over a year old is not a current price,
        # so a stored copy of it must not come back through this fallback either.
        if row is not None and row.timestamp is not None:
            if datetime.now(IST) - to_ist(row.timestamp) > timedelta(days=MAX_QUOTE_AGE_DAYS):
                return None
        return row

    async def _get_db_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str,
        from_date: datetime,
        to_date: datetime,
    ) -> List[MarketCandle]:
        stock = await self._resolve_stock(exchange, symbol)
        if not stock:
            return []

        stmt = (
            select(MarketCandle)
            .where(
                MarketCandle.stock_id == stock.id,
                MarketCandle.interval == interval,
                MarketCandle.candle_timestamp >= from_date,
                MarketCandle.candle_timestamp <= to_date,
            )
            .order_by(MarketCandle.candle_timestamp.asc())
        )
        if self.provider.provider_name != "SANDBOX":
            stmt = stmt.where(MarketCandle.provider != "SANDBOX", MarketCandle.data_status != "DEMO")
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def _persist_quote(self, q: QuoteResponse) -> None:
        stock = await self._resolve_stock(q.exchange, q.symbol)
        if not stock:
            return

        mq = MarketQuote(
            id=uuid.uuid4(),
            stock_id=stock.id,
            provider=q.provider,
            exchange=q.exchange,
            symbol=q.symbol,
            last_price=q.last_price,
            open_price=q.open_price,
            high_price=q.high_price,
            low_price=q.low_price,
            previous_close=q.previous_close,
            change=q.change,
            change_percent=q.change_percent,
            volume=q.volume,
            bid_price=q.bid_price,
            ask_price=q.ask_price,
            timestamp=q.timestamp,
            received_at=datetime.now(IST),
            data_status=q.data_status,
        )
        self.db.add(mq)
        await self.db.commit()

    async def _persist_candle(
        self,
        stock: Stock,
        interval: str,
        candle_data: Dict[str, Any],
        data_status: str,
    ) -> None:
        ts = candle_data["candle_timestamp"]
        # Check if candle already exists to prevent duplicate key error
        stmt = select(MarketCandle).where(
            MarketCandle.stock_id == stock.id,
            MarketCandle.interval == interval,
            MarketCandle.candle_timestamp == ts,
        )
        existing = (await self.db.execute(stmt)).scalar_one_or_none()
        if existing:
            existing.open = Decimal(str(candle_data["open"]))
            existing.high = Decimal(str(candle_data["high"]))
            existing.low = Decimal(str(candle_data["low"]))
            existing.close = Decimal(str(candle_data["close"]))
            existing.volume = int(candle_data.get("volume", 0))
            existing.data_status = data_status
            return

        mc = MarketCandle(
            id=uuid.uuid4(),
            stock_id=stock.id,
            provider=self.provider.provider_name,
            exchange=stock.exchange,
            symbol=stock.symbol,
            interval=interval,
            candle_timestamp=ts,
            open=Decimal(str(candle_data["open"])),
            high=Decimal(str(candle_data["high"])),
            low=Decimal(str(candle_data["low"])),
            close=Decimal(str(candle_data["close"])),
            volume=int(candle_data.get("volume", 0)),
            is_adjusted=candle_data.get("is_adjusted", False),
            data_status=data_status,
        )
        self.db.add(mc)

    def _quote_to_schema(self, q: MarketQuote, forced_status: Optional[str] = None) -> QuoteResponse:
        return QuoteResponse(
            symbol=q.symbol,
            exchange=q.exchange,
            last_price=q.last_price,
            open_price=q.open_price,
            high_price=q.high_price,
            low_price=q.low_price,
            previous_close=q.previous_close,
            change=q.change,
            change_percent=q.change_percent,
            volume=q.volume,
            bid_price=q.bid_price,
            ask_price=q.ask_price,
            timestamp=q.timestamp,
            data_status=forced_status or q.data_status,
            provider=q.provider,
        )
