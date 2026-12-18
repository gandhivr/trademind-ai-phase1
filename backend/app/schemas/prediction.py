import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PredictionAnalyzeRequest(BaseModel):
    symbol: str = Field(description="Stock symbol, e.g. RELIANCE, TCS")
    exchange: str = Field(default="NSE", description="NSE or BSE")
    horizon: str = Field(default="SWING", description="INTRADAY, SWING, POSITIONAL, LONGTERM")
    parameters: Optional[Dict[str, Any]] = Field(default=None, description="Optional custom feature weighting or lookback parameters")


class PredictionFeatureSchema(BaseModel):
    feature_name: str
    feature_value: str
    attribution_score: Decimal
    category: str  # TECHNICAL, MOMENTUM, MACRO, ORDER_FLOW


class ForecastRangeSchema(BaseModel):
    low: Decimal
    high: Decimal
    target: Decimal


class ProbabilityDistributionSchema(BaseModel):
    up: Decimal
    down: Decimal
    neutral: Decimal


class PredictionContractResponse(BaseModel):
    id: Optional[uuid.UUID] = None
    symbol: str
    exchange: str
    current_price: Decimal
    price_timestamp: datetime
    forecast_horizon: str
    expected_return: Optional[Decimal] = None
    forecast_price_range: Optional[ForecastRangeSchema] = None
    probabilities: Optional[ProbabilityDistributionSchema] = None
    confidence_score: Optional[Decimal] = None
    signal: Optional[str] = None
    model_version: str
    risk_classification: Optional[str] = None
    feature_explanations: List[PredictionFeatureSchema] = Field(default_factory=list)
    data_freshness: str
    status: str = "PENDING_MODEL_INTEGRATION"
    message: str = (
        "Phase 2 Prediction Architecture: Actual machine learning inference engine is pending integration. "
        "No live or fabricated AI forecasts are generated at this phase."
    )

    model_config = ConfigDict(from_attributes=True)
