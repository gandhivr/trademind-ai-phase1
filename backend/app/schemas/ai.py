"""
Pydantic V2 Schemas for AI Prediction, Technical Analysis & Intelligence Engine (Phase 5).
"""
from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class IndicatorTrendSchema(BaseModel):
    sma_10: Optional[float] = None
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_100: Optional[float] = None
    sma_200: Optional[float] = None
    ema_9: Optional[float] = None
    ema_12: Optional[float] = None
    ema_20: Optional[float] = None
    ema_26: Optional[float] = None
    ema_50: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_hist: Optional[float] = None
    adx: Optional[float] = None
    plus_di: Optional[float] = None
    minus_di: Optional[float] = None
    supertrend: Optional[float] = None
    supertrend_direction: Optional[int] = None


class IndicatorMomentumSchema(BaseModel):
    rsi_14: Optional[float] = None
    stoch_k: Optional[float] = None
    stoch_d: Optional[float] = None
    roc_12: Optional[float] = None
    williams_r: Optional[float] = None


class IndicatorVolatilitySchema(BaseModel):
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    bb_bandwidth: Optional[float] = None
    bb_pct_b: Optional[float] = None
    atr_14: Optional[float] = None
    historical_volatility: Optional[float] = None
    std_20: Optional[float] = None


class IndicatorVolumeSchema(BaseModel):
    volume_sma_20: Optional[float] = None
    rvol: Optional[float] = None
    obv: Optional[float] = None
    vwap: Optional[float] = None
    vwap_mode: Optional[str] = "APPROXIMATE_DAILY_VWAP"
    is_vwap_approximated: bool = True
    vwap_note: Optional[str] = "Calculated on daily OHLCV bars as multi-day cumulative typical price approximation; true intraday VWAP requires minute ticks."


class IndicatorStructureSchema(BaseModel):
    swing_highs: List[float] = []
    swing_lows: List[float] = []
    nearest_support: Optional[float] = None
    nearest_resistance: Optional[float] = None
    support_levels: List[float] = []
    resistance_levels: List[float] = []
    golden_cross: bool = False
    death_cross: bool = False
    ema_bullish_cross: bool = False
    recent_gap_percent: float = 0.0
    gap_type: str = "NONE"


class IndicatorsResponse(BaseModel):
    symbol: str
    exchange: str
    data_status: str = "HISTORICAL"
    trend: IndicatorTrendSchema
    momentum: IndicatorMomentumSchema
    volatility: IndicatorVolatilitySchema
    volume: IndicatorVolumeSchema
    structure: IndicatorStructureSchema
    candle_count: int


class MarketRegimeResponse(BaseModel):
    regime: str
    confidence: float
    trend_direction: str
    volatility_state: str
    adx: Optional[float] = None
    rsi: Optional[float] = None
    atr_percent: Optional[float] = None
    historical_volatility: Optional[float] = None
    description: str
    recommendation_bias: str
    benchmark_symbol: str = "NIFTY 50"


class TargetRangeSchema(BaseModel):
    low: float
    high: float


class FeatureAttributionSchema(BaseModel):
    feature: str
    importance: float


class RiskMetricsSchema(BaseModel):
    risk_level: str
    current_price: float
    atr_14: float
    atr_percent: float
    suggested_stop_loss: float
    target_1: float
    target_2: float
    risk_reward_ratio: float
    var_95_percent_1d: float
    var_95_inr_1d: float
    max_historical_drawdown_pct: float
    historical_volatility_pct: float


class ExplainabilitySchema(BaseModel):
    reasoning: str
    positive_factors: List[str]
    negative_factors: List[str]
    invalidation_criteria: str
    top_feature_attributions: List[FeatureAttributionSchema] = []


class PredictionDetailSchema(BaseModel):
    direction: str
    horizon: str
    probabilities: Dict[str, float]
    confidence: float
    current_price: float
    expected_change_percent: float
    target_range: TargetRangeSchema
    top_features: List[FeatureAttributionSchema] = []
    reliability_status: str = "AVAILABLE"
    model_disagreement: Optional[float] = None
    expected_calibration_error: Optional[float] = None
    brier_score: Optional[float] = None
    meta_weights: Optional[Dict[str, float]] = None


class StockAnalysisResponse(BaseModel):
    symbol: str
    exchange: str
    status: str
    data_status: str = "HISTORICAL"
    message: Optional[str] = None
    current_price: Optional[float] = None
    horizon: str = "5d"
    candle_count: int = 0
    indicators: Optional[Dict[str, Any]] = None
    regime: Optional[MarketRegimeResponse] = None
    prediction: Optional[PredictionDetailSchema] = None
    risk: Optional[RiskMetricsSchema] = None
    signal: Optional[Dict[str, Any]] = None
    explainability: Optional[ExplainabilitySchema] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AISignalResponse(BaseModel):
    symbol: str
    exchange: str
    signal: str
    composite_score: float
    trend_score: float
    momentum_score: float
    volume_score: float
    ai_model_score: float
    key_drivers: List[str] = []
    regime: str
    timestamp: str


class RankedStockSummary(BaseModel):
    symbol: str
    name: Optional[str] = None
    exchange: str
    current_price: Optional[float] = None
    signal: str
    composite_score: float
    confidence: float
    rsi_14: Optional[float] = None
    historical_volatility_pct: Optional[float] = None
    regime: str


class StockRankingsResponse(BaseModel):
    top_bullish: List[RankedStockSummary]
    top_bearish: List[RankedStockSummary]
    momentum_leaders: List[RankedStockSummary]
    low_volatility: List[RankedStockSummary]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class BacktestRequest(BaseModel):
    symbol: str
    exchange: str = "NSE"
    strategy_name: str = "AI_CONSENSUS"
    initial_capital: float = 100000.0
    horizon: str = "5d"
    stop_loss_pct: Optional[float] = 0.03
    take_profit_pct: Optional[float] = 0.06
    brokerage_pct: float = 0.0005
    slippage_pct: float = 0.0005
    stt_pct: float = 0.0010
    trading_type: str = "DELIVERY"


class BacktestResponse(BaseModel):
    id: Optional[str] = None
    symbol: str
    exchange: str
    strategy_name: str
    initial_capital: float
    metrics: Dict[str, Any]
    trades: List[Dict[str, Any]]
    equity_curve: List[Dict[str, Any]]
    fee_breakdown: Optional[Dict[str, float]] = None
    sample_bars: int
    executed_at: datetime = Field(default_factory=datetime.utcnow)


class ModelTrainingRequest(BaseModel):
    symbol: str
    exchange: str = "NSE"
    horizon: str = "5d"
    model_type: str = "STACKING"
    version: str = "1.1.0"


class ModelComparisonResponse(BaseModel):
    symbol: str
    exchange: str
    horizon: str
    sample_size: int
    train_samples: Optional[int] = None
    test_samples: Optional[int] = None
    date_range: Dict[str, str]
    train_date_range: Optional[Dict[str, str]] = None
    test_date_range: Optional[Dict[str, str]] = None
    models: List[Dict[str, Any]]
    best_model_by_f1: str
    best_model_by_brier: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TransactionCostRequest(BaseModel):
    entry_price: float = Field(..., gt=0, description="Entry/buy price per share in INR")
    exit_price: float = Field(..., gt=0, description="Exit/sell price per share in INR")
    quantity: int = Field(..., gt=0, description="Number of shares")
    trading_type: str = Field("DELIVERY", pattern="^(DELIVERY|INTRADAY)$")
    exchange: str = Field("NSE", pattern="^(NSE|BSE)$")
    slippage_pct: Optional[float] = Field(0.0005, ge=0)


class DataSyncRequest(BaseModel):
    exchange: str = "NSE"
    symbols: Optional[List[str]] = None
    interval: str = "1d"
    years: int = 3


class DataSyncResponse(BaseModel):
    status: str
    synced_symbols: List[str]
    total_candles_inserted: int
    total_candles_updated: int
    gaps_detected: int
    anomalies_detected: int
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AIHealthResponse(BaseModel):
    status: str
    engine_version: str = "5.1.0"
    active_models: List[str]
    supported_horizons: List[str]
    transaction_cost_engine: str = "IndianEquityCostCalculator_SEBI_Compliant"
    candle_count_total: Optional[int] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
