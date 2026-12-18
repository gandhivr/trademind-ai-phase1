"""SQLAlchemy 2.0 models for TradeMind AI Phase 5: AI Prediction, Technical Analysis & Intelligence Engine."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, GUID, TimestampMixin


class AIModel(Base, TimestampMixin):
    """Registered AI/ML or quantitative model architecture."""
    __tablename__ = "ai_models"

    name: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_type: Mapped[str] = mapped_column(String(50), nullable=False)  # BASELINE, LOGISTIC_REGRESSION, RANDOM_FOREST, GRADIENT_BOOSTING, ENSEMBLE
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    versions: Mapped[List["AIModelVersion"]] = relationship("AIModelVersion", back_populates="model", cascade="all, delete-orphan")


class AIModelVersion(Base, TimestampMixin):
    """Specific trained artifact and hyperparameter version of an AIModel."""
    __tablename__ = "ai_model_versions"

    model_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("ai_models.id", ondelete="CASCADE"), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(30), nullable=False)
    hyperparameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    feature_names: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    target_horizons: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)  # ["1d", "5d", "10d", "20d"]

    # Out-of-sample evaluation metrics
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    precision: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recall: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    f1_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    brier_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    directional_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sharpe_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_drawdown: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    artifact_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trained_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    model: Mapped["AIModel"] = relationship("AIModel", back_populates="versions")
    training_runs: Mapped[List["ModelTrainingRun"]] = relationship("ModelTrainingRun", back_populates="model_version")

    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_model_version"),
    )


class ModelTrainingRun(Base, TimestampMixin):
    """Historical audit of an execution training or walk-forward validation cycle."""
    __tablename__ = "model_training_runs"

    model_version_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("ai_model_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(10), default="NSE", nullable=False)
    symbol_universe: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    train_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    train_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    samples_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    features_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="COMPLETED", nullable=False)  # COMPLETED, FAILED, RUNNING
    metrics_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    model_version: Mapped["AIModelVersion"] = relationship("AIModelVersion", back_populates="training_runs")


class StockPredictionRecord(Base, TimestampMixin):
    """Generated research prediction for an equity over a defined horizon."""
    __tablename__ = "stock_predictions"

    stock_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    model_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID, ForeignKey("ai_model_versions.id", ondelete="SET NULL"), nullable=True)
    horizon: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # 1d, 5d, 10d, 20d

    prediction_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    data_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    data_status: Mapped[str] = mapped_column(String(20), default="HISTORICAL", nullable=False)

    predicted_direction: Mapped[str] = mapped_column(String(15), nullable=False)  # UP, DOWN, SIDEWAYS
    probability_up: Mapped[float] = mapped_column(Float, nullable=False)
    probability_down: Mapped[float] = mapped_column(Float, nullable=False)
    probability_sideways: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_level: Mapped[float] = mapped_column(Float, nullable=False)  # 0.0 to 1.0

    current_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    expected_return_min_pct: Mapped[float] = mapped_column(Float, nullable=False)
    expected_return_max_pct: Mapped[float] = mapped_column(Float, nullable=False)

    market_regime: Mapped[str] = mapped_column(String(30), nullable=False)  # BULLISH_TREND, BEARISH_TREND, SIDEWAYS, etc.
    risk_level: Mapped[str] = mapped_column(String(15), nullable=False)  # LOW, MEDIUM, HIGH
    prediction_status: Mapped[str] = mapped_column(String(25), default="AVAILABLE", nullable=False)  # AVAILABLE, INSUFFICIENT_DATA, LOW_CONFIDENCE

    key_positive_factors: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    key_negative_factors: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    invalidation_conditions: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    outcome: Mapped[Optional["PredictionOutcome"]] = relationship("PredictionOutcome", back_populates="prediction", uselist=False)

    __table_args__ = (
        Index("ix_stock_pred_lookup", "exchange", "symbol", "horizon", "prediction_timestamp"),
    )


class PredictionOutcome(Base, TimestampMixin):
    """Actual market realization tracked against historical predictions to evaluate model calibration."""
    __tablename__ = "prediction_outcomes"

    prediction_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("stock_predictions.id", ondelete="CASCADE"), unique=True, nullable=False)
    actual_realized_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    actual_return_pct: Mapped[float] = mapped_column(Float, nullable=False)
    actual_direction: Mapped[str] = mapped_column(String(15), nullable=False)  # UP, DOWN, SIDEWAYS
    is_direction_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    prediction: Mapped["StockPredictionRecord"] = relationship("StockPredictionRecord", back_populates="outcome")


class AISignalHistory(Base, TimestampMixin):
    """Multi-factor research conviction signals (Bullish, Bearish, Neutral)."""
    __tablename__ = "ai_signal_history"

    stock_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    signal: Mapped[str] = mapped_column(String(20), nullable=False)  # STRONG_BULLISH, BULLISH, NEUTRAL, BEARISH, STRONG_BEARISH, NO_SIGNAL
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)  # -1.0 to +1.0
    technical_score: Mapped[float] = mapped_column(Float, nullable=False)
    ml_conviction_score: Mapped[float] = mapped_column(Float, nullable=False)
    regime_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    rationale: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    __table_args__ = (
        Index("ix_signal_history_sym_time", "exchange", "symbol", "timestamp"),
    )


class BacktestRun(Base, TimestampMixin):
    """Complete historical backtest simulation record with risk and benchmark metrics."""
    __tablename__ = "backtest_runs"

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    strategy_name: Mapped[str] = mapped_column(String(60), nullable=False)
    exchange: Mapped[str] = mapped_column(String(10), default="NSE", nullable=False)
    symbols: Mapped[List[str]] = mapped_column(JSON, nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, default=1000000.0, nullable=False)
    final_capital: Mapped[float] = mapped_column(Float, nullable=False)
    total_return_pct: Mapped[float] = mapped_column(Float, nullable=False)
    benchmark_symbol: Mapped[str] = mapped_column(String(30), default="^NSEI", nullable=False)
    benchmark_return_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    alpha: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    beta: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sharpe_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sortino_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_drawdown_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    win_rate_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    profit_factor: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    total_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    brokerage_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    slippage_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="COMPLETED", nullable=False)
    equity_curve: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)

    trades: Mapped[List["BacktestTrade"]] = relationship("BacktestTrade", back_populates="backtest", cascade="all, delete-orphan")


class BacktestTrade(Base, TimestampMixin):
    """Individual trade executed in a historical backtest run."""
    __tablename__ = "backtest_trades"

    backtest_id: Mapped[uuid.UUID] = mapped_column(GUID, ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(10), nullable=False)
    symbol: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    position_type: Mapped[str] = mapped_column(String(10), nullable=False)  # BUY, SELL
    entry_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    exit_price: Mapped[float] = mapped_column(Float, nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_pnl: Mapped[float] = mapped_column(Float, nullable=False)
    net_pnl: Mapped[float] = mapped_column(Float, nullable=False)
    return_pct: Mapped[float] = mapped_column(Float, nullable=False)
    exit_reason: Mapped[str] = mapped_column(String(50), default="TARGET", nullable=False)  # TARGET, STOP_LOSS, TIMEOUT

    backtest: Mapped["BacktestRun"] = relationship("BacktestRun", back_populates="trades")
