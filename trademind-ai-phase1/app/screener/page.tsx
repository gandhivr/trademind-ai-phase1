'use client';

import React, { useState, useEffect, useMemo } from "react";
import { mockStocks } from "@/lib/mock-stocks-data";
import { StockTable } from "@/components/common/StockTable";
import { SlidersHorizontal, Search, Filter, RefreshCw, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { getStocksList, withoutPrice } from "@/services/stockService";
import { Stock } from "@/types/stock";
import { useLivePrices } from "@/lib/useLivePrices";
import { useMarketSignals } from "@/lib/useMarketSignals";

export default function StockScreenerPage() {
  const [sectorFilter, setSectorFilter] = useState("all");
  const [signalFilter, setSignalFilter] = useState("all");
  const [search, setSearch] = useState("");
  // Start with names only (no stale sample prices); the API returns live prices.
  const [stocks, setStocks] = useState<Stock[]>(() => mockStocks.map(withoutPrice));
  const [isLoading, setIsLoading] = useState(false);

  const sectors = ["all", "Energy", "Information Technology", "Banking", "Automobile", "Pharmaceuticals", "Consumer Tech", "Defense"];

  useEffect(() => {
    let active = true;
    async function load() {
      setIsLoading(true);
      try {
        const { stocks: fetched } = await getStocksList({
          sector: sectorFilter !== "all" ? sectorFilter : undefined,
          query: search.trim() ? search.trim() : undefined,
          pageSize: 40,
        });
        // Always reflect the latest filter result - including "no matches" (previously the
        // old list stayed on screen when a filter returned nothing).
        if (active) {
          setStocks(fetched);
        }
      } catch (err) {
        console.debug("Screener failed to fetch from API", err);
      } finally {
        if (active) setIsLoading(false);
      }
    }
    const timer = setTimeout(load, 200);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [sectorFilter, search]);

  // Results carry genuine API prices; the Live Price Agent keeps them ticking.
  const { stocks: liveStocks } = useLivePrices(stocks, { trustInitialPrices: true });

  // Real model signals (cached, instant). Stocks the model has not analysed show "-" instead of a placeholder.
  const visibleSymbols = useMemo(() => liveStocks.map((x) => x.symbol), [liveStocks]);
  const { signals } = useMarketSignals({ symbols: visibleSymbols, limit: 200 });
  const signalBySymbol = useMemo(() => new Map(signals.map((sg) => [`${sg.exchange}:${sg.symbol}`, sg])), [signals]);
  const withSignals = useMemo(
    () =>
      liveStocks.map((s) => {
        const sg = signalBySymbol.get(`${s.exchange}:${s.symbol}`);
        if (!sg) return { ...s, hasModelSignal: false, targetPrice: 0 };
        return {
          ...s,
          hasModelSignal: true,
          signal: sg.signal,
          risk: sg.risk_level === "HIGH" ? ("High" as const) : sg.risk_level === "LOW" ? ("Low" as const) : ("Medium" as const),
          targetPrice: sg.target_1 ?? 0,
        };
      }),
    [liveStocks, signalBySymbol]
  );

  const filtered = withSignals.filter((s) => {
    if (signalFilter !== "all") {
      if (s.hasModelSignal === false) return false;
      if (!s.signal.toLowerCase().includes(signalFilter.toLowerCase())) return false;
    }
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 text-xs font-mono text-blue-400 uppercase tracking-widest mb-1">
          <SlidersHorizontal size={14} />
          <span>MULTI-FACTOR SCREENING ENGINE</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Stock Screener</h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Filter through Indian equities using valuation ratios, sector momentum, risk classifications, and AI confidence.
        </p>
      </div>

      {/* Filter Bar */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="relative w-full sm:w-72">
            <Search size={14} className="absolute left-3 top-3 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search in screened universe..."
              className="w-full bg-[#060B16] border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs font-mono text-slate-400">Signal:</span>
            <select
              value={signalFilter}
              onChange={(e) => setSignalFilter(e.target.value)}
              className="bg-[#060B16] border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-blue-500 cursor-pointer"
            >
              <option value="all">All Signals</option>
              <option value="buy">Buy / Strong Buy</option>
              <option value="neutral">Neutral</option>
              <option value="sell">Sell</option>
            </select>
          </div>
        </div>

        {/* Sector Chips */}
        <div className="flex items-center gap-1.5 overflow-x-auto pt-1">
          <span className="text-[11px] font-mono text-slate-400 shrink-0 uppercase">Sector:</span>
          {sectors.map((sec) => (
            <button
              key={sec}
              onClick={() => setSectorFilter(sec)}
              className={cn(
                "px-2.5 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer shrink-0",
                sectorFilter === sec
                  ? "bg-blue-600 text-white font-bold"
                  : "bg-slate-800/40 text-slate-400 hover:text-slate-200"
              )}
            >
              {sec === "all" ? "All Sectors" : sec}
            </button>
          ))}
        </div>
      </div>

      {/* Results Count & Table */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-3">
        <div className="flex items-center justify-between pb-2 border-b border-slate-800/60">
          <span className="text-xs font-mono text-slate-400">
            Matching Instruments: <strong className="text-slate-200">{filtered.length}</strong>
          </span>
          <span className="text-[11px] font-mono text-blue-400">AI signals for {signals.length} of {liveStocks.length} shown (others show "-")</span>
        </div>

        <StockTable stocks={filtered} />
      </div>
    </div>
  );
}
