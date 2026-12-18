import React from "react";
import Link from "next/link";
import { ArrowUpRight, ArrowDownRight, Star, Sparkles } from "lucide-react";
import { Stock } from "@/types/stock";
import { useMarketStore } from "@/store/useMarketStore";
import { MiniSparkline } from "@/components/charts/MiniSparkline";
import { formatINR, formatPrice, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface WatchlistCardProps {
  stock: Stock;
  className?: string;
}

export function WatchlistCard({ stock, className }: WatchlistCardProps) {
  const { toggleWatchlist, setSelectedStock } = useMarketStore();
  const isUp = stock.isPositive;

  return (
    <div
      onClick={() => setSelectedStock(stock)}
      className={cn(
        "p-3 rounded-xl bg-[#0C1424] border border-slate-800/80 hover:border-slate-700/80 transition-all flex items-center justify-between cursor-pointer group",
        className
      )}
    >
      <div className="flex items-center gap-2.5">
        <div className="w-8 h-8 rounded-lg bg-[#111C30] border border-slate-700/60 flex items-center justify-center font-bold text-[10px] text-blue-300 shrink-0">
          {stock.symbol.slice(0, 2)}
        </div>
        <div>
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-semibold text-slate-200 group-hover:text-blue-400 transition-colors">
              {stock.symbol}
            </span>
            <span className="text-[10px] text-slate-400 font-mono">NSE</span>
          </div>
          <span className="text-[10px] text-slate-400 block line-clamp-1">{stock.name}</span>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <MiniSparkline data={stock.sparkline} isPositive={stock.isPositive} width={50} height={18} />

        <div className="text-right">
          <span className="text-xs font-mono font-semibold text-slate-100 block">
            {formatPrice(stock.ltp)}
          </span>
          <div
            className={cn(
              "flex items-center justify-end gap-0.5 text-[10px] font-mono font-semibold",
              isUp ? "text-emerald-400" : "text-rose-400"
            )}
          >
            {isUp ? <ArrowUpRight size={11} /> : <ArrowDownRight size={11} />}
            <span>{formatPercent(stock.changePercent)}</span>
          </div>
        </div>

        <button
          onClick={(e) => {
            e.stopPropagation();
            toggleWatchlist(stock.symbol);
          }}
          className="p-1 rounded hover:bg-slate-800 text-amber-400 hover:text-slate-400 transition-colors"
          aria-label="Remove from watchlist"
        >
          <Star size={14} className="fill-amber-400" />
        </button>
      </div>
    </div>
  );
}
