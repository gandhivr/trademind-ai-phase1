'use client';

import { useMemo } from "react";
import { Stock } from "@/types/stock";
import { applyQuoteToStock } from "@/services/marketService";
import { withoutPrice } from "@/services/stockService";
import { quoteKey, useLiveQuotes, useLivePriceStore } from "@/lib/livePriceAgent";

/**
 * Overlays GENUINE live exchange quotes (from the shared Live Price Agent stream) on a list
 * of stocks. Prices update the moment the agent sees a new exchange print.
 *
 * - `trustInitialPrices=false` (default): the list's own prices are sample/mock data and are
 *   hidden ("N/A") until the live quote arrives.
 * - `trustInitialPrices=true`: the list already carries real API prices (e.g. screener
 *   results); they are shown until a newer live tick replaces them.
 * - A price the feed cannot provide stays "N/A" - nothing is estimated.
 */
export function useLivePrices(
  stocks: Stock[],
  options: { trustInitialPrices?: boolean } = {}
): { stocks: Stock[]; loading: boolean; lastUpdated: Date | null } {
  const trust = !!options.trustInitialPrices;
  const keys = useMemo(() => stocks.map((s) => quoteKey(s.exchange, s.symbol)), [stocks]);
  const base = useMemo(() => (trust ? stocks : stocks.map(withoutPrice)), [stocks, trust]);
  const quotes = useLiveQuotes(keys);
  const connection = useLivePriceStore((s) => s.connection);
  const lastMessageAt = useLivePriceStore((s) => s.lastMessageAt);

  const priced = useMemo(
    () =>
      base.map((s, i) => {
        const q = quotes[keys[i]];
        if (!q) return s;
        // A genuine-price list keeps its price if the live feed has nothing better.
        if (trust && q.data_status === "UNAVAILABLE" && s.ltp > 0) return s;
        return applyQuoteToStock(s, q);
      }),
    [base, quotes, keys, trust]
  );

  const waiting = keys.length > 0 && keys.every((k) => !quotes[k]);
  const loading = waiting && connection !== "offline" && !trust;
  return { stocks: priced, loading, lastUpdated: lastMessageAt ? new Date(lastMessageAt) : null };
}
