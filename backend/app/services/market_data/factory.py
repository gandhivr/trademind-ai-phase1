"""Market Data Provider Factory.

Instantiates and returns the configured market data provider instance.
"""
from app.core.config import settings
from app.services.market_data.base import MarketDataProvider
from app.services.market_data.providers.kite_provider import KiteConnectProvider
from app.services.market_data.providers.live_exchange_provider import LiveExchangeProvider
from app.services.market_data.providers.sandbox_provider import SandboxProvider


def get_market_data_provider() -> MarketDataProvider:
    """Return the active MarketDataProvider based on application settings."""
    provider_name = settings.MARKET_DATA_PROVIDER.upper()

    if provider_name == "KITE":
        return KiteConnectProvider()
    elif provider_name == "SANDBOX":
        return SandboxProvider()
    elif provider_name in ("LIVE", "LIVE_EXCHANGE", "AUTO", "REAL"):
        return LiveExchangeProvider()
    else:
        # Default to LiveExchangeProvider for genuine real-time Indian equity quotes
        return LiveExchangeProvider()
