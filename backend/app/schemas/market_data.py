"""Pydantic V2 Schemas for Market Data API (Quotes, Candles, Indices, Status, Sync).
"""
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field


class QuoteResponse(BaseModel):
    """Real-time or delayed stock quote."""

    symbol: str
    exchange: str
    last_price: Decimal
    open_price: Optional[Decimal] = None
    high_price: Optional[Decimal] = None
    low_price: Optional[Decimal] = None
    previous_close: Optional[Decimal] = None
    change: Optional[Decimal] = None
    change_percent: Optional[Decimal] = None
    volume: Optional[int] = None
    bid_price: Optional[Decimal] = None
    ask_price: Optional[Decimal] = None
    timestamp: datetime
    data_status: str = Field(
        ...,
        description="Explicit classification: LIVE, DELAYED, HISTORICAL, DEMO, UNAVAILABLE",
    )
    provider: str

    model_config = ConfigDict(from_attributes=True)


class BatchQuotesRequest(BaseModel):
    """Batch quote lookup request."""

    symbols: List[str] = Field(
        ...,
        description="List of symbols or exchange:symbol pairs, e.g. ['RELIANCE', 'TCS'] or ['NSE:INFY']",
    )
    exchange: Optional[str] = Field(default="NSE", description="Default exchange if not specified in symbol")


class BatchQuotesResponse(BaseModel):
    """Batch quote lookup response."""

    quotes: Dict[str, QuoteResponse]
    count: int
    timestamp: datetime


class CandleResponse(BaseModel):
    """Single OHLCV candlestick bar."""

    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    data_status: str = "HISTORICAL"

    model_config = ConfigDict(from_attributes=True)


class HistoricalCandlesResponse(BaseModel):
    """Historical or intraday OHLCV candlestick series."""

    symbol: str
    exchange: str
    interval: str
    count: int
    candles: List[CandleResponse]
    data_status: str

    model_config = ConfigDict(from_attributes=True)


class IndexQuoteResponse(BaseModel):
    """Market benchmark index quote."""

    name: str
    exchange: str
    last_price: Decimal
    change: Optional[Decimal] = None
    change_percent: Optional[Decimal] = None
    high: Optional[Decimal] = None
    low: Optional[Decimal] = None
    timestamp: datetime
    data_status: str

    model_config = ConfigDict(from_attributes=True)


class TradingHours(BaseModel):
    pre_open: str
    regular: str
    post_market: str


class MarketStatusResponse(BaseModel):
    """Market status and current session timings in Asia/Kolkata."""

    exchange: str
    timezone: str
    current_time: datetime
    is_open: bool
    session: str
    is_trading_day: bool
    holiday_name: Optional[str] = None
    next_open: datetime
    next_close: Optional[datetime] = None
    trading_hours: TradingHours

    model_config = ConfigDict(from_attributes=True)


class SyncHistoryResponse(BaseModel):
    """Market data synchronization history item."""

    id: uuid.UUID
    provider: str
    exchange: str
    sync_type: str
    instrument_count: int
    successful_count: int
    failed_count: int
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_summary: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class MarketDataGapResponse(BaseModel):
    """Detected market data gap entry."""

    id: uuid.UUID
    stock_id: uuid.UUID
    provider: str
    interval: str
    missing_from: datetime
    missing_to: datetime
    detection_time: datetime
    resolution_status: str
    resolution_notes: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ProviderHealthResponse(BaseModel):
    """Market data provider diagnostic and health report."""

    provider: str
    status: str
    connected: bool
    message: str
    latency_ms: Optional[float] = None
    details: Optional[Dict[str, Any]] = None
