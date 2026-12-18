import { Stock, Exchange, DataStatus } from "@/types/stock";
import { mockStocks } from "@/lib/mock-stocks-data";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export interface StockSummary {
  total_securities: number;
  nse_count: number;
  bse_count: number;
  active_count: number;
  sme_count: number;
  unique_isins: number;
  last_sync_time?: string;
  last_source?: string;
}

export interface BackendStockItem {
  id: string;
  symbol: string;
  name: string;
  company_name?: string;
  exchange: string;
  sector: string;
  bse_scrip_code?: string;
  isin?: string;
  series?: string;
  is_sme?: boolean;
  listing_status?: string;
  is_sample_data?: boolean;
  /** LIVE exchange price (null => no genuine price available => show "N/A"). */
  last_price?: number | string | null;
  price_status?: string;
  price_timestamp?: string | null;
  prev_close?: number | string | null;
  change?: number | string | null;
  change_percent?: number | string | null;
  fifty_two_week_high?: number | string | null;
  fifty_two_week_low?: number | string | null;
  market_cap?: string | null;
  pe_ratio?: number | string | null;
  pb_ratio?: number | string | null;
  /** Legacy static seed price - NOT a live price, never displayed as one. */
  demo_ltp?: number | string | null;
}

const VALID_STATUSES: DataStatus[] = ["LIVE", "DELAYED", "HISTORICAL", "DEMO", "UNAVAILABLE"];

function num(v: unknown): number | null {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

const round2 = (v: number) => Math.round(v * 100) / 100;

/**
 * Removes every price-related value from a stock so it renders as "N/A" instead of a
 * stale/fake number (used for offline mock entries and as the base for API stocks).
 */
export function withoutPrice(stock: Stock): Stock {
  return {
    ...stock,
    ltp: 0,
    prevClose: 0,
    change: 0,
    changePercent: 0,
    open: 0,
    high: 0,
    low: 0,
    isPositive: true,
    targetPrice: 0,
    sparkline: [],
    priceStatus: "UNAVAILABLE",
    priceTimestamp: undefined,
  };
}

/**
 * Maps a backend stock to the UI model.
 *
 * PRICE INTEGRITY: the price comes ONLY from the backend's live exchange quote
 * (`last_price`). Previously this used the static `demo_ltp` seed, a hard-coded price
 * table, mock data and finally ₹100 / +1.25% - which is why some stocks showed correct
 * prices and others were completely wrong. If there is no genuine price, ltp = 0 and the
 * UI shows "N/A". No signal/target/sparkline is invented either.
 */
function mapBackendToStock(item: BackendStockItem): Stock {
  const symNorm = item.symbol.toUpperCase();
  // Mock data is only used for descriptive fundamentals of well-known sample stocks.
  const matchedMock = mockStocks.find((m) => m.symbol.toUpperCase() === symNorm);

  const ltp = num(item.last_price) ?? 0;
  const hasLive = ltp > 0;
  const prevClose = num(item.prev_close) ?? 0;
  const change = num(item.change) ?? (hasLive && prevClose > 0 ? round2(ltp - prevClose) : 0);
  const changePct =
    num(item.change_percent) ?? (hasLive && prevClose > 0 ? round2(((ltp - prevClose) / prevClose) * 100) : 0);
  const rawStatus = (item.price_status || "").toUpperCase() as DataStatus;
  const priceStatus: DataStatus = hasLive && VALID_STATUSES.includes(rawStatus) ? rawStatus : "UNAVAILABLE";

  return {
    symbol: item.symbol,
    name: item.company_name || item.name,
    companyName: item.company_name || item.name,
    exchange: (item.exchange.toUpperCase() === "BSE" ? "BSE" : "NSE") as Exchange,
    sector: item.sector || "Diversified",
    isin: item.isin,
    bseScripCode: item.bse_scrip_code,
    series: item.series,
    isSme: item.is_sme ?? false,
    listingStatus: item.listing_status ?? "ACTIVE",
    isSampleData: item.is_sample_data ?? false,
    ltp,
    priceStatus,
    priceTimestamp: item.price_timestamp ?? undefined,
    prevClose,
    change,
    changePercent: changePct,
    // Intraday OHLC is not part of the list payload; the detail pages load the full quote.
    open: 0,
    high: 0,
    low: 0,
    volume: matchedMock?.volume ?? "—",
    volumeNumeric: matchedMock?.volumeNumeric ?? 0,
    value: matchedMock?.value ?? "—",
    marketCap: item.market_cap ?? matchedMock?.marketCap ?? "—",
    pe: num(item.pe_ratio) ?? matchedMock?.pe ?? 0,
    pb: num(item.pb_ratio) ?? matchedMock?.pb ?? 0,
    roe: matchedMock?.roe ?? 0,
    roce: matchedMock?.roce ?? 0,
    dividendYield: matchedMock?.dividendYield ?? 0,
    eps: matchedMock?.eps ?? 0,
    beta: matchedMock?.beta ?? 0,
    fiftyTwoWeekHigh: num(item.fifty_two_week_high) ?? 0,
    fiftyTwoWeekLow: num(item.fifty_two_week_low) ?? 0,
    isPositive: changePct >= 0,
    // No fabricated "Buy" signal / target: the AI verdict engine provides these on demand.
    signal: "Neutral",
    risk: matchedMock?.risk ?? "Medium",
    targetPrice: 0,
    sparkline: [],
  };
}

export async function searchStocks(
  query: string,
  exchange?: "NSE" | "BSE" | "ALL",
  limit = 15
): Promise<{ stocks: Stock[]; isLiveApi: boolean }> {
  if (!query || query.trim().length === 0) {
    // Suggestions only (symbols/names) - no stale mock prices; the live price loads on selection.
    const defaultList = exchange && exchange !== "ALL"
      ? mockStocks.filter((s) => s.exchange === exchange)
      : mockStocks;
    return { stocks: defaultList.slice(0, 8).map(withoutPrice), isLiveApi: false };
  }

  try {
    const exchangeParam = exchange && exchange !== "ALL" ? `&exchange=${exchange}` : "";
    // Backend fetches live exchange quotes for each result, so allow a little longer.
    const res = await fetch(
      `${API_BASE_URL}/stocks/search?q=${encodeURIComponent(query.trim())}${exchangeParam}&limit=${limit}`,
      { cache: "no-store", signal: AbortSignal.timeout(10000) }
    );

    if (res.ok) {
      const data = await res.json();
      if (data.success && Array.isArray(data.data)) {
        const mapped = data.data.map(mapBackendToStock);
        return { stocks: mapped, isLiveApi: true };
      }
    }
  } catch {
    // Fall back gracefully to client-side mock search if backend is offline
  }

  // Fallback search in mock data
  const qLower = query.toLowerCase();
  const filtered = mockStocks.filter((s) => {
    const matchesExchange = !exchange || exchange === "ALL" || s.exchange === exchange;
    const matchesQuery =
      s.symbol.toLowerCase().includes(qLower) ||
      s.name.toLowerCase().includes(qLower) ||
      s.sector.toLowerCase().includes(qLower);
    return matchesExchange && matchesQuery;
  });

  // Backend offline: names only, prices shown as N/A (never stale mock prices as if live).
  return { stocks: filtered.slice(0, limit).map(withoutPrice), isLiveApi: false };
}

export async function getStocksList(params?: {
  exchange?: string;
  sector?: string;
  query?: string;
  page?: number;
  pageSize?: number;
}): Promise<{ stocks: Stock[]; total: number }> {
  try {
    const searchParams = new URLSearchParams();
    if (params?.exchange && params.exchange !== "ALL") searchParams.set("exchange", params.exchange);
    if (params?.sector && params.sector !== "all") searchParams.set("sector", params.sector);
    if (params?.query) searchParams.set("q", params.query);
    searchParams.set("page", String(params?.page || 1));
    searchParams.set("page_size", String(params?.pageSize || 25));

    const res = await fetch(`${API_BASE_URL}/stocks?${searchParams.toString()}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(12000),
    });

    if (res.ok) {
      const data = await res.json();
      if (data.success && Array.isArray(data.items)) {
        return {
          stocks: data.items.map(mapBackendToStock),
          total: data.total || 0,
        };
      }
    }
  } catch (err) {
    console.debug("Failed to fetch stocks list", err);
  }

  return { stocks: mockStocks.map(withoutPrice), total: mockStocks.length };
}

export async function getStockSummary(): Promise<StockSummary | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/stocks/summary`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (res.ok) {
      const json = await res.json();
      if (json.success && json.data) {
        return json.data;
      }
    }
  } catch {
    // Graceful fallback
  }
  return null;
}

export async function getStocksByIsin(isin: string): Promise<Stock[]> {
  try {
    const res = await fetch(`${API_BASE_URL}/stocks/by-isin/${encodeURIComponent(isin.trim().toUpperCase())}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (res.ok) {
      const json = await res.json();
      if (json.success && Array.isArray(json.data)) {
        return json.data.map(mapBackendToStock);
      }
    }
  } catch (err) {
    console.debug(`Failed to fetch stocks for ISIN ${isin}`, err);
  }
  return [];
}

export async function getStockBySymbol(symbol: string, exchange = "NSE"): Promise<Stock | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/stocks/${encodeURIComponent(symbol.trim().toUpperCase())}?exchange=${exchange}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (res.ok) {
      const json = await res.json();
      if (json.success && json.data) {
        return mapBackendToStock(json.data);
      }
    }
  } catch (err) {
    console.debug(`Failed to fetch stock ${symbol}`, err);
  }
  return null;
}
