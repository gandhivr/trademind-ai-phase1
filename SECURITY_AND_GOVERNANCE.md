# TradeMind AI — Security, Governance & Regulatory Boundaries

## Executive Statement

TradeMind AI is an equity research, predictive analytics, and portfolio risk management platform engineered exclusively for Indian equity markets.

The system is developed with strict adherence to the **Securities and Exchange Board of India (SEBI)** regulatory framework for research and decision-support tools:
1. **Decision Support Exclusivity**: The platform provides analytical insights, quantitative risk measurements, and mathematical position sizing recommendations.
2. **Absolute Prohibition of Automated Execution**: TradeMind AI **does not** place orders, manage live broker accounts, interact with broker trade execution APIs, or execute automated algorithmic trading strategies. All decisions, entries, exits, and executions remain strictly at the sole discretion of the human investor.

---

## 1. Regulatory Governance Architecture

```mermaid
flowchart TD
    MarketData[(NSE / BSE Historical & Market Data)] --> AI[TradeMind AI Analytical Engine]
    AI --> Risk[Quantitative Risk & Sizing Model]
    Risk --> UI[Interactive User Dashboard]
    UI -.-> Disclaimer["Strict Disclaimer: For Informational Research & Risk Planning Only"]
    UI --> UserAction([Human Investor Review & Manual Action])
    
    subgraph Prohibited Boundary
        ExecEngine[Automated Broker Execution]
        BrokerAPI[Direct Broker Trading APIs]
    end
    
    UserAction -.->|Not Allowed by System Architecture| ExecEngine
    AI -.->|No Network/API Connectivity| BrokerAPI
```

---

## 2. Multi-Tenant User Isolation & Authorization

Every data model and API route enforces cryptographic multi-tenant isolation:
- **JWT Verification**: Every request requires a valid Bearer token signed with HMAC-SHA256. Expired or forged tokens are rejected immediately with HTTP 401 Unauthorized.
- **Strict Row-Level Scoping**:
  - `Portfolio` records are filtered strictly by `user_id = current_user.id`.
  - `PortfolioTransaction` records verify user ownership of the parent portfolio.
  - `PortfolioRiskConfig` and `PortfolioRiskHistory` records are scoped to the user's portfolio.
  - `UserAlert` and `Notification` models enforce user isolation on every read, write, and deletion.
- **Cross-Tenant Access Prevention**: Any attempt to access, modify, or delete a portfolio or alert owned by another user returns an HTTP 404 or 403 Forbidden without leaking resource existence.

---

## 3. Server-Side Secret Protection & Data Hygiene

- **No Plaintext Secrets**: API keys, database credentials, and JWT signing keys are managed strictly via environment variables (`.env`) and never committed to source control.
- **Database Sanitization**: All database interactions use SQLAlchemy Async ORM with parameterized queries, preventing SQL injection vulnerabilities.
- **Pydantic Data Validation**: Strict input validation prevents buffer overflow, script injection, and invalid monetary or numerical inputs (e.g., negative prices, zero quantities, inverted dates).

---

## 4. Audit Logging & Regulatory Transparency

- **Immutable Transaction Ledger**: The `portfolio_transactions` table retains an immutable chronological log of every portfolio event (`BUY`, `SELL`, `DIVIDEND`, `SPLIT`, `BONUS`, `RIGHTS`) with timestamps, quantities, prices, and breakdown of statutory taxes (STT, Stamp Duty, GST, Exchange turnover charges).
- **Alert Trigger Audit Trail**: Every alert trigger records the exact evaluation conditions, metric values, timestamp, and target user in `alert_trigger_history`.
- **Statutory Fee Transparency**: All costs are explicitly broken down according to Indian tax regulations so users can audit friction and net realized returns accurately.
