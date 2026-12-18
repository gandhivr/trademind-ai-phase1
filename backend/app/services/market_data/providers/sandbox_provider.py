"""Sandbox / Deterministic Mock Provider for TradeMind AI Phase 4.

Provides realistic Indian market quotes, OHLCV candles, indices, and instrument mapping
for local development, continuous integration, and offline evaluation without paid broker subscriptions.
All data produced is explicitly marked with data_status="DEMO" to uphold data transparency.
"""
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import math
from typing import Any, Dict, List, Optional, Tuple
from app.services.market_data.base import MarketDataProvider
from app.services.market_data.calendar import IST, get_market_status, to_ist

# Baseline prices for well-known Indian securities to anchor realistic synthetic movement
BASE_PRICES: Dict[str, Decimal] = {
    "COCHINSHIP": Decimal("1147.00"),
    "540678": Decimal("1147.00"),
    "RELIANCE": Decimal("1367.00"),
    "500325": Decimal("1367.00"),
    "TCS": Decimal("2406.60"),
    "532540": Decimal("2406.60"),
    "HDFCBANK": Decimal("815.00"),
    "500180": Decimal("815.00"),
    "INFY": Decimal("1130.00"),
    "500209": Decimal("1130.00"),
    "ICICIBANK": Decimal("1598.70"),
    "532174": Decimal("1598.70"),
    "BHARTIARTL": Decimal("2138.30"),
    "532454": Decimal("2138.30"),
    "SBIN": Decimal("1108.60"),
    "500112": Decimal("1108.60"),
    "ITC": Decimal("293.30"),
    "500875": Decimal("293.30"),
    "LT": Decimal("4155.50"),
    "500510": Decimal("4155.50"),
    "TATAMOTORS": Decimal("785.00"),
    "500570": Decimal("785.00"),
    "KOTAKBANK": Decimal("497.25"),
    "HINDUNILVR": Decimal("2009.90"),
    "AXISBANK": Decimal("1369.00"),
    "BAJFINANCE": Decimal("1121.10"),
    "MARUTI": Decimal("12625.00"),
    "MRF": Decimal("128840.00"),
    "PAGEIND": Decimal("31105.00"),
    "ULTRACEMCO": Decimal("12290.00"),
    "DIVISLAB": Decimal("11150.00"),
    "BAJAJ-AUTO": Decimal("10770.00"),
    "APOLLOHOSP": Decimal("8712.50"),
    "EICHERMOT": Decimal("7828.00"),
    "PERSISTENT": Decimal("5911.00"),
    "HEROMOTOCO": Decimal("5329.00"),
    "HAL": Decimal("4727.00"),
    "BSE": Decimal("3864.90"),
    "MCX": Decimal("3705.40"),
    "TRENT": Decimal("3176.30"),
    "GRASIM": Decimal("3054.80"),
    "ADANIENT": Decimal("2745.10"),
    "ASIANPAINT": Decimal("2625.00"),
    "ADANIPORTS": Decimal("1917.00"),
    "PAYTM": Decimal("1903.40"),
    "MAZDOCK": Decimal("1847.00"),
    "SUNPHARMA": Decimal("1870.00"),
    "TECHM": Decimal("1762.00"),
    "CDSL": Decimal("1439.80"),
    "DRREDDY": Decimal("1388.00"),
    "CIPLA": Decimal("1388.00"),
    "HCLTECH": Decimal("1355.70"),
    "JSWSTEEL": Decimal("1332.00"),
    "NESTLEIND": Decimal("1294.30"),
    "HINDALCO": Decimal("927.75"),
    "IRCTC": Decimal("449.35"),
    "BEL": Decimal("399.55"),
    "COALINDIA": Decimal("391.55"),
    "NYKAA": Decimal("358.00"),
    "TATAPOWER": Decimal("344.50"),
    "NTPC": Decimal("321.80"),
    "BPCL": Decimal("305.80"),
    "POWERGRID": Decimal("258.00"),
    "VEDL": Decimal("255.03"),
    "ONGC": Decimal("223.52"),
    "RVNL": Decimal("195.50"),
    "WIPRO": Decimal("189.89"),
    "GAIL": Decimal("187.00"),
    "IOC": Decimal("145.56"),
    "IRFC": Decimal("82.65"),
    "SUZLON": Decimal("37.19"),
    "IDEA": Decimal("12.30"),
    "ZOMATO": Decimal("265.00"),
    "JIOFIN": Decimal("315.00"),
    "LICHSGFIN": Decimal("610.00"),
    "500253": Decimal("611.00"),
    "NIFTY 50": Decimal("25387.40"),
    "NIFTY BANK": Decimal("62273.25"),
    "SENSEX": Decimal("82649.13"),
    "INDIA VIX": Decimal("15.48"),
}


def _deterministic_hash_float(seed_str: str) -> float:
    """Produce a deterministic float between 0.0 and 1.0 from a string seed."""
    digest = hashlib.md5(seed_str.encode("utf-8")).hexdigest()
    int_val = int(digest[:8], 16)
    return int_val / float(0xFFFFFFFF)


class SandboxProvider(MarketDataProvider):
    """Deterministic, high-fidelity sandbox market data provider."""

    @property
    def provider_name(self) -> str:
        return "SANDBOX"

    def _get_base_price(self, symbol: str) -> Decimal:
        norm = symbol.upper().replace(".NS", "").replace(".BO", "")
        if norm in BASE_PRICES:
            return BASE_PRICES[norm]
        # Generate stable anchor from symbol name if not in dictionary
        val = 100.0 + (_deterministic_hash_float(norm) * 2400.0)
        return Decimal(f"{val:.2f}")

    def _generate_synthetic_quote(self, exchange: str, symbol: str, ts: Optional[datetime] = None) -> Dict[str, Any]:
        curr_ts = to_ist(ts or datetime.now(IST))
        base = self._get_base_price(symbol)

        # Deterministic variation using symbol and current minute/hour
        time_seed = f"{symbol}_{curr_ts.strftime('%Y%m%d%H%M')}"
        rnd1 = _deterministic_hash_float(time_seed + "_1")
        rnd2 = _deterministic_hash_float(time_seed + "_2")
        rnd3 = _deterministic_hash_float(time_seed + "_3")

        # Slight price oscillation (+/- 2%)
        oscillation = Decimal(str(round((rnd1 - 0.48) * 0.04, 4)))
        last_price = round(base * (Decimal("1") + oscillation), 2)
        previous_close = base

        change = round(last_price - previous_close, 2)
        change_pct = round((change / previous_close) * Decimal("100"), 2)

        # Realistic high and low bounds
        high_price = round(max(last_price, previous_close) * (Decimal("1") + Decimal(str(round(rnd2 * 0.015, 4)))), 2)
        low_price = round(min(last_price, previous_close) * (Decimal("1") - Decimal(str(round(rnd3 * 0.015, 4)))), 2)
        open_price = round(previous_close * (Decimal("1") + Decimal(str(round((rnd1 - 0.5) * 0.01, 4)))), 2)

        high_price = max(high_price, last_price, open_price)
        low_price = min(low_price, last_price, open_price)

        volume = int(50000 + (rnd1 * 450000))

        return {
            "provider": self.provider_name,
            "exchange": exchange.upper(),
            "symbol": symbol.upper(),
            "last_price": last_price,
            "open_price": open_price,
            "high_price": high_price,
            "low_price": low_price,
            "previous_close": previous_close,
            "change": change,
            "change_percent": change_pct,
            "volume": volume,
            "bid_price": round(last_price * Decimal("0.9995"), 2),
            "ask_price": round(last_price * Decimal("1.0005"), 2),
            "timestamp": curr_ts,
            "received_at": curr_ts,
            "data_status": "DEMO",
        }

    async def get_quote(self, exchange: str, symbol: str) -> Optional[Dict[str, Any]]:
        return self._generate_synthetic_quote(exchange, symbol)

    async def get_quotes(self, symbols: List[Tuple[str, str]]) -> Dict[str, Dict[str, Any]]:
        result: Dict[str, Dict[str, Any]] = {}
        for ex, sym in symbols:
            key = f"{ex.upper()}:{sym.upper()}"
            result[key] = self._generate_synthetic_quote(ex, sym)
        return result

    def _interval_to_delta(self, interval: str) -> timedelta:
        mapping = {
            "1m": timedelta(minutes=1),
            "5m": timedelta(minutes=5),
            "15m": timedelta(minutes=15),
            "30m": timedelta(minutes=30),
            "1h": timedelta(hours=1),
            "1d": timedelta(days=1),
            "1w": timedelta(weeks=1),
            "1M": timedelta(days=30),
        }
        return mapping.get(interval, timedelta(days=1))

    async def get_historical_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str,
        from_date: datetime,
        to_date: datetime,
    ) -> List[Dict[str, Any]]:
        candles: List[Dict[str, Any]] = []
        base = self._get_base_price(symbol)
        step = self._interval_to_delta(interval)

        start_dt = to_ist(from_date)
        end_dt = to_ist(to_date)
        if start_dt > end_dt:
            start_dt, end_dt = end_dt, start_dt

        curr_time = start_dt
        current_close = base
        count = 0
        max_candles = 1500  # Guardrail against giant queries

        while curr_time <= end_dt and count < max_candles:
            # Skip non-trading weekends for daily/intraday candles
            if interval in ("1d", "1m", "5m", "15m", "30m", "1h") and curr_time.weekday() >= 5:
                curr_time += step
                continue

            time_str = curr_time.strftime("%Y%m%d%H%M")
            h1 = _deterministic_hash_float(f"{symbol}_{time_str}_1")
            h2 = _deterministic_hash_float(f"{symbol}_{time_str}_2")
            h3 = _deterministic_hash_float(f"{symbol}_{time_str}_3")

            open_p = current_close
            pct_change = (h1 - 0.49) * 0.03
            close_p = round(open_p * (Decimal("1") + Decimal(str(round(pct_change, 4)))), 2)

            high_p = round(max(open_p, close_p) * (Decimal("1") + Decimal(str(round(h2 * 0.015, 4)))), 2)
            low_p = round(min(open_p, close_p) * (Decimal("1") - Decimal(str(round(h3 * 0.015, 4)))), 2)

            high_p = max(high_p, open_p, close_p)
            low_p = min(low_p, open_p, close_p)
            vol = int(10000 + (h1 * 200000))

            candles.append({
                "candle_timestamp": curr_time,
                "open": open_p,
                "high": high_p,
                "low": low_p,
                "close": close_p,
                "volume": vol,
                "is_adjusted": False,
                "data_status": "DEMO",
            })

            current_close = close_p
            curr_time += step
            count += 1

        return candles

    async def get_intraday_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str = "5m",
    ) -> List[Dict[str, Any]]:
        now_ist = datetime.now(IST)
        start_of_day = now_ist.replace(hour=9, minute=15, second=0, microsecond=0)
        if now_ist < start_of_day:
            start_of_day -= timedelta(days=1)
            start_of_day = start_of_day.replace(hour=9, minute=15)

        return await self.get_historical_candles(
            exchange=exchange,
            symbol=symbol,
            interval=interval,
            from_date=start_of_day,
            to_date=now_ist,
        )

    async def get_indices(self) -> List[Dict[str, Any]]:
        indices = ["NIFTY 50", "NIFTY BANK", "SENSEX", "INDIA VIX"]
        res: List[Dict[str, Any]] = []
        for name in indices:
            ex = "NSE" if "NIFTY" in name or "VIX" in name else "BSE"
            res.append(self._generate_synthetic_quote(ex, name))
        return res

    async def get_market_status(self) -> Dict[str, Any]:
        return get_market_status()

    async def fetch_instruments(self, exchange: str) -> List[Dict[str, Any]]:
        instruments: List[Dict[str, Any]] = []
        for sym, price in BASE_PRICES.items():
            if "NIFTY" in sym or "SENSEX" in sym or "VIX" in sym:
                continue
            token = str(abs(hash(f"{exchange}_{sym}")) % 900000 + 100000)
            instruments.append({
                "provider": self.provider_name,
                "exchange": exchange.upper(),
                "provider_instrument_id": token,
                "provider_symbol": sym,
                "segment": exchange.upper(),
                "active_status": "ACTIVE",
            })
        return instruments

    async def test_connection(self) -> Dict[str, Any]:
        return {
            "status": "HEALTHY",
            "provider": self.provider_name,
            "connected": True,
            "latency_ms": 1.2,
            "message": "Sandbox provider is fully operational. Synthetic market feeds active.",
        }
