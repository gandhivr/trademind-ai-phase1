import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, GUID, TimestampMixin


class NewsArticle(Base, TimestampMixin):
    __tablename__ = "news_articles"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # MACRO, CORPORATE, MARKET
    sentiment: Mapped[str] = mapped_column(String(20), nullable=False)  # BULLISH, BEARISH, NEUTRAL
    sentiment_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    related_symbols: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class Notification(Base, TimestampMixin):
    """In-app notification record with read tracking, severity levels, and alert linkages."""
    __tablename__ = "notifications"

    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alert_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("user_alerts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(50), default="SIGNAL", nullable=False)
    # Types: SIGNAL, ALERT_TRIGGER, RISK_BREACH, SYSTEM, CORPORATE_ACTION
    severity: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)
    # Severity: INFO, WARNING, CRITICAL, SUCCESS

    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="notifications")
    alert: Mapped[Optional["UserAlert"]] = relationship("UserAlert", back_populates="notifications")
