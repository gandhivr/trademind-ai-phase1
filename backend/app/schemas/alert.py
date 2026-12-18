import uuid
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class AlertCreateRequest(BaseModel):
    alert_type: str = Field(..., description="PRICE_ABOVE, PRICE_BELOW, PERCENT_CHANGE, RSI_THRESHOLD, MA_CROSSOVER, MACD_CROSSOVER, VOLUME_SPIKE, PORTFOLIO_DRAWDOWN, POSITION_ALLOCATION_BREACH, DAILY_PORTFOLIO_LOSS, AI_RELIABILITY_CHANGE, MARKET_DATA_STATUS_CHANGE, MARKET_DATA_OUTAGE")
    symbol: Optional[str] = None
    exchange: Optional[str] = "NSE"
    portfolio_id: Optional[uuid.UUID] = None
    condition_operator: str = Field(..., description="GT, LT, GTE, LTE, CROSS_ABOVE, CROSS_BELOW, EQUALS, CHANGE_TO")
    threshold_value: Decimal = Field(..., description="Numerical trigger threshold or target level")
    secondary_threshold: Optional[Decimal] = None
    cooldown_minutes: int = Field(default=60, ge=1, le=10080, description="Minimum minutes before alert re-triggers")
    notes: Optional[str] = None

    @field_validator("alert_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        valid_types = {
            "PRICE_ABOVE", "PRICE_BELOW", "PERCENT_CHANGE", "RSI_THRESHOLD",
            "MA_CROSSOVER", "MACD_CROSSOVER", "VOLUME_SPIKE", "PORTFOLIO_DRAWDOWN",
            "POSITION_ALLOCATION_BREACH", "DAILY_PORTFOLIO_LOSS", "AI_RELIABILITY_CHANGE",
            "MARKET_DATA_STATUS_CHANGE", "MARKET_DATA_OUTAGE"
        }
        upper = v.upper()
        if upper not in valid_types:
            raise ValueError(f"Invalid alert_type. Must be one of: {sorted(list(valid_types))}")
        return upper


class AlertUpdateRequest(BaseModel):
    threshold_value: Optional[Decimal] = None
    secondary_threshold: Optional[Decimal] = None
    condition_operator: Optional[str] = None
    cooldown_minutes: Optional[int] = Field(default=None, ge=1, le=10080)
    status: Optional[str] = Field(default=None, description="ACTIVE, PAUSED, EXPIRED")
    notes: Optional[str] = None


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    portfolio_id: Optional[uuid.UUID] = None
    alert_type: str
    symbol: Optional[str] = None
    exchange: Optional[str] = None
    condition_operator: str
    threshold_value: Decimal
    secondary_threshold: Optional[Decimal] = None
    status: str
    cooldown_minutes: int
    last_evaluated_at: Optional[datetime] = None
    last_triggered_at: Optional[datetime] = None
    trigger_value: Optional[Decimal] = None
    data_source: Optional[str] = None
    data_status: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AlertTriggerHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alert_id: uuid.UUID
    user_id: uuid.UUID
    trigger_timestamp: datetime
    trigger_value: Decimal
    threshold_value: Decimal
    message: str
    data_source: Optional[str] = None
    data_status: Optional[str] = None
    created_at: datetime


class AlertHealthResponse(BaseModel):
    status: str  # HEALTHY, DEGRADED, DOWN
    total_alerts: int
    active_alerts: int
    triggered_today: int
    last_evaluation_timestamp: Optional[datetime] = None
    market_data_status: str
    cache_status: str
    server_time_ist: str
