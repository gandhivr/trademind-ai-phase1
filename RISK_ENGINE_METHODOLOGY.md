# TradeMind AI — Quantitative Risk Engine Methodology

## Overview

The TradeMind AI Risk Engine provides an institutional-grade, multi-asset quantitative risk framework calibrated for Indian equities. The engine integrates portfolio theory, empirical value-at-risk, parametric Gaussian models, conditional tail risk, downside deviation, and benchmark beta sensitivity.

---

## 1. Portfolio Representation & Return Dynamics

Let a portfolio consist of $N$ assets with invested monetary values $v_1, v_2, \dots, v_N$ and available cash balance $C$.
The total portfolio value is:
$$V_p = C + \sum_{i=1}^N v_i$$

The weight of asset $i$ relative to the total portfolio is:
$$w_i = \frac{v_i}{V_p}$$
The cash weight is $w_{\text{cash}} = \frac{C}{V_p}$, such that:
$$w_{\text{cash}} + \sum_{i=1}^N w_i = 1.0$$

For each asset $i$, daily simple percentage returns over historical time series $t = 1, \dots, T$ are computed as:
$$R_{i, t} = \frac{P_{i, t} - P_{i, t-1}}{P_{i, t-1}}$$

The daily portfolio return at time $t$ is the weighted sum of individual constituent returns:
$$R_{p, t} = \sum_{i=1}^N w_i R_{i, t}$$

---

## 2. Minimum Observation Safety Gating

To prevent spurious statistical conclusions on freshly listed IPOs or thinly traded stocks:
- The risk engine strictly requires a minimum of **$T \ge 30$ valid historical daily trading sessions** across all portfolio holdings.
- If any holding or the benchmark series has $T < 30$, the engine safely returns:
  - `data_status: "INSUFFICIENT_DATA"`
  - Informative explanatory message indicating the exact number of available sessions.
  - Zero/neutral risk values to prevent misinforming the user.

---

## 3. Covariance Matrix & Portfolio Volatility

Given the return matrix $\mathbf{R} \in \mathbb{R}^{T \times N}$, the sample covariance matrix $\mathbf{\Sigma} \in \mathbb{R}^{N \times N}$ is:
$$\Sigma_{ij} = \frac{1}{T-1} \sum_{t=1}^T (R_{i, t} - \bar{R}_i)(R_{j, t} - \bar{R}_j)$$

The daily portfolio variance taking all pairwise correlations into account is:
$$\sigma_p^2 = \mathbf{w}^T \mathbf{\Sigma} \mathbf{w} = \sum_{i=1}^N \sum_{j=1}^N w_i w_j \Sigma_{ij}$$

The daily portfolio volatility is $\sigma_p = \sqrt{\sigma_p^2}$.

### Annualized Volatility
Assuming 252 trading days per calendar year in the Indian market:
$$\sigma_{p, \text{annual}} = \sigma_p \times \sqrt{252}$$

### Correlation Matrix
The correlation between asset $i$ and asset $j$ is:
$$\rho_{ij} = \frac{\Sigma_{ij}}{\sigma_i \sigma_j} \in [-1.0, 1.0]$$

---

## 4. Value at Risk (VaR) Formulations

Value at Risk represents the maximum expected monetary loss over a 1-day horizon at a specified confidence level $\alpha$ (e.g., 95% and 99%).

### A. Historical VaR (Non-Parametric)
Historical VaR makes no assumptions regarding return distribution normality and captures fat tails, skewness, and kurtosis.
Given the sorted historical daily portfolio returns $R_{p, (1)} \le R_{p, (2)} \le \dots \le R_{p, (T)}$:
$$q_\alpha = \text{Percentile}(R_p, 100 \times (1 - \alpha))$$
$$\text{Historical VaR}_{\alpha, \%} = \max(0, -q_\alpha)$$
$$\text{Historical VaR}_{\alpha, \text{INR}} = V_p \times \text{Historical VaR}_{\alpha, \%}$$

### B. Parametric VaR (Variance-Covariance)
Parametric VaR assumes portfolio returns are normally distributed:
$$\text{Parametric VaR}_{\alpha, \%} = \max(0, -(\mu_p - Z_\alpha \times \sigma_p))$$
where:
- $\mu_p$ is the mean daily portfolio return.
- $Z_{0.95} \approx 1.64485$ (95% standard normal quantile).
- $Z_{0.99} \approx 2.32635$ (99% standard normal quantile).
$$\text{Parametric VaR}_{\alpha, \text{INR}} = V_p \times \text{Parametric VaR}_{\alpha, \%}$$

---

## 5. Conditional Value at Risk (CVaR / Expected Shortfall)

CVaR quantifies the average loss incurred on trading days when the loss exceeds the VaR threshold:
$$\text{CVaR}_\alpha = -\mathbb{E}[R_{p, t} \mid R_{p, t} \le - \text{VaR}_\alpha]$$

Empirically computed as the arithmetic mean of all historical daily returns falling at or below the $(1 - \alpha)$ percentile:
$$\text{CVaR}_{\alpha, \%} = \max\left(\text{VaR}_{\alpha, \%}, -\frac{1}{K} \sum_{k=1}^K R_{p, (k)}\right)$$
where $R_{p, (1)}, \dots, R_{p, (K)}$ are all returns $\le q_\alpha$.

$$\text{CVaR}_{\alpha, \text{INR}} = V_p \times \text{CVaR}_{\alpha, \%}$$

---

## 6. Benchmark Sensitivity (Beta vs NIFTY 50)

The portfolio's systematic market exposure is measured against the benchmark index $R_m$ (NIFTY 50):
$$\beta_p = \frac{\text{Cov}(R_p, R_m)}{\text{Var}(R_m)} = \frac{\sum_{t=1}^T (R_{p, t} - \bar{R}_p)(R_{m, t} - \bar{R}_m)}{\sum_{t=1}^T (R_{m, t} - \bar{R}_m)^2}$$

Interpretation:
- $\beta_p > 1.0$: Aggressive / High market sensitivity.
- $\beta_p = 1.0$: Neutral / Mirrors benchmark volatility.
- $\beta_p < 1.0$: Defensive / Subdued systematic sensitivity.

---

## 7. Risk-Adjusted Performance Metrics

### Annualized Return
$$\mu_{p, \text{annual}} = (1 + \bar{R}_p)^{252} - 1 \approx \bar{R}_p \times 252$$

### Indian Risk-Free Rate Calibration
TradeMind AI calibrates the baseline risk-free rate to the 91-day Government of India (GoI) Treasury Bill yield:
$$R_f = 6.50\% \text{ per annum} \quad (0.0650)$$

### Sharpe Ratio
Measures excess return per unit of total portfolio volatility:
$$\text{Sharpe Ratio} = \frac{\mu_{p, \text{annual}} - R_f}{\sigma_{p, \text{annual}}}$$

### Downside Deviation & Sortino Ratio
Unlike Sharpe ratio which penalizes upside volatility, the Sortino ratio isolates harmful downside deviation below the minimum acceptable return (MAR = daily $R_f$):
$$d_{p, t} = \min(0, R_{p, t} - R_{f, \text{daily}})$$
$$\sigma_{\text{downside}} = \sqrt{\frac{1}{T} \sum_{t=1}^T d_{p, t}^2} \times \sqrt{252}$$
$$\text{Sortino Ratio} = \frac{\mu_{p, \text{annual}} - R_f}{\sigma_{\text{downside}}}$$

### Undefined Ratio Handling & Strict Mathematical Correctness
In quantitative risk systems, returning `0.0` for undefined statistical ratios is a critical defect that misleads risk managers:
1. **Zero Volatility / Flat Prices**: If $\sigma_{p, \text{annual}} = 0.0$, Sharpe ratio is mathematically undefined (division by zero). The engine returns `None` (`null` in JSON).
2. **Zero Downside Deviation**: If all daily returns are non-negative or $\sigma_{\text{downside}} = 0.0$, Sortino ratio is undefined. The engine returns `None`.
3. **100% Cash Portfolios**: When portfolio exposure is 0.0%, Beta vs NIFTY 50, Sharpe ratio, and Sortino ratio return `None`.
4. **Negative Sharpe Ratios**: If annualized portfolio return is below the 6.5% risk-free rate, the engine correctly computes a negative Sharpe ratio without truncation.

---

## 8. Concentration & Diversity Metrics

### Herfindahl-Hirschman Index (HHI)
Measures portfolio diversification concentration on holdings:
$$\text{HHI} = \sum_{i=1}^N \left(\frac{v_i}{\sum_{j=1}^N v_j} \times 100\right)^2$$
- $\text{HHI} < 1,500$: Highly Diversified.
- $1,500 \le \text{HHI} \le 2,500$: Moderately Concentrated.
- $\text{HHI} > 2,500$: Highly Concentrated.

### Largest Single Holding Exposure
$$\text{Concentration}_{\text{largest}} = \max_{i} (w_i) \times 100\%$$

---

## 9. Position Sizing Calculator Formulation

TradeMind AI implements fixed-fractional risk position sizing distinguishing between **price-only risk** and **all-in risk**:

### Mathematical Formulations
$$\text{Risk Budget (INR)} = \text{Portfolio Capital} \times \left(\frac{\text{Risk \%}}{100}\right)$$
$$\Delta P = |\text{Entry Price} - \text{Stop Loss Price}|$$
$$\text{Price-Only Quantity} = \left\lfloor \frac{\text{Risk Budget}}{\Delta P \times \text{Lot Size}} \right\rfloor \times \text{Lot Size}$$

### All-In Risk Sizing Guarantee
In cash delivery equity trading, statutory charges (STT, Stamp Duty, Brokerage, GST, Exchange charges) and market slippage expand the trader's total downside loss. If a trader uses price-only sizing, hitting the stop-loss will cause an all-in monetary loss exceeding their risk budget.

To guarantee that the realized total loss never exceeds the configured risk budget:
$$\text{All-In Risk}(Q) = (Q \times \Delta P) + \text{Statutory Charges}_{\text{entry+exit}}(Q) + \text{Slippage Cost}(Q)$$

The engine iteratively derives the maximal quantity $Q_{\text{all-in}}$ satisfying:
$$\text{All-In Risk}(Q_{\text{all-in}}) \le \text{Risk Budget}$$
with constraints:
1. **Capital Cap**: $Q_{\text{all-in}} \times \text{Entry Price} + \text{Entry Charges} \le \text{Available Capital}$.
2. **Lot Size Multiplier**: $Q_{\text{all-in}} \equiv 0 \pmod{\text{Lot Size}}$.
3. **Short Selling Restrictions**: In delivery cash mode, SELL position sizing requires existing unencumbered holdings.
