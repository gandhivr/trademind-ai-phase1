import React from "react";
import { ArrowUpRight, ArrowDownRight } from "lucide-react";
import { IndexData } from "@/types/stock";
import { MiniSparkline } from "@/components/charts/MiniSparkline";
import { formatINR, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface MarketCardProps {
  index: IndexData;
  className?: string;
}

export function MarketCard({ index, className }: MarketCardProps) {
  const isVix = index.name.includes("VIX");
  const isUp = index.isPositive;

  return (
    <div
      className={cn(
        "relative flex flex-col justify-between p-3.5 rounded-xl bg-gradient-to-br from-[#0F1728] to-[#0A101C] border border-slate-800/80 hover:border-slate-700/80 transition-all duration-200 shadow-sm group",
        className
      )}
    >
      <div className="flex items-center justify-between">
        <div>
          <span className="text-xs font-semibold tracking-tight text-slate-200">{index.name}</span>
          <span className="block text-[10px] text-slate-400 font-mono mt-0.5">{index.symbol}</span>
        </div>
        <span
          className={cn(
            "text-[9px] font-mono font-medium px-1.5 py-0.5 rounded border",
            isVix
              ? "bg-purple-500/10 text-purple-400 border-purple-500/20"
              : "bg-blue-500/10 text-blue-400 border-blue-500/20"
          )}
        >
          {isVix ? "VOLATILITY" : "INDEX"}
        </span>
      </div>

      <div className="my-2.5 flex items-baseline justify-between">
        <span className="text-lg font-bold font-mono tracking-tight text-slate-100">
          {isVix ? index.value.toFixed(2) : index.value.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
        </span>
        <div
          className={cn(
            "flex items-center gap-0.5 text-xs font-mono font-semibold",
            isUp ? "text-emerald-400" : "text-rose-400"
          )}
        >
          {isUp ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
          <span>{formatPercent(index.changePercent)}</span>
        </div>
      </div>

      <div className="flex items-end justify-between pt-1 border-t border-slate-800/60">
        <div className="text-[10px] text-slate-400">
          <span className="font-mono">
            {isUp ? "+" : ""}
            {index.change.toFixed(2)} pts
          </span>
          <span className="block text-[9px] text-slate-400 line-clamp-1">{index.note}</span>
        </div>
        <MiniSparkline data={index.sparkline} isPositive={index.isPositive} width={68} height={20} />
      </div>
    </div>
  );
}
