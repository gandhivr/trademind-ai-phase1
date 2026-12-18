import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, GUID, TimestampMixin


class StockMasterSyncHistory(Base, TimestampMixin):
    """Audit log and execution history for official NSE & BSE security master imports."""

    __tablename__ = "stock_master_sync_history"

    exchange: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # NSE, BSE, ALL
    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    file_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    file_checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # SHA-256
    sync_mode: Mapped[str] = mapped_column(String(20), default="FULL", nullable=False)  # FULL, INCREMENTAL, DRY_RUN, MANUAL
    status: Mapped[str] = mapped_column(String(20), default="IN_PROGRESS", index=True, nullable=False)  # IN_PROGRESS, COMPLETED, FAILED, ROLLED_BACK

    total_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    added_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unchanged_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
