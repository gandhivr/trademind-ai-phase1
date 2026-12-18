"""Live Indian Stock Market Data Provider (NSE & BSE).

Fetches genuine Indian stock market quotes, historical OHLCV candles and indices from
the public exchange chart feed (NSE tickers ``.NS`` / BSE tickers ``.BO``).

DATA INTEGRITY RULES (do not relax):
  * This provider NEVER fabricates prices. If the live feed cannot price a symbol
    (unknown/delisted ticker, network error, zero price) it returns ``None`` / ``[]`` and the
    caller shows the price as unavailable. Previously it silently substituted synthetic
    random-walk prices from the sandbox and labelled them LIVE, which is why some stocks
    showed completely wrong prices.
  * Quote timestamps are the exchange's real last-trade time (``regularMarketTime``), not
    "now", so the quality engine can correctly label stale quotes as DELAYED.
  * Tickers are URL-encoded so symbols such as ``M&M`` or ``J&KBANK`` resolve correctly.
"""
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
import logging
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote as url_quote

import httpx

from app.services.market_data.base import MarketDataProvider
from app.services.market_data.calendar import IST, get_market_status, to_ist
from app.services.market_data.providers.sandbox_provider import SandboxProvider

logger = logging.getLogger(__name__)

# A quote whose last trade is older than this is not a "current price" and is never shown.
# Thinly traded stocks that last traded weeks/months ago keep their (dated) last price.
MAX_QUOTE_AGE_DAYS = 365


def _dec(val: Any) -> Optional[Decimal]:
    """Convert a feed number to Decimal, rejecting None/NaN/non-positive values."""
    if val is None:
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if f != f or f <= 0:  # NaN or non-positive
        return None
    return Decimal(str(round(f, 2)))


class LiveExchangeProvider(MarketDataProvider):
    """Live Indian market data provider connecting to the public exchange chart feed."""

    BASE_URL = "https://query1.finance.yahoo.com/v8/finance/chart"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
    QUOTE_TIMEOUT = 5.0
    HISTORY_TIMEOUT = 10.0
    MAX_CONCURRENT_REQUESTS = 8

    INTERVAL_MAP = {
        "1m": ("1m", "7d"),
        "5m": ("5m", "60d"),
        "15m": ("15m", "60d"),
        "30m": ("30m", "60d"),
        "1h": ("60m", "730d"),
        "1d": ("1d", "3y"),
        "1w": ("1wk", "5y"),
        "1M": ("1mo", "10y"),
    }

    INDEX_MAP = {
        "NIFTY 50": "^NSEI",
        "NIFTY BANK": "^NSEBANK",
        "SENSEX": "^BSESN",
        "INDIA VIX": "^INDIAVIX",
    }

    def __init__(self) -> None:
        # Only used for the static instrument catalogue (fetch_instruments) - never for prices.
        self._instrument_catalogue = SandboxProvider()
        self._bse_cache: Dict[str, str] = {
            "540678": "COCHINSHIP",
            "500325": "RELIANCE",
            "532540": "TCS",
            "500209": "INFY",
            "500180": "HDFCBANK",
        }
        # Symbols resolved from the BSE master's Security Id (BSE-only companies, no ISIN). An NSE
        # ticker with the same text may be a different company, so they never borrow NSE data.
        self._bse_only_symbols: set = set()
        self._semaphore: Optional[asyncio.Semaphore] = None

    @property
    def provider_name(self) -> str:
        return "LIVE_EXCHANGE"

    # ------------------------------------------------------------------ helpers
    _bse_security_ids: Optional[Dict[str, str]] = None  # scrip code -> BSE Security Id, loaded once

    @classmethod
    def _bse_security_id(cls, code: str) -> Optional[str]:
        if cls._bse_security_ids is None:
            try:
                from app.services.stock_master.bse_adapter import BseMasterAdapter

                cls._bse_security_ids = BseMasterAdapter.load_security_ids()
            except Exception as e:  # pragma: no cover - missing/corrupt master file
                logger.warning("Could not load BSE Security Ids: %s", e)
                cls._bse_security_ids = {}
        return cls._bse_security_ids.get(code)

    def _resolve_bse_code(self, code: str) -> str:
        """Map a numeric BSE scrip code to its trading symbol.

        1. Same ISIN -> the active NSE symbol (verified to price the same company on BSE).
        2. No ISIN (BSE-only company) -> its BSE Security Id from the BSE master (531119 -> CEENIK).
        3. Otherwise the bare code, which the feed does not know (404) or has frozen in 2024;
           the quote age check rejects the latter.
        """
        if code in self._bse_cache:
            return self._bse_cache[code]
        try:
            import os
            import sqlite3

            potential_paths = [
                os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))), "trademind.db"),
                os.path.abspath("trademind.db"),
            ]
            for db_path in potential_paths:
                if not os.path.exists(db_path):
                    continue
                with sqlite3.connect(db_path) as conn:
                    cur = conn.cursor()
                    cur.execute(
                        """
                        SELECT s2.symbol
                        FROM stocks s1
                        JOIN stocks s2 ON s1.isin = s2.isin
                        WHERE (s1.symbol = ? OR s1.bse_scrip_code = ?)
                          -- skip pure numeric scrip codes, but keep symbols that merely
                          -- START with a digit (3MINDIA, 63MOONS, 360ONE, 5PAISA ...)
                          AND s2.symbol GLOB '*[^0-9]*'
                        -- a renamed/demerged company keeps its ISIN: prefer the ACTIVE
                        -- listing (TMPV, ETERNAL) over the dead one (TATAMOTORS, ZOMATO)
                        ORDER BY CASE WHEN s2.listing_status = 'ACTIVE' THEN 0 ELSE 1 END,
                                 CASE WHEN s2.exchange = 'NSE' THEN 0 ELSE 1 END
                        LIMIT 1
                        """,
                        (code, code),
                    )
                    row = cur.fetchone()
                    if not row:
                        cur.execute(
                            "SELECT symbol FROM stocks WHERE bse_scrip_code = ? AND symbol GLOB '*[^0-9]*' "
                            "ORDER BY CASE WHEN listing_status = 'ACTIVE' THEN 0 ELSE 1 END LIMIT 1",
                            (code,),
                        )
                        row = cur.fetchone()
                    if row and row[0]:
                        resolved = str(row[0]).upper()
                        self._bse_cache[code] = resolved
                        return resolved
        except Exception as e:  # pragma: no cover - best effort mapping
            logger.debug("BSE code resolution failed for %s: %s", code, e)
        sec_id = self._bse_security_id(code)
        if sec_id:
            self._bse_cache[code] = sec_id
            self._bse_only_symbols.add(sec_id)
            return sec_id
        return code

    def _format_ticker(self, exchange: str, symbol: str) -> str:
        sym = symbol.upper().strip()
        if sym in self.INDEX_MAP:
            return self.INDEX_MAP[sym]
        if sym.startswith("^"):
            return sym

        sym_clean = sym.replace(".NS", "").replace(".BO", "")
        if sym_clean.isdigit():
            sym_clean = self._resolve_bse_code(sym_clean)

        if exchange.upper() == "BSE":
            return f"{sym_clean}.BO"
        return f"{sym_clean}.NS"

    def _chart_url(self, ticker: str) -> str:
        # Encode '&', spaces etc. so e.g. "M&M.NS" is not truncated to "M".
        return f"{self.BASE_URL}/{url_quote(ticker, safe='^.-_')}"

    def _get_semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.MAX_CONCURRENT_REQUESTS)
        return self._semaphore

    async def _fetch_chart(
        self,
        client: httpx.AsyncClient,
        ticker: str,
        params: Dict[str, Any],
        retries: int = 2,
    ) -> Optional[Dict[str, Any]]:
        """Fetch a chart payload; returns the first result entry or None. Retries transient errors,
        alternating between the feed's two mirror hosts so one throttled host doesn't fail us."""
        url = self._chart_url(ticker)
        for attempt in range(retries + 1):
            if attempt % 2 == 1:
                url = url.replace("://query1.", "://query2.", 1)
            elif attempt:
                url = url.replace("://query2.", "://query1.", 1)
            try:
                async with self._get_semaphore():
                    resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    result = (resp.json().get("chart") or {}).get("result") or []
                    return result[0] if result else None
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                    await asyncio.sleep(0.6 * (attempt + 1))
                    continue
                logger.debug("Chart feed returned %d for %s", resp.status_code, ticker)
                return None
            except (httpx.HTTPError, ValueError) as e:
                if attempt < retries:
                    await asyncio.sleep(0.6 * (attempt + 1))
                    continue
                logger.debug("Chart feed error for %s: %s", ticker, e)
                return None
        return None

    def _quote_from_meta(self, exchange: str, symbol: str, meta: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        last_price = _dec(meta.get("regularMarketPrice"))
        if last_price is None:
            return None  # No genuine price available -> caller shows N/A

        prev_close = _dec(meta.get("chartPreviousClose")) or _dec(meta.get("previousClose"))
        high_price = _dec(meta.get("regularMarketDayHigh")) or last_price
        low_price = _dec(meta.get("regularMarketDayLow")) or last_price
        open_price = _dec(meta.get("regularMarketDayOpen"))

        change = None
        change_pct = None
        if prev_close:
            change = round(last_price - prev_close, 2)
            change_pct = round((change / prev_close) * Decimal("100"), 2)

        now_ist = datetime.now(IST)
        market_time = meta.get("regularMarketTime")
        try:
            trade_ts = datetime.fromtimestamp(int(market_time), tz=IST) if market_time else None
        except (TypeError, ValueError, OSError):
            trade_ts = None
        if trade_ts is None:
            # No exchange trade time (seen on BSE bonds/debentures): the price could be years
            # old, so it must not be stamped "now" and shown as current.
            logger.debug("Rejecting %s:%s - feed gave no trade time", exchange, symbol)
            return None
        if now_ist - trade_ts > timedelta(days=MAX_QUOTE_AGE_DAYS):
            # Last trade over a year ago: not a current price. (The feed's raw BSE scrip-code
            # tickers froze on 2024-07-24 and kept returning those prices as if current.)
            logger.debug("Rejecting %s:%s - last trade %s is too old", exchange, symbol, trade_ts.date())
            return None

        vol = meta.get("regularMarketVolume") or 0
        return {
            "provider": self.provider_name,
            "exchange": exchange.upper(),
            "symbol": symbol.upper(),
            "last_price": last_price,
            "open_price": open_price,
            "high_price": high_price,
            "low_price": low_price,
            "previous_close": prev_close,
            "change": change,
            "change_percent": change_pct,
            "volume": int(vol) if vol else 0,
            # The public feed has no order book; bid/ask are not fabricated.
            "bid_price": None,
            "ask_price": None,
            "timestamp": trade_ts,
            "received_at": now_ist,
            "currency": meta.get("currency"),
            "feed_symbol": meta.get("symbol"),
        }

    # --------------------------------------------------------------- quotes
    async def _get_quote_with_client(
        self, client: httpx.AsyncClient, exchange: str, symbol: str
    ) -> Optional[Dict[str, Any]]:
        ticker = self._format_ticker(exchange, symbol)
        # interval=1d carries the same live meta (price, exchange time, prev close, day high/low,
        # volume) as interval=1m in an ~18x smaller payload -> faster, fewer timeouts/throttles.
        entry = await self._fetch_chart(client, ticker, {"range": "1d", "interval": "1d"}, retries=1)
        if not entry:
            return None
        return self._quote_from_meta(exchange, symbol, entry.get("meta") or {})

    async def get_quote(self, exchange: str, symbol: str) -> Optional[Dict[str, Any]]:
        async with httpx.AsyncClient(timeout=self.QUOTE_TIMEOUT, headers=self.HEADERS) as client:
            return await self._get_quote_with_client(client, exchange, symbol)

    async def get_quotes(self, symbols: List[Tuple[str, str]]) -> Dict[str, Dict[str, Any]]:
        """Fetch many quotes concurrently over one connection pool. Missing quotes are omitted."""
        if not symbols:
            return {}
        async with httpx.AsyncClient(timeout=self.QUOTE_TIMEOUT, headers=self.HEADERS) as client:
            tasks = [self._get_quote_with_client(client, ex, sym) for ex, sym in symbols]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        batch: Dict[str, Dict[str, Any]] = {}
        for (ex, sym), res in zip(symbols, results):
            if isinstance(res, dict) and res:
                batch[f"{ex.upper()}:{sym.upper()}"] = res
        return batch

    # -------------------------------------------------------------- candles
    @staticmethod
    def _parse_candles(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
        timestamps = entry.get("timestamp") or []
        quote_data = ((entry.get("indicators") or {}).get("quote") or [{}])[0]
        opens = quote_data.get("open") or []
        highs = quote_data.get("high") or []
        lows = quote_data.get("low") or []
        closes = quote_data.get("close") or []
        volumes = quote_data.get("volume") or []

        candles: List[Dict[str, Any]] = []
        n = min(len(timestamps), len(opens), len(highs), len(lows), len(closes))
        for i in range(n):
            o, h, l, c = _dec(opens[i]), _dec(highs[i]), _dec(lows[i]), _dec(closes[i])
            if o is None or h is None or l is None or c is None:
                continue  # Missing or corrupt zero/negative prices
            if h < l or h < max(o, c) or l > min(o, c):
                continue  # Logically inconsistent bar
            v = volumes[i] if i < len(volumes) and volumes[i] is not None else 0
            candles.append({
                "candle_timestamp": to_ist(datetime.fromtimestamp(timestamps[i], tz=IST)),
                "open": o,
                "high": h,
                "low": l,
                "close": c,
                "volume": int(v),
                "is_adjusted": False,
                "data_status": "HISTORICAL",
            })
        return candles

    async def get_historical_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str,
        from_date: datetime,
        to_date: datetime,
    ) -> List[Dict[str, Any]]:
        ticker = self._format_ticker(exchange, symbol)
        yf_interval, default_range = self.INTERVAL_MAP.get(interval, ("1d", "3y"))

        p1 = int(to_ist(from_date).timestamp()) if from_date else None
        p2 = int(to_ist(to_date).timestamp()) if to_date else None
        if p1 and p2 and p2 > p1:
            params: Dict[str, Any] = {"period1": p1, "period2": p2, "interval": yf_interval}
        else:
            params = {"range": default_range, "interval": yf_interval}

        async with httpx.AsyncClient(timeout=self.HISTORY_TIMEOUT, headers=self.HEADERS) as client:
            entry = await self._fetch_chart(client, ticker, params)
            candles = self._parse_candles(entry) if entry else []

            if (
                len(candles) < 10
                and exchange.upper() == "BSE"
                and not ticker.startswith("^")
                and ticker[:-3] not in self._bse_only_symbols
            ):
                # Thin BSE history: use the NSE listing of the same company (same ISIN/symbol).
                nse_ticker = ticker[:-3] + ".NS" if ticker.endswith(".BO") else ticker
                nse_entry = await self._fetch_chart(client, nse_ticker, params, retries=1)
                nse_candles = self._parse_candles(nse_entry) if nse_entry else []
                if len(nse_candles) >= 10:
                    return nse_candles

        return candles  # [] when the feed has no genuine data - never synthetic

    async def get_intraday_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str = "5m",
    ) -> List[Dict[str, Any]]:
        now_ist = datetime.now(IST)
        start_of_day = now_ist.replace(hour=9, minute=15, second=0, microsecond=0)
        return await self.get_historical_candles(
            exchange=exchange,
            symbol=symbol,
            interval=interval,
            from_date=start_of_day,
            to_date=now_ist,
        )

    # -------------------------------------------------------------- indices
    async def get_indices(self) -> List[Dict[str, Any]]:
        index_names = ["NIFTY 50", "NIFTY BANK", "SENSEX", "INDIA VIX"]
        exchanges = ["NSE", "NSE", "BSE", "NSE"]
        quotes = await self.get_quotes(list(zip(exchanges, index_names)))

        res: List[Dict[str, Any]] = []
        for ex, name in zip(exchanges, index_names):
            q = quotes.get(f"{ex}:{name}")
            if q:
                q["symbol"] = name
                q["data_status"] = "LIVE" if get_market_status().get("is_open") else "HISTORICAL"
                res.append(q)
        return res

    async def get_market_status(self) -> Dict[str, Any]:
        return get_market_status()

    async def fetch_instruments(self, exchange: str) -> List[Dict[str, Any]]:
        return await self._instrument_catalogue.fetch_instruments(exchange)

    async def test_connection(self) -> Dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=self.QUOTE_TIMEOUT, headers=self.HEADERS) as client:
                entry = await self._fetch_chart(client, "^NSEI", {"range": "1d", "interval": "1d"}, retries=0)
                if entry:
                    return {
                        "status": "HEALTHY",
                        "provider": self.provider_name,
                        "connected": True,
                        "message": "Live Indian exchange market data feed is active.",
                    }
        except Exception:
            pass
        return {
            "status": "DEGRADED",
            "provider": self.provider_name,
            "connected": False,
            "message": "Live feed unreachable; prices will show as unavailable (no synthetic fallback).",
        }
