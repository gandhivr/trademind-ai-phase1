# Model Assumptions, Limitations & Risk Disclosures

## 1. Regulatory & Use Classification

1. **Non-Advisory Research Platform**: TradeMind AI is designed strictly for quantitative market research, decision-support, and analytical educational modeling. It is **not** a SEBI-registered Investment Adviser or Research Analyst.
2. **No Automated Order Execution**: The platform does not place real orders, hold client funds, or route capital to exchange brokerages automatically. All trades simulated in the platform remain paper/hypothetical calculations.
3. **No Guaranteed Outcomes**: Machine learning predictions represent probabilistic hypotheses derived from historical patterns. Financial markets are non-stationary; past statistical patterns may fail during regime transitions.

---

## 2. Statistical & Mathematical Limitations

1. **Stationarity Violations**: Asset price returns exhibit time-varying volatility, fat-tailed distributions (leptokurtosis), and structural breaks caused by macro announcements, geopolitics, or central bank policy shifts.
2. **Extreme Volatility & Black Swan Events**: Standard deviation and Gaussian Value at Risk (VaR) understate tail risk during flash crashes or illiquid market openings.
3. **Execution Realities**: Real-world execution is subject to market impact, order queue latency, exchange circuit breakers (upper/lower circuit limits of 5%, 10%, 20%), and liquidity shortages during abnormal market sessions.
4. **Corporate Action Adjustments**: Unadjusted price jumps resulting from stock splits, bonus issues, dividends, or rights issues can create artificial pattern distortion if candle adjustments are delayed.

---

## 3. Data Integrity & Safety Safeguards

1. **Insufficient Data Fallback**: Whenever available candles fall below the minimum lookback threshold ($60$ bars for prediction, $35$ for indicators), the engine strictly disables inference and returns status `INSUFFICIENT_DATA`.
2. **Confidence Degradation**: Probabilities near uniform distribution ($33\%$) automatically trigger `LOW_CONFIDENCE` status.
3. **Purged Cross-Validation**: All model training employs chronological splits with forward embargoes to eliminate lookahead bias and label overlap leakage.
