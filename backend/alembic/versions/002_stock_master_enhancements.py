"""Stock master enhancements for NSE and BSE complete market database

Revision ID: 002_stock_master
Revises: 001_initial_schema
Create Date: 2026-11-17 12:56:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from app.models.base import GUID

revision: str = "002_stock_master"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Enhance stocks table with complete security master attributes
    with op.batch_alter_table("stocks", schema=None) as batch_op:
        batch_op.add_column(sa.Column("company_name", sa.String(length=250), nullable=True))
        batch_op.add_column(sa.Column("bse_scrip_code", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("series", sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column("security_type", sa.String(length=50), nullable=False, server_default="EQUITY"))
        batch_op.add_column(sa.Column("listing_status", sa.String(length=20), nullable=False, server_default="ACTIVE"))
        batch_op.add_column(sa.Column("is_sme", sa.Boolean(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("source_name", sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True))

        # Make demo figures nullable for security-master imports
        batch_op.alter_column("demo_ltp", existing_type=sa.Numeric(precision=12, scale=2), nullable=True)
        batch_op.alter_column("prev_close", existing_type=sa.Numeric(precision=12, scale=2), nullable=True)
        batch_op.alter_column("fifty_two_week_high", existing_type=sa.Numeric(precision=12, scale=2), nullable=True)
        batch_op.alter_column("fifty_two_week_low", existing_type=sa.Numeric(precision=12, scale=2), nullable=True)
        batch_op.alter_column("market_cap", existing_type=sa.String(length=50), nullable=True)

        batch_op.create_index(batch_op.f("ix_stocks_isin"), ["isin"], unique=False)
        batch_op.create_index(batch_op.f("ix_stocks_bse_scrip_code"), ["bse_scrip_code"], unique=False)
        batch_op.create_index(batch_op.f("ix_stocks_listing_status"), ["listing_status"], unique=False)
        batch_op.create_index(batch_op.f("ix_stocks_is_sme"), ["is_sme"], unique=False)
        batch_op.create_index("ix_stocks_exchange_symbol", ["exchange", "symbol"], unique=False)
        batch_op.create_index("ix_stocks_isin_exchange", ["isin", "exchange"], unique=False)

    # 2. Create stock_master_sync_history table
    op.create_table(
        "stock_master_sync_history",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("exchange", sa.String(length=20), nullable=False),
        sa.Column("source_name", sa.String(length=100), nullable=False),
        sa.Column("source_url", sa.String(length=255), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=True),
        sa.Column("file_checksum", sa.String(length=64), nullable=True),
        sa.Column("sync_mode", sa.String(length=20), nullable=False, server_default="FULL"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="IN_PROGRESS"),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("added_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unchanged_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("details_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_stock_master_sync_history_exchange"), "stock_master_sync_history", ["exchange"], unique=False)
    op.create_index(op.f("ix_stock_master_sync_history_status"), "stock_master_sync_history", ["status"], unique=False)
    op.create_index(op.f("ix_stock_master_sync_history_id"), "stock_master_sync_history", ["id"], unique=False)


def downgrade() -> None:
    op.drop_table("stock_master_sync_history")
    with op.batch_alter_table("stocks", schema=None) as batch_op:
        batch_op.drop_index("ix_stocks_isin_exchange")
        batch_op.drop_index("ix_stocks_exchange_symbol")
        batch_op.drop_index(batch_op.f("ix_stocks_is_sme"))
        batch_op.drop_index(batch_op.f("ix_stocks_listing_status"))
        batch_op.drop_index(batch_op.f("ix_stocks_bse_scrip_code"))
        batch_op.drop_index(batch_op.f("ix_stocks_isin"))
        batch_op.drop_column("last_verified_at")
        batch_op.drop_column("source_updated_at")
        batch_op.drop_column("source_name")
        batch_op.drop_column("is_sme")
        batch_op.drop_column("listing_status")
        batch_op.drop_column("security_type")
        batch_op.drop_column("series")
        batch_op.drop_column("bse_scrip_code")
        batch_op.drop_column("company_name")
