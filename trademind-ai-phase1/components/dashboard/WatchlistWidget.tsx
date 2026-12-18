'use client';

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { Star, Search, Plus, ArrowRight } from "lucide-react";
import { useMarketStore } from "@/store/useMarketStore";
import { mockStocks } from "@/lib/mock-stocks-data";
import { useLivePrices } from "@/lib/useLivePrices";
import { WatchlistCard } from "@/components/common/WatchlistCard";

export function WatchlistWidget() {
  const { watchlist, addToWatchlist } = useMarketStore();
  const [search, setSearch] = useState("");

  const watchedBase = useMemo(() => mockStocks.filter((s) => watchlist.includes(s.symbol)), [watchlist]);
  const { stocks: watchedStocks } = useLivePrices(watchedBase); // genuine live prices
  const filtered = watchedStocks.filter(
    (s) =>
      s.symbol.toLowerCase().includes(search.toLowerCase()) ||
      s.name.toLowerCase().includes(search.toLowerCase())
  );

  const availableToAdd = mockStocks
    .filter((s) => !watchlist.includes(s.symbol))
    .slice(0, 3);

  return (
    <div className="p-4 sm:p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col justify-between">
      {/* Header */}
      <div>
        <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center justify-center">
              <Star size={16} className="fill-amber-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-slate-100">Live Watchlist</h3>
                <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-slate-800 text-slate-300">
                  {watchlist.length} symbols
                </span>
              </div>
              <span className="text-[10px] text-slate-400">Pinned Indian Equities</span>
            </div>
          </div>

          <Link
            href="/watchlist"
            className="text-xs text-blue-400 hover:text-blue-300 font-medium inline-flex items-center gap-1 transition-colors"
          >
            <span>Manage</span>
            <ArrowRight size={13} />
          </Link>
        </div>

        {/* Search inside Watchlist */}
        <div className="mt-3 relative">
          <Search size={14} className="absolute left-2.5 top-2.5 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter watchlist..."
            className="w-full bg-[#070D18] border border-slate-800/80 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-blue-500/50"
          />
        </div>

        {/* Watchlist Cards List */}
        <div className="space-y-2 mt-3 max-h-72 overflow-y-auto pr-1">
          {filtered.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-500 border border-dashed border-slate-800 rounded-xl">
              No matching stocks in watchlist.
            </div>
          ) : (
            filtered.map((stock) => <WatchlistCard key={stock.symbol} stock={stock} />)
          )}
        </div>
      </div>

      {/* Quick Add Suggestions */}
      {availableToAdd.length > 0 && (
        <div className="mt-4 pt-3 border-t border-slate-800/60 flex items-center gap-2 flex-wrap">
          <span className="text-[10px] text-slate-400 uppercase font-mono">Quick Add:</span>
          {availableToAdd.map((stock) => (
            <button
              key={stock.symbol}
              onClick={() => addToWatchlist(stock.symbol)}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-medium bg-slate-800/60 hover:bg-slate-800 text-slate-300 hover:text-blue-400 border border-slate-700/50 transition-colors"
            >
              <Plus size={10} />
              <span>{stock.symbol}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
