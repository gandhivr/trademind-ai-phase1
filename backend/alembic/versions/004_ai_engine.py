"""Phase 5 tables for AI Prediction, Technical Analysis & Intelligence Engine

Revision ID: 004_ai_engine
Revises: 003_market_data
Create Date: 2026-11-18 10:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from app.models.base import GUID

revision: str = "004_ai_engine"
down_revision: Union[str, None] = "003_market_data"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. ai_models
    op.create_table(
        "ai_models",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("model_type", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_models_id"), "ai_models", ["id"], unique=False)
    op.create_index(op.f("ix_ai_models_name"), "ai_models", ["name"], unique=True)

    # 2. ai_model_versions
    op.create_table(
        "ai_model_versions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("model_id", GUID(), nullable=False),
        sa.Column("version", sa.String(length=30), nullable=False),
        sa.Column("hyperparameters", sa.JSON(), nullable=True),
        sa.Column("feature_names", sa.JSON(), nullable=False),
        sa.Column("target_horizons", sa.JSON(), nullable=False),
        sa.Column("accuracy", sa.Float(), nullable=True),
        sa.Column("precision", sa.Float(), nullable=True),
        sa.Column("recall", sa.Float(), nullable=True),
        sa.Column("f1_score", sa.Float(), nullable=True),
        sa.Column("brier_score", sa.Float(), nullable=True),
        sa.Column("directional_accuracy", sa.Float(), nullable=True),
        sa.Column("sharpe_ratio", sa.Float(), nullable=True),
        sa.Column("max_drawdown", sa.Float(), nullable=True),
        sa.Column("artifact_path", sa.String(length=255), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["model_id"], ["ai_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_id", "version", name="uq_model_version"),
    )
    op.create_index(op.f("ix_ai_model_versions_id"), "ai_model_versions", ["id"], unique=False)
    op.create_index(op.f("ix_ai_model_versions_model_id"), "ai_model_versions", ["model_id"], unique=False)

    # 3. model_training_runs
    op.create_table(
        "model_training_runs",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("model_version_id", GUID(), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("symbol_universe", sa.JSON(), nullable=False),
        sa.Column("train_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("train_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("samples_count", sa.Integer(), nullable=False),
        sa.Column("features_count", sa.Integer(), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("metrics_summary", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["model_version_id"], ["ai_model_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_model_training_runs_id"), "model_training_runs", ["id"], unique=False)
    op.create_index(op.f("ix_model_training_runs_model_version_id"), "model_training_runs", ["model_version_id"], unique=False)

    # 4. stock_predictions
    op.create_table(
        "stock_predictions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("model_version_id", GUID(), nullable=True),
        sa.Column("horizon", sa.String(length=10), nullable=False),
        sa.Column("prediction_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_status", sa.String(length=20), nullable=False),
        sa.Column("predicted_direction", sa.String(length=15), nullable=False),
        sa.Column("probability_up", sa.Float(), nullable=False),
        sa.Column("probability_down", sa.Float(), nullable=False),
        sa.Column("probability_sideways", sa.Float(), nullable=False),
        sa.Column("confidence_level", sa.Float(), nullable=False),
        sa.Column("current_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("expected_return_min_pct", sa.Float(), nullable=False),
        sa.Column("expected_return_max_pct", sa.Float(), nullable=False),
        sa.Column("market_regime", sa.String(length=30), nullable=False),
        sa.Column("risk_level", sa.String(length=15), nullable=False),
        sa.Column("prediction_status", sa.String(length=25), nullable=False),
        sa.Column("key_positive_factors", sa.JSON(), nullable=False),
        sa.Column("key_negative_factors", sa.JSON(), nullable=False),
        sa.Column("invalidation_conditions", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_version_id"], ["ai_model_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_stock_predictions_id"), "stock_predictions", ["id"], unique=False)
    op.create_index(op.f("ix_stock_predictions_stock_id"), "stock_predictions", ["stock_id"], unique=False)
    op.create_index("ix_stock_pred_lookup", "stock_predictions", ["exchange", "symbol", "horizon", "prediction_timestamp"], unique=False)

    # 5. prediction_outcomes
    op.create_table(
        "prediction_outcomes",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("prediction_id", GUID(), nullable=False),
        sa.Column("actual_realized_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("actual_return_pct", sa.Float(), nullable=False),
        sa.Column("actual_direction", sa.String(length=15), nullable=False),
        sa.Column("is_direction_correct", sa.Boolean(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["prediction_id"], ["stock_predictions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("prediction_id"),
    )
    op.create_index(op.f("ix_prediction_outcomes_id"), "prediction_outcomes", ["id"], unique=False)

    # 6. ai_signal_history
    op.create_table(
        "ai_signal_history",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("signal", sa.String(length=20), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("technical_score", sa.Float(), nullable=False),
        sa.Column("ml_conviction_score", sa.Float(), nullable=False),
        sa.Column("regime_score", sa.Float(), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("rationale", sa.JSON(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_signal_history_id"), "ai_signal_history", ["id"], unique=False)
    op.create_index("ix_signal_history_sym_time", "ai_signal_history", ["exchange", "symbol", "timestamp"], unique=False)

    # 7. backtest_runs
    op.create_table(
        "backtest_runs",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("strategy_name", sa.String(length=60), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("symbols", sa.JSON(), nullable=False),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("initial_capital", sa.Float(), nullable=False),
        sa.Column("final_capital", sa.Float(), nullable=False),
        sa.Column("total_return_pct", sa.Float(), nullable=False),
        sa.Column("benchmark_symbol", sa.String(length=30), nullable=False),
        sa.Column("benchmark_return_pct", sa.Float(), nullable=False),
        sa.Column("alpha", sa.Float(), nullable=True),
        sa.Column("beta", sa.Float(), nullable=True),
        sa.Column("sharpe_ratio", sa.Float(), nullable=True),
        sa.Column("sortino_ratio", sa.Float(), nullable=True),
        sa.Column("max_drawdown_pct", sa.Float(), nullable=False),
        sa.Column("win_rate_pct", sa.Float(), nullable=False),
        sa.Column("profit_factor", sa.Float(), nullable=False),
        sa.Column("total_trades", sa.Integer(), nullable=False),
        sa.Column("brokerage_cost", sa.Float(), nullable=False),
        sa.Column("slippage_cost", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("equity_curve", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_backtest_runs_id"), "backtest_runs", ["id"], unique=False)
    op.create_index(op.f("ix_backtest_runs_user_id"), "backtest_runs", ["user_id"], unique=False)

    # 8. backtest_trades
    op.create_table(
        "backtest_trades",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("backtest_id", GUID(), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("position_type", sa.String(length=10), nullable=False),
        sa.Column("entry_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("exit_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("exit_price", sa.Float(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("gross_pnl", sa.Float(), nullable=False),
        sa.Column("net_pnl", sa.Float(), nullable=False),
        sa.Column("return_pct", sa.Float(), nullable=False),
        sa.Column("exit_reason", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["backtest_id"], ["backtest_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_backtest_trades_id"), "backtest_trades", ["id"], unique=False)
    op.create_index(op.f("ix_backtest_trades_backtest_id"), "backtest_trades", ["backtest_id"], unique=False)


def downgrade() -> None:
    op.drop_table("backtest_trades")
    op.drop_table("backtest_runs")
    op.drop_table("ai_signal_history")
    op.drop_table("prediction_outcomes")
    op.drop_table("stock_predictions")
    op.drop_table("model_training_runs")
    op.drop_table("ai_model_versions")
    op.drop_table("ai_models")
