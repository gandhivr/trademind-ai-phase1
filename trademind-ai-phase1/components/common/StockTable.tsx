'use client';

import React from "react";
import Link from "next/link";
import { Star, ArrowUpRight, ArrowDownRight, Sparkles, TrendingUp } from "lucide-react";
import { Stock } from "@/types/stock";
import { useMarketStore } from "@/store/useMarketStore";
import { Badge } from "@/components/common/Badge";
import { formatINR, formatPrice, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface StockTableProps {
  stocks: Stock[];
  showAction?: boolean;
  className?: string;
}

export function StockTable({ stocks, showAction = true, className }: StockTableProps) {
  const { watchlist, toggleWatchlist, setSelectedStock } = useMarketStore();

  return (
    <div className={cn("overflow-x-auto w-full", className)}>
      <table className="w-full border-collapse text-left whitespace-nowrap">
        <thead>
          <tr className="border-b border-slate-800/80 text-[11px] font-semibold tracking-wider text-slate-400 uppercase bg-[#090E1A]/40">
            <th className="py-3 px-4">Stock</th>
            <th className="py-3 px-4 text-right">LTP (₹)</th>
            <th className="py-3 px-4 text-right">Change</th>
            <th className="py-3 px-4 text-right">Volume</th>
            <th className="py-3 px-4 text-center">AI Signal</th>
            <th className="py-3 px-4 text-center">Risk</th>
            <th className="py-3 px-4 text-right">Target (₹)</th>
            <th className="py-3 px-3 text-center">Watch</th>
            {showAction && <th className="py-3 px-4 text-right">Action</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/40 text-xs">
          {stocks.map((stock) => {
            const isWatched = watchlist.includes(stock.symbol);
            const isUp = stock.isPositive;
            // Only meaningful when both a genuine price and a model target exist.
            const upside =
              stock.ltp > 0 && stock.targetPrice > 0 ? ((stock.targetPrice - stock.ltp) / stock.ltp) * 100 : null;

            const signalVariant =
              stock.signal === "Strong Buy" || stock.signal === "Buy"
                ? "bullish"
                : stock.signal === "Neutral"
                ? "neutral"
                : "bearish";

            const riskVariant =
              stock.risk === "Low" ? "risk-low" : stock.risk === "Medium" ? "risk-med" : "risk-high";

            return (
              <tr
                key={stock.symbol}
                className="hover:bg-slate-800/30 transition-colors group cursor-pointer"
                onClick={() => setSelectedStock(stock)}
              >
                {/* Stock info */}
                <td className="py-3 px-4">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-[#111A2D] border border-slate-700/60 flex items-center justify-center font-bold text-[11px] text-blue-300 shrink-0">
                      {stock.symbol.slice(0, 2)}
                    </div>
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="font-semibold text-slate-200 group-hover:text-blue-400 transition-colors">
                          {stock.symbol}
                        </span>
                        <span className="text-[10px] text-slate-400 font-mono">NSE</span>
                      </div>
                      <span className="text-[11px] text-slate-400 block line-clamp-1">{stock.name}</span>
                    </div>
                  </div>
                </td>

                {/* LTP */}
                <td className="py-3 px-4 text-right font-mono font-semibold text-slate-100">
                  {formatPrice(stock.ltp)}
                </td>

                {/* Change */}
                <td className="py-3 px-4 text-right font-mono">
                  <div
                    className={cn(
                      "inline-flex items-center gap-0.5 text-xs font-semibold",
                      isUp ? "text-emerald-400" : "text-rose-400"
                    )}
                  >
                    {isUp ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
                    <span>{formatPercent(stock.changePercent)}</span>
                  </div>
                  <span className="block text-[10px] text-slate-400">
                    {isUp ? "+" : ""}
                    {stock.change.toFixed(2)}
                  </span>
                </td>

                {/* Volume */}
                <td className="py-3 px-4 text-right font-mono text-slate-400">
                  <span>{stock.volume}</span>
                  <span className="block text-[10px] text-slate-400">{stock.value}</span>
                </td>

                {/* AI Signal */}
                <td className="py-3 px-4 text-center">
                  {stock.hasModelSignal === false ? (
                    <span className="text-[11px] font-mono text-slate-500" title="The AI model has not analysed this stock yet">-</span>
                  ) : (
                  <Badge variant={signalVariant} size="sm">
                    <Sparkles size={10} />
                    <span>{stock.signal}</span>
                  </Badge>
                  )}
                </td>

                {/* Risk */}
                <td className="py-3 px-4 text-center">
                  {stock.hasModelSignal === false ? (
                    <span className="text-[11px] font-mono text-slate-500">-</span>
                  ) : (
                    <Badge variant={riskVariant} size="sm">
                      {stock.risk} Risk
                    </Badge>
                  )}
                </td>

                {/* Target & Upside */}
                <td className="py-3 px-4 text-right font-mono">
                  <span className="font-semibold text-slate-200">{formatPrice(stock.targetPrice)}</span>
                  {upside !== null && (
                    <span
                      className={cn(
                        "block text-[10px]",
                        upside > 0 ? "text-emerald-400" : "text-rose-400"
                      )}
                    >
                      {upside > 0 ? "+" : ""}
                      {upside.toFixed(1)}% est.
                    </span>
                  )}
                </td>

                {/* Watchlist toggle */}
                <td className="py-3 px-3 text-center" onClick={(e) => e.stopPropagation()}>
                  <button
                    onClick={() => toggleWatchlist(stock.symbol)}
                    className="p-1 rounded-md hover:bg-slate-800 text-slate-400 hover:text-amber-400 transition-colors"
                    aria-label={`Toggle ${stock.symbol} watchlist`}
                  >
                    <Star
                      size={15}
                      className={isWatched ? "text-amber-400 fill-amber-400" : "text-slate-500"}
                    />
                  </button>
                </td>

                {/* Action button */}
                {showAction && (
                  <td className="py-3 px-4 text-right" onClick={(e) => e.stopPropagation()}>
                    <Link
                      href="/prediction"
                      onClick={() => setSelectedStock(stock)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-medium text-blue-400 bg-blue-500/10 hover:bg-blue-500/20 border border-blue-500/20 rounded-md transition-colors"
                    >
                      <Sparkles size={11} />
                      <span>Studio</span>
                    </Link>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
