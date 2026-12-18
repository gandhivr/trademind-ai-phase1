'use client';

import React, { useState, useEffect, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Search, X, Sparkles, CandlestickChart, Loader2, Database, ShieldCheck } from "lucide-react";
import { useMarketStore } from "@/store/useMarketStore";
import { mockIndices } from "@/lib/mock-stocks-data";
import { Stock } from "@/types/stock";
import { searchStocks } from "@/services/stockService";
import { formatINR, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";

export function GlobalSearchModal() {
  const router = useRouter();
  const { isSearchOpen, setIsSearchOpen, setSelectedStock } = useMarketStore();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Stock[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isLiveSource, setIsLiveSource] = useState(false);
  const [exchangeFilter, setExchangeFilter] = useState<"ALL" | "NSE" | "BSE">("ALL");
  const [, startTransition] = useTransition();

  // Keyboard shortcut Ctrl/Cmd + K
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        setIsSearchOpen(!isSearchOpen);
      }
      if (e.key === "Escape" && isSearchOpen) {
        setIsSearchOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isSearchOpen, setIsSearchOpen]);

  // Debounced API search across 15,000+ Indian securities
  useEffect(() => {
    if (!isSearchOpen) return;
    let active = true;
    const timer = setTimeout(async () => {
      setIsLoading(true);
      try {
        const { stocks, isLiveApi } = await searchStocks(query, exchangeFilter, 15);
        if (active) {
          startTransition(() => {
            setResults(stocks);
            setIsLiveSource(isLiveApi);
            setIsLoading(false);
          });
        }
      } catch {
        if (active) setIsLoading(false);
      }
    }, 200);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query, exchangeFilter, isSearchOpen]);

  if (!isSearchOpen) return null;

  function handleSelect(stock: Stock, destination: "prediction" | "analysis") {
    setSelectedStock(stock);
    setIsSearchOpen(false);
    setQuery("");
    router.push(`/${destination}`);
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-16 sm:pt-24 p-4">
      <div
        className="fixed inset-0 bg-[#040711]/85 backdrop-blur-md transition-opacity"
        onClick={() => setIsSearchOpen(false)}
      />

      <div className="relative w-full max-w-xl z-10 bg-[#0B1220] border border-slate-800 rounded-2xl shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Search Input Bar */}
        <div className="flex items-center gap-3 px-4 py-3.5 border-b border-slate-800 bg-[#0A101D]">
          {isLoading ? (
            <Loader2 size={18} className="text-blue-400 animate-spin shrink-0" />
          ) : (
            <Search size={18} className="text-blue-400 shrink-0" />
          )}
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search 15,000+ Indian stocks (e.g. RELIANCE, TCS, 500325, INFY, ISIN)..."
            autoFocus
            className="w-full bg-transparent text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none font-medium"
          />
          <div className="flex items-center gap-1.5 shrink-0">
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
              ESC
            </span>
            <button
              onClick={() => setIsSearchOpen(false)}
              className="p-1 rounded text-slate-400 hover:text-slate-200"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Quick Indices & Filter Controls */}
        <div className="px-4 py-2 bg-[#080D1A] border-b border-slate-800/60 flex items-center justify-between text-[11px] font-mono text-slate-400">
          <div className="flex items-center gap-2 overflow-x-auto">
            <span className="text-slate-500 uppercase text-[9px]">Market:</span>
            {mockIndices.slice(0, 3).map((idx) => (
              <div key={idx.symbol} className="flex items-center gap-1 shrink-0 text-[10px]">
                <span className="text-slate-300 font-medium">{idx.name}</span>
                <span className={idx.isPositive ? "text-emerald-400" : "text-rose-400"}>
                  {formatPercent(idx.changePercent)}
                </span>
              </div>
            ))}
          </div>

          <div className="flex items-center gap-1 shrink-0 bg-[#131D31] p-0.5 rounded border border-slate-800">
            {(["ALL", "NSE", "BSE"] as const).map((ex) => (
              <button
                key={ex}
                onClick={() => setExchangeFilter(ex)}
                className={cn(
                  "px-2 py-0.5 text-[9px] font-semibold rounded transition-colors",
                  exchangeFilter === ex
                    ? "bg-blue-600 text-white shadow-sm"
                    : "text-slate-400 hover:text-slate-200"
                )}
              >
                {ex}
              </button>
            ))}
          </div>
        </div>

        {/* Results List */}
        <div className="max-h-96 overflow-y-auto p-2 divide-y divide-slate-800/30">
          {isLoading && results.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-400 flex flex-col items-center gap-2">
              <Loader2 size={20} className="animate-spin text-blue-400" />
              <span>Querying official NSE & BSE database...</span>
            </div>
          ) : results.length === 0 ? (
            <div className="p-8 text-center text-xs text-slate-500 space-y-1">
              <p className="font-medium text-slate-400">No Indian stocks found matching &ldquo;{query}&rdquo;.</p>
              <p className="text-[11px] text-slate-600">
                Try searching by company name, NSE symbol (TCS), BSE scrip code (532540), or ISIN.
              </p>
            </div>
          ) : (
            results.map((stock) => (
              <div
                key={`${stock.exchange}-${stock.symbol}`}
                className="flex items-center justify-between p-2.5 rounded-xl hover:bg-slate-800/50 transition-colors group"
              >
                <div className="flex items-center gap-3 min-w-0 pr-3">
                  <div className="w-9 h-9 rounded-lg bg-[#101827] border border-slate-800 flex items-center justify-center font-bold text-xs text-blue-400 shrink-0 font-mono">
                    {stock.symbol.slice(0, 3)}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-sm font-semibold text-slate-200 font-mono">
                        {stock.symbol}
                      </span>
                      <span
                        className={cn(
                          "text-[9px] font-bold px-1.5 py-0.5 rounded font-mono uppercase",
                          stock.exchange === "NSE"
                            ? "bg-blue-500/10 text-blue-400 border border-blue-500/20"
                            : "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                        )}
                      >
                        {stock.exchange}
                      </span>
                      {stock.isSme && (
                        <span className="text-[9px] bg-purple-500/15 text-purple-300 border border-purple-500/30 px-1.5 py-0.5 rounded font-mono font-semibold">
                          SME
                        </span>
                      )}
                      {stock.bseScripCode && stock.exchange === "NSE" && (
                        <span className="text-[10px] text-slate-500 font-mono">
                          BSE: {stock.bseScripCode}
                        </span>
                      )}
                      <span className="text-[11px] text-slate-400">· {stock.sector}</span>
                    </div>
                    <span className="text-xs text-slate-400 block truncate">
                      {stock.name}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0">
                  <div className="text-right">
                    {stock.ltp && stock.ltp > 0 ? (
                      <>
                        <span className="text-xs font-mono font-semibold text-slate-200 block">
                          {formatINR(stock.ltp)}
                        </span>
                        <span
                          className={cn(
                            "text-[10px] font-mono font-medium",
                            stock.isPositive ? "text-emerald-400" : "text-rose-400"
                          )}
                        >
                          {formatPercent(stock.changePercent)}
                        </span>
                      </>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[10px] font-mono text-slate-400 bg-slate-800/80 px-2 py-0.5 rounded border border-slate-700/50">
                        <ShieldCheck size={11} className="text-blue-400" /> Listed
                      </span>
                    )}
                  </div>

                  {/* Action Shortcuts */}
                  <div className="flex items-center gap-1 opacity-70 group-hover:opacity-100 transition-opacity">
                    <button
                      onClick={() => handleSelect(stock, "prediction")}
                      title="AI Prediction Studio"
                      className="p-1.5 rounded-lg bg-blue-600/15 text-blue-400 hover:bg-blue-600 hover:text-white transition-colors cursor-pointer"
                    >
                      <Sparkles size={14} />
                    </button>
                    <button
                      onClick={() => handleSelect(stock, "analysis")}
                      title="Technical Analysis"
                      className="p-1.5 rounded-lg bg-slate-800 text-slate-300 hover:bg-slate-700 hover:text-white transition-colors cursor-pointer"
                    >
                      <CandlestickChart size={14} />
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Modal Footer */}
        <div className="px-4 py-2.5 bg-[#080D1A] border-t border-slate-800 flex items-center justify-between text-[11px] text-slate-400">
          <div className="flex items-center gap-1">
            <Database size={12} className="text-blue-400" />
            <span>Database: 15,680+ NSE & BSE Indian Equities</span>
          </div>
          <div className="flex items-center gap-3 text-[10px]">
            <span>Select: Click Icon</span>
            <span>Close: ESC</span>
          </div>
        </div>
      </div>
    </div>
  );
}
