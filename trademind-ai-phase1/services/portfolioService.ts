/**
 * TradeMind AI Phase 6 - Frontend Portfolio, Risk & Alerting Service Client.
 * Connects to /api/v1/portfolio, /api/v1/risk, /api/v1/alerts, and /api/v1/notifications
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

function getAuthHeader(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const token = localStorage.getItem("access_token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

// ----------------------------------------------------------------------------
// Decimal normalisation
// The backend serialises money/percent fields (Python Decimal) as JSON *strings*
// (e.g. "1367.50"). Calling .toFixed() on those crashed the portfolio & risk pages.
// We convert numeric strings to numbers once, here, for every response - except for
// identifier-like fields that merely look numeric (BSE scrip codes such as "500325").
// ----------------------------------------------------------------------------
const STRING_KEYS = new Set([
  "id", "symbol", "name", "company_name", "isin", "bse_scrip_code", "series",
  "category", "largest_position_symbol", "largest_sector_name", "notes", "message",
  "title", "description", "exchange", "sector",
]);
const NUMERIC_RE = /^-?\d+(\.\d+)?([eE][-+]?\d+)?$/;

export function normalizeDecimals<T>(value: T, key?: string): T {
  if (Array.isArray(value)) {
    return value.map((v) => normalizeDecimals(v, key)) as unknown as T;
  }
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      out[k] = normalizeDecimals(v, k);
    }
    return out as T;
  }
  if (typeof value === "string" && key && !STRING_KEYS.has(key) && !key.endsWith("_id") && NUMERIC_RE.test(value)) {
    return Number(value) as unknown as T;
  }
  return value;
}

/** Turns a FastAPI error body (string detail or 422 validation array) into readable text. */
function errorMessage(body: any, fallback: string): string {
  const detail = body?.detail ?? body?.message;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: any) => {
        const field = Array.isArray(d?.loc) ? d.loc.filter((p: unknown) => p !== "body").join(".") : "";
        return field ? `${field}: ${d?.msg ?? "invalid"}` : String(d?.msg ?? "invalid");
      })
      .join("; ");
  }
  return fallback;
}

async function readData<T>(res: Response, fallback: T): Promise<T> {
  const json = await res.json();
  return json?.data !== undefined && json?.data !== null ? normalizeDecimals(json.data as T) : fallback;
}

// ============================================================================
// Types
// ============================================================================
export interface PortfolioHolding {
  id: string;
  stock: {
    symbol: string;
    exchange: string;
    name: string;
    sector?: string;
  };
  quantity: number;
  average_buy_price: number;
  current_price: number;
  invested_value: number;
  current_value: number;
  unrealized_pnl: number;
  unrealized_pnl_percent: number;
  realized_pnl: number;
  weight_percent: number;
  sector?: string;
  exchange: string;
  notes?: string;
}

export interface PortfolioData {
  id: string;
  name: string;
  description?: string;
  base_currency: string;
  is_paper_trading: boolean;
  is_archived: boolean;
  archived_at?: string;
  virtual_balance: number;
  cash_balance: number;
  total_invested: number;
  total_current_value: number;
  total_unrealized_pnl: number;
  total_realized_pnl: number;
  total_portfolio_value: number;
  holdings_count: number;
  holdings: PortfolioHolding[];
  created_at: string;
  updated_at?: string;
  price_disclosure: string;
}

export interface TransactionRecord {
  id: string;
  portfolio_id: string;
  symbol: string;
  exchange: string;
  company_name?: string;
  transaction_type: "BUY" | "SELL" | "DIVIDEND" | "SPLIT" | "BONUS" | "RIGHTS";
  quantity: number;
  price: number;
  execution_timestamp: string;
  source_type: "MANUAL" | "PAPER_TRADING" | "IMPORTED";
  brokerage: number;
  stt: number;
  stamp_duty: number;
  exchange_charges: number;
  sebi_charges: number;
  gst: number;
  total_charges: number;
  net_amount: number;
  realized_pnl?: number;
  notes?: string;
  created_at: string;
}

export interface AllocationCategoryItem {
  category: string;
  value: number;
  weight_percent: number;
}

export interface PortfolioAllocation {
  portfolio_id: string;
  by_stock: AllocationCategoryItem[];
  by_sector: AllocationCategoryItem[];
  by_exchange: AllocationCategoryItem[];
  cash_value: number;
  cash_percent: number;
  invested_value: number;
  invested_percent: number;
  total_value: number;
}

export interface RiskBreach {
  metric_name: string;
  current_value: number;
  threshold_value: number;
  severity: "INFO" | "WARNING" | "CRITICAL";
  message: string;
  timestamp: string;
}

export interface PortfolioRiskMetrics {
  portfolio_id: string;
  status: "SUCCESS" | "INSUFFICIENT_DATA" | "ERROR";
  observation_count: number;
  lookback_period: string;
  data_status: string;
  portfolio_exposure_percent: number;
  cash_percent: number;
  position_concentration_hhi: number;
  largest_position_percent: number;
  largest_position_symbol?: string;
  sector_concentration: Record<string, number>;
  largest_sector_percent: number;
  largest_sector_name?: string;
  portfolio_volatility_annualized?: number;
  var_historical_95?: number;
  var_historical_99?: number;
  var_parametric_95?: number;
  var_parametric_99?: number;
  cvar_95?: number;
  cvar_99?: number;
  var_inr_historical_95?: number;
  var_inr_historical_99?: number;
  max_drawdown_percent?: number;
  beta_benchmark?: number;
  benchmark_symbol: string;
  sharpe_ratio?: number;
  sortino_ratio?: number;
  downside_deviation?: number;
  correlation_matrix: Record<string, Record<string, number>>;
  active_breaches: RiskBreach[];
  assumptions_and_limitations: string[];
}

export interface RiskConfig {
  id: string;
  portfolio_id: string;
  max_single_stock_percent: number;
  max_sector_percent: number;
  max_drawdown_percent: number;
  max_daily_loss_percent: number;
  min_cash_percent: number;
  max_positions: number;
  max_exchange_percent: number;
  is_enabled: boolean;
}

export interface PositionSizingResult {
  trade_direction: string;
  entry_price: number;
  stop_loss_price: number;
  target_price?: number;
  max_risk_percent: number;
  max_risk_amount_inr: number;
  max_permissible_quantity: number;
  capital_required: number;
  max_loss_inr: number;
  risk_reward_ratio?: number;
  allocation_percent: number;
  estimated_transaction_costs: Record<string, number>;
  disclaimer: string;
}

export interface UserAlertItem {
  id: string;
  user_id: string;
  portfolio_id?: string;
  alert_type: string;
  symbol?: string;
  exchange?: string;
  condition_operator: string;
  threshold_value: number;
  secondary_threshold?: number;
  status: "ACTIVE" | "PAUSED" | "TRIGGERED" | "EXPIRED";
  cooldown_minutes: number;
  last_evaluated_at?: string;
  last_triggered_at?: string;
  trigger_value?: number;
  data_source?: string;
  data_status?: string;
  notes?: string;
  created_at: string;
}

export interface InAppNotification {
  id: string;
  user_id: string;
  alert_id?: string;
  title: string;
  message: string;
  notification_type: string;
  severity: string;
  is_read: boolean;
  read_at?: string;
  created_at: string;
}

// ============================================================================
// Service Methods
// ============================================================================

export async function fetchPortfolios(includeArchived = false): Promise<PortfolioData[]> {
  try {
    const res = await fetch(`${API_BASE}/portfolio?include_archived=${includeArchived}`, {
      headers: { ...getAuthHeader() },
      cache: "no-store",
    });
    if (!res.ok) return [];
    return await readData(res, []);
  } catch (err) {
    console.debug("Failed to fetch portfolios", err);
    return [];
  }
}

export async function createPortfolio(data: {
  name: string;
  description?: string;
  is_paper_trading?: boolean;
  initial_virtual_balance?: number;
  base_currency?: string;
}): Promise<PortfolioData | null> {
  try {
    const res = await fetch(`${API_BASE}/portfolio`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeader() },
      body: JSON.stringify(data),
    });
    if (!res.ok) return null;
    return await readData(res, null);
  } catch (err) {
    console.error("Failed to create portfolio", err);
    return null;
  }
}

export async function fetchPortfolioById(id: string): Promise<PortfolioData | null> {
  try {
    const res = await fetch(`${API_BASE}/portfolio/${id}`, {
      headers: { ...getAuthHeader() },
      cache: "no-store",
    });
    if (!res.ok) return null;
    return await readData(res, null);
  } catch (err) {
    console.debug("Failed to fetch portfolio detail", err);
    return null;
  }
}

export async function recordPortfolioTransaction(portfolioId: string, data: {
  symbol: string;
  exchange?: string;
  transaction_type: string;
  quantity: number;
  price: number;
  notes?: string;
  source_type?: string;
}): Promise<TransactionRecord | null> {
  try {
    const res = await fetch(`${API_BASE}/portfolio/${portfolioId}/transactions`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeader() },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const errJson = await res.json().catch(() => ({}));
      throw new Error(errorMessage(errJson, "Transaction failed"));
    }
    return await readData(res, null);
  } catch (err) {
    console.error("Failed to record transaction", err);
    throw err;
  }
}

export async function fetchPortfolioTransactions(portfolioId: string): Promise<TransactionRecord[]> {
  try {
    const res = await fetch(`${API_BASE}/portfolio/${portfolioId}/transactions`, {
      headers: { ...getAuthHeader() },
      cache: "no-store",
    });
    if (!res.ok) return [];
    return await readData(res, []);
  } catch (err) {
    console.debug("Failed to fetch transactions", err);
    return [];
  }
}

export async function fetchPortfolioAllocation(portfolioId: string): Promise<PortfolioAllocation | null> {
  try {
    const res = await fetch(`${API_BASE}/portfolio/${portfolioId}/allocation`, {
      headers: { ...getAuthHeader() },
      cache: "no-store",
    });
    if (!res.ok) return null;
    return await readData(res, null);
  } catch (err) {
    console.debug("Failed to fetch allocation", err);
    return null;
  }
}

export async function fetchPortfolioRisk(portfolioId: string): Promise<PortfolioRiskMetrics | null> {
  try {
    const res = await fetch(`${API_BASE}/risk/portfolio/${portfolioId}`, {
      headers: { ...getAuthHeader() },
      cache: "no-store",
    });
    if (!res.ok) return null;
    return await readData(res, null);
  } catch (err) {
    console.debug("Failed to fetch portfolio risk", err);
    return null;
  }
}

export async function calculatePositionSize(params: {
  available_capital: number;
  entry_price: number;
  stop_loss_price: number;
  max_risk_percent: number;
  trade_direction: "BUY" | "SELL";
  target_price?: number;
  exchange?: "NSE" | "BSE";
}): Promise<PositionSizingResult | null> {
  try {
    const res = await fetch(`${API_BASE}/risk/position-size`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeader() },
      body: JSON.stringify(params),
    });
    if (!res.ok) return null;
    return await readData(res, null);
  } catch (err) {
    console.error("Failed to calculate position size", err);
    return null;
  }
}

export async function fetchUserAlerts(statusFilter?: string): Promise<UserAlertItem[]> {
  try {
    const query = statusFilter ? `?status_filter=${statusFilter}` : "";
    const res = await fetch(`${API_BASE}/alerts${query}`, {
      headers: { ...getAuthHeader() },
      cache: "no-store",
    });
    if (!res.ok) return [];
    return await readData(res, []);
  } catch (err) {
    console.debug("Failed to fetch alerts", err);
    return [];
  }
}

export async function createUserAlert(data: {
  alert_type: string;
  symbol?: string;
  exchange?: string;
  condition_operator: string;
  threshold_value: number;
  cooldown_minutes?: number;
  notes?: string;
}): Promise<UserAlertItem | null> {
  try {
    const res = await fetch(`${API_BASE}/alerts`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...getAuthHeader() },
      body: JSON.stringify(data),
    });
    if (!res.ok) return null;
    return await readData(res, null);
  } catch (err) {
    console.error("Failed to create alert", err);
    return null;
  }
}

export async function fetchNotifications(): Promise<{ notifications: InAppNotification[]; unread_count: number }> {
  try {
    const res = await fetch(`${API_BASE}/notifications`, {
      headers: { ...getAuthHeader() },
      cache: "no-store",
    });
    if (!res.ok) return { notifications: [], unread_count: 0 };
    return await readData(res, { notifications: [], unread_count: 0 });
  } catch (err) {
    console.debug("Failed to fetch notifications", err);
    return { notifications: [], unread_count: 0 };
  }
}

export async function markNotificationAsRead(id: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/notifications/${id}/read`, {
      method: "PATCH",
      headers: { ...getAuthHeader() },
    });
    return res.ok;
  } catch (err) {
    return false;
  }
}

export async function markAllNotificationsAsRead(): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/notifications/read-all`, {
      method: "POST",
      headers: { ...getAuthHeader() },
    });
    return res.ok;
  } catch (err) {
    return false;
  }
}
