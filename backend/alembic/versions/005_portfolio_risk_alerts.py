"""Phase 6 tables for Portfolio Management, Advanced Risk Engine & Intelligent Alerting

Revision ID: 005_portfolio_risk_alerts
Revises: 004_ai_engine
Create Date: 2026-11-18 18:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from app.models.base import GUID

revision: str = "005_portfolio_risk_alerts"
down_revision: Union[str, None] = "004_ai_engine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Update portfolios table with base_currency, description, is_archived, archived_at, cash_balance, total_realized_pnl
    with op.batch_alter_table("portfolios", schema=None) as batch_op:
        batch_op.add_column(sa.Column("base_currency", sa.String(length=10), server_default="INR", nullable=False))
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("is_archived", sa.Boolean(), server_default=sa.text("0"), nullable=False))
        batch_op.add_column(sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("cash_balance", sa.Numeric(14, 2), server_default="1000000.00", nullable=False))
        batch_op.add_column(sa.Column("total_realized_pnl", sa.Numeric(14, 2), server_default="0.00", nullable=False))
        batch_op.create_index("ix_portfolios_is_archived", ["is_archived"], unique=False)
        batch_op.create_index("ix_portfolios_user_archived", ["user_id", "is_archived"], unique=False)

    # 2. portfolio_transactions table
    op.create_table(
        "portfolio_transactions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("portfolio_id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("transaction_type", sa.String(length=20), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("execution_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_type", sa.String(length=30), server_default="MANUAL", nullable=False),
        sa.Column("brokerage", sa.Numeric(10, 2), server_default="0.00", nullable=False),
        sa.Column("stt", sa.Numeric(10, 2), server_default="0.00", nullable=False),
        sa.Column("stamp_duty", sa.Numeric(10, 2), server_default="0.00", nullable=False),
        sa.Column("exchange_charges", sa.Numeric(10, 2), server_default="0.00", nullable=False),
        sa.Column("sebi_charges", sa.Numeric(10, 2), server_default="0.00", nullable=False),
        sa.Column("gst", sa.Numeric(10, 2), server_default="0.00", nullable=False),
        sa.Column("total_charges", sa.Numeric(10, 2), server_default="0.00", nullable=False),
        sa.Column("net_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("realized_pnl", sa.Numeric(14, 2), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("audit_trail_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_portfolio_transactions_id"), "portfolio_transactions", ["id"], unique=False)
    op.create_index(op.f("ix_portfolio_transactions_portfolio_id"), "portfolio_transactions", ["portfolio_id"], unique=False)
    op.create_index(op.f("ix_portfolio_transactions_stock_id"), "portfolio_transactions", ["stock_id"], unique=False)
    op.create_index(op.f("ix_portfolio_transactions_type"), "portfolio_transactions", ["transaction_type"], unique=False)
    op.create_index(op.f("ix_portfolio_transactions_exec_time"), "portfolio_transactions", ["execution_timestamp"], unique=False)
    op.create_index("ix_portfolio_tx_date", "portfolio_transactions", ["portfolio_id", "execution_timestamp"], unique=False)

    # 3. portfolio_snapshots table
    op.create_table(
        "portfolio_snapshots",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("portfolio_id", GUID(), nullable=False),
        sa.Column("snapshot_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("invested_capital", sa.Numeric(14, 2), nullable=False),
        sa.Column("cash_balance", sa.Numeric(14, 2), nullable=False),
        sa.Column("unrealized_pnl", sa.Numeric(14, 2), nullable=False),
        sa.Column("realized_pnl", sa.Numeric(14, 2), nullable=False),
        sa.Column("daily_pnl", sa.Numeric(14, 2), server_default="0.00", nullable=False),
        sa.Column("daily_return_percent", sa.Numeric(8, 4), server_default="0.0000", nullable=False),
        sa.Column("drawdown_percent", sa.Numeric(8, 4), server_default="0.0000", nullable=False),
        sa.Column("holdings_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("metrics_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_portfolio_snapshots_id"), "portfolio_snapshots", ["id"], unique=False)
    op.create_index(op.f("ix_portfolio_snapshots_portfolio_id"), "portfolio_snapshots", ["portfolio_id"], unique=False)
    op.create_index(op.f("ix_portfolio_snapshots_date"), "portfolio_snapshots", ["snapshot_date"], unique=False)
    op.create_index("ix_portfolio_snapshots_p_date", "portfolio_snapshots", ["portfolio_id", "snapshot_date"], unique=False)

    # 4. portfolio_risk_configs table
    op.create_table(
        "portfolio_risk_configs",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("portfolio_id", GUID(), nullable=False),
        sa.Column("max_single_stock_percent", sa.Numeric(6, 2), server_default="25.00", nullable=False),
        sa.Column("max_sector_percent", sa.Numeric(6, 2), server_default="40.00", nullable=False),
        sa.Column("max_drawdown_percent", sa.Numeric(6, 2), server_default="15.00", nullable=False),
        sa.Column("max_daily_loss_percent", sa.Numeric(6, 2), server_default="5.00", nullable=False),
        sa.Column("min_cash_percent", sa.Numeric(6, 2), server_default="10.00", nullable=False),
        sa.Column("max_positions", sa.Integer(), server_default="15", nullable=False),
        sa.Column("max_exchange_percent", sa.Numeric(6, 2), server_default="80.00", nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("portfolio_id", name="uq_portfolio_risk_config"),
    )
    op.create_index(op.f("ix_portfolio_risk_configs_id"), "portfolio_risk_configs", ["id"], unique=False)
    op.create_index(op.f("ix_portfolio_risk_configs_portfolio_id"), "portfolio_risk_configs", ["portfolio_id"], unique=True)

    # 5. portfolio_risk_history table
    op.create_table(
        "portfolio_risk_history",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("portfolio_id", GUID(), nullable=False),
        sa.Column("calculation_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("var_historical_95", sa.Numeric(8, 4), nullable=True),
        sa.Column("var_historical_99", sa.Numeric(8, 4), nullable=True),
        sa.Column("var_parametric_95", sa.Numeric(8, 4), nullable=True),
        sa.Column("var_parametric_99", sa.Numeric(8, 4), nullable=True),
        sa.Column("cvar_95", sa.Numeric(8, 4), nullable=True),
        sa.Column("cvar_99", sa.Numeric(8, 4), nullable=True),
        sa.Column("volatility_annualized", sa.Numeric(8, 4), nullable=True),
        sa.Column("beta", sa.Numeric(8, 4), nullable=True),
        sa.Column("sharpe_ratio", sa.Numeric(8, 4), nullable=True),
        sa.Column("sortino_ratio", sa.Numeric(8, 4), nullable=True),
        sa.Column("max_drawdown", sa.Numeric(8, 4), nullable=True),
        sa.Column("hhi_concentration", sa.Numeric(8, 4), nullable=True),
        sa.Column("top_position_percent", sa.Numeric(6, 2), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="SUCCESS", nullable=False),
        sa.Column("lookback_bars", sa.Integer(), server_default="252", nullable=False),
        sa.Column("metrics_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_portfolio_risk_history_id"), "portfolio_risk_history", ["id"], unique=False)
    op.create_index(op.f("ix_portfolio_risk_history_portfolio_id"), "portfolio_risk_history", ["portfolio_id"], unique=False)
    op.create_index(op.f("ix_portfolio_risk_history_calc_time"), "portfolio_risk_history", ["calculation_timestamp"], unique=False)

    # 6. user_alerts table
    op.create_table(
        "user_alerts",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("portfolio_id", GUID(), nullable=True),
        sa.Column("alert_type", sa.String(length=50), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=True),
        sa.Column("exchange", sa.String(length=10), server_default="NSE", nullable=True),
        sa.Column("condition_operator", sa.String(length=20), nullable=False),
        sa.Column("threshold_value", sa.Numeric(14, 4), nullable=False),
        sa.Column("secondary_threshold", sa.Numeric(14, 4), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("cooldown_minutes", sa.Integer(), server_default="60", nullable=False),
        sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trigger_value", sa.Numeric(14, 4), nullable=True),
        sa.Column("data_source", sa.String(length=50), nullable=True),
        sa.Column("data_status", sa.String(length=30), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_user_alerts_id"), "user_alerts", ["id"], unique=False)
    op.create_index(op.f("ix_user_alerts_user_id"), "user_alerts", ["user_id"], unique=False)
    op.create_index(op.f("ix_user_alerts_portfolio_id"), "user_alerts", ["portfolio_id"], unique=False)
    op.create_index(op.f("ix_user_alerts_type"), "user_alerts", ["alert_type"], unique=False)
    op.create_index(op.f("ix_user_alerts_symbol"), "user_alerts", ["symbol"], unique=False)
    op.create_index(op.f("ix_user_alerts_status"), "user_alerts", ["status"], unique=False)
    op.create_index("ix_user_alerts_status_type", "user_alerts", ["user_id", "status", "alert_type"], unique=False)

    # 7. alert_trigger_history table
    op.create_table(
        "alert_trigger_history",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("alert_id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("trigger_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trigger_value", sa.Numeric(14, 4), nullable=False),
        sa.Column("threshold_value", sa.Numeric(14, 4), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("data_source", sa.String(length=50), nullable=True),
        sa.Column("data_status", sa.String(length=30), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["alert_id"], ["user_alerts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_alert_trigger_history_id"), "alert_trigger_history", ["id"], unique=False)
    op.create_index(op.f("ix_alert_trigger_history_alert_id"), "alert_trigger_history", ["alert_id"], unique=False)
    op.create_index(op.f("ix_alert_trigger_history_user_id"), "alert_trigger_history", ["user_id"], unique=False)
    op.create_index(op.f("ix_alert_trigger_history_time"), "alert_trigger_history", ["trigger_timestamp"], unique=False)

    # 8. notifications table updates
    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.add_column(sa.Column("alert_id", GUID(), nullable=True))
        batch_op.add_column(sa.Column("severity", sa.String(length=20), server_default="INFO", nullable=False))
        batch_op.add_column(sa.Column("read_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("metadata_json", sa.Text(), nullable=True))
        batch_op.create_index("ix_notifications_alert_id", ["alert_id"], unique=False)
        batch_op.create_index("ix_notifications_user_read", ["user_id", "is_read"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("notifications", schema=None) as batch_op:
        batch_op.drop_index("ix_notifications_user_read")
        batch_op.drop_index("ix_notifications_alert_id")
        batch_op.drop_column("metadata_json")
        batch_op.drop_column("read_at")
        batch_op.drop_column("severity")
        batch_op.drop_column("alert_id")

    op.drop_table("alert_trigger_history")
    op.drop_table("user_alerts")
    op.drop_table("portfolio_risk_history")
    op.drop_table("portfolio_risk_configs")
    op.drop_table("portfolio_snapshots")
    op.drop_table("portfolio_transactions")

    with op.batch_alter_table("portfolios", schema=None) as batch_op:
        batch_op.drop_index("ix_portfolios_user_archived")
        batch_op.drop_index("ix_portfolios_is_archived")
        batch_op.drop_column("total_realized_pnl")
        batch_op.drop_column("cash_balance")
        batch_op.drop_column("archived_at")
        batch_op.drop_column("is_archived")
        batch_op.drop_column("description")
        batch_op.drop_column("base_currency")
