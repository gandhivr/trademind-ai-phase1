# AI Model Training & Walk-Forward Validation Guide

## 1. Overview

Financial time series exhibit non-stationarity, regime shifts, and low signal-to-noise ratios. Standard $k$-fold cross validation leaks future information into past splits and produces artificially inflated metrics.

TradeMind AI implements **Chronological Purged Walk-Forward Cross Validation**:
1. Splits data in chronological order ($t_0 \to t_1 \to t_2$).
2. Inserts an **embargo window** equal to the forecast horizon ($H$ days) between training folds and test folds to eliminate label overlap leakage.
3. Fits the model strictly on historical training bars and validates against unseen subsequent test bars.

---

## 2. Target Label Construction

For each bar $t$ and horizon $H \in \{1, 5, 10, 20\}$:
$$\text{Forward Return } R_{t \to t+H} = \frac{C_{t+H} - C_t}{C_t}$$

Direction labels:
$$y_t = \begin{cases}
+1 & \text{if } R_{t \to t+H} > +\theta_H \quad (\text{UP}) \\
0 & \text{if } -\theta_H \le R_{t \to t+H} \le +\theta_H \quad (\text{SIDEWAYS}) \\
-1 & \text{if } R_{t \to t+H} < -\theta_H \quad (\text{DOWN})
\end{cases}$$

Thresholds:
- 1d: $\pm 1.0\%$
- 5d: $\pm 2.0\%$
- 10d: $\pm 3.0\%$
- 20d: $\pm 4.5\%$

---

## 3. Evaluation Metrics

- **Accuracy & Balanced Accuracy**: Multi-class categorization rate.
- **Precision, Recall, F1-Score**: Macro-averaged across UP, SIDEWAYS, and DOWN.
- **Directional Accuracy (Hit Rate)**: Proportion of directional calls (+1 or -1) where the sign of the actual return matched the predicted direction.
- **Multi-Class Brier Score**: Mean squared error between predicted class probabilities and one-hot true outcome vector. Lower is better ($0.0$ is perfect probability calibration).
- **Hypothetical Sharpe Ratio**: Risk-adjusted annualized return of following directional model signals.

---

## 4. Triggering Model Training

### Via Python Script
```python
from app.ai_engine.model_training import train_model_pipeline

result = train_model_pipeline(
    candles_df=stock_candles_df,
    horizon="5d",
    model_type="ENSEMBLE",
    version="1.0.0",
)
print("Walk-forward CV F1:", result["cv_results"]["average_f1_macro"])
print("Artifact saved at:", result["artifact_path"])
```

### Via Admin REST API
```http
POST /api/v1/admin/ai/train
Authorization: Bearer <ADMIN_JWT_TOKEN>
Content-Type: application/json

{
  "symbol": "RELIANCE",
  "exchange": "NSE",
  "horizon": "5d",
  "model_type": "ENSEMBLE",
  "version": "1.0.0"
}
```
