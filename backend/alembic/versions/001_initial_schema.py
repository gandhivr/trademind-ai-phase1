"""Initial schema with users, stocks, watchlists, predictions, portfolios

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-11-17 11:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from app.models.base import GUID

# revision identifiers, used by Alembic.
revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="USER"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("workspace_type", sa.String(length=50), nullable=False, server_default="PERSONAL"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)
    op.create_index(op.f("ix_users_id"), "users", ["id"], unique=False)

    # 2. user_profiles
    op.create_table(
        "user_profiles",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("phone_number", sa.String(length=20), nullable=True),
        sa.Column("risk_tolerance", sa.String(length=50), nullable=False, server_default="MODERATE"),
        sa.Column("default_exchange", sa.String(length=10), nullable=False, server_default="NSE"),
        sa.Column("avatar_url", sa.String(length=255), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(op.f("ix_user_profiles_id"), "user_profiles", ["id"], unique=False)
    op.create_index(op.f("ix_user_profiles_user_id"), "user_profiles", ["user_id"], unique=True)

    # 3. stocks
    op.create_table(
        "stocks",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("sector", sa.String(length=100), nullable=False),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("isin", sa.String(length=20), nullable=True),
        sa.Column("demo_ltp", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("prev_close", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("fifty_two_week_high", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("fifty_two_week_low", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("market_cap", sa.String(length=50), nullable=False),
        sa.Column("pe_ratio", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("pb_ratio", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("is_sample_data", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("symbol", "exchange", name="uq_stock_symbol_exchange"),
    )
    op.create_index(op.f("ix_stocks_exchange"), "stocks", ["exchange"], unique=False)
    op.create_index(op.f("ix_stocks_id"), "stocks", ["id"], unique=False)
    op.create_index(op.f("ix_stocks_sector"), "stocks", ["sector"], unique=False)
    op.create_index(op.f("ix_stocks_symbol"), "stocks", ["symbol"], unique=False)

    # 4. watchlists
    op.create_table(
        "watchlists",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_watchlists_id"), "watchlists", ["id"], unique=False)
    op.create_index(op.f("ix_watchlists_user_id"), "watchlists", ["user_id"], unique=False)

    # 5. watchlist_items
    op.create_table(
        "watchlist_items",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("watchlist_id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["watchlist_id"], ["watchlists.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("watchlist_id", "stock_id", name="uq_watchlist_stock_item"),
    )
    op.create_index(op.f("ix_watchlist_items_id"), "watchlist_items", ["id"], unique=False)
    op.create_index(op.f("ix_watchlist_items_stock_id"), "watchlist_items", ["stock_id"], unique=False)
    op.create_index(op.f("ix_watchlist_items_watchlist_id"), "watchlist_items", ["watchlist_id"], unique=False)

    # 6. predictions
    op.create_table(
        "predictions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=True),
        sa.Column("horizon", sa.String(length=20), nullable=False),
        sa.Column("forecast_range_low", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("forecast_range_high", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("forecast_target", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("up_probability", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("down_probability", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("neutral_probability", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("confidence_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("signal", sa.String(length=20), nullable=False),
        sa.Column("model_version", sa.String(length=50), nullable=False),
        sa.Column("risk_classification", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="PENDING_MODEL_INTEGRATION"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("raw_parameters", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_predictions_id"), "predictions", ["id"], unique=False)
    op.create_index(op.f("ix_predictions_stock_id"), "predictions", ["stock_id"], unique=False)
    op.create_index(op.f("ix_predictions_user_id"), "predictions", ["user_id"], unique=False)

    # 7. prediction_features
    op.create_table(
        "prediction_features",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("prediction_id", GUID(), nullable=False),
        sa.Column("feature_name", sa.String(length=100), nullable=False),
        sa.Column("feature_value", sa.String(length=100), nullable=False),
        sa.Column("attribution_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["prediction_id"], ["predictions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_prediction_features_id"), "prediction_features", ["id"], unique=False)
    op.create_index(op.f("ix_prediction_features_prediction_id"), "prediction_features", ["prediction_id"], unique=False)

    # 8. portfolios
    op.create_table(
        "portfolios",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_paper_trading", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("virtual_balance", sa.Numeric(precision=14, scale=2), nullable=False, server_default="1000000.00"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_portfolios_id"), "portfolios", ["id"], unique=False)
    op.create_index(op.f("ix_portfolios_user_id"), "portfolios", ["user_id"], unique=False)

    # 9. holdings
    op.create_table(
        "holdings",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("portfolio_id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("average_buy_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("realized_pnl", sa.Numeric(precision=14, scale=2), nullable=False, server_default="0.00"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("portfolio_id", "stock_id", name="uq_portfolio_stock_holding"),
    )
    op.create_index(op.f("ix_holdings_id"), "holdings", ["id"], unique=False)
    op.create_index(op.f("ix_holdings_portfolio_id"), "holdings", ["portfolio_id"], unique=False)
    op.create_index(op.f("ix_holdings_stock_id"), "holdings", ["stock_id"], unique=False)

    # 10. trading_journal
    op.create_table(
        "trading_journal",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=True),
        sa.Column("entry_type", sa.String(length=20), nullable=False),
        sa.Column("price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=True),
        sa.Column("setup_reason", sa.Text(), nullable=False),
        sa.Column("lessons_learned", sa.Text(), nullable=True),
        sa.Column("tags", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_trading_journal_id"), "trading_journal", ["id"], unique=False)
    op.create_index(op.f("ix_trading_journal_stock_id"), "trading_journal", ["stock_id"], unique=False)
    op.create_index(op.f("ix_trading_journal_user_id"), "trading_journal", ["user_id"], unique=False)

    # 11. news_articles
    op.create_table(
        "news_articles",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("sentiment", sa.String(length=20), nullable=False),
        sa.Column("sentiment_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("related_symbols", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_news_articles_id"), "news_articles", ["id"], unique=False)

    # 12. notifications
    op.create_table(
        "notifications",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("notification_type", sa.String(length=50), nullable=False, server_default="SIGNAL"),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_notifications_id"), "notifications", ["id"], unique=False)
    op.create_index(op.f("ix_notifications_user_id"), "notifications", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("news_articles")
    op.drop_table("trading_journal")
    op.drop_table("holdings")
    op.drop_table("portfolios")
    op.drop_table("prediction_features")
    op.drop_table("predictions")
    op.drop_table("watchlist_items")
    op.drop_table("watchlists")
    op.drop_table("stocks")
    op.drop_table("user_profiles")
    op.drop_table("users")
