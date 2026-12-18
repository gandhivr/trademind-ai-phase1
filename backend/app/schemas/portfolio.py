import uuid
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schemas.stock import StockResponse


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = None
    is_paper_trading: bool = True
    initial_virtual_balance: Decimal = Field(default=Decimal("1000000.00"), ge=Decimal("0.00"))
    base_currency: str = Field(default="INR", max_length=10)


class PortfolioUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None


class HoldingCreate(BaseModel):
    symbol: str
    exchange: str = "NSE"
    quantity: int = Field(gt=0, description="Number of shares bought")
    average_buy_price: Decimal = Field(gt=Decimal("0.00"), description="Execution price per share")
    notes: Optional[str] = None


class HoldingUpdate(BaseModel):
    quantity: Optional[int] = Field(default=None, gt=0)
    average_buy_price: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    notes: Optional[str] = None


class HoldingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    stock: StockResponse
    quantity: int
    average_buy_price: Decimal
    current_price: Decimal
    invested_value: Decimal
    current_value: Decimal
    unrealized_pnl: Decimal
    unrealized_pnl_percent: Decimal
    realized_pnl: Decimal
    weight_percent: Decimal = Decimal("0.00")
    sector: Optional[str] = "Diversified"
    exchange: str = "NSE"
    notes: Optional[str] = None
    created_at: datetime
    is_sample_pricing: bool = False


class TransactionCreate(BaseModel):
    symbol: str
    exchange: str = "NSE"
    transaction_type: str = Field(..., description="BUY, SELL, DIVIDEND, SPLIT, BONUS, RIGHTS")
    quantity: int = Field(gt=0, description="Number of shares")
    price: Decimal = Field(ge=Decimal("0.00"), description="Execution price or dividend amount per share")
    execution_timestamp: Optional[datetime] = None
    source_type: str = Field(default="MANUAL", description="MANUAL, PAPER_TRADING, IMPORTED")

    # Optional user-specified fees (if None, auto-calculated via statutory cost calculator)
    brokerage: Optional[Decimal] = None
    stt: Optional[Decimal] = None
    stamp_duty: Optional[Decimal] = None
    exchange_charges: Optional[Decimal] = None
    sebi_charges: Optional[Decimal] = None
    gst: Optional[Decimal] = None
    notes: Optional[str] = None
    client_reference_id: Optional[str] = Field(default=None, max_length=100, description="Idempotency key / client reference")

    @field_validator("transaction_type")
    @classmethod
    def validate_tx_type(cls, v: str) -> str:
        valid = {"BUY", "SELL", "DIVIDEND", "SPLIT", "BONUS", "RIGHTS"}
        upper = v.upper()
        if upper not in valid:
            raise ValueError(f"Invalid transaction_type. Must be one of: {sorted(list(valid))}")
        return upper


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    portfolio_id: uuid.UUID
    stock_id: uuid.UUID
    symbol: str
    exchange: str
    company_name: Optional[str] = None
    transaction_type: str
    quantity: int
    price: Decimal
    execution_timestamp: datetime
    source_type: str
    brokerage: Decimal
    stt: Decimal
    stamp_duty: Decimal
    exchange_charges: Decimal
    sebi_charges: Decimal
    gst: Decimal
    total_charges: Decimal
    net_amount: Decimal
    realized_pnl: Optional[Decimal] = None
    notes: Optional[str] = None
    client_reference_id: Optional[str] = None
    created_at: datetime


class TransactionReverseRequest(BaseModel):
    reason: Optional[str] = Field(default="User requested correction/reversal", max_length=255)


class LedgerAuditResponse(BaseModel):
    portfolio_id: uuid.UUID
    is_consistent: bool
    total_transactions_evaluated: int
    computed_cash_balance: Decimal
    actual_cash_balance: Decimal
    discrepancy_cash: Decimal
    holdings_audited: int
    status: str
    message: str


class AllocationItem(BaseModel):
    category: str
    value: Decimal
    weight_percent: Decimal


class PortfolioAllocationResponse(BaseModel):
    portfolio_id: uuid.UUID
    by_stock: List[AllocationItem]
    by_sector: List[AllocationItem]
    by_exchange: List[AllocationItem]
    cash_value: Decimal
    cash_percent: Decimal
    invested_value: Decimal
    invested_percent: Decimal
    total_value: Decimal


class SnapshotItem(BaseModel):
    snapshot_date: datetime
    total_value: Decimal
    invested_capital: Decimal
    cash_balance: Decimal
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    daily_pnl: Decimal
    daily_return_percent: Decimal
    drawdown_percent: Decimal


class PortfolioPerformanceResponse(BaseModel):
    portfolio_id: uuid.UUID
    total_portfolio_value: Decimal
    invested_capital: Decimal
    cash_balance: Decimal
    total_unrealized_pnl: Decimal
    total_realized_pnl: Decimal
    total_pnl: Decimal
    total_return_percent: Decimal
    daily_pnl: Decimal
    daily_return_percent: Decimal
    max_drawdown_percent: Decimal
    snapshots: List[SnapshotItem]


class PortfolioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: Optional[str] = None
    base_currency: str = "INR"
    is_paper_trading: bool
    is_archived: bool = False
    archived_at: Optional[datetime] = None
    virtual_balance: Decimal
    cash_balance: Decimal
    total_invested: Decimal
    total_current_value: Decimal
    total_unrealized_pnl: Decimal
    total_realized_pnl: Decimal = Decimal("0.00")
    total_portfolio_value: Decimal
    holdings_count: int
    holdings: List[HoldingResponse]
    created_at: datetime
    updated_at: Optional[datetime] = None
    price_disclosure: str = "Valuations use verified historical closing or live exchange quotes with full statutory cost accounting."
