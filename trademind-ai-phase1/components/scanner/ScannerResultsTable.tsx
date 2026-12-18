'use client';

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { Zap, Sparkles, ArrowUpRight, ArrowDownRight, Filter, ExternalLink, RefreshCw } from "lucide-react";
import { ScannerResult, ScannerCategory } from "@/types/scanner";
import { useMarketSignals } from "@/lib/useMarketSignals";
import { useMarketStore } from "@/store/useMarketStore";
import { Badge } from "@/components/common/Badge";
import { formatINR, formatPrice, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";
import { quoteKey, useLiveQuotes } from "@/lib/livePriceAgent";

function timeAgoFrom(iso?: string | null): string {
  if (!iso) return "-";
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso.endsWith("Z") ? iso : iso + "Z").getTime()) / 60000));
  if (!Number.isFinite(mins)) return "-";
  return mins < 60 ? `${mins}m ago` : `${Math.round(mins / 60)}h ago`;
}

export function ScannerResultsTable() {
  const [selectedFilter, setSelectedFilter] = useState<ScannerCategory>("all");
  const { setSelectedStockBySymbol } = useMarketStore();
  const { signals, loading, failed, refresh } = useMarketSignals({ withSetup: true, limit: 200, exchange: "NSE", minMarketCap: 1e11 });
  const [isScanning, setIsScanning] = useState(false);

  // Live quotes only supply the current price/change; the setups themselves come from the real model.
  const quotes = useLiveQuotes(signals.map((r) => quoteKey("NSE", r.symbol)));
  const liveResults: ScannerResult[] = useMemo(
    () =>
      signals
        .filter((sg) => sg.setups.length > 0)
        .map((sg) => {
          const q = quotes[quoteKey("NSE", sg.symbol)];
          const liveLtp = q && q.data_status !== "UNAVAILABLE" ? Number(q.last_price) : 0;
          const pct = liveLtp > 0 ? Number(q!.change_percent ?? 0) : 0;
          return {
            symbol: sg.symbol,
            name: `${sg.confidence}% model confidence`,
            sector: "-",
            ltp: liveLtp > 0 ? liveLtp : sg.price ?? 0,
            changePercent: pct,
            isPositive: pct >= 0,
            volume: "-",
            rvol: sg.rvol ?? 0,
            signal: sg.signal,
            matchedFilters: sg.setups,
            risk: sg.risk_level === "HIGH" ? "High" : sg.risk_level === "LOW" ? "Low" : "Medium",
            timeAgo: timeAgoFrom(sg.as_of),
          } as ScannerResult;
        }),
    [signals, quotes]
  );

  const count = (fn: (r: ScannerResult) => boolean) => liveResults.filter(fn).length;
  const filterTabs: { id: ScannerCategory; label: string; count?: number }[] = [
    { id: "all", label: "All Setups", count: liveResults.length },
    { id: "breakout", label: "Near Resistance", count: count((r) => r.matchedFilters.some((f) => f.includes("Resistance"))) },
    { id: "volume_surge", label: "Volume Surge (>1.5x)", count: count((r) => r.matchedFilters.some((f) => f.includes("Volume Surge"))) },
    { id: "rsi_momentum", label: "RSI Momentum", count: count((r) => r.matchedFilters.some((f) => f.includes("RSI"))) },
    { id: "ema_cross", label: "EMA / Golden Cross", count: count((r) => r.matchedFilters.some((f) => f.includes("Cross") && !f.includes("Death"))) },
    { id: "bullish_setups", label: "Bullish Signal", count: count((r) => r.signal.includes("Buy")) },
    { id: "bearish_setups", label: "Bearish / Breakdown", count: count((r) => r.signal.includes("Sell") || r.matchedFilters.some((f) => f.includes("Bearish") || f.includes("Death"))) },
  ];

  const filteredResults = liveResults.filter((item) => {
    if (selectedFilter === "all") return true;
    if (selectedFilter === "breakout") return item.matchedFilters.some((f) => f.includes("Resistance"));
    if (selectedFilter === "volume_surge") return item.matchedFilters.some((f) => f.includes("Volume Surge"));
    if (selectedFilter === "rsi_momentum") return item.matchedFilters.some((f) => f.includes("RSI"));
    if (selectedFilter === "ema_cross") return item.matchedFilters.some((f) => f.includes("Cross") && !f.includes("Death"));
    if (selectedFilter === "bullish_setups") return item.signal.includes("Buy");
    if (selectedFilter === "bearish_setups")
      return item.signal.includes("Sell") || item.matchedFilters.some((f) => f.includes("Bearish") || f.includes("Death"));
    return true;
  });

  async function triggerRefresh() {
    setIsScanning(true);
    await refresh();
    setIsScanning(false);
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
            <h3 className="text-sm font-bold text-slate-100">AI Setup Scanner</h3>
            <span className="text-[10px] text-slate-400 font-mono">
              Real indicators from daily candles + model signal
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 text-[11px] font-mono text-emerald-400 px-2.5 py-1 rounded bg-emerald-500/10 border border-emerald-500/20">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            <span>DAILY DATA · REFRESHED ~HOURLY</span>
          </div>

          <button
            onClick={triggerRefresh}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 border border-blue-500/30 text-xs font-medium transition-colors"
          >
            <RefreshCw size={13} className={isScanning ? "animate-spin" : ""} />
            <span>Refresh</span>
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
                <th className="py-3 px-4 text-right">Price (₹)</th>
                <th className="py-3 px-4 text-right">Change</th>
                <th className="py-3 px-4 text-right">RVOL</th>
                <th className="py-3 px-4">Matched Scanning Criteria</th>
                <th className="py-3 px-4 text-center">AI Signal</th>
                <th className="py-3 px-4 text-center">Risk</th>
                <th className="py-3 px-4 text-right">Analysed</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/40">
              {filteredResults.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-slate-500 font-mono text-xs">
                    {loading ? "Loading real model signals..." : failed ? "Backend is waking up or offline. Try Refresh in a minute." : signals.length === 0 ? `No analyses are ready yet. They appear as the daily job and server finish - try again in a few minutes.` : "No stocks match this filter right now."}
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
