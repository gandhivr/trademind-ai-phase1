import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class StockResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    symbol: str
    name: str
    company_name: Optional[str] = None
    exchange: str
    sector: str = "Diversified"
    industry: Optional[str] = None
    isin: Optional[str] = None
    bse_scrip_code: Optional[str] = None
    series: Optional[str] = None
    security_type: str = "EQUITY"
    listing_status: str = "ACTIVE"
    is_sme: bool = False
    is_active: bool = True
    is_sample_data: bool = False
    source_name: Optional[str] = None
    source_updated_at: Optional[datetime] = None
    last_verified_at: Optional[datetime] = None

    # LIVE pricing from the exchange feed. last_price is None when no genuine price is
    # available (price_status="UNAVAILABLE") - clients must show "N/A", never a guess.
    last_price: Optional[Decimal] = None
    price_status: str = "UNAVAILABLE"  # LIVE | DELAYED | HISTORICAL | DEMO | UNAVAILABLE
    price_timestamp: Optional[datetime] = None
    price_provider: Optional[str] = None
    prev_close: Optional[Decimal] = None
    change: Optional[Decimal] = None
    change_percent: Optional[Decimal] = None

    # Legacy static seed price from the stock master (NOT a live price; kept for compatibility).
    demo_ltp: Optional[Decimal] = None
    fifty_two_week_high: Optional[Decimal] = None
    fifty_two_week_low: Optional[Decimal] = None
    market_cap: Optional[str] = None
    pe_ratio: Optional[Decimal] = None
    pb_ratio: Optional[Decimal] = None


class StockSearchItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    symbol: str
    name: str
    company_name: Optional[str] = None
    exchange: str
    bse_scrip_code: Optional[str] = None
    isin: Optional[str] = None
    series: Optional[str] = None
    sector: str = "Diversified"
    is_sme: bool = False
    listing_status: str = "ACTIVE"
    # Live pricing (see StockResponse). last_price None => show "N/A".
    last_price: Optional[Decimal] = None
    price_status: str = "UNAVAILABLE"
    price_timestamp: Optional[datetime] = None
    prev_close: Optional[Decimal] = None
    change: Optional[Decimal] = None
    change_percent: Optional[Decimal] = None
    # Legacy static seed price (NOT live).
    demo_ltp: Optional[Decimal] = None


class StockSummaryResponse(BaseModel):
    total_securities: int
    nse_count: int
    bse_count: int
    active_count: int
    sme_count: int
    unique_isins: int
    last_sync_time: Optional[datetime] = None
    last_source: Optional[str] = None


class StockMasterSyncRequest(BaseModel):
    exchange: str = Field(default="ALL", description="Target exchange: NSE, BSE, or ALL")
    sync_mode: str = Field(default="FULL", description="FULL or INCREMENTAL")
    dry_run: bool = Field(default=False, description="When True, validates parsing without saving to database")


class StockMasterImportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sync_id: Optional[uuid.UUID] = None
    exchange: str
    source_name: str
    file_name: Optional[str] = None
    file_checksum: Optional[str] = None
    sync_mode: str
    status: str
    total_records: int
    added_records: int
    updated_records: int
    unchanged_records: int
    error_records: int
    duration_seconds: float
    sample_added: List[str] = Field(default_factory=list)
    sample_updated: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)


class StockMasterPreviewResponse(BaseModel):
    exchange: str
    file_name: str
    total_detected_rows: int
    preview_rows: List[Dict[str, Any]]
