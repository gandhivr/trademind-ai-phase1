'use client';

import React, { useMemo, useState } from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { mockStocks } from "@/lib/mock-stocks-data";
import { useLivePrices } from "@/lib/useLivePrices";
import { withoutPrice } from "@/services/stockService";
import { Stock } from "@/types/stock";
import { StockTable } from "@/components/common/StockTable";
import { StockSearch } from "@/components/common/StockSearch";
import { Star, Plus, Trash2, ArrowUpRight } from "lucide-react";
import { cn } from "@/lib/utils";

export default function WatchlistPage() {
  const { watchlist, addToWatchlist, removeFromWatchlist } = useMarketStore();
  const [activeList, setActiveList] = useState("Main Watchlist");

  const lists = ["Main Watchlist", "Banking & Finance", "IT & Tech Momentum", "High Growth EV"];

  // Every watched symbol (not only those in the sample list), priced from the live feed.
  const watchedBase = useMemo<Stock[]>(
    () =>
      watchlist.map((sym) => {
        const known = mockStocks.find((s) => s.symbol.toUpperCase() === sym.toUpperCase());
        return known ?? { ...withoutPrice(mockStocks[0]), symbol: sym, name: sym, companyName: sym, sector: "—", exchange: "NSE" };
      }),
    [watchlist]
  );
  const { stocks: watchedStocks } = useLivePrices(watchedBase);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 text-xs font-mono text-amber-400 uppercase tracking-widest mb-1">
          <Star size={14} className="fill-amber-400" />
          <span>PERSONALIZED EQUITY TRACKER</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Watchlist Manager</h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Organize, track, and monitor high conviction setups across Indian market sectors.
        </p>
      </div>

      {/* Add Stock Bar & List Selector */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 p-4 rounded-xl bg-[#090F1C] border border-slate-800/80">
        <div className="flex items-center gap-1.5 overflow-x-auto">
          {lists.map((l) => (
            <button
              key={l}
              onClick={() => setActiveList(l)}
              className={cn(
                "px-3 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer shrink-0",
                activeList === l
                  ? "bg-blue-600 text-white font-bold"
                  : "bg-slate-800/40 text-slate-400 hover:text-slate-200"
              )}
            >
              {l}
            </button>
          ))}
        </div>

        <div className="w-full lg:w-80">
          <StockSearch
            onSelect={(stock) => addToWatchlist(stock.symbol)}
            placeholder="Add stock to watchlist..."
          />
        </div>
      </div>

      {/* Watched Table */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-3">
        <div className="flex items-center justify-between pb-2 border-b border-slate-800/60 text-xs">
          <span className="font-mono text-slate-400">
            Active Symbols: <strong className="text-slate-200">{watchedStocks.length}</strong>
          </span>
          <span className="text-[11px] font-mono text-amber-400">★ Click star to remove</span>
        </div>

        {watchedStocks.length === 0 ? (
          <div className="py-12 text-center text-slate-500 text-xs">
            No symbols in this watchlist. Use the search bar above to add Indian stocks.
          </div>
        ) : (
          <StockTable stocks={watchedStocks} />
        )}
      </div>
    </div>
  );
}
