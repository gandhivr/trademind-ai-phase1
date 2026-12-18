import React from "react";
import Link from "next/link";
import { Sparkles, ArrowUpRight, ArrowDownRight, ShieldCheck, Target, TrendingUp } from "lucide-react";
import { PredictionData } from "@/types/prediction";
import { Badge } from "@/components/common/Badge";
import { formatINR, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface PredictionCardProps {
  prediction: PredictionData;
  className?: string;
}

export function PredictionCard({ prediction, className }: PredictionCardProps) {
  const isBull = prediction.signal === "Bullish";
  const isBear = prediction.signal === "Bearish";
  const upsidePercent = ((prediction.forecastRange.target - prediction.currentPrice) / prediction.currentPrice) * 100;

  return (
    <div
      className={cn(
        "p-4 rounded-xl bg-gradient-to-br from-[#0E1627] to-[#0A101C] border border-slate-800/90 shadow-sm hover:border-slate-700/80 transition-all",
        className
      )}
    >
      {/* Top Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-800/70">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400">
            <Sparkles size={16} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-slate-100 text-sm">{prediction.symbol}</span>
              <Badge variant={isBull ? "bullish" : isBear ? "bearish" : "neutral"} size="sm">
                {prediction.signal} · {prediction.signalStrength}
              </Badge>
            </div>
            <span className="text-[10px] text-slate-400 font-mono">
              Horizon: {prediction.horizonLabel} ({prediction.timeframe})
            </span>
          </div>
        </div>

        <div className="text-right">
          <span className="text-xs font-mono font-bold text-slate-100">
            {formatINR(prediction.currentPrice)}
          </span>
          <span className="block text-[10px] text-slate-400">Current LTP</span>
        </div>
      </div>

      {/* Target & Forecast */}
      <div className="grid grid-cols-2 gap-3 my-3.5 p-3 rounded-lg bg-[#070D18]/80 border border-slate-800/80">
        <div>
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Forecast Range</span>
          <span className="text-xs font-mono font-semibold text-slate-200 mt-0.5 block">
            ₹{prediction.forecastRange.low.toLocaleString("en-IN")} - ₹{prediction.forecastRange.high.toLocaleString("en-IN")}
          </span>
        </div>

        <div className="text-right">
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Target 2 (Primary)</span>
          <div className="flex items-center justify-end gap-1 mt-0.5">
            <span className="text-xs font-mono font-bold text-emerald-400">
              {formatINR(prediction.forecastRange.target)}
            </span>
            <span className="text-[10px] font-mono text-emerald-400">
              (+{upsidePercent.toFixed(1)}%)
            </span>
          </div>
        </div>
      </div>

      {/* Probability Split Bar */}
      <div className="space-y-1.5">
        <div className="flex justify-between text-[11px] font-mono text-slate-400">
          <span className="text-emerald-400">▲ {prediction.probabilities.up}% Upward</span>
          <span className="text-slate-400">Confidence {prediction.confidenceScore}%</span>
          <span className="text-rose-400">▼ {prediction.probabilities.down}% Downward</span>
        </div>
        <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden flex">
          <div style={{ width: `${prediction.probabilities.up}%` }} className="bg-emerald-500" />
          <div style={{ width: `${prediction.probabilities.neutral}%` }} className="bg-slate-600" />
          <div style={{ width: `${prediction.probabilities.down}%` }} className="bg-rose-500" />
        </div>
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between mt-3.5 pt-2.5 border-t border-slate-800/60 text-[10px] text-slate-400">
        <span className="font-mono">R:R {prediction.levels.riskRewardRatio}</span>
        <Link
          href="/prediction"
          className="text-blue-400 hover:text-blue-300 font-medium inline-flex items-center gap-1 transition-colors"
        >
          <span>Open Full Analysis</span>
          <ArrowUpRight size={12} />
        </Link>
      </div>
    </div>
  );
}
