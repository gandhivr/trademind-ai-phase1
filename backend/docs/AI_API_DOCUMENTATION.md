# TradeMind AI – Phase 5 API Documentation

Base URL: `/api/v1`

---

## 1. Engine Health & Status

### `GET /ai/status`
Returns the operational status, version, and active models of the quantitative engine.

**Response `200 OK`**:
```json
{
  "status": "ACTIVE",
  "engine_version": "5.0.0",
  "active_models": [
    "NaiveBaseline",
    "LogisticRegression",
    "RandomForest",
    "GradientBoosting",
    "TradeMindEnsemble"
  ],
  "supported_horizons": ["1d", "5d", "10d", "20d"],
  "timestamp": "2026-11-18T07:54:00Z"
}
```

---

## 2. Market Regime

### `GET /ai/market-regime`
Returns the classified condition of the overall Indian equity benchmark (NIFTY 50).

**Response `200 OK`**:
```json
{
  "regime": "BULLISH_TREND",
  "confidence": 0.88,
  "trend_direction": "BULLISH",
  "volatility_state": "NORMAL",
  "adx": 28.4,
  "rsi": 58.2,
  "atr_percent": 1.45,
  "historical_volatility": 14.8,
  "description": "Strong bullish trending regime (ADX 28.4, RSI 58.2, Price > 20 SMA > 50 SMA).",
  "recommendation_bias": "Favor trend-following pullback buys and momentum breakouts.",
  "benchmark_symbol": "NIFTY 50"
}
```

---

## 3. Stock Quantitative Analysis

### `GET /ai/analysis/{exchange}/{symbol}?horizon={horizon}`
Runs full quantitative analysis: indicators snapshot, regime, multi-model ensemble prediction, risk engine, and explainability.

**Query Parameters**:
- `horizon`: `1d`, `5d` (default), `10d`, or `20d`

**Response `200 OK`**:
```json
{
  "symbol": "COCHINSHIP",
  "exchange": "NSE",
  "status": "AVAILABLE",
  "current_price": 1147.00,
  "horizon": "5d",
  "candle_count": 180,
  "indicators": {
    "trend": {
      "sma_20": 1132.50,
      "sma_50": 1098.20,
      "macd": 12.40,
      "adx": 26.50,
      "supertrend_direction": 1
    },
    "momentum": {
      "rsi_14": 58.40,
      "stoch_k": 62.10
    },
    "volatility": {
      "atr_14": 28.50,
      "historical_volatility": 24.50
    }
  },
  "prediction": {
    "direction": "UP",
    "horizon": "5d",
    "probabilities": {
      "up": 0.62,
      "down": 0.16,
      "sideways": 0.22
    },
    "confidence": 0.84,
    "current_price": 1147.00,
    "expected_change_percent": 2.85,
    "target_range": {
      "low": 1170.00,
      "high": 1215.00
    }
  },
  "risk": {
    "risk_level": "MEDIUM",
    "suggested_stop_loss": 1104.25,
    "target_1": 1189.75,
    "target_2": 1218.25,
    "risk_reward_ratio": 1.95,
    "var_95_percent_1d": 2.54,
    "var_95_inr_1d": 29.13
  },
  "signal": {
    "signal": "BULLISH",
    "composite_score": 58.2
  },
  "explainability": {
    "reasoning": "TradeMind AI multi-model ensemble projects a bullish outlook for COCHINSHIP with 84.0% calibrated confidence...",
    "positive_factors": [
      "Price (₹1,147.00) is trading comfortably above 20-day SMA (₹1,132.50)",
      "RSI (14) at 58.4 shows sustained bullish momentum without overbought exhaustion"
    ],
    "negative_factors": [
      "Identified nearby horizontal resistance zone at ₹1,180.00"
    ],
    "invalidation_criteria": "This research projection is invalidated if daily closing price drops below ₹1,098.00..."
  }
}
```

---

## 4. Stock Rankings

### `GET /ai/rankings`
Returns multi-criteria rankings across Indian universe stocks:
- `top_bullish`
- `top_bearish`
- `momentum_leaders`
- `low_volatility`

---

## 5. Backtesting Strategy Lab

### `POST /ai/backtests/run`
Executes strategy simulation with transaction costs.

**Request Body**:
```json
{
  "symbol": "COCHINSHIP",
  "exchange": "NSE",
  "strategy_name": "AI_CONSENSUS",
  "initial_capital": 100000.0,
  "horizon": "5d",
  "stop_loss_pct": 0.03,
  "take_profit_pct": 0.06,
  "brokerage_pct": 0.0005,
  "slippage_pct": 0.0005,
  "stt_pct": 0.0010
}
```

**Response `200 OK`**:
```json
{
  "id": "e81d73c2-48f8-4b72-9eb2-69024f2b189a",
  "symbol": "COCHINSHIP",
  "exchange": "NSE",
  "strategy_name": "AI_CONSENSUS",
  "initial_capital": 100000.0,
  "metrics": {
    "final_capital": 128450.00,
    "total_return_percent": 28.45,
    "cagr_percent": 34.20,
    "max_drawdown_percent": 8.50,
    "sharpe_ratio": 1.84,
    "sortino_ratio": 2.45,
    "win_rate_percent": 68.20,
    "profit_factor": 2.15,
    "total_trades": 22
  },
  "trades": [...],
  "equity_curve": [...]
}
```
