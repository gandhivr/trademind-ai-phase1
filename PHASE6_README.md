# TradeMind AI — Phase 6: Portfolio Management, Advanced Risk Engine & Intelligent Alerting

## Executive Summary

Phase 6 elevates TradeMind AI from an individual stock research and predictive intelligence tool (Phases 1–5.2) into a comprehensive, multi-asset **portfolio risk management and decision-support workstation** tailored exclusively for the Indian equity markets (NSE and BSE).

Phase 6 implements three interconnected enterprise subsystems:
1. **Multi-Portfolio Accounting & Transaction Engine**: Full transaction lifecycle tracking (`BUY`, `SELL`, `DIVIDEND`, `SPLIT`, `BONUS`, `RIGHTS`), statutory tax and transaction cost deductions (STT, Stamp Duty, GST, Exchange Turnover, SEBI turnover fees), holding-level weighted average cost calculations, realized vs unrealized P&L decomposition, and portfolio lifecycle management (create, rename, archive, restore, soft-delete).
2. **Quantitative Portfolio Risk & Sizing Engine**: Multi-asset covariance and correlation analysis, historical and parametric Value at Risk (VaR at 95% & 99%), Conditional Value at Risk (CVaR / Expected Shortfall), benchmark beta vs NIFTY 50, annualized volatility ($\sigma_p \sqrt{252}$), downside deviation, Sharpe and Sortino ratios calibrated to a 6.50% Indian risk-free rate, portfolio concentration analysis (Herfindahl-Hirschman Index and Top Asset Concentration), configurable risk limit breach detection, and a standalone position sizing calculator with statutory fee projections.
3. **Intelligent Alerting & Notification Engine**: Comprehensive multi-condition alert evaluations across price thresholds, percentage changes, RSI(14) overbought/oversold levels, 20/50/200-day moving average crossovers, abnormal volume spikes (>2.0x 20-day average), portfolio drawdown warnings, position allocation breaches, and market data status changes. Includes strict cooldown logic (minimum 15-minute re-trigger prevention) and in-app notification center.

> [!IMPORTANT]
> **Strict Decision-Support Boundary**: TradeMind AI is strictly a research and risk management platform. In accordance with SEBI guidelines, TradeMind AI **does NOT execute live market orders, route trades to brokerages, or automate algorithmic trading**. All position sizing and risk breach warnings are for informational decision support only.

---

## Architecture Overview

```mermaid
graph TD
    User([User / Browser]) <--> NextUI[Next.js 15 Frontend UI]
    NextUI <--> APIRouter[FastAPI REST API v1]

    subgraph Backend Services
        APIRouter --> PortSvc[Portfolio Service]
        APIRouter --> RiskSvc[Portfolio Risk Service]
        APIRouter --> AlertSvc[Alert Engine Service]
        APIRouter --> NotifSvc[Notification Service]
        
        PortSvc --> CostCalc[Indian Equity Cost Calculator]
        RiskSvc --> RiskEng[Portfolio Risk Engine]
        RiskSvc --> MktData[Market Data / OHLCV Cache]
        AlertSvc --> MktData
        AlertSvc --> NotifSvc
    end

    subgraph Database Layer
        PortSvc <--> PortModels[(Portfolio & Holdings DB)]
        RiskSvc <--> RiskModels[(Risk Config & History DB)]
        AlertSvc <--> AlertModels[(UserAlerts & Trigger DB)]
        NotifSvc <--> NotifModels[(Notifications DB)]
    end
```

---

## Key Modules & Component Catalog

### 1. Backend Architecture
| Module | Location | Purpose |
| :--- | :--- | :--- |
| **Portfolio Models** | `backend/app/models/portfolio.py` | `Portfolio`, `PortfolioHolding`, `PortfolioTransaction`, `PortfolioSnapshot`, `PortfolioRiskConfig`, `PortfolioRiskHistory` |
| **Alert Models** | `backend/app/models/alert.py` | `UserAlert`, `AlertTriggerHistory` |
| **Notification Models** | `backend/app/models/news_notification.py` | `Notification` (extended with `alert_id`, `severity`, `read_at`, `metadata_json`) |
| **Cost Calculator** | `backend/app/core/cost_calculator.py` | Statutory Indian tax schedule (STT, Stamp Duty, Exchange Charges, SEBI, GST) |
| **Portfolio Service** | `backend/app/services/portfolio_service.py` | Portfolio CRUD, transaction processing, average cost accounting, corporate action adjustments |
| **Risk Engine** | `backend/app/ai_engine/portfolio_risk.py` | Mathematical VaR, CVaR, Covariance, Correlation, Beta, Sharpe, Sortino, Position Sizing |
| **Risk Service** | `backend/app/services/portfolio_risk_service.py` | Historical data retrieval, return series generation, benchmark alignment, risk limits validation |
| **Alert Service** | `backend/app/services/alert_service.py` | Rule creation, multi-condition evaluation, cooldown enforcement, trigger history persistence |
| **API Endpoints** | `backend/app/api/routes/` | `portfolio.py`, `risk.py`, `alerts.py`, `notifications.py` registered in `router.py` |

### 2. Frontend Architecture
| Component / Page | Location | Description |
| :--- | :--- | :--- |
| **Portfolio Page** | `trademind-ai-phase1/app/portfolio/page.tsx` | Multi-portfolio selector, KPI summary cards, holdings table, transaction ledger, asset allocation breakdown |
| **Alerts Page** | `trademind-ai-phase1/app/alerts/page.tsx` | Alert rules management, trigger history audit, in-app notification center, and alert engine health status |
| **Risk Dashboard** | `trademind-ai-phase1/components/portfolio/RiskDashboard.tsx` | VaR / CVaR metrics, Sharpe / Sortino ratios, correlation matrix heatmap, active risk limit warnings |
| **Position Sizing Calculator** | `trademind-ai-phase1/components/portfolio/PositionSizingCalculator.tsx` | Sizing by account risk %, statutory fee breakdown, lot sizing, and risk-reward profile |
| **Transaction Modal** | `trademind-ai-phase1/components/portfolio/TransactionModal.tsx` | Modal form for logging transactions with live statutory fee estimation |
| **Portfolio API Client** | `trademind-ai-phase1/services/portfolioService.ts` | Complete TypeScript client for all Phase 6 REST API endpoints |

---

## Quickstart Guide

### 1. Backend Setup & Verification
```powershell
# Navigate to backend directory
cd backend

# Activate virtual environment
.venv\Scripts\activate

# Run database migrations
alembic upgrade head

# Run complete unified test suite (Phase 1 through Phase 6)
python -m pytest -v
```

### 2. Frontend Verification & Build
```powershell
# Navigate to frontend directory
cd trademind-ai-phase1

# Run TypeScript typecheck
node node_modules/typescript/bin/tsc --noEmit

# Run optimized production build
npm run build
```

---

## Verification & Test Results
- **Pytest Suite**: **115 passed** across all 12 test files with 0 failures and 0 skips.
- **Phase 6 Test Suites**:
  - `test_portfolio_phase6.py`: 4 passed (Lifecycle, multi-portfolio, weighted cost accounting, statutory fee calculations).
  - `test_risk_engine_phase6.py`: 4 passed (VaR/CVaR mathematical accuracy, Sharpe/Sortino, insufficient data safety gating, position sizing).
  - `test_alerts_phase6.py`: 3 passed (Rule creation, condition evaluation, cooldown enforcement, trigger logging).
- **TypeScript**: `tsc --noEmit` exited 0 with 0 errors.
- **Database Migrations**: Alembic revision `005_portfolio_risk_alerts` verified on clean database and existing development database.
