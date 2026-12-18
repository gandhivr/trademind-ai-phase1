"""Phase 4 market data tables for real-time quotes, historical candles, and instrument mapping

Revision ID: 003_market_data
Revises: 002_stock_master
Create Date: 2026-11-17 14:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from app.models.base import GUID

revision: str = "003_market_data"
down_revision: Union[str, None] = "002_stock_master"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. market_quotes
    op.create_table(
        "market_quotes",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("symbol", sa.String(length=50), nullable=False),
        sa.Column("last_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("open_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("high_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("low_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("previous_close", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("change", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("change_percent", sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column("volume", sa.BigInteger(), nullable=True),
        sa.Column("bid_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("ask_price", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data_status", sa.String(length=20), server_default="LIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_market_quotes_id"), "market_quotes", ["id"], unique=False)
    op.create_index(op.f("ix_market_quotes_stock_id"), "market_quotes", ["stock_id"], unique=False)
    op.create_index("ix_market_quotes_exchange_symbol", "market_quotes", ["exchange", "symbol"], unique=False)
    op.create_index("ix_market_quotes_timestamp", "market_quotes", ["timestamp"], unique=False)

    # 2. market_candles
    op.create_table(
        "market_candles",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("symbol", sa.String(length=50), nullable=False),
        sa.Column("interval", sa.String(length=20), nullable=False),
        sa.Column("candle_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("open", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("high", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("low", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("close", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("volume", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("is_adjusted", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("data_status", sa.String(length=20), server_default="HISTORICAL", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stock_id", "interval", "candle_timestamp", name="uq_candle_stock_interval_time"),
    )
    op.create_index(op.f("ix_market_candles_id"), "market_candles", ["id"], unique=False)
    op.create_index(op.f("ix_market_candles_stock_id"), "market_candles", ["stock_id"], unique=False)
    op.create_index("ix_market_candles_lookup", "market_candles", ["stock_id", "interval", "candle_timestamp"], unique=False)

    # 3. provider_instruments
    op.create_table(
        "provider_instruments",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("provider_instrument_id", sa.String(length=100), nullable=False),
        sa.Column("provider_symbol", sa.String(length=100), nullable=False),
        sa.Column("segment", sa.String(length=50), nullable=True),
        sa.Column("active_status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "exchange", "provider_instrument_id", name="uq_provider_instrument"),
    )
    op.create_index(op.f("ix_provider_instruments_id"), "provider_instruments", ["id"], unique=False)
    op.create_index(op.f("ix_provider_instruments_stock_id"), "provider_instruments", ["stock_id"], unique=False)
    op.create_index("ix_provider_instruments_provider_symbol", "provider_instruments", ["provider", "exchange", "provider_symbol"], unique=False)

    # 4. market_data_sync_history
    op.create_table(
        "market_data_sync_history",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("exchange", sa.String(length=10), nullable=False),
        sa.Column("sync_type", sa.String(length=50), nullable=False),
        sa.Column("instrument_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("successful_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="IN_PROGRESS", nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_market_data_sync_history_id"), "market_data_sync_history", ["id"], unique=False)

    # 5. market_data_gaps
    op.create_table(
        "market_data_gaps",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("stock_id", GUID(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("interval", sa.String(length=20), nullable=False),
        sa.Column("missing_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("missing_to", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detection_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolution_status", sa.String(length=20), server_default="DETECTED", nullable=False),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["stock_id"], ["stocks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_market_data_gaps_id"), "market_data_gaps", ["id"], unique=False)
    op.create_index(op.f("ix_market_data_gaps_stock_id"), "market_data_gaps", ["stock_id"], unique=False)


def downgrade() -> None:
    op.drop_table("market_data_gaps")
    op.drop_table("market_data_sync_history")
    op.drop_table("provider_instruments")
    op.drop_table("market_candles")
    op.drop_table("market_quotes")
