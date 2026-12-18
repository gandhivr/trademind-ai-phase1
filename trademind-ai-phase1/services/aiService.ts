/**
 * TradeMind AI Phase 5 - Frontend AI Service Client.
 * Connects to the backend Quantitative AI Engine (/api/v1/ai/...)
 */

export interface MarketRegimeData {
  regime: string;
  confidence: number;
  trend_direction: string;
  volatility_state: string;
  adx?: number;
  rsi?: number;
  atr_percent?: number;
  historical_volatility?: number;
  description: string;
  recommendation_bias: string;
  benchmark_symbol: string;
}

export interface PredictionData {
  direction: "UP" | "DOWN" | "SIDEWAYS";
  horizon: string;
  probabilities: {
    up: number;
    down: number;
    sideways: number;
  };
  confidence: number;
  current_price: number;
  expected_change_percent: number;
  target_range: {
    low: number;
    high: number;
  };
  top_features: Array<{
    feature: string;
    importance: number;
  }>;
  reliability_status?: string;
  model_disagreement?: number;
  oof_brier_score?: number;
  oof_ece?: number;
  meta_weights?: Record<string, number>;
}

export interface ModelMetricData {
  model_name: string;
  accuracy: number;
  balanced_accuracy: number;
  precision_macro?: number;
  recall_macro?: number;
  f1_macro?: number;
  f1_weighted?: number;
  brier_score?: number;
  log_loss?: number;
  expected_calibration_error?: number;
  directional_accuracy?: number;
}

export interface ModelComparisonData {
  symbol: string;
  exchange: string;
  horizon: string;
  sample_size: number;
  train_samples?: number;
  test_samples?: number;
  date_range: { start: string; end: string };
  train_date_range?: { start: string; end: string };
  test_date_range?: { start: string; end: string };
  models: ModelMetricData[];
  best_model_by_f1: string;
  best_model_by_brier: string;
  timestamp: string;
}

export interface IndianFeeBreakdown {
  brokerage: number;
  stt: number;
  exchange_charges: number;
  sebi_charges: number;
  gst: number;
  stamp_duty: number;
  slippage: number;
  total_statutory_fees: number;
  total_costs: number;
}

export interface RiskMetricsData {
  risk_level: "LOW" | "MEDIUM" | "HIGH";
  current_price: number;
  atr_14: number;
  atr_percent: number;
  suggested_stop_loss: number;
  target_1: number;
  target_2: number;
  risk_reward_ratio: number;
  var_95_percent_1d: number;
  var_95_inr_1d: number;
  max_historical_drawdown_pct: number;
  historical_volatility_pct: number;
}

export interface StockAnalysisData {
  symbol: string;
  exchange: string;
  status: "AVAILABLE" | "INSUFFICIENT_DATA" | "LOW_CONFIDENCE" | "UNAVAILABLE";
  message?: string;
  current_price?: number;
  horizon: string;
  candle_count: number;
  indicators?: any;
  regime?: MarketRegimeData;
  prediction?: PredictionData;
  risk?: RiskMetricsData;
  signal?: any;
  explainability?: {
    reasoning: string;
    positive_factors: string[];
    negative_factors: string[];
    invalidation_criteria: string;
  };
}

export interface BacktestParams {
  symbol: string;
  exchange?: string;
  strategy_name: string;
  initial_capital?: number;
  horizon?: string;
  trading_type?: "DELIVERY" | "INTRADAY";
  stop_loss_pct?: number;
  take_profit_pct?: number;
  brokerage_pct?: number;
  slippage_pct?: number;
  stt_pct?: number;
}

export interface BacktestResult {
  id: string;
  symbol: string;
  exchange: string;
  strategy_name: string;
  initial_capital: number;
  fee_breakdown?: IndianFeeBreakdown;
  metrics: {
    initial_capital: number;
    final_capital: number;
    total_net_profit: number;
    total_return_percent: number;
    cagr_percent: number;
    max_drawdown_percent: number;
    sharpe_ratio: number;
    sortino_ratio: number;
    calmar_ratio: number;
    total_trades: number;
    win_rate_percent: number;
    profit_factor: number;
    average_trade_percent: number;
    benchmark_return_percent?: number;
    buy_and_hold_return_percent?: number;
    exposure_percent?: number;
    alpha_percent?: number;
    fee_breakdown?: IndianFeeBreakdown;
  };
  trades: Array<{
    entry_date: string;
    exit_date?: string;
    trade_type: string;
    entry_price: number;
    exit_price?: number;
    shares: number;
    gross_pnl: number;
    fees: number;
    net_pnl: number;
    return_percent: number;
    holding_bars: number;
    exit_reason: string;
  }>;
  equity_curve: Array<{
    date: string;
    equity: number;
    cash: number;
    holding_value: number;
  }>;
  sample_bars: number;
  executed_at: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

/**
 * Retrieves overall Indian market regime (NIFTY 50).
 */
export async function getMarketRegime(): Promise<MarketRegimeData | null> {
  try {
    const res = await fetch(`${API_BASE}/ai/market-regime`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to fetch market regime", err);
    return null;
  }
}

/**
 * Fetches full AI quantitative analysis (indicators, regime, prediction, risk, signals).
 */
export async function getStockAnalysis(
  exchange: string,
  symbol: string,
  horizon: string = "5d"
): Promise<StockAnalysisData | null> {
  try {
    const res = await fetch(
      `${API_BASE}/ai/analysis/${encodeURIComponent(exchange.toUpperCase())}/${encodeURIComponent(symbol.toUpperCase())}?horizon=${horizon}`,
      { cache: "no-store" }
    );
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug(`Failed to fetch stock analysis for ${symbol}`, err);
    return null;
  }
}

// ============================================================================
// Unified Verdict Engine (AI model + charts + history + backtest + news + market)
// ============================================================================
export type VerdictLabel = "STRONG_BUY" | "BUY" | "HOLD" | "SELL" | "STRONG_SELL" | "NO_VERDICT";
export type Stance = "BULLISH" | "BEARISH" | "NEUTRAL" | "UNAVAILABLE";

export interface VerdictComponent {
  key: "ai_model" | "technical" | "price_history" | "news" | "backtest" | "market" | "fundamentals";
  label: string;
  available: boolean;
  score: number | null;
  confidence: number;
  weight: number;
  stance: Stance;
  summary: string;
  signals: string[];
  details: Record<string, any>;
}

export interface VerdictReason {
  component: string;
  impact: number;
  text: string;
  signals: string[];
}

export interface NewsArticle {
  title: string;
  url: string;
  source: string;
  published_at: string | null;
  age_days: number;
  sentiment: "BULLISH" | "BEARISH" | "NEUTRAL";
  sentiment_score: number;
  matched_positive: string[];
  matched_negative: string[];
}

export interface NewsResult {
  status: "AVAILABLE" | "NO_RECENT_NEWS" | "UNAVAILABLE";
  article_count: number;
  sentiment_score: number;
  sentiment: "BULLISH" | "BEARISH" | "NEUTRAL";
  counts: { bullish: number; bearish: number; neutral: number };
  articles: NewsArticle[];
  lookback_days?: number;
  source?: string;
  fetched_at?: string;
  error?: string;
}

export interface StockVerdict {
  symbol: string;
  exchange: string;
  company_name?: string;
  horizon: string;
  status: "AVAILABLE" | "INSUFFICIENT_DATA" | "UNAVAILABLE";
  verdict: VerdictLabel;
  score: number | null;
  confidence: number;
  agreement?: number;
  coverage?: number;
  headline: string;
  components: VerdictComponent[];
  reasons_for: VerdictReason[];
  reasons_against: VerdictReason[];
  conflicts: string[];
  risk_plan: {
    risk_level?: string;
    reference_price?: number;
    suggested_stop_loss?: number;
    target_1?: number;
    target_2?: number;
    risk_reward_ratio?: number;
    var_95_percent_1d?: number;
    note?: string;
  } | null;
  price?: { last_price?: number | string; data_status?: string; timestamp?: string } | null;
  price_history?: Record<string, any>;
  news?: NewsResult | null;
  backtest_summary?: { strategy: string; period_bars: number; metrics: Record<string, number | null> };
  data_sources?: Record<string, string | number | null>;
  generated_at: string;
  disclaimer: string;
}

/** Unified Verdict: one explainable decision from every evidence source. */
export async function getStockVerdict(
  exchange: string,
  symbol: string,
  horizon: string = "5d"
): Promise<StockVerdict | null> {
  try {
    const res = await fetch(
      `${API_BASE}/ai/verdict/${encodeURIComponent(exchange.toUpperCase())}/${encodeURIComponent(symbol.toUpperCase())}?horizon=${horizon}`,
      { cache: "no-store", signal: AbortSignal.timeout(150000) }
    );
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug(`Failed to fetch verdict for ${symbol}`, err);
    return null;
  }
}

/** Real recent headlines + sentiment for one stock. */
export async function getStockNews(exchange: string, symbol: string, limit = 25): Promise<NewsResult | null> {
  try {
    const res = await fetch(
      `${API_BASE}/news/stock/${encodeURIComponent(exchange.toUpperCase())}/${encodeURIComponent(symbol.toUpperCase())}?limit=${limit}`,
      { cache: "no-store", signal: AbortSignal.timeout(15000) }
    );
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug(`Failed to fetch news for ${symbol}`, err);
    return null;
  }
}

/** Real Indian market & economy headlines + sentiment. */
export async function getMarketNews(limit = 40): Promise<NewsResult | null> {
  try {
    const res = await fetch(`${API_BASE}/news/market?limit=${limit}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to fetch market news", err);
    return null;
  }
}

/**
 * Retrieves stock rankings across Bullish, Bearish, Momentum, and Low Volatility.
 */
export async function getStockRankings(): Promise<any> {
  try {
    const res = await fetch(`${API_BASE}/ai/rankings`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to fetch stock rankings", err);
    return null;
  }
}

/**
 * Executes a quantitative strategy backtest with transaction costs.
 */
export async function executeBacktest(params: BacktestParams): Promise<BacktestResult | null> {
  try {
    const res = await fetch(`${API_BASE}/ai/backtests/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        symbol: params.symbol.toUpperCase(),
        exchange: params.exchange || "NSE",
        strategy_name: params.strategy_name,
        initial_capital: params.initial_capital || 100000,
        horizon: params.horizon || "5d",
        stop_loss_pct: params.stop_loss_pct ?? 0.03,
        take_profit_pct: params.take_profit_pct ?? 0.06,
        brokerage_pct: params.brokerage_pct ?? 0.0005,
        slippage_pct: params.slippage_pct ?? 0.0005,
        stt_pct: params.stt_pct ?? 0.001,
        trading_type: params.trading_type || "DELIVERY",
      }),
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to execute backtest", err);
    return null;
  }
}

/**
 * Retrieves historical backtests.
 */
export async function getBacktestHistory(): Promise<any[]> {
  try {
    const res = await fetch(`${API_BASE}/ai/backtests`, { cache: "no-store" });
    if (!res.ok) return [];
    const data = await res.json();
    return data.runs || [];
  } catch (err) {
    console.debug("Failed to fetch backtest history", err);
    return [];
  }
}

/**
 * Fetches multi-model comparison metrics (NaiveBaseline, LR, RF, GB, Ensemble, Stacking).
 */
export async function getModelComparison(
  exchange: string,
  symbol: string,
  horizon: string = "5d"
): Promise<ModelComparisonData | null> {
  try {
    const res = await fetch(
      `${API_BASE}/ai/models/comparison/${encodeURIComponent(exchange.toUpperCase())}/${encodeURIComponent(symbol.toUpperCase())}?horizon=${horizon}`,
      { cache: "no-store" }
    );
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to fetch model comparison", err);
    return null;
  }
}

/**
 * Calculates SEBI statutory Indian equity transaction costs.
 */
export async function calculateIndianTransactionCosts(params: {
  entry_price: number;
  exit_price: number;
  quantity: number;
  trading_type?: "DELIVERY" | "INTRADAY";
  exchange?: "NSE" | "BSE";
  slippage_pct?: number;
}): Promise<any | null> {
  try {
    const res = await fetch(`${API_BASE}/ai/transaction-costs/calculate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        entry_price: params.entry_price,
        exit_price: params.exit_price,
        quantity: params.quantity,
        trading_type: params.trading_type || "DELIVERY",
        exchange: params.exchange || "NSE",
        slippage_pct: params.slippage_pct ?? 0.0005,
      }),
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to calculate transaction costs", err);
    return null;
  }
}

/**
 * Fetches dataset candle coverage and gaps across Indian exchanges.
 */
export async function getDataCoverage(): Promise<any | null> {
  try {
    const res = await fetch(`${API_BASE}/ai/data/coverage`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to fetch data coverage", err);
    return null;
  }
}

export interface MarketSignal {
  symbol: string;
  exchange: string;
  price: number | null;
  direction: "UP" | "DOWN" | "SIDEWAYS";
  confidence: number; // percent
  signal: "Strong Buy" | "Buy" | "Neutral" | "Sell" | "Strong Sell";
  reliability: "HIGH" | "MEDIUM" | "LOW";
  reliability_status?: string | null;
  horizon: string;
  expected_change_percent?: number | null;
  target_range?: { low: number; high: number } | null;
  rsi: number | null;
  rvol: number | null;
  adx: number | null;
  setups: string[];
  risk_level?: "LOW" | "MEDIUM" | "HIGH" | null;
  stop_loss?: number | null;
  target_1?: number | null;
  target_2?: number | null;
  risk_reward?: number | null;
  atr_percent?: number | null;
  as_of?: string | null;
  market_cap?: number | null;
  conflict?: boolean;
}

export interface SignalQuery {
  horizon?: string;
  symbols?: string[];
  direction?: "UP" | "DOWN" | "SIDEWAYS";
  minConfidence?: number;
  withSetup?: boolean;
  sort?: "confidence" | "rvol";
  limit?: number;
  exchange?: "NSE" | "BSE";
  minMarketCap?: number;
}

/** Real model signals for every analysed stock (filtering/sorting happens on the server). */
export async function getMarketSignals(
  q: SignalQuery = {}
): Promise<{ signals: MarketSignal[]; universe_size: number; count: number } | null> {
  try {
    const p = new URLSearchParams({ horizon: q.horizon ?? "5d", limit: String(q.limit ?? 60) });
    if (q.symbols?.length) p.set("symbols", q.symbols.slice(0, 200).join(","));
    if (q.direction) p.set("direction", q.direction);
    if (q.minConfidence) p.set("min_confidence", String(q.minConfidence));
    if (q.withSetup) p.set("with_setup", "true");
    if (q.sort) p.set("sort", q.sort);
    if (q.exchange) p.set("exchange", q.exchange);
    if (q.minMarketCap) p.set("min_market_cap", String(q.minMarketCap));
    const res = await fetch(`${API_BASE}/ai/market-signals?${p.toString()}`, { cache: "no-store" });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to fetch market signals", err);
    return null;
  }
}
