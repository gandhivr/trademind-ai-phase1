import React from "react";
import { ShieldCheck, Target, AlertTriangle } from "lucide-react";
import { formatINR } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface RiskRewardCardProps {
  currentPrice: number;
  entryZone: [number, number];
  stopLoss: number;
  target1: number;
  target2: number;
  target3: number;
  riskRewardRatio: string;
  className?: string;
}

export function RiskRewardCard({
  currentPrice,
  entryZone,
  stopLoss,
  target1,
  target2,
  target3,
  riskRewardRatio,
  className,
}: RiskRewardCardProps) {
  const riskAmount = currentPrice - stopLoss;
  const riskPercent = ((stopLoss - currentPrice) / currentPrice) * 100;

  const reward1Percent = ((target1 - currentPrice) / currentPrice) * 100;
  const reward2Percent = ((target2 - currentPrice) / currentPrice) * 100;
  const reward3Percent = ((target3 - currentPrice) / currentPrice) * 100;

  return (
    <div
      className={cn(
        "p-4 rounded-xl bg-[#090E1A] border border-slate-800/90 text-slate-200",
        className
      )}
    >
      <div className="flex items-center justify-between pb-3 border-b border-slate-800/70">
        <div className="flex items-center gap-1.5">
          <Target size={16} className="text-blue-400" />
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Execution Strategy & Target Zones
          </span>
        </div>
        <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
          R:R {riskRewardRatio}
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-3.5">
        {/* Entry Zone */}
        <div className="p-2.5 rounded-lg bg-[#0F1729] border border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block font-semibold">
            Optimal Entry
          </span>
          <span className="text-xs font-mono font-bold text-blue-400 mt-1 block">
            ₹{entryZone[0].toLocaleString("en-IN")} - ₹{entryZone[1].toLocaleString("en-IN")}
          </span>
          <span className="text-[9px] text-slate-400 block mt-0.5">Recommended zone</span>
        </div>

        {/* Stop Loss */}
        <div className="p-2.5 rounded-lg bg-rose-500/5 border border-rose-500/20">
          <div className="flex items-center justify-between">
            <span className="text-[10px] text-rose-400 uppercase tracking-wider font-semibold">
              Stop-Loss
            </span>
            <AlertTriangle size={11} className="text-rose-400" />
          </div>
          <span className="text-xs font-mono font-bold text-rose-400 mt-1 block">
            {formatINR(stopLoss)}
          </span>
          <span className="text-[9px] font-mono text-rose-400 block mt-0.5">
            {riskPercent.toFixed(1)}% max risk
          </span>
        </div>

        {/* Target 1 */}
        <div className="p-2.5 rounded-lg bg-emerald-500/5 border border-emerald-500/20">
          <span className="text-[10px] text-emerald-400 uppercase tracking-wider block font-semibold">
            Target 1 (Base)
          </span>
          <span className="text-xs font-mono font-bold text-emerald-400 mt-1 block">
            {formatINR(target1)}
          </span>
          <span className="text-[9px] font-mono text-emerald-400 block mt-0.5">
            +{reward1Percent.toFixed(1)}% upside
          </span>
        </div>

        {/* Target 2 */}
        <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30">
          <span className="text-[10px] text-emerald-300 uppercase tracking-wider block font-semibold">
            Target 2 (Primary)
          </span>
          <span className="text-xs font-mono font-bold text-emerald-300 mt-1 block">
            {formatINR(target2)}
          </span>
          <span className="text-[9px] font-mono text-emerald-300 block mt-0.5">
            +{reward2Percent.toFixed(1)}% upside
          </span>
        </div>
      </div>

      <div className="mt-3 pt-2.5 border-t border-slate-800/60 flex items-center justify-between text-[11px] text-slate-400">
        <span className="flex items-center gap-1.5">
          <ShieldCheck size={13} className="text-emerald-400" />
          <span>Capital protection: strict trailing stop at T1 recommended</span>
        </span>
        <span className="font-mono text-slate-400">
          Extended Target 3: <strong className="text-emerald-400">{formatINR(target3)}</strong> (+{reward3Percent.toFixed(1)}%)
        </span>
      </div>
    </div>
  );
}
