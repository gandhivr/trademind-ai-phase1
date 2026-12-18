# TradeMind AI – Phase 5: AI Prediction, Technical Analysis & Intelligence Engine

## 1. Executive Summary

TradeMind AI Phase 5 delivers a complete quantitative machine learning prediction, technical analysis, and intelligence engine built specifically for Indian equities (NSE and BSE) in the `Asia/Kolkata` market timezone with INR currency accounting.

The platform is designed strictly as a **quantitative research and decision-support tool**. It does **NOT** place trades or execute orders automatically. It strictly adheres to mathematical integrity:
- **Zero Lookahead Bias**: Every feature at bar $t$ is computed strictly using candles up to and including $t$.
- **No Fabricated Predictions**: If data is insufficient (< 60 candles for prediction, < 35 for indicators), the system explicitly returns `INSUFFICIENT_DATA` or `UNAVAILABLE` rather than inventing false values.
- **Realistic Friction**: Backtests account for Indian equities transaction costs: Brokerage (0.05%), Slippage (0.05%), and Securities Transaction Tax (STT, 0.10%), with execution strictly simulated at the **next bar's Open price**.

---

## 2. Architecture & Directory Layout

```
backend/app/
    ai_engine/
        __init__.py              # Package exports & public API
        config.py                 # Hyperparameters, horizons, thresholds, cost models
        data_loader.py            # Candle retrieval & DataFrame normalization
        data_quality.py           # OHLC integrity checks, duplicate & anomaly detection
        indicators.py             # Vectorized trend, momentum, volatility, volume indicators
        feature_engineering.py    # Zero-lookahead feature matrix & forward target labels
        market_regime.py          # Market condition classifier (BULLISH, BEARISH, SIDEWAYS, etc.)
        confidence.py             # Calibrated confidence scoring (volatility & history penalties)
        risk_engine.py            # ATR stops/targets, 95% 1-day VaR, max drawdown
        signal_generator.py       # Multi-factor composite signal scoring (-100 to +100)
        explainability.py         # Human-readable drivers, catalysts, and invalidation rules
        ranking.py                # Universe ranking (Top Bullish, Bearish, Momentum, Stability)
        model_registry.py         # Joblib artifact serialization and versioning
        model_training.py         # Purged walk-forward CV and production training pipeline
        model_evaluation.py       # Multi-class accuracy, F1, Brier score, Sharpe ratio
        prediction_service.py     # High-level inference orchestrator
        backtesting/
            __init__.py
            engine.py             # Bar-by-bar simulation with SL/TP and cost deductions
            metrics.py            # CAGR, Sharpe, Sortino, Calmar, Win Rate, Profit Factor
            portfolio.py          # State and cash accounting
            reports.py            # Summary formatting
        models/
            __init__.py
            base.py               # BaseAIModel abstract class
            baseline.py           # NaiveBaselineModel & LogisticRegressionModel
            random_forest.py      # Calibrated RandomForestPredictionModel
            gradient_boosting.py  # HistGradientBoostingPredictionModel
            ensemble.py           # TradeMindEnsembleModel (Consensus weighted)
```

---

## 3. Technical Indicators Implemented

| Category | Indicator | Parameters | Description |
| :--- | :--- | :--- | :--- |
| **Trend** | SMA | 10, 20, 50, 100, 200 | Simple moving averages of closing prices |
| | EMA | 9, 12, 20, 26, 50 | Exponential moving averages with faster reaction |
| | MACD | (12, 26, 9) | MACD line, 9-period Signal line, and Histogram |
| | ADX / +DI / -DI | 14 | Average Directional Index using Wilder's smoothing |
| | Supertrend | 10, multiplier 3.0 | Trailing volatility trend direction (1=Bull, -1=Bear) |
| **Momentum** | RSI | 14 | Wilder's Relative Strength Index (0 to 100) |
| | Stochastic | %K 14, %D 3 | Stochastic oscillator for cyclic turning points |
| | ROC | 12 | Rate of Change percentage over 12 bars |
| | Williams %R | 14 | Williams %R momentum oscillator (-100 to 0) |
| **Volatility** | Bollinger Bands | 20, 2.0 std dev | Upper, Middle, Lower bands, Bandwidth & %B |
| | ATR | 14 | Average True Range for dynamic volatility scaling |
| | Historical Volatility | 20 bars | Annualized log-return standard deviation ($\times \sqrt{252}$) |
| **Volume** | Volume SMA | 20 | 20-period baseline average volume |
| | RVOL | Current / Vol SMA 20 | Relative volume institutional expansion ratio |
| | OBV | Cumulative | On-Balance Volume flow direction |
| | VWAP | Typical price | Volume-weighted average price |
| **Structure** | Swing Pivots | 5-bar left/right | Recent swing highs & lows |
| | Support & Resistance | Nearest 3 clusters | Horizontal price levels |
| | Crossovers | 50/200, 20/50, 9/21 | Golden cross, death cross, and EMA momentum cross |
| | Gap Detection | $\ge \pm 0.75\%$ | Overnight opening price gaps |

---

## 4. Machine Learning & Multi-Model Ensemble

1. **TradeMind Consensus Ensemble**:
   - **Random Forest (45% Weight)**: 100 trees, constrained depth (`max_depth=5`) to prevent overfitting financial noise, with Platt Sigmoid probability calibration.
   - **Gradient Boosting (40% Weight)**: Histogram-based gradient boosted decision trees with monotonic split regularizers and early stopping.
   - **Logistic Regression (15% Weight)**: L2-regularized multinomial linear benchmark with standardized features.
2. **Forecast Horizons**:
   - `1d`: Next trading day horizon ($\theta = \pm 1.0\%$)
   - `5d`: 1-week swing horizon ($\theta = \pm 2.0\%$)
   - `10d`: 2-week swing horizon ($\theta = \pm 3.0\%$)
   - `20d`: 1-month monthly horizon ($\theta = \pm 4.5\%$)
3. **Calibrated Confidence**:
   - Compares maximum class probability against uniform random chance ($33.3\%$).
   - Penalizes short historical depth (< 100 candles).
   - Penalizes high volatility regimes ($> 80\text{th}$ percentile bandwidth).

---

## 5. Quantitative Risk Engine

- **Hypothetical ATR Stop Loss**: Placed at $1.5 \times \text{ATR}$ from entry (or nearest confirmed swing support).
- **Target Projections**:
  - Target 1: Entry $+ 1.5 \times \text{ATR}$
  - Target 2: Entry $+ 2.5 \times \text{ATR}$
- **Value at Risk (95% 1-Day VaR)**: Parametric estimate $1.645 \times \sigma_{\text{daily}}$ in percentage and INR currency terms.
- **Max Drawdown**: Historical peak-to-trough percentage drawdown.

---

## 6. Historical Backtesting Engine

- **Next-Bar Execution**: Trading orders trigger based on signals generated at bar $t$ close and execute strictly at bar $t+1$ **Open price**.
- **Frictional Costs Deducted**:
  - Brokerage: 0.05%
  - Slippage: 0.05%
  - Securities Transaction Tax (STT): 0.10%
- **Performance Output**:
  - Equity curve array
  - Total Net Return (INR & %)
  - CAGR (Annualized return)
  - Sharpe Ratio (against 6.5% Indian risk-free rate)
  - Sortino Ratio (downside risk adjusted)
  - Calmar Ratio (CAGR / Max Drawdown)
  - Win Rate % & Profit Factor
  - Complete trade execution log
