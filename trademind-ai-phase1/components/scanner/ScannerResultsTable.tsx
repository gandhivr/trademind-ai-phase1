'use client';

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { Zap, Sparkles, ArrowUpRight, ArrowDownRight, Filter, ExternalLink, RefreshCw } from "lucide-react";
import { ScannerResult, ScannerCategory } from "@/types/scanner";
import { mockScannerResults } from "@/lib/mock-stocks-data";
import { useMarketStore } from "@/store/useMarketStore";
import { Badge } from "@/components/common/Badge";
import { formatINR, formatPrice, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { quoteKey, useLiveQuotes } from "@/lib/livePriceAgent";

const SCANNER_KEYS = mockScannerResults.map((r) => quoteKey("NSE", r.symbol));

export function ScannerResultsTable() {
  const [selectedFilter, setSelectedFilter] = useState<ScannerCategory>("all");
  const [isScanning, setIsScanning] = useState(false);
  const { setSelectedStockBySymbol } = useMarketStore();

  const filterTabs: { id: ScannerCategory; label: string; count?: number }[] = [
    { id: "all", label: "All Real-Time Signals", count: mockScannerResults.length },
    { id: "breakout", label: "Multi-Day Breakout", count: 2 },
    { id: "volume_surge", label: "Volume Surge (>2x)", count: 3 },
    { id: "rsi_momentum", label: "RSI Momentum", count: 3 },
    { id: "vwap_cross", label: "VWAP Crossover", count: 4 },
    { id: "ema_cross", label: "EMA Golden Cross", count: 2 },
    { id: "high_rvol", label: "High RVOL", count: 3 },
    { id: "bullish_setups", label: "Bullish Setups", count: 5 },
    { id: "bearish_setups", label: "Bearish Breakdowns", count: 1 },
  ];

  // Prices come from the Live Price Agent - the sample list's built-in prices were being shown
  // as real "LTP"s. No live quote => N/A.
  const quotes = useLiveQuotes(SCANNER_KEYS);
  const liveResults: ScannerResult[] = useMemo(
    () =>
      mockScannerResults.map((item) => {
        const q = quotes[quoteKey("NSE", item.symbol)];
        const ltp = q && q.data_status !== "UNAVAILABLE" ? Number(q.last_price) : 0;
        if (!(ltp > 0)) return { ...item, ltp: 0, changePercent: 0, isPositive: true };
        const pct = Number(q!.change_percent ?? 0);
        return { ...item, ltp, changePercent: pct, isPositive: pct >= 0 };
      }),
    [quotes]
  );

  const filteredResults = liveResults.filter((item) => {
    if (selectedFilter === "all") return true;
    if (selectedFilter === "breakout") return item.matchedFilters.some((f) => f.includes("Breakout"));
    if (selectedFilter === "volume_surge") return item.matchedFilters.some((f) => f.includes("Volume Surge"));
    if (selectedFilter === "rsi_momentum") return item.matchedFilters.some((f) => f.includes("RSI"));
    if (selectedFilter === "vwap_cross") return item.matchedFilters.some((f) => f.includes("VWAP"));
    if (selectedFilter === "ema_cross") return item.matchedFilters.some((f) => f.includes("EMA"));
    if (selectedFilter === "high_rvol") return item.rvol >= 1.8;
    if (selectedFilter === "bullish_setups") return item.signal.includes("Buy");
    if (selectedFilter === "bearish_setups") return item.signal.includes("Sell");
    return true;
  });

  function triggerRefresh() {
    setIsScanning(true);
    setTimeout(() => setIsScanning(false), 800);
  }

  return (
    <div className="space-y-4">
      {/* Scanner Controls Bar */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 flex items-center justify-between gap-3 flex-wrap">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center justify-center">
            <Zap size={16} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-100">Algorithmic Intraday Scanner</h3>
            <span className="text-[10px] text-slate-400 font-mono">
              High-Frequency Rule & Pattern Matching Engine
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 text-[11px] font-mono text-emerald-400 px-2.5 py-1 rounded bg-emerald-500/10 border border-emerald-500/20">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            <span>STREAMING (5s)</span>
          </div>

          <button
            onClick={triggerRefresh}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 border border-blue-500/30 text-xs font-medium transition-colors"
          >
            <RefreshCw size={13} className={isScanning ? "animate-spin" : ""} />
            <span>Re-Scan Universe</span>
          </button>
        </div>
      </div>

      {/* Filter Chips Bar */}
      <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
        {filterTabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setSelectedFilter(tab.id)}
            className={cn(
              "flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono font-medium whitespace-nowrap transition-colors cursor-pointer",
              selectedFilter === tab.id
                ? "bg-blue-600 text-white font-bold shadow-sm"
                : "bg-slate-800/40 text-slate-400 hover:text-slate-200 hover:bg-slate-800/80 border border-slate-800"
            )}
          >
            <span>{tab.label}</span>
            {tab.count !== undefined && (
              <span
                className={cn(
                  "text-[10px] px-1.5 py-0.2 rounded-full",
                  selectedFilter === tab.id ? "bg-blue-800 text-white" : "bg-slate-800 text-slate-300"
                )}
              >
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Scanner Table */}
      <div className="rounded-xl bg-[#090F1C] border border-slate-800/80 overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse whitespace-nowrap text-xs">
            <thead>
              <tr className="border-b border-slate-800/80 bg-[#060A14] text-[11px] font-semibold tracking-wider text-slate-400 uppercase font-mono">
                <th className="py-3 px-4">Stock</th>
                <th className="py-3 px-4 text-right">LTP (₹)</th>
                <th className="py-3 px-4 text-right">Change</th>
                <th className="py-3 px-4 text-right">RVOL</th>
                <th className="py-3 px-4">Matched Scanning Criteria</th>
                <th className="py-3 px-4 text-center">AI Signal</th>
                <th className="py-3 px-4 text-center">Risk</th>
                <th className="py-3 px-4 text-right">Detected</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/40">
              {filteredResults.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-slate-500 font-mono text-xs">
                    No stocks matching filter criteria in current scanning cycle.
                  </td>
                </tr>
              ) : (
                filteredResults.map((item) => {
                  const isUp = item.isPositive;
                  return (
                    <tr
                      key={item.symbol}
                      className="hover:bg-slate-800/30 transition-colors group"
                    >
                      {/* Stock Info */}
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2.5">
                          <div className="w-8 h-8 rounded-lg bg-[#111A2D] border border-slate-700/60 flex items-center justify-center font-bold text-[11px] text-blue-300 shrink-0">
                            {item.symbol.slice(0, 2)}
                          </div>
                          <div>
                            <div className="flex items-center gap-1.5">
                              <span className="font-semibold text-slate-200 group-hover:text-blue-400 transition-colors">
                                {item.symbol}
                              </span>
                              <span className="text-[10px] text-slate-400 font-mono">NSE</span>
                            </div>
                            <span className="text-[11px] text-slate-400 block line-clamp-1">
                              {item.name}
                            </span>
                          </div>
                        </div>
                      </td>

                      {/* LTP */}
                      <td className="py-3 px-4 text-right font-mono font-semibold text-slate-100">
                        {formatPrice(item.ltp)}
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
                          <span>{formatPercent(item.changePercent)}</span>
                        </div>
                      </td>

                      {/* Relative Volume */}
                      <td className="py-3 px-4 text-right font-mono">
                        <span
                          className={cn(
                            "font-bold",
                            item.rvol >= 2.5
                              ? "text-emerald-400"
                              : item.rvol >= 1.5
                              ? "text-blue-400"
                              : "text-slate-300"
                          )}
                        >
                          {item.rvol.toFixed(1)}x
                        </span>
                        <span className="block text-[10px] text-slate-400">{item.volume}</span>
                      </td>

                      {/* Matched Criteria Badges */}
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-1.5 flex-wrap max-w-sm">
                          {item.matchedFilters.map((tag) => (
                            <span
                              key={tag}
                              className="px-2 py-0.5 rounded text-[10px] font-mono font-medium bg-blue-500/10 text-blue-300 border border-blue-500/20"
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      </td>

                      {/* Signal */}
                      <td className="py-3 px-4 text-center">
                        <Badge
                          variant={
                            item.signal.includes("Buy")
                              ? "bullish"
                              : item.signal.includes("Sell")
                              ? "bearish"
                              : "neutral"
                          }
                          size="sm"
                        >
                          {item.signal}
                        </Badge>
                      </td>

                      {/* Risk */}
                      <td className="py-3 px-4 text-center">
                        <Badge
                          variant={
                            item.risk === "Low"
                              ? "risk-low"
                              : item.risk === "Medium"
                              ? "risk-med"
                              : "risk-high"
                          }
                          size="sm"
                        >
                          {item.risk}
                        </Badge>
                      </td>

                      {/* Timestamp */}
                      <td className="py-3 px-4 text-right font-mono text-[11px] text-slate-400">
                        {item.timeAgo}
                      </td>

                      {/* Action */}
                      <td className="py-3 px-4 text-right">
                        <Link
                          href="/prediction"
                          onClick={() => setSelectedStockBySymbol(item.symbol)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-medium bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 border border-blue-500/30 transition-colors"
                        >
                          <Sparkles size={11} />
                          <span>Predict</span>
                        </Link>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
