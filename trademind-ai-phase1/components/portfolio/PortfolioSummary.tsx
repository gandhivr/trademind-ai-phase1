'use client';

import React from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { formatINR, formatPercent } from "@/lib/formatters";
import { Wallet, TrendingUp, TrendingDown, RefreshCcw, ShieldCheck, DollarSign } from "lucide-react";
import { cn } from "@/lib/utils";
import { useLivePaperPositions } from "@/lib/useLivePaperPositions";

export function PortfolioSummary() {
  const { paperBalance, positions, resetPaperAccount } = useMarketStore();
  useLivePaperPositions(); // portfolio value follows the live market

  const totalInvested = positions.reduce((acc, p) => acc + p.avgPrice * p.qty, 0);
  const totalCurrentValue = positions.reduce((acc, p) => acc + p.currentPrice * p.qty, 0);
  const totalUnrealizedPnL = totalCurrentValue - totalInvested;
  const totalPnLPercent = totalInvested > 0 ? (totalUnrealizedPnL / totalInvested) * 100 : 0;
  const portfolioTotalValue = paperBalance + totalCurrentValue;

  const isUp = totalUnrealizedPnL >= 0;

  return (
    <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-4">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-800/60">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 flex items-center justify-center">
            <Wallet size={16} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-100">Simulated Paper Portfolio</h3>
            <span className="text-[10px] text-slate-400 font-mono">
              NSE / BSE Virtual Execution Account
            </span>
          </div>
        </div>

        <button
          onClick={resetPaperAccount}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono text-slate-400 hover:text-slate-200 bg-slate-800/40 hover:bg-slate-800 border border-slate-800 transition-colors self-start sm:self-auto"
        >
          <RefreshCcw size={12} />
          <span>Reset Demo Capital (₹10L)</span>
        </button>
      </div>

      {/* Main KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {/* Total Portfolio Value */}
        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Total Account Value</span>
          <span className="text-xl font-bold font-mono text-slate-100 mt-1 block">
            {formatINR(portfolioTotalValue)}
          </span>
          <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">Cash + Equities</span>
        </div>

        {/* Available Cash Balance */}
        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Available Cash</span>
          <span className="text-xl font-bold font-mono text-emerald-400 mt-1 block">
            {formatINR(paperBalance)}
          </span>
          <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">Ready to deploy</span>
        </div>

        {/* Invested Capital */}
        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Invested Margin</span>
          <span className="text-xl font-bold font-mono text-slate-200 mt-1 block">
            {formatINR(totalInvested)}
          </span>
          <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">
            {positions.length} Active Positions
          </span>
        </div>

        {/* Total Unrealized P&L */}
        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Unrealized P&L</span>
          <div
            className={cn(
              "text-xl font-bold font-mono mt-1 flex items-center gap-1",
              isUp ? "text-emerald-400" : "text-rose-400"
            )}
          >
            <span>
              {isUp ? "+" : ""}
              {formatINR(totalUnrealizedPnL)}
            </span>
          </div>
          <span
            className={cn(
              "text-[10px] font-mono mt-0.5 block font-semibold",
              isUp ? "text-emerald-400" : "text-rose-400"
            )}
          >
            {formatPercent(totalPnLPercent)}
          </span>
        </div>
      </div>
    </div>
  );
}
