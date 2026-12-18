'use client';

import React from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { formatINR, formatPercent } from "@/lib/formatters";
import { ArrowUpRight, ArrowDownRight, X, TrendingUp } from "lucide-react";
import { cn } from "@/lib/utils";
import { useLivePaperPositions } from "@/lib/useLivePaperPositions";

export function PositionsTable() {
  const { positions, closePosition } = useMarketStore();
  useLivePaperPositions(); // current price & P&L follow the live market

  return (
    <div className="rounded-xl bg-[#090F1C] border border-slate-800/80 overflow-hidden shadow-sm">
      <div className="p-3.5 border-b border-slate-800/80 bg-[#060A14] flex items-center justify-between">
        <span className="text-xs font-bold text-slate-200 uppercase tracking-wider font-mono">
          Open Positions ({positions.length})
        </span>
        <span className="text-[11px] font-mono text-slate-400">
          Mark-to-Market Real-time Value
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse whitespace-nowrap text-xs">
          <thead>
            <tr className="border-b border-slate-800/80 text-[11px] font-semibold tracking-wider text-slate-400 uppercase font-mono bg-[#070D18]">
              <th className="py-3 px-4">Instrument</th>
              <th className="py-3 px-4 text-center">Type</th>
              <th className="py-3 px-4 text-right">Quantity</th>
              <th className="py-3 px-4 text-right">Avg Price (₹)</th>
              <th className="py-3 px-4 text-right">Current LTP (₹)</th>
              <th className="py-3 px-4 text-right">Invested Value</th>
              <th className="py-3 px-4 text-right">Current Value</th>
              <th className="py-3 px-4 text-right">Unrealized P&L</th>
              <th className="py-3 px-4 text-center">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/40 font-mono">
            {positions.length === 0 ? (
              <tr>
                <td colSpan={9} className="py-8 text-center text-slate-500 text-xs font-sans">
                  No open positions. Use the Quick Order or Studio to place simulated trades.
                </td>
              </tr>
            ) : (
              positions.map((pos) => {
                const investedVal = pos.avgPrice * pos.qty;
                const currentVal = pos.currentPrice * pos.qty;
                const pnl = currentVal - investedVal;
                const pnlPercent = (pnl / investedVal) * 100;
                const isProfit = pnl >= 0;

                return (
                  <tr key={pos.id} className="hover:bg-slate-800/30 transition-colors">
                    <td className="py-3 px-4 font-sans font-semibold text-slate-200">
                      <div className="flex items-center gap-2">
                        <span>{pos.symbol}</span>
                        <span className="text-[10px] text-slate-400 font-mono">NSE</span>
                      </div>
                    </td>

                    <td className="py-3 px-4 text-center">
                      <span
                        className={cn(
                          "px-2 py-0.5 rounded text-[10px] font-bold font-mono",
                          pos.type === "BUY"
                            ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                            : "bg-rose-500/10 text-rose-400 border border-rose-500/20"
                        )}
                      >
                        {pos.type}
                      </span>
                    </td>

                    <td className="py-3 px-4 text-right text-slate-200 font-semibold">{pos.qty}</td>

                    <td className="py-3 px-4 text-right text-slate-300">
                      {formatINR(pos.avgPrice)}
                    </td>

                    <td className="py-3 px-4 text-right text-slate-100 font-bold">
                      {formatINR(pos.currentPrice)}
                    </td>

                    <td className="py-3 px-4 text-right text-slate-400">
                      {formatINR(investedVal)}
                    </td>

                    <td className="py-3 px-4 text-right text-slate-200">
                      {formatINR(currentVal)}
                    </td>

                    <td className="py-3 px-4 text-right">
                      <span
                        className={cn(
                          "font-bold block",
                          isProfit ? "text-emerald-400" : "text-rose-400"
                        )}
                      >
                        {isProfit ? "+" : ""}
                        {formatINR(pnl)}
                      </span>
                      <span
                        className={cn(
                          "text-[10px] block",
                          isProfit ? "text-emerald-400" : "text-rose-400"
                        )}
                      >
                        {formatPercent(pnlPercent)}
                      </span>
                    </td>

                    <td className="py-3 px-4 text-center font-sans">
                      <button
                        onClick={() => closePosition(pos.id)}
                        className="px-2 py-1 rounded text-[11px] font-medium text-rose-400 hover:text-white bg-rose-500/10 hover:bg-rose-600 border border-rose-500/20 transition-colors"
                      >
                        Exit
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
