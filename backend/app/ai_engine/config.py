"""
Phase 5 AI Engine Configuration & Hyperparameters.
TradeMind AI - Quantitative Research & Intelligence Engine.
"""
from enum import Enum
from typing import Dict, List, Any
from pydantic import BaseModel


class MarketRegimeType(str, Enum):
    BULLISH_TREND = "BULLISH_TREND"
    BEARISH_TREND = "BEARISH_TREND"
    SIDEWAYS = "SIDEWAYS"
    HIGH_VOLATILITY = "HIGH_VOLATILITY"
    LOW_VOLATILITY = "LOW_VOLATILITY"
    UNKNOWN = "UNKNOWN"


class PredictionHorizon(str, Enum):
    HORIZON_1D = "1d"
    HORIZON_5D = "5d"
    HORIZON_10D = "10d"
    HORIZON_20D = "20d"


class PriceDirection(str, Enum):
    UP = "UP"
    DOWN = "DOWN"
    SIDEWAYS = "SIDEWAYS"


class SignalType(str, Enum):
    STRONG_BULLISH = "STRONG_BULLISH"
    BULLISH = "BULLISH"
    NEUTRAL = "NEUTRAL"
    BEARISH = "BEARISH"
    STRONG_BEARISH = "STRONG_BEARISH"
    NO_SIGNAL = "NO_SIGNAL"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class PredictionStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    LOW_RELIABILITY = "LOW_RELIABILITY"
    MODEL_DISAGREEMENT = "MODEL_DISAGREEMENT"
    HIGH_VOLATILITY = "HIGH_VOLATILITY"
    UNAVAILABLE = "UNAVAILABLE"


# Direction percentage thresholds per horizon
HORIZON_THRESHOLDS: Dict[str, float] = {
    "1d": 0.010,   # +/- 1.0%
    "5d": 0.020,   # +/- 2.0%
    "10d": 0.030,  # +/- 3.0%
    "20d": 0.045,  # +/- 4.5%
}

HORIZON_DAYS: Dict[str, int] = {
    "1d": 1,
    "5d": 5,
    "10d": 10,
    "20d": 20,
}

# Data quality & minimum history requirements
MIN_CANDLES_FOR_INDICATORS = 35
MIN_CANDLES_FOR_PREDICTION = 60
MIN_CANDLES_FOR_TRAINING = 120
MAX_LOOKBACK_CANDLES = 1000

# Transaction costs for backtesting (NSE/BSE Indian equities)
DEFAULT_INITIAL_CAPITAL = 100000.0  # INR 1,00,000
DEFAULT_BROKERAGE_PCT = 0.0005     # 0.05%
DEFAULT_SLIPPAGE_PCT = 0.0005      # 0.05%
DEFAULT_STT_PCT = 0.0010           # 0.10% delivery STT
DEFAULT_RISK_FREE_RATE = 0.065     # 6.5% Indian 10y G-Sec yield

# Indian Market Constants
MARKET_TIMEZONE = "Asia/Kolkata"
NSE_BENCHMARK_SYMBOL = "NIFTY 50"
BSE_BENCHMARK_SYMBOL = "SENSEX"
