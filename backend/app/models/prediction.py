import uuid
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, GUID, TimestampMixin


class Prediction(Base, TimestampMixin):
    __tablename__ = "predictions"

    stock_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    horizon: Mapped[str] = mapped_column(String(20), nullable=False)  # INTRADAY, SWING, POSITIONAL, LONGTERM
    forecast_range_low: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    forecast_range_high: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    forecast_target: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    up_probability: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    down_probability: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    neutral_probability: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)

    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    signal: Mapped[str] = mapped_column(String(20), nullable=False)  # BULLISH, BEARISH, NEUTRAL
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    risk_classification: Mapped[str] = mapped_column(String(20), nullable=False)  # LOW, MEDIUM, HIGH

    status: Mapped[str] = mapped_column(
        String(50), default="PENDING_MODEL_INTEGRATION", nullable=False
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    raw_parameters: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    stock: Mapped["Stock"] = relationship("Stock", back_populates="predictions")
    features: Mapped[List["PredictionFeature"]] = relationship(
        "PredictionFeature", back_populates="prediction", cascade="all, delete-orphan"
    )


class PredictionFeature(Base, TimestampMixin):
    __tablename__ = "prediction_features"

    prediction_id: Mapped[uuid.UUID] = mapped_column(
        GUID, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feature_name: Mapped[str] = mapped_column(String(100), nullable=False)
    feature_value: Mapped[str] = mapped_column(String(100), nullable=False)
    attribution_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # TECHNICAL, MOMENTUM, MACRO, ORDER_FLOW

    # Relationships
    prediction: Mapped["Prediction"] = relationship("Prediction", back_populates="features")
