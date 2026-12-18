'use client';

import React, { useState, useRef, useEffect, useTransition } from "react";
import { Search, X, Loader2, Database, ShieldCheck } from "lucide-react";
import { Stock } from "@/types/stock";
import { useMarketStore } from "@/store/useMarketStore";
import { searchStocks } from "@/services/stockService";
import { formatINR, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface StockSearchProps {
  onSelect?: (stock: Stock) => void;
  placeholder?: string;
  className?: string;
  autoFocus?: boolean;
}

export function StockSearch({
  onSelect,
  placeholder = "Search 15,000+ Indian stocks by symbol, name, ISIN, or BSE code...",
  className,
  autoFocus = false,
}: StockSearchProps) {
  const [query, setQuery] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const [results, setResults] = useState<Stock[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isLiveSource, setIsLiveSource] = useState(false);
  const [filterExchange, setFilterExchange] = useState<"ALL" | "NSE" | "BSE">("ALL");
  const containerRef = useRef<HTMLDivElement>(null);
  const { setSelectedStock } = useMarketStore();
  const [, startTransition] = useTransition();

  // Debounced API search
  useEffect(() => {
    let active = true;
    const timer = setTimeout(async () => {
      setIsLoading(true);
      try {
        const { stocks, isLiveApi } = await searchStocks(query, filterExchange, 15);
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
  }, [query, filterExchange]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  function handleSelect(stock: Stock) {
    setSelectedStock(stock);
    if (onSelect) onSelect(stock);
    setQuery("");
    setIsOpen(false);
  }

  return (
    <div ref={containerRef} className={cn("relative w-full", className)}>
      <div className="flex items-center gap-2 px-3 py-2 bg-[#090F1C] border border-slate-800 rounded-lg focus-within:border-blue-500/60 focus-within:ring-1 focus-within:ring-blue-500/20 transition-all">
        {isLoading ? (
          <Loader2 size={16} className="text-blue-400 animate-spin shrink-0" />
        ) : (
          <Search size={16} className="text-slate-400 shrink-0" />
        )}
        <input
          type="text"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setIsOpen(true);
          }}
          onFocus={() => setIsOpen(true)}
          placeholder={placeholder}
          autoFocus={autoFocus}
          className="w-full bg-transparent text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none"
        />
        {query && (
          <button
            onClick={() => setQuery("")}
            className="text-slate-400 hover:text-slate-200 transition-colors"
          >
            <X size={14} />
          </button>
        )}
      </div>

      {/* Dropdown Suggestions */}
      {isOpen && (
        <div className="absolute top-full left-0 right-0 mt-1.5 z-40 bg-[#0B1220] border border-slate-800 rounded-xl shadow-2xl overflow-hidden max-h-96 overflow-y-auto">
          {/* Header & Exchange Filter Controls */}
          <div className="p-2 border-b border-slate-800/80 flex items-center justify-between text-[11px] text-slate-400 bg-[#090E1A]">
            <div className="flex items-center gap-2">
              <span className="font-medium text-slate-300">
                {query ? `Matches (${results.length})` : "Popular Indian Stocks"}
              </span>
              {isLiveSource && (
                <span className="inline-flex items-center gap-1 text-[9px] bg-blue-500/15 text-blue-400 border border-blue-500/30 px-1.5 py-0.5 rounded-full font-mono">
                  <Database size={10} /> NSE+BSE Master
                </span>
              )}
            </div>

            {/* Exchange Filter Switcher */}
            <div className="flex items-center gap-1 bg-[#131D31] p-0.5 rounded-md border border-slate-800">
              {(["ALL", "NSE", "BSE"] as const).map((ex) => (
                <button
                  key={ex}
                  onClick={(e) => {
                    e.stopPropagation();
                    setFilterExchange(ex);
                  }}
                  className={cn(
                    "px-2 py-0.5 text-[9px] font-semibold rounded transition-colors",
                    filterExchange === ex
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-400 hover:text-slate-200"
                  )}
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>

          <div className="p-1 space-y-0.5">
            {isLoading && results.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-400 flex flex-col items-center gap-2">
                <Loader2 size={18} className="animate-spin text-blue-400" />
                <span>Searching official NSE & BSE database...</span>
              </div>
            ) : results.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-500 space-y-1">
                <p className="font-medium text-slate-400">No securities found matching &ldquo;{query}&rdquo;</p>
                <p className="text-[10px] text-slate-600">
                  Try searching by company name (e.g. Reliance), NSE ticker (INFY), BSE scrip code (500325), or ISIN.
                </p>
              </div>
            ) : (
              results.map((stock) => (
                <button
                  key={`${stock.exchange}-${stock.symbol}`}
                  onClick={() => handleSelect(stock)}
                  className="w-full flex items-center justify-between p-2 rounded-lg hover:bg-slate-800/60 transition-colors text-left group cursor-pointer border border-transparent hover:border-slate-800"
                >
                  <div className="flex items-center gap-2.5 min-w-0 pr-2">
                    <div className="w-8 h-8 rounded-lg bg-[#131D31] border border-slate-700/60 flex items-center justify-center font-bold text-[10px] text-blue-300 shrink-0">
                      {stock.symbol.slice(0, 3)}
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="text-xs font-semibold text-slate-200 group-hover:text-blue-400 transition-colors font-mono">
                          {stock.symbol}
                        </span>
                        <span
                          className={cn(
                            "text-[9px] font-bold px-1.5 py-0.2 rounded font-mono uppercase",
                            stock.exchange === "NSE"
                              ? "bg-blue-500/10 text-blue-400 border border-blue-500/20"
                              : "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                          )}
                        >
                          {stock.exchange}
                        </span>
                        {stock.isSme && (
                          <span className="text-[9px] bg-purple-500/15 text-purple-300 border border-purple-500/30 px-1 py-0.2 rounded font-mono font-semibold">
                            SME
                          </span>
                        )}
                        {stock.bseScripCode && stock.exchange === "NSE" && (
                          <span className="text-[9px] text-slate-500 font-mono">
                            BSE: {stock.bseScripCode}
                          </span>
                        )}
                      </div>
                      <span className="text-[11px] text-slate-400 block truncate">
                        {stock.name}
                      </span>
                    </div>
                  </div>

                  <div className="text-right shrink-0">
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
                        <ShieldCheck size={11} className="text-blue-400" />
                        Verified
                      </span>
                    )}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
