# TradeMind AI — Portfolio Management Specification

## Overview

The TradeMind AI Portfolio Management Engine provides comprehensive multi-portfolio accounting, transaction lifecycle management, average cost tracking, and statutory tax calculations tailored for Indian equities traded on the National Stock Exchange (NSE) and Bombay Stock Exchange (BSE).

---

## 1. Multi-Portfolio Management

Users can manage multiple isolated portfolios to segment different trading and investment strategies (e.g., *Long-term Compounders*, *Momentum Swing*, *Dividend Income*).

### Lifecycle Operations
- **Creation**: Initializes a new portfolio with a custom name, description, and an initial virtual cash balance in Indian Rupees (INR).
- **Renaming & Updating**: Users can update the name, description, and target risk profile.
- **Archival**: Portfolios can be soft-archived (`is_archived = True`, `archived_at = timestamp`). Archived portfolios are excluded from active risk evaluations and alert monitors, but historical data is preserved.
- **Restoration**: Archived portfolios can be restored to active status at any time.
- **Deletion**: Soft-deletion removes the portfolio from active lists while maintaining transaction integrity in the audit ledger.

---

## 2. Supported Transaction Types & Accounting Rules

All portfolio modifications occur strictly through immutable audit-trailed records stored in `portfolio_transactions`.

| Transaction Type | Description | Cash Impact | Holdings Impact | P&L Impact |
| :--- | :--- | :--- | :--- | :--- |
| **`BUY`** | Purchase of shares | $-(\text{Turnover} + \text{Statutory Fees})$ | $+\text{Quantity}$, recomputed WAC | None (unrealized begins) |
| **`SELL`** | Sale of shares | $+(\text{Turnover} - \text{Statutory Fees})$ | $-\text{Quantity}$ | Realized P&L calculated against WAC |
| **`DIVIDEND`** | Corporate dividend payout | $+\text{Net Amount}$ | None | Credited to cash balance |
| **`SPLIT`** | Stock split (e.g., 1:2, 1:5) | None | $\text{Qty} \times \text{Ratio}$, $\text{WAC} / \text{Ratio}$ | Preserves invested capital |
| **`BONUS`** | Bonus shares issuance | None | $+\text{Bonus Shares}$, WAC diluted | Preserves invested capital |
| **`RIGHTS`** | Rights issue subscription | $-(\text{Rights Price} \times \text{Qty})$ | $+\text{Quantity}$, WAC adjusted | Cash deducted for rights cost |

---

## 3. Weighted Average Cost (WAC) Accounting

TradeMind AI employs the standard SEBI/Income Tax compliant **Weighted Average Acquisition Cost** method for tracking equity holdings and calculating realized gains.

### Purchase Formula
When an investor buys $Q_{\text{new}}$ shares at price $P_{\text{new}}$:
$$Q_{\text{total}} = Q_{\text{existing}} + Q_{\text{new}}$$
$$\text{WAC}_{\text{new}} = \frac{(Q_{\text{existing}} \times \text{WAC}_{\text{existing}}) + (Q_{\text{new}} \times P_{\text{new}})}{Q_{\text{total}}}$$

*Note: In accordance with Indian accounting practice, statutory transaction fees on purchases may optionally be capitalized into the acquisition cost or accounted as separate transaction expenses.*

### Sale / Partial Exit Formula
When an investor sells $Q_{\text{sold}}$ shares at price $P_{\text{sale}}$:
$$Q_{\text{remaining}} = Q_{\text{existing}} - Q_{\text{sold}}$$
$$\text{Gross Realized P\&L} = Q_{\text{sold}} \times (P_{\text{sale}} - \text{WAC}_{\text{existing}})$$
$$\text{Net Realized P\&L} = \text{Gross Realized P\&L} - \text{Statutory Fees}_{\text{sale}}$$

The remaining shares maintain the same $\text{WAC}_{\text{existing}}$ acquisition cost.

---

## 4. Statutory Indian Equity Tax & Fee Schedule

Every transaction automatically calculates the mandatory Indian regulatory taxes and exchange charges via `IndianEquityCostCalculator`:

| Fee Component | Statutory Rate / Specification | Applicable Leg |
| :--- | :--- | :--- |
| **Securities Transaction Tax (STT)** | 0.10% (0.001) on turnover | Both BUY and SELL (Delivery) |
| **Stamp Duty** | 0.015% (0.00015) on turnover | BUY leg only |
| **Exchange Turnover Fee** | 0.00345% (NSE) / 0.00375% (BSE) | Both BUY and SELL |
| **SEBI Turnover Charges** | ₹10 per crore (0.0001%) | Both BUY and SELL |
| **Goods & Services Tax (GST)** | 18% on (Brokerage + Exchange Fees + SEBI Fees) | Both BUY and SELL |

### Calculation Example
**Buy Order**: 100 shares of RELIANCE at ₹2,500.00 (Turnover = ₹250,000.00):
- **STT (0.10%)**: ₹250.00
- **Stamp Duty (0.015%)**: ₹37.50
- **Exchange Turnover (0.00345%)**: ₹8.63
- **SEBI Fee (0.0001%)**: ₹0.25
- **GST (18% on Exchange + SEBI)**: ₹1.60
- **Total Statutory Charges**: ₹297.98
- **Total Cash Outflow**: ₹250,297.98

---

## 5. Asset Allocation Analysis

The portfolio engine continuously decomposes portfolio equity into three dynamic allocation distributions:
1. **Stock Concentration**: Weight of each individual security ($\frac{\text{Current Value}_i}{\text{Total Portfolio Value}}$).
2. **Sector Allocation**: Aggregate exposure across industry sectors (e.g., Financial Services, IT, Oil & Gas, Automobile, Healthcare).
3. **Exchange Allocation**: Breakdown between National Stock Exchange (NSE) and Bombay Stock Exchange (BSE) holdings.

---

## 6. Idempotency & Duplicate Transaction Prevention

To guarantee financial data integrity and eliminate accidental duplicate trade submissions:
1. **Client Reference ID / Idempotency Key**:
   Clients can supply a unique `client_reference_id` UUID with every `POST /api/v1/portfolio/{id}/transactions` request. If a transaction with the same reference ID has already been processed for the portfolio, the API immediately rejects the request with `HTTP 409 Conflict`.
2. **5-Second Rapid Double-Click Window**:
   Even if no client reference ID is provided, the engine queries recent transactions executed within the last 5 seconds. If an identical transaction (same portfolio, stock, transaction type, quantity, and price) exists within this window, it is rejected with `HTTP 409 Conflict`.

---

## 7. Transaction Reversal & Correction Protocol

TradeMind AI enforces an immutable ledger standard. Rather than destructively altering or deleting existing entries, transactions are reversed via compensating audit records:
- **Endpoint**: `POST /api/v1/portfolio/{id}/transactions/{tx_id}/reverse`
- **Compensating Action**:
  - For `BUY` reversals: Deducts the purchased quantity from holdings, restores WAC to its pre-purchase level, and credits cash back to the portfolio balance (including statutory charges).
  - For `SELL` reversals: Restores holding quantity, inverts realized P&L, and debits net cash proceeds.
  - For `RIGHTS` reversals: Decreases holding quantity, restores previous acquisition cost basis, and refunds subscription cash.
- **Audit Record**: Emits a `REVERSAL_<ORIG_TYPE>` transaction recording the reversing operator, timestamp, and audit trail metadata.

---

## 8. Ledger Audit Engine (Single Source of Truth)

The transaction ledger serves as the authoritative source of financial truth.
- **Endpoint**: `POST /api/v1/portfolio/{id}/audit-ledger`
- **Replay Verification**: Chronologically replays all historical transactions starting from initial virtual capital deposit. It recalculates the theoretical cash balance and compares it with the database `cash_balance`.
- **Status Flag**: Returns `VERIFIED_CONSISTENT` when cash discrepancy is within standard rounding tolerance ($\le ₹0.05$), proving ledger integrity.

---

## 9. Numeric and Decimal Financial Precision

All monetary amounts, quantities, statutory rates, and P&L calculations strictly use Python `Decimal` objects and database `Numeric(12, 2)` / `Numeric(14, 2)` columns. Binary floating-point arithmetic (`float`) is strictly forbidden in accounting state mutations to prevent IEEE-754 precision drift.
