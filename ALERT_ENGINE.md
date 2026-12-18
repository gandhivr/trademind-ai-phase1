# TradeMind AI — Intelligent Alerting & Notification Engine

## Overview

The TradeMind AI Alert Engine is an intelligent monitoring and notification subsystem designed to track technical price action, technical indicators, portfolio risk limits, and market data integrity events across NSE and BSE instruments.

---

## 1. Supported Alert Types & Trigger Conditions

The engine evaluates eight distinct rule categories:

| Alert Category | Metric Key | Trigger Condition / Operators | Description |
| :--- | :--- | :--- | :--- |
| **Price Level** | `PRICE` | `GREATER_THAN`, `LESS_THAN`, `EQUALS` | Triggered when live/latest close breaches specified target price (e.g., RELIANCE > ₹2,600.00). |
| **Percentage Change** | `PERCENT_CHANGE` | `GREATER_THAN`, `LESS_THAN` | Triggered on 1-day percentage change (e.g., TCS moves > +3.5% or < -2.0%). |
| **RSI Extremes** | `RSI` | `GREATER_THAN`, `LESS_THAN` | Evaluates 14-period RSI for overbought (> 70.0) or oversold (< 30.0) conditions. |
| **Moving Average Cross** | `MA_CROSSOVER` | `CROSS_ABOVE`, `CROSS_BELOW` | Detects Golden Cross / Death Cross (e.g., SMA 20 crosses above SMA 50 or SMA 200). |
| **Volume Spike** | `VOLUME_SPIKE` | `GREATER_THAN` | Triggered when session volume exceeds $k \times$ 20-day average volume (default $k = 2.0\times$). |
| **Portfolio Drawdown** | `DRAWDOWN` | `GREATER_THAN` | Triggered if peak-to-trough portfolio drawdown breaches user risk tolerance (e.g., > 10.0%). |
| **Position Allocation** | `POSITION_ALLOCATION` | `GREATER_THAN` | Triggered if any single holding exceeds allocation limit (e.g., > 25% of total capital). |
| **Data Status Change** | `DATA_STATUS` | `EQUALS` | Alerts on data degradation (e.g., instrument status changes to `INSUFFICIENT_DATA`). |

---

## 2. Cooldown Mechanics & Anti-Spam Design

To eliminate notification fatigue and spam loops:
- Every alert enforces a configurable **cooldown period** (default: **15 minutes**; minimum: **5 minutes**).
- When a rule condition evaluates to `TRUE`:
  1. The engine checks `last_triggered_at`.
  2. If `(current_time - last_triggered_at) < cooldown_minutes`, the trigger is **suppressed**.
  3. If elapsed time exceeds cooldown, the trigger is dispatched, `trigger_count` is incremented, and `last_triggered_at` is updated.
- One-shot alerts (`is_recurring = False`) are automatically transitioned to `is_active = False` upon the first trigger.

---

## 3. Trigger History & Notification Dispatch

Every successful trigger execution writes to two persistent audit tables:

1. **`alert_trigger_history`**:
   - `alert_id`: Foreign key to parent `UserAlert`.
   - `user_id`: Owning user.
   - `symbol`: Instrument symbol evaluated.
   - `trigger_type`: e.g., `PRICE_THRESHOLD`, `RSI_CROSSOVER`.
   - `threshold_value` vs `actual_value`: Precision snapshot of values at trigger time.
   - `message`: Formatted human-readable alert explanation.
   - `created_at`: UTC timestamp.

2. **`notifications` (In-App Notification Center)**:
   - Dispatches user notification with appropriate severity (`INFO`, `WARNING`, `CRITICAL`).
   - Tracks read state (`is_read`, `read_at`).
   - Links directly to target portfolio or instrument chart.

---

## 4. Alert Engine Health & Monitoring

The engine exposes a health endpoint (`GET /api/v1/alerts/health`) for operations and uptime monitoring:
```json
{
  "status": "healthy",
  "active_alert_count": 42,
  "triggers_last_24h": 128,
  "engine_uptime_seconds": 86400,
  "last_evaluation_timestamp": "2026-11-18T19:30:00Z"
}
```

---

## 5. Security & Isolation

- **User Isolation**: All alert queries, creations, modifications, and deletions enforce strict user scoping (`user_id = current_user.id`).
- **No Broker Integration**: Alerts are strictly informational notifications dispatched inside the platform. Alerts never trigger external order execution.

---

## 6. Automated Background Scheduler Architecture

The alert engine operates autonomously in production via `AlertScheduler` (`app/services/alert_scheduler.py`):
- **FastAPI Lifespan Lifecycle**: Automatically started on server boot (`alert_scheduler.start(interval_seconds=60)`) and gracefully cancelled on server shutdown.
- **Concurrency Locks**: Managed as an asynchronous singleton with runtime locks to prevent duplicate background workers from spawning across worker restarts.
- **Scheduler Status API**:
  - `GET /api/v1/alerts/scheduler/status`: Reports worker state (`is_running`, `interval_seconds`, `runs_count`, `started_at`, `last_run_at`, `last_error`).
  - `POST /api/v1/alerts/scheduler/trigger-tick`: Triggers an immediate evaluation cycle for operational testing.

---

## 7. Data Quality Filters & False-Positive Prevention

To prevent catastrophic false alarms during market closures, exchange feed disruptions, or incomplete historical datasets:
1. **Stale Quote Suppression**:
   Quotes with timestamps older than 24 hours (`now - timestamp > 24h`) are automatically suppressed from price alerts, preventing outdated weekend/holiday quotes from triggering erroneous intraday notifications.
2. **Provider Error Bypass**:
   Quotes with data status flags of `DATA_ERROR`, `UNAVAILABLE`, or `STALE` are ignored by price evaluation routines.
3. **Indicator History Gating**:
   - **RSI Threshold**: Strictly requires at least **15 valid daily candles** ($N \ge 15$). If fewer candles exist, evaluation is bypassed and tagged with `INSUFFICIENT_DATA`.
   - **Moving Average Crossover**: Requires at least **50 daily candles** ($N \ge 50$) to evaluate SMA 20 vs SMA 50.
   - **Volume Spike**: Requires at least **21 daily candles** ($N \ge 21$) to establish an empirical 20-day baseline average volume.
