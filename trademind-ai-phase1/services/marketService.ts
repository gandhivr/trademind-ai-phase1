import { CandleData, DataStatus, IndexData, MarketQuote, MarketStatus, Stock } from "@/types/stock";
import { mockIndices } from "@/lib/mock-stocks-data";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
const IST_OFFSET_SECONDS = 5.5 * 3600;

export async function getMarketQuote(
  exchange: string,
  symbol: string
): Promise<MarketQuote | null> {
  try {
    const res = await fetch(
      `${API_BASE_URL}/market/quote/${encodeURIComponent(exchange.toUpperCase())}/${encodeURIComponent(symbol.toUpperCase())}`,
      { cache: "no-store", signal: AbortSignal.timeout(8000) }
    );
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug(`Failed to fetch live quote for ${exchange}:${symbol}`, err);
    return null;
  }
}

const toNum = (v: unknown): number | null => {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};
const r2 = (v: number) => Math.round(v * 100) / 100;

/**
 * Applies a genuine exchange quote to a stock. Only real values are used - nothing is
 * estimated (previously missing high/low/prev-close were invented as ltp ±2.5%).
 * Passing `null` (quote unavailable) marks the price as UNAVAILABLE so the UI shows "N/A"
 * instead of keeping a stale or sample price.
 */
export function applyQuoteToStock(stock: Stock, quote: MarketQuote | null): Stock {
  const ltp = quote ? toNum(quote.last_price) : null;
  if (!quote || ltp === null || ltp <= 0 || quote.data_status === "UNAVAILABLE") {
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
      priceStatus: "UNAVAILABLE",
      priceTimestamp: undefined,
    };
  }
  const prev = toNum(quote.previous_close) ?? 0;
  const change = toNum(quote.change) ?? (prev > 0 ? ltp - prev : 0);
  const changePct = toNum(quote.change_percent) ?? (prev > 0 ? (change / prev) * 100 : 0);
  return {
    ...stock,
    ltp,
    prevClose: prev,
    change: r2(change),
    changePercent: r2(changePct),
    open: toNum(quote.open_price) ?? 0,
    high: toNum(quote.high_price) ?? 0,
    low: toNum(quote.low_price) ?? 0,
    volumeNumeric: toNum(quote.volume) ?? stock.volumeNumeric,
    isPositive: change >= 0,
    priceStatus: quote.data_status,
    priceTimestamp: quote.timestamp,
  };
}

/**
 * Moves TODAY's daily candle with the live price (close; high/low widened if exceeded), so the
 * chart follows the market between history refreshes. Only an existing bar dated today (IST)
 * is touched - nothing is appended or invented. Intraday/weekly series are returned as is.
 */
export function overlayLiveCandle(candles: CandleData[], quote: MarketQuote | undefined | null): CandleData[] {
  if (!quote || quote.data_status === "UNAVAILABLE" || candles.length === 0) return candles;
  const price = Number(quote.last_price);
  const last = candles[candles.length - 1];
  if (!(price > 0) || typeof last.time !== "string" || !quote.timestamp) return candles;
  // Backend timestamps are IST ("2026-11-19T14:06:49+05:30"), so the date prefix is the IST date.
  if (quote.timestamp.slice(0, 10) !== last.time || last.close === price) return candles;
  return [
    ...candles.slice(0, -1),
    { ...last, close: price, high: Math.max(last.high, price), low: Math.min(last.low, price) },
  ];
}

export async function getBatchQuotes(
  symbols: string[],
  exchange = "NSE"
): Promise<Record<string, MarketQuote>> {
  try {
    const res = await fetch(`${API_BASE_URL}/market/quotes`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ symbols, exchange }),
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    if (!res.ok) return {};
    const data = await res.json();
    return data.quotes || {};
  } catch (err) {
    console.debug("Failed to fetch batch quotes", err);
    return {};
  }
}

export async function getHistoricalCandles(
  exchange: string,
  symbol: string,
  interval = "1d",
  fromDate?: string,
  toDate?: string
): Promise<{ candles: CandleData[]; dataStatus: DataStatus }> {
  try {
    let url = `${API_BASE_URL}/market/history/${encodeURIComponent(exchange.toUpperCase())}/${encodeURIComponent(symbol.toUpperCase())}?interval=${interval}`;
    if (fromDate) url += `&from_date=${encodeURIComponent(fromDate)}`;
    if (toDate) url += `&to_date=${encodeURIComponent(toDate)}`;

    const res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(12000) });
    if (!res.ok) throw new Error("Fetch error");

    const data = await res.json();
    const isIntraday = ["1m", "5m", "15m", "30m", "1h"].includes(interval);
    const mappedCandles: CandleData[] = (data.candles || []).map((c: any) => ({
      // Daily+ bars use the trading date; intraday bars keep the full timestamp so 5m/1h
      // candles don't collapse onto the same date.
      // (lightweight-charts needs epoch seconds for intraday; shifted +5:30 so the axis shows IST.)
      time:
        typeof c.timestamp === "string"
          ? isIntraday
            ? Math.floor(Date.parse(c.timestamp) / 1000) + IST_OFFSET_SECONDS
            : c.timestamp.split("T")[0]
          : String(c.timestamp),
      open: Number(c.open),
      high: Number(c.high),
      low: Number(c.low),
      close: Number(c.close),
      volume: Number(c.volume || 0),
    }));

    return {
      candles: mappedCandles,
      dataStatus: data.data_status as DataStatus,
    };
  } catch (err) {
    console.debug(`Failed to fetch history for ${symbol}, using fallback`, err);
    return { candles: [], dataStatus: "UNAVAILABLE" };
  }
}

export async function getMarketIndices(): Promise<{ indices: IndexData[]; isLive: boolean }> {
  try {
    const res = await fetch(`${API_BASE_URL}/market/indices`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) throw new Error("Index fetch failed");

    const rawList = await res.json();
    const mapped: IndexData[] = rawList.map((item: any) => {
      const isPositive = Number(item.change || 0) >= 0;
      return {
        name: item.name,
        symbol: item.name,
        value: Number(item.last_price),
        change: Number(item.change || 0),
        changePercent: Number(item.change_percent || 0),
        isPositive,
        high: Number(item.high || item.last_price),
        low: Number(item.low || item.last_price),
        note: `${item.exchange} ${item.data_status}`,
        sparkline: [
          item.last_price * 0.995,
          item.last_price * 1.002,
          item.last_price * 0.998,
          item.last_price,
        ],
      };
    });

    return { indices: mapped, isLive: true };
  } catch (err) {
    console.debug("Failed to fetch indices from API, falling back to mock indices", err);
    return { indices: mockIndices, isLive: false };
  }
}

export async function getMarketStatus(): Promise<MarketStatus | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/market/status`, {
      cache: "no-store",
      signal: AbortSignal.timeout(2000),
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (err) {
    console.debug("Failed to fetch market status", err);
    return null;
  }
}
