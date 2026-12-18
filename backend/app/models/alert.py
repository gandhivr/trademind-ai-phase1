import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, GUID, TimestampMixin


class UserAlert(Base, TimestampMixin):
    """User-configured intelligent alert rules across price, indicators, portfolio risk, and system health."""
    __tablename__ = "user_alerts"

    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    portfolio_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("portfolios.id", ondelete="SET NULL"), nullable=True, index=True
    )

    alert_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Types: PRICE_ABOVE, PRICE_BELOW, PERCENT_CHANGE, RSI_THRESHOLD, MA_CROSSOVER,
    # MACD_CROSSOVER, VOLUME_SPIKE, PORTFOLIO_DRAWDOWN, POSITION_ALLOCATION_BREACH,
    # DAILY_PORTFOLIO_LOSS, AI_RELIABILITY_CHANGE, MARKET_DATA_STATUS_CHANGE, MARKET_DATA_OUTAGE

    symbol: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    exchange: Mapped[Optional[str]] = mapped_column(String(10), default="NSE", nullable=True)
    condition_operator: Mapped[str] = mapped_column(String(20), nullable=False)
    # Operators: GT, LT, GTE, LTE, CROSS_ABOVE, CROSS_BELOW, EQUALS, CHANGE_TO

    threshold_value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    secondary_threshold: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)

    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, index=True)
    # ACTIVE, PAUSED, TRIGGERED, EXPIRED

    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    last_evaluated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    trigger_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)

    data_source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    data_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("ix_user_alerts_status_type", "user_id", "status", "alert_type"),
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="alerts")
    portfolio: Mapped[Optional["Portfolio"]] = relationship("Portfolio", back_populates="alerts")
    trigger_history: Mapped[List["AlertTriggerHistory"]] = relationship(
        "AlertTriggerHistory", back_populates="alert", cascade="all, delete-orphan",
        order_by="AlertTriggerHistory.trigger_timestamp.desc()"
    )
    notifications: Mapped[List["Notification"]] = relationship(
        "Notification", back_populates="alert"
    )


class AlertTriggerHistory(Base, TimestampMixin):
    """Historical audit log of all alert triggers, evaluation values, and delivery contexts."""
    __tablename__ = "alert_trigger_history"

    alert_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("user_alerts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trigger_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    trigger_value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    threshold_value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    data_source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    data_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    # Relationships
    alert: Mapped["UserAlert"] = relationship("UserAlert", back_populates="trigger_history")
    user: Mapped["User"] = relationship("User")
