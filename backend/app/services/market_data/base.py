"""Abstract Base Class for Indian Stock Market Data Providers.

Enables clean decoupling between market-data consumers and external broker APIs
(Zerodha Kite Connect, Upstox, Angel One, or Sandbox mock provider).
"""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


class MarketDataProvider(ABC):
    """Abstract interface defining required provider capabilities."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the uppercase identifier of this provider (e.g. 'KITE', 'UPSTOX', 'SANDBOX')."""
        pass

    @abstractmethod
    async def get_quote(self, exchange: str, symbol: str) -> Optional[Dict[str, Any]]:
        """Fetch the latest quote/tick for a single instrument."""
        pass

    @abstractmethod
    async def get_quotes(self, symbols: List[Tuple[str, str]]) -> Dict[str, Dict[str, Any]]:
        """Fetch quotes in bulk for a list of (exchange, symbol) tuples."""
        pass

    @abstractmethod
    async def get_historical_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str,
        from_date: datetime,
        to_date: datetime,
    ) -> List[Dict[str, Any]]:
        """Fetch historical OHLCV candles within a given date range.

        Supported intervals: 1m, 5m, 15m, 30m, 1h, 1d, 1w, 1M.
        """
        pass

    @abstractmethod
    async def get_intraday_candles(
        self,
        exchange: str,
        symbol: str,
        interval: str = "5m",
    ) -> List[Dict[str, Any]]:
        """Fetch current session intraday candles."""
        pass

    @abstractmethod
    async def get_indices(self) -> List[Dict[str, Any]]:
        """Fetch quotes for key Indian indices (NIFTY 50, NIFTY BANK, SENSEX, INDIA VIX)."""
        pass

    @abstractmethod
    async def get_market_status(self) -> Dict[str, Any]:
        """Fetch market status according to current provider."""
        pass

    @abstractmethod
    async def fetch_instruments(self, exchange: str) -> List[Dict[str, Any]]:
        """Fetch provider-specific instrument master list (for token mapping)."""
        pass

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        """Verify API credentials, network reachability, and session health."""
        pass
