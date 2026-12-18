from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import Boolean, DateTime, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin


class Stock(Base, TimestampMixin):
    """Indian listed equity security master supporting both NSE and BSE markets."""

    __tablename__ = "stocks"

    symbol: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    company_name: Mapped[Optional[str]] = mapped_column(String(250), nullable=True)
    exchange: Mapped[str] = mapped_column(String(10), index=True, nullable=False)  # NSE, BSE
    isin: Mapped[Optional[str]] = mapped_column(String(20), index=True, nullable=True)
    bse_scrip_code: Mapped[Optional[str]] = mapped_column(String(20), index=True, nullable=True)
    series: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # EQ, BE, SM, ST, A, B, etc.
    security_type: Mapped[str] = mapped_column(String(50), default="EQUITY", nullable=False)  # EQUITY, SME_EQUITY, ETF
    sector: Mapped[str] = mapped_column(String(100), default="Diversified", index=True, nullable=False)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    listing_status: Mapped[str] = mapped_column(String(20), default="ACTIVE", index=True, nullable=False)  # ACTIVE, SUSPENDED, DELISTED, REVIEW

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    is_sme: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    is_sample_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    source_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Market figures (nullable for raw security-master imports; populated by demo seed or live feeds)
    demo_ltp: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    prev_close: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    fifty_two_week_high: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    fifty_two_week_low: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    market_cap: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    pe_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    pb_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)

    __table_args__ = (
        UniqueConstraint("symbol", "exchange", name="uq_stock_symbol_exchange"),
        Index("ix_stocks_exchange_symbol", "exchange", "symbol"),
        Index("ix_stocks_isin_exchange", "isin", "exchange"),
    )

    # Relationships
    watchlist_items: Mapped[List["WatchlistItem"]] = relationship(
        "WatchlistItem", back_populates="stock", cascade="all, delete-orphan"
    )
    holdings: Mapped[List["Holding"]] = relationship(
        "Holding", back_populates="stock", cascade="all, delete-orphan"
    )
    predictions: Mapped[List["Prediction"]] = relationship(
        "Prediction", back_populates="stock", cascade="all, delete-orphan"
    )
