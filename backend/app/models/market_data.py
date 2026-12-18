import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, GUID, TimestampMixin


class MarketQuote(Base, TimestampMixin):
    """Latest tick/quote record for a stock instrument from a market-data provider."""

    __tablename__ = "market_quotes"

    stock_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # KITE, UPSTOX, SANDBOX
    exchange: Mapped[str] = mapped_column(String(10), nullable=False)  # NSE, BSE
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)

    last_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    open_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    high_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    low_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    previous_close: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    change: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    change_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    volume: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    bid_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    ask_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # Tick time
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # System arrival time
    data_status: Mapped[str] = mapped_column(String(20), default="LIVE", nullable=False)  # LIVE, DELAYED, HISTORICAL, DEMO, UNAVAILABLE

    __table_args__ = (
        Index("ix_market_quotes_exchange_symbol", "exchange", "symbol"),
        Index("ix_market_quotes_timestamp", "timestamp"),
    )

    stock = relationship("Stock", backref="market_quotes")


class MarketCandle(Base, TimestampMixin):
    """Historical and intraday OHLCV candle for technical analysis and backtesting."""

    __tablename__ = "market_candles"

    stock_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    exchange: Mapped[str] = mapped_column(String(10), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    interval: Mapped[str] = mapped_column(String(20), nullable=False)  # 1m, 5m, 15m, 30m, 1h, 1d, 1w, 1M

    candle_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    is_adjusted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    data_status: Mapped[str] = mapped_column(String(20), default="HISTORICAL", nullable=False)

    __table_args__ = (
        UniqueConstraint("stock_id", "interval", "candle_timestamp", name="uq_candle_stock_interval_time"),
        Index("ix_market_candles_lookup", "stock_id", "interval", "candle_timestamp"),
    )

    stock = relationship("Stock", backref="market_candles")


class ProviderInstrument(Base, TimestampMixin):
    """Mapping between an internal stock record and provider-specific instrument IDs (e.g. Kite instrument_token)."""

    __tablename__ = "provider_instruments"

    stock_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # KITE, UPSTOX, etc.
    exchange: Mapped[str] = mapped_column(String(10), nullable=False)  # NSE, BSE
    provider_instrument_id: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. "738561"
    provider_symbol: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. "RELIANCE"
    segment: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # NSE, BSE, NFO
    active_status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("provider", "exchange", "provider_instrument_id", name="uq_provider_instrument"),
        Index("ix_provider_instruments_provider_symbol", "provider", "exchange", "provider_symbol"),
    )

    stock = relationship("Stock", backref="provider_instruments")


class MarketDataSyncHistory(Base, TimestampMixin):
    """Audit log tracking market data syncs, instrument mapping updates, and historical backfills."""

    __tablename__ = "market_data_sync_history"

    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    exchange: Mapped[str] = mapped_column(String(10), nullable=False)
    sync_type: Mapped[str] = mapped_column(String(50), nullable=False)  # INSTRUMENT_MAP, QUOTE_SYNC, CANDLE_BACKFILL
    instrument_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    successful_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="IN_PROGRESS", nullable=False)  # IN_PROGRESS, COMPLETED, FAILED
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class MarketDataGap(Base, TimestampMixin):
    """Tracks detected missing candles or time intervals for targeted backfill recovery."""

    __tablename__ = "market_data_gaps"

    stock_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    interval: Mapped[str] = mapped_column(String(20), nullable=False)
    missing_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    missing_to: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    detection_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(20), default="DETECTED", nullable=False)  # DETECTED, RESOLVING, RESOLVED, IRRESOLVABLE
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    stock = relationship("Stock", backref="market_data_gaps")
