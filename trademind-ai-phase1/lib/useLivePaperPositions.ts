'use client';

import { useEffect, useMemo } from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { quoteKey, useLiveQuotes } from "@/lib/livePriceAgent";

/**
 * Marks paper-trading positions to the LIVE market price. Previously a position's
 * "current price" stayed at its fill price forever, so P&L always read ~₹0 and closing a
 * position settled at that stale price.
 */
export function useLivePaperPositions(): void {
  const positions = useMarketStore((s) => s.positions);
  const markToMarket = useMarketStore((s) => s.markToMarket);
  const keys = useMemo(
    () => positions.map((p) => quoteKey(p.exchange, p.symbol)),
    [positions]
  );
  const quotes = useLiveQuotes(keys);

  useEffect(() => {
    const prices: Record<string, number> = {};
    for (const [k, q] of Object.entries(quotes)) {
      const p = q && q.data_status !== "UNAVAILABLE" ? Number(q.last_price) : 0;
      if (p > 0) prices[k] = p;
    }
    if (Object.keys(prices).length) markToMarket(prices);
  }, [quotes, markToMarket]);
}
