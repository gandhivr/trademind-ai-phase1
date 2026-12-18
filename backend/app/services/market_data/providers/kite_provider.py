"""Zerodha Kite Connect Market Data Provider Adapter.

Implements the MarketDataProvider interface for live Indian equity data
from Zerodha Kite Connect REST API.
"""
import csv
from datetime import datetime
from decimal import Decimal
import io
import logging
from typing import Any, Dict, List, Optional, Tuple
import httpx
from app.core.config import settings
from app.services.market_data.base import MarketDataProvider
from app.services.market_data.calendar import IST, get_market_status, to_ist

logger = logging.getLogger(__name__)


class KiteConnectProvider(MarketDataProvider):
    """Zerodha Kite Connect REST API Adapter."""

    BASE_URL = "https://api.kite.trade"

    INTERVAL_MAP = {
        "1m": "minute",
        "5m": "5minute",
        "15m": "15minute",
        "30m": "30minute",
        "1h": "60minute",
        "1d": "day",
        "1w": "day",  # Will aggregate or fetch daily
        "1M": "month",
    }

    def __init__(
        self,
        api_key: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> None:
        self.api_key = api_key or settings.MARKET_DATA_API_KEY
        self.access_token = access_token or settings.MARKET_DATA_ACCESS_TOKEN
        self._token_cache: Dict[str, str] = {}  # "NSE:INFY" -> instrument_token

    @property
    def provider_name(self) -> str:
        return "KITE"

    def _get_headers(self) -> Dict[str, str]:
        auth_header = f"token {self.api_key}:{self.access_token}" if self.access_token else ""
        return {
            "X-Kite-Version": "3",
            "Authorization": auth_header,
        }

    async def test_connection(self) -> Dict[str, Any]:
        """Test authentication and connectivity with Kite Connect API."""
        if not self.api_key or not self.access_token:
            return {
                "status": "UNCONFIGURED",
                "provider": self.provider_name,
                "connected": False,
                "message": "MARKET_DATA_API_KEY or MARKET_DATA_ACCESS_TOKEN is missing.",
            }

        url = f"{self.BASE_URL}/user/profile"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url, headers=self._get_headers())
                if resp.status_code == 200:
                    data = resp.json().get("data", {})
                    return {
                        "status": "HEALTHY",
                        "provider": self.provider_name,
                        "connected": True,
                        "user_id": data.get("user_id"),
                        "user_name": data.get("user_name"),
                        "message": "Kite Connect session is active and authenticated.",
                    }
                else:
                    return {
                        "status": "AUTH_FAILED",
                        "provider": self.provider_name,
                        "connected": False,
                        "status_code": resp.status_code,
                        "message": resp.text,
                    }
        except Exception as e:
            return {
                "status": "ERROR",
                "provider": self.provider_name,
                "connected": False,
                "message": str(e),
            }

    async def get_quote(self, exchange: str, symbol: str) -> Optional[Dict[str, Any]]:
        batch = await self.get_quotes([(exchange, symbol)])
        key = f"{exchange.upper()}:{symbol.upper()}"
        return batch.get(key)

    async def get_quotes(self, symbols: List[Tuple[str, str]]) -> Dict[str, Dict[str, Any]]:
        if not symbols or not self.access_token:
            return {}

        # Build query parameters: i=NSE:INFY&i=NSE:RELIANCE
        instruments = [f"{ex.upper()}:{sym.upper()}" for ex, sym in symbols]
        params = [("i", inst) for inst in instruments]
        url = f"{self.BASE_URL}/quote"

        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(url, params=params, headers=self._get_headers())
                if resp.status_code != 200:
                    logger.warning("Kite quote API returned %d: %s", resp.status_code, resp.text)
                    return {}

                data = resp.json().get("data", {})
                result: Dict[str, Dict[str, Any]] = {}
                now_ist = datetime.now(IST)

                for inst, q in data.items():
                    ohlc = q.get("ohlc", {})
                    depth = q.get("depth", {})
                    buy_depth = depth.get("buy", [{}])[0] if depth.get("buy") else {}
                    sell_depth = depth.get("sell", [{}])[0] if depth.get("sell") else {}

                    ex, sym = inst.split(":", 1) if ":" in inst else ("NSE", inst)
                    last_price = Decimal(str(q.get("last_price", 0)))
                    prev_close = Decimal(str(ohlc.get("close", 0))) if ohlc.get("close") else None

                    change = Decimal(str(q.get("net_change", 0))) if q.get("net_change") is not None else None
                    change_pct = None
                    if prev_close and prev_close > 0 and change is not None:
                        change_pct = round((change / prev_close) * Decimal("100"), 2)

                    result[inst] = {
                        "provider": self.provider_name,
                        "exchange": ex,
                        "symbol": sym,
                        "instrument_token": str(q.get("instrument_token")),
                        "last_price": last_price,
                        "open_price": Decimal(str(ohlc.get("open", 0))) if ohlc.get("open") else None,
                        "high_price": Decimal(str(ohlc.get("high", 0))) if ohlc.get("high") else None,
                        "low_price": Decimal(str(ohlc.get("low", 0))) if ohlc.get("low") else None,
                        "previous_close": prev_close,
                        "change": change,
                        "change_percent": change_pct,
                        "volume": q.get("volume"),
                        "bid_price": Decimal(str(buy_depth.get("price", 0))) if buy_depth.get("price") else None,
                        "ask_price": Decimal(str(sell_depth.get("price", 0))) if sell_depth.get("price") else None,
                        "timestamp": now_ist,
                        "received_at": now_ist,
                        "data_status": "LIVE",
                    }
                return result
        except Exception as e:
            logger.error("Kite get_quotes error: %s", e)
            return {}

    async def get_historical_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str,
        from_date: datetime,
        to_date: datetime,
    ) -> List[Dict[str, Any]]:
        # Instrument token is needed for Kite Historical API
        key = f"{exchange.upper()}:{symbol.upper()}"
        token = self._token_cache.get(key)
        if not token:
            # Attempt to resolve from quote
            quote = await self.get_quote(exchange, symbol)
            if quote and "instrument_token" in quote:
                token = quote["instrument_token"]
                self._token_cache[key] = token

        if not token:
            logger.warning("No instrument token available for Kite history %s", key)
            return []

        kite_interval = self.INTERVAL_MAP.get(interval, "day")
        from_str = to_ist(from_date).strftime("%Y-%m-%d %H:%M:%S")
        to_str = to_ist(to_date).strftime("%Y-%m-%d %H:%M:%S")

        url = f"{self.BASE_URL}/instruments/historical/{token}/{kite_interval}"
        params = {"from": from_str, "to": to_str}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, params=params, headers=self._get_headers())
                if resp.status_code != 200:
                    logger.warning("Kite historical API returned %d: %s", resp.status_code, resp.text)
                    return []

                raw_candles = resp.json().get("data", {}).get("candles", [])
                candles: List[Dict[str, Any]] = []

                for row in raw_candles:
                    # Format: [timestamp, open, high, low, close, volume, open_interest]
                    ts = datetime.fromisoformat(row[0]) if isinstance(row[0], str) else row[0]
                    candles.append({
                        "candle_timestamp": to_ist(ts),
                        "open": Decimal(str(row[1])),
                        "high": Decimal(str(row[2])),
                        "low": Decimal(str(row[3])),
                        "close": Decimal(str(row[4])),
                        "volume": int(row[5]),
                        "is_adjusted": False,
                        "data_status": "HISTORICAL",
                    })
                return candles
        except Exception as e:
            logger.error("Kite get_historical_candles error: %s", e)
            return []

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

    async def get_indices(self) -> List[Dict[str, Any]]:
        index_pairs = [
            ("NSE", "NIFTY 50"),
            ("NSE", "NIFTY BANK"),
            ("BSE", "SENSEX"),
            ("NSE", "INDIA VIX"),
        ]
        quotes = await self.get_quotes(index_pairs)
        return list(quotes.values())

    async def get_market_status(self) -> Dict[str, Any]:
        return get_market_status()

    async def fetch_instruments(self, exchange: str) -> List[Dict[str, Any]]:
        """Download Kite instrument master CSV and parse records for exchange."""
        url = f"{self.BASE_URL}/instruments"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return []

                reader = csv.DictReader(io.StringIO(resp.text))
                instruments: List[Dict[str, Any]] = []
                ex_filter = exchange.upper()

                for row in reader:
                    if row.get("exchange", "").upper() == ex_filter:
                        instruments.append({
                            "provider": self.provider_name,
                            "exchange": ex_filter,
                            "provider_instrument_id": row.get("instrument_token"),
                            "provider_symbol": row.get("tradingsymbol"),
                            "segment": row.get("segment"),
                            "active_status": "ACTIVE",
                        })
                return instruments
        except Exception as e:
            logger.error("Error fetching Kite instruments: %s", e)
            return []
