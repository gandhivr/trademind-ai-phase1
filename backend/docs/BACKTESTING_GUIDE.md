# Historical Backtesting Engine Guide

## 1. Backtesting Philosophy

The TradeMind AI Backtesting Engine is engineered to produce realistic, honest trading strategy assessments by eliminating common pitfalls:
- **No Lookahead**: Entry orders are generated at bar $t$ close and executed strictly at bar $t+1$ **Open price**.
- **No Zero-Friction Assumptions**: Frictional costs are deducted on every transaction.
- **Intraday High/Low Triggers**: Stop-loss and take-profit triggers evaluate whether the subsequent bar's Low or High touched the price threshold, accounting for adverse gap slippage.

---

## 2. Realistic Indian Equity Cost Structure

| Fee Component | Default Rate | Notes |
| :--- | :--- | :--- |
| **Brokerage** | 0.05% | Applied on trade turnover value |
| **Slippage** | 0.05% | Added to entry price, subtracted from exit price |
| **STT (Securities Transaction Tax)** | 0.10% | Applied on delivery equity buy & sell turnover |
| **Combined Drag** | **~0.20% per round-trip** | Prevents high-frequency over-trading artifacts |

---

## 3. Supported Strategies

1. **`AI_CONSENSUS`**:
   - Buy when AI Composite Signal is `BULLISH` or `STRONG_BULLISH` (trend above 20 EMA, positive momentum, RVOL > 1.0).
   - Exit when signal flips `BEARISH`, or trailing stop / target is reached.
2. **`EMA_CROSSOVER`**:
   - Buy when fast EMA 9 crosses above slow EMA 21.
   - Exit when fast EMA 9 crosses below slow EMA 21.
3. **`RSI_MEAN_REVERSION`**:
   - Buy when RSI (14) drops into oversold territory (< 35) and curls upward.
   - Exit when RSI rises above 65.
4. **`SUPERTREND`**:
   - Buy when Supertrend flips from Bearish (-1) to Bullish (+1).
   - Exit when Supertrend flips back to Bearish (-1).
5. **`MACD_MOMENTUM`**:
   - Buy when MACD line crosses above 9-period Signal line.
   - Exit when MACD line crosses below Signal line.

---

## 4. Performance Metrics Formulas

- **CAGR**:
  $$\text{CAGR} = \left(\frac{\text{Ending Equity}}{\text{Starting Capital}}\right)^{\frac{252}{N}} - 1$$
- **Sharpe Ratio**:
  $$\text{Sharpe} = \frac{\bar{R}_{\text{strategy}} - R_f}{\sigma_{\text{daily}}} \times \sqrt{252}$$
- **Sortino Ratio**:
  $$\text{Sortino} = \frac{\bar{R}_{\text{strategy}} - R_f}{\sigma_{\text{downside}}} \times \sqrt{252}$$
- **Profit Factor**:
  $$\text{Profit Factor} = \frac{\sum \text{Gross Winning Trades}}{\sum |\text{Gross Losing Trades}|}$$
- **Win Rate %**:
  $$\text{Win Rate} = \frac{N_{\text{winning}}}{N_{\text{total}}} \times 100$$
