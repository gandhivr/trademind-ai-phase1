# TradeMind AI — Phase 6 REST API Reference

All Phase 6 endpoints require a standard Bearer JWT authentication token in the request header:
```http
Authorization: Bearer <jwt_access_token>
```

---

## 1. Portfolio Management Endpoints (`/api/v1/portfolio`)

### 1.1 List User Portfolios
- **`GET /api/v1/portfolio/`**
- **Query Params**: `include_archived` (boolean, default: `false`)
- **Response**: Array of `PortfolioResponse` objects with cash balance, realized P&L, and holdings count.

### 1.2 Create Portfolio
- **`POST /api/v1/portfolio/`**
- **Request Body**:
  ```json
  {
    "name": "Midcap Alpha",
    "description": "Momentum midcap strategy on NSE",
    "initial_capital": 500000.0,
    "base_currency": "INR"
  }
  ```
- **Response**: Created `PortfolioResponse`.

### 1.3 Get Portfolio Details & Holdings
- **`GET /api/v1/portfolio/{portfolio_id}`**
- **Response**: Full portfolio model including list of active holdings with average price, current market price, unrealized P&L, and weight %.

### 1.4 Update Portfolio Metadata
- **`PUT /api/v1/portfolio/{portfolio_id}`**
- **Request Body**: `{"name": "...", "description": "..."}`

### 1.5 Archive Portfolio
- **`POST /api/v1/portfolio/{portfolio_id}/archive`**
- Soft-archives portfolio; suspends risk checks while preserving transaction history.

### 1.6 Restore Portfolio
- **`POST /api/v1/portfolio/{portfolio_id}/restore`**
- Restores an archived portfolio to active status.

### 1.7 Soft Delete Portfolio
- **`DELETE /api/v1/portfolio/{portfolio_id}`**
- Soft-deletes portfolio from active user view.

### 1.8 Record Transaction
- **`POST /api/v1/portfolio/{portfolio_id}/transactions`**
- **Request Body**:
  ```json
  {
    "transaction_type": "BUY",
    "symbol": "RELIANCE",
    "exchange": "NSE",
    "quantity": 50.0,
    "price": 2500.0,
    "notes": "Breakout pullback entry"
  }
  ```
- **Response**: Recorded `PortfolioTransactionResponse` with statutory fees breakdown (STT, Stamp Duty, GST, Exchange charges).

### 1.9 Get Transaction Ledger
- **`GET /api/v1/portfolio/{portfolio_id}/transactions`**
- **Query Params**: `skip` (default 0), `limit` (default 50)
- **Response**: Paginated audit list of historical transactions.

### 1.10 Asset Allocation Breakdown
- **`GET /api/v1/portfolio/{portfolio_id}/allocation`**
- **Response**: `PortfolioAllocationResponse` containing:
  - `by_asset`: Holdings list with weight and market value.
  - `by_sector`: Sector exposure percentages.
  - `by_exchange`: NSE vs BSE exposure percentages.
  - `cash_percentage`: Free cash reserve percentage.

### 1.11 Reverse Transaction
- **`POST /api/v1/portfolio/{portfolio_id}/transactions/{transaction_id}/reverse`**
- **Request Body**: `{"reason": "Optional reason for reversal"}`
- **Response**: Recorded `REVERSAL_<TYPE>` compensating transaction; restores cash balance, holding quantity, and WAC.

### 1.12 Audit Ledger (Single Source of Truth)
- **`POST /api/v1/portfolio/{portfolio_id}/audit-ledger`**
- **Response**: `LedgerAuditResponse` verifying ledger consistency, computed vs actual cash balances, and discrepancy amount.

---

## 2. Risk Engine & Sizing Endpoints (`/api/v1/risk`)

### 2.1 Calculate Comprehensive Portfolio Risk
- **`GET /api/v1/risk/portfolio/{portfolio_id}`**
- **Response**: `PortfolioRiskResponse` containing:
  - `portfolio_id`: UUID
  - `total_value`: Portfolio monetary value (INR)
  - `cash_percentage` & `equity_percentage`
  - `historical_var_95`, `historical_var_99` (percentage & INR)
  - `parametric_var_95`, `parametric_var_99` (percentage & INR)
  - `cvar_95`, `cvar_99` (percentage & INR)
  - `annualized_volatility` ($\sigma_p \sqrt{252}$)
  - `downside_deviation`
  - `sharpe_ratio` (6.5% risk-free rate)
  - `sortino_ratio`
  - `beta_to_nifty`
  - `hhi_concentration` & `largest_holding_weight`
  - `correlation_matrix`: Map of asset pair correlations
  - `data_status`: `VALID` or `INSUFFICIENT_DATA` (if $< 30$ sessions)

### 2.2 Get / Set Portfolio Risk Limits
- **`GET /api/v1/risk/portfolio/{portfolio_id}/limits`**
- **`POST /api/v1/risk/portfolio/{portfolio_id}/limits`**
- **Request Body**:
  ```json
  {
    "max_single_stock_pct": 25.0,
    "max_sector_pct": 40.0,
    "max_drawdown_pct": 15.0,
    "max_daily_loss_pct": 3.0,
    "min_cash_pct": 10.0,
    "max_positions": 15
  }
  ```

### 2.3 Check Active Risk Limit Breaches
- **`GET /api/v1/risk/portfolio/{portfolio_id}/breaches`**
- **Response**: List of active rule breach warnings with severity (`WARNING` or `CRITICAL`).

### 2.4 Standalone Position Sizing Calculator
- **`POST /api/v1/risk/position-size`**
- **Request Body**:
  ```json
  {
    "portfolio_capital": 500000.0,
    "risk_pct": 1.5,
    "entry_price": 2500.0,
    "stop_loss_price": 2400.0,
    "target_price": 2750.0,
    "exchange": "NSE",
    "lot_size": 1
  }
  ```
- **Response**:
  ```json
  {
    "symbol": "CUSTOM",
    "entry_price": 2500.0,
    "stop_loss_price": 2400.0,
    "target_price": 2750.0,
    "risk_per_share": 100.0,
    "reward_per_share": 250.0,
    "risk_reward_ratio": 2.5,
    "recommended_quantity": 75,
    "total_position_value": 187500.0,
    "total_risk_amount": 7500.0,
    "statutory_charges": 223.49,
    "disclaimer": "Informational calculation for manual decision-support only. Not an order execution request."
  }
  ```

---

## 3. Intelligent Alerting Endpoints (`/api/v1/alerts`)

### 3.1 List Alerts
- **`GET /api/v1/alerts/`**
- **Query Params**: `symbol`, `is_active`

### 3.2 Create Alert Rule
- **`POST /api/v1/alerts/`**
- **Request Body**:
  ```json
  {
    "name": "RELIANCE Breakout Alert",
    "symbol": "RELIANCE",
    "exchange": "NSE",
    "metric": "PRICE",
    "condition_operator": "GREATER_THAN",
    "threshold_value": 2600.0,
    "cooldown_minutes": 15,
    "is_recurring": true
  }
  ```

### 3.3 Delete Alert Rule
- **`DELETE /api/v1/alerts/{alert_id}`**

### 3.4 Trigger History
- **`GET /api/v1/alerts/triggers/history`**
- **Query Params**: `symbol`, `limit` (default: 50)

### 3.5 Alert Engine Health
- **`GET /api/v1/alerts/health`**
- Returns engine operational status, active rules count, and 24h triggers.

### 3.6 Alert Scheduler Status
- **`GET /api/v1/alerts/scheduler/status`**
- Returns automated background evaluation worker status (`is_running`, `interval_seconds`, `runs_count`, `started_at`, `last_run_at`, `last_error`).

### 3.7 Trigger Immediate Evaluation Tick
- **`POST /api/v1/alerts/scheduler/trigger-tick`**
- Manually initiates an evaluation cycle across active alert rules.

---

## 4. Notifications Endpoints (`/api/v1/notifications`)

### 4.1 List Notifications
- **`GET /api/v1/notifications/`**
- **Query Params**: `unread_only` (default: `false`), `limit` (default: 50)

### 4.2 Mark Single Notification Read
- **`PUT /api/v1/notifications/{notification_id}/read`**

### 4.3 Mark All Notifications Read
- **`POST /api/v1/notifications/read-all`**
