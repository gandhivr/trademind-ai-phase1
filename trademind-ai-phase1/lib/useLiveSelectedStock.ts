'use client';

import { useEffect } from "react";
import { MarketQuote } from "@/types/stock";
import { applyQuoteToStock } from "@/services/marketService";
import { useMarketStore } from "@/store/useMarketStore";
import { useLiveQuote } from "@/lib/livePriceAgent";

/**
 * Keeps the globally selected stock (Prediction Studio, Analysis, Paper Trading, order forms)
 * on the live exchange price. Every new tick from the Live Price Agent is applied to the
 * store, so the price, change and levels shown next to a prediction are never a frozen
 * snapshot from when the page was opened.
 */
export function useLiveSelectedStock(): MarketQuote | undefined {
  const exchange = useMarketStore((s) => s.selectedStock.exchange);
  const symbol = useMarketStore((s) => s.selectedStock.symbol);
  const quote = useLiveQuote(exchange, symbol);

  useEffect(() => {
    if (!quote) return;
    const { selectedStock, setSelectedStock } = useMarketStore.getState();
    // Guard against a late tick for the previously selected symbol.
    if (
      selectedStock.symbol.toUpperCase() !== quote.symbol.toUpperCase() ||
      (selectedStock.exchange || "NSE").toUpperCase() !== quote.exchange.toUpperCase()
    ) {
      return;
    }
    setSelectedStock(applyQuoteToStock(selectedStock, quote));
  }, [quote]);

  return quote;
}
