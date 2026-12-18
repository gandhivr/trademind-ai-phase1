import uuid
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class RiskConfigRequest(BaseModel):
    max_single_stock_percent: Decimal = Field(default=Decimal("25.00"), ge=Decimal("1.00"), le=Decimal("100.00"))
    max_sector_percent: Decimal = Field(default=Decimal("40.00"), ge=Decimal("1.00"), le=Decimal("100.00"))
    max_drawdown_percent: Decimal = Field(default=Decimal("15.00"), ge=Decimal("1.00"), le=Decimal("100.00"))
    max_daily_loss_percent: Decimal = Field(default=Decimal("5.00"), ge=Decimal("0.50"), le=Decimal("50.00"))
    min_cash_percent: Decimal = Field(default=Decimal("10.00"), ge=Decimal("0.00"), le=Decimal("90.00"))
    max_positions: int = Field(default=15, ge=1, le=100)
    max_exchange_percent: Decimal = Field(default=Decimal("80.00"), ge=Decimal("10.00"), le=Decimal("100.00"))
    is_enabled: bool = True


class RiskConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    portfolio_id: uuid.UUID
    max_single_stock_percent: Decimal
    max_sector_percent: Decimal
    max_drawdown_percent: Decimal
    max_daily_loss_percent: Decimal
    min_cash_percent: Decimal
    max_positions: int
    max_exchange_percent: Decimal
    is_enabled: bool
    created_at: datetime
    updated_at: datetime


class RiskBreachItem(BaseModel):
    metric_name: str
    current_value: Decimal
    threshold_value: Decimal
    severity: str  # WARNING, CRITICAL
    message: str
    timestamp: datetime


class PortfolioRiskResponse(BaseModel):
    portfolio_id: uuid.UUID
    status: str  # SUCCESS, INSUFFICIENT_DATA, ERROR
    observation_count: int
    lookback_period: str
    data_status: str

    portfolio_exposure_percent: Decimal
    cash_percent: Decimal
    position_concentration_hhi: Decimal
    largest_position_percent: Decimal
    largest_position_symbol: Optional[str] = None
    sector_concentration: Dict[str, float]
    largest_sector_percent: Decimal
    largest_sector_name: Optional[str] = None

    portfolio_volatility_annualized: Optional[Decimal] = None
    var_historical_95: Optional[Decimal] = None
    var_historical_99: Optional[Decimal] = None
    var_parametric_95: Optional[Decimal] = None
    var_parametric_99: Optional[Decimal] = None
    cvar_95: Optional[Decimal] = None
    cvar_99: Optional[Decimal] = None
    var_inr_historical_95: Optional[Decimal] = None
    var_inr_historical_99: Optional[Decimal] = None
    max_drawdown_percent: Optional[Decimal] = None
    beta_benchmark: Optional[Decimal] = None
    benchmark_symbol: str = "NIFTY 50"
    sharpe_ratio: Optional[Decimal] = None
    sortino_ratio: Optional[Decimal] = None
    downside_deviation: Optional[Decimal] = None

    correlation_matrix: Dict[str, Dict[str, float]]
    active_breaches: List[RiskBreachItem]
    assumptions_and_limitations: List[str]


class PositionSizingRequest(BaseModel):
    available_capital: Decimal = Field(gt=Decimal("0.00"), description="Total trading capital in INR")
    entry_price: Decimal = Field(gt=Decimal("0.00"), description="Planned execution price")
    stop_loss_price: Decimal = Field(gt=Decimal("0.00"), description="Protective stop-loss exit price")
    max_risk_percent: Decimal = Field(default=Decimal("1.00"), gt=Decimal("0.00"), le=Decimal("20.00"), description="% of capital risked")
    trade_direction: str = Field(default="BUY", description="BUY (Long) or SELL (Short)")
    target_price: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"), description="Optional profit take target")
    exchange: str = Field(default="NSE", description="NSE or BSE")
    lot_size: int = Field(default=1, ge=1, description="Minimum tradeable lot size")
    slippage_pct: Decimal = Field(default=Decimal("0.05"), ge=Decimal("0.00"), le=Decimal("5.00"), description="Estimated execution slippage % (default 0.05%)")

    @field_validator("trade_direction")
    @classmethod
    def validate_dir(cls, v: str) -> str:
        upper = v.upper()
        if upper not in {"BUY", "SELL"}:
            raise ValueError("trade_direction must be BUY or SELL")
        return upper


class PositionSizingResponse(BaseModel):
    trade_direction: str
    entry_price: Decimal
    stop_loss_price: Decimal
    target_price: Optional[Decimal]
    max_risk_percent: Decimal
    max_risk_amount_inr: Decimal

    # Sizing breakdown: price-only vs all-in (with fees & slippage)
    price_only_quantity: int
    all_in_quantity: int
    max_permissible_quantity: int  # Bound by all-in risk budget and capital cap
    capital_required: Decimal
    price_only_risk_inr: Decimal
    all_in_risk_inr: Decimal
    max_loss_inr: Decimal

    risk_reward_ratio: Optional[Decimal]
    allocation_percent: Decimal
    slippage_cost: Decimal
    statutory_charges_total: Decimal
    estimated_transaction_costs: Dict[str, float]
    disclaimer: str = (
        "Estimates based on Indian statutory equity cash delivery schedules (STT, Stamp Duty, GST, Exchange). "
        "Stop-loss execution is not guaranteed during extreme slippage, market gaps, or circuit limits."
    )
