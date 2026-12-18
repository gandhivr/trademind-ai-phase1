import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, GUID, TimestampMixin


class Portfolio(Base, TimestampMixin):
    """User-specific portfolio supporting manual records, paper trading, and multi-portfolio management."""
    __tablename__ = "portfolios"

    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    base_currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    is_paper_trading: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Capital tracking
    virtual_balance: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("1000000.00"), nullable=False
    )
    cash_balance: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("1000000.00"), nullable=False
    )
    total_realized_pnl: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )

    __table_args__ = (
        Index("ix_portfolios_user_archived", "user_id", "is_archived"),
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="portfolios")
    holdings: Mapped[List["Holding"]] = relationship(
        "Holding", back_populates="portfolio", cascade="all, delete-orphan"
    )
    transactions: Mapped[List["PortfolioTransaction"]] = relationship(
        "PortfolioTransaction", back_populates="portfolio", cascade="all, delete-orphan",
        order_by="PortfolioTransaction.execution_timestamp.desc()"
    )
    snapshots: Mapped[List["PortfolioSnapshot"]] = relationship(
        "PortfolioSnapshot", back_populates="portfolio", cascade="all, delete-orphan",
        order_by="PortfolioSnapshot.snapshot_date.desc()"
    )
    risk_config: Mapped[Optional["PortfolioRiskConfig"]] = relationship(
        "PortfolioRiskConfig", back_populates="portfolio", uselist=False, cascade="all, delete-orphan"
    )
    risk_history: Mapped[List["PortfolioRiskHistory"]] = relationship(
        "PortfolioRiskHistory", back_populates="portfolio", cascade="all, delete-orphan",
        order_by="PortfolioRiskHistory.calculation_timestamp.desc()"
    )
    alerts: Mapped[List["UserAlert"]] = relationship(
        "UserAlert", back_populates="portfolio"
    )


class Holding(Base, TimestampMixin):
    """Current consolidated security holding derived from transaction history."""
    __tablename__ = "holdings"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stock_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    average_buy_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("portfolio_id", "stock_id", name="uq_portfolio_stock_holding"),
    )

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="holdings")
    stock: Mapped["Stock"] = relationship("Stock", back_populates="holdings")


class PortfolioTransaction(Base, TimestampMixin):
    """Immutable audit trail of individual buy, sell, dividend, and corporate-action transactions."""
    __tablename__ = "portfolio_transactions"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stock_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_type: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True
    )  # BUY, SELL, DIVIDEND, SPLIT, BONUS, RIGHTS
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    execution_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(
        String(30), default="MANUAL", nullable=False
    )  # MANUAL, PAPER_TRADING, IMPORTED

    # Statutory Taxes and Regulatory Fees (INR)
    brokerage: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    stt: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    stamp_duty: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    exchange_charges: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    sebi_charges: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    gst: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    total_charges: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)

    # Net Cash Amount (+ for sell/dividend, - for buy)
    net_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    realized_pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    audit_trail_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_portfolio_tx_date", "portfolio_id", "execution_timestamp"),
    )

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="transactions")
    stock: Mapped["Stock"] = relationship("Stock")


class PortfolioSnapshot(Base, TimestampMixin):
    """Historical mark-to-market valuations and equity curve tracking."""
    __tablename__ = "portfolio_snapshots"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    snapshot_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    total_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    invested_capital: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    unrealized_pnl: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    daily_pnl: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    daily_return_percent: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.0000"), nullable=False)
    drawdown_percent: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.0000"), nullable=False)
    holdings_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metrics_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_portfolio_snapshots_date", "portfolio_id", "snapshot_date"),
    )

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="snapshots")


class PortfolioRiskConfig(Base, TimestampMixin):
    """User-configurable risk limits and circuit breaker rules per portfolio."""
    __tablename__ = "portfolio_risk_configs"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("portfolios.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    max_single_stock_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("25.00"), nullable=False)
    max_sector_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("40.00"), nullable=False)
    max_drawdown_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("15.00"), nullable=False)
    max_daily_loss_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("5.00"), nullable=False)
    min_cash_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("10.00"), nullable=False)
    max_positions: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    max_exchange_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("80.00"), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="risk_config")


class PortfolioRiskHistory(Base, TimestampMixin):
    """Audit records of multi-asset VaR, CVaR, covariance, and downside risk calculations."""
    __tablename__ = "portfolio_risk_history"

    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    calculation_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    # Risk Metrics
    var_historical_95: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    var_historical_99: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    var_parametric_95: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    var_parametric_99: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    cvar_95: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    cvar_99: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    volatility_annualized: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    beta: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    sharpe_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    sortino_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    max_drawdown: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    hhi_concentration: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    top_position_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)

    status: Mapped[str] = mapped_column(String(30), default="SUCCESS", nullable=False)
    lookback_bars: Mapped[int] = mapped_column(Integer, default=252, nullable=False)
    metrics_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    portfolio: Mapped["Portfolio"] = relationship("Portfolio", back_populates="risk_history")
