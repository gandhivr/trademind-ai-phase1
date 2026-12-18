'use client';

import React, { useState } from "react";
import Link from "next/link";
import { Sparkles, ArrowRight } from "lucide-react";
import { mockStocks } from "@/lib/mock-stocks-data";
import { StockTable } from "@/components/common/StockTable";
import { cn } from "@/lib/utils";
import { useLivePrices } from "@/lib/useLivePrices";

export function TopOpportunities() {
  const [filter, setFilter] = useState<"all" | "buy" | "low-risk">("all");
  // Genuine live prices for EVERY row (previously only mock prices were ever shown here).
  const { stocks } = useLivePrices(mockStocks);

  const filteredStocks = stocks.filter((s) => {
    if (filter === "buy") return s.signal.includes("Buy");
    if (filter === "low-risk") return s.risk === "Low";
    return true;
  });

  return (
    <section className="p-4 sm:p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-4">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-800/60">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 flex items-center justify-center">
            <Sparkles size={16} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-base font-bold text-slate-100">Top Market Opportunities</h3>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                AI CURATED
              </span>
            </div>
            <span className="text-[11px] text-slate-400">
              High probability algorithmic trade setups across NSE large-cap universe
            </span>
          </div>
        </div>

        {/* Quick Filter Buttons */}
        <div className="flex items-center gap-1.5 self-start sm:self-auto">
          <button
            onClick={() => setFilter("all")}
            className={cn(
              "px-2.5 py-1 rounded-md text-xs font-medium transition-colors",
              filter === "all"
                ? "bg-blue-600 text-white font-semibold"
                : "text-slate-400 hover:text-slate-200 bg-slate-800/40"
            )}
          >
            All ({mockStocks.length})
          </button>
          <button
            onClick={() => setFilter("buy")}
            className={cn(
              "px-2.5 py-1 rounded-md text-xs font-medium transition-colors",
              filter === "buy"
                ? "bg-emerald-600 text-white font-semibold"
                : "text-slate-400 hover:text-slate-200 bg-slate-800/40"
            )}
          >
            Strong Buy Only
          </button>
          <button
            onClick={() => setFilter("low-risk")}
            className={cn(
              "px-2.5 py-1 rounded-md text-xs font-medium transition-colors",
              filter === "low-risk"
                ? "bg-blue-600 text-white font-semibold"
                : "text-slate-400 hover:text-slate-200 bg-slate-800/40"
            )}
          >
            Low Risk
          </button>
        </div>
      </div>

      {/* Table */}
      <StockTable stocks={filteredStocks.slice(0, 7)} />

      {/* Footer */}
      <div className="flex items-center justify-between pt-2 border-t border-slate-800/60 text-xs text-slate-400">
        <span>Showing top {Math.min(filteredStocks.length, 7)} high conviction setups</span>
        <Link
          href="/screener"
          className="text-blue-400 hover:text-blue-300 font-medium inline-flex items-center gap-1 transition-colors"
        >
          <span>Open Full Stock Screener</span>
          <ArrowRight size={13} />
        </Link>
      </div>
    </section>
  );
}
