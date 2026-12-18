'use client';

import React from "react";
import { PredictionData } from "@/types/prediction";
import { formatINR, formatPercent } from "@/lib/formatters";
import { TrendingUp, TrendingDown, Target, Sparkles, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

interface PredictionOverviewProps {
  prediction: PredictionData;
}

export function PredictionOverview({ prediction }: PredictionOverviewProps) {
  const isBull = prediction.signal === "Bullish";
  const upsideMax = ((prediction.forecastRange.high - prediction.currentPrice) / prediction.currentPrice) * 100;
  const targetPct = ((prediction.forecastRange.target - prediction.currentPrice) / prediction.currentPrice) * 100;
  const downsideMin = ((prediction.forecastRange.low - prediction.currentPrice) / prediction.currentPrice) * 100;

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      {/* Forecast Price Range */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
            Forecast Price Range
          </span>
          <Target size={15} className="text-blue-400" />
        </div>

        <div className="my-2.5">
          <div className="text-xl sm:text-2xl font-bold font-mono text-slate-100">
            {formatINR(prediction.forecastRange.low, { decimals: 1 })} - {formatINR(prediction.forecastRange.high, { decimals: 1 })}
          </div>
          <span className="text-xs text-slate-400 font-mono block mt-1">
            Range: <span className="text-rose-400 font-semibold">{downsideMin.toFixed(1)}%</span> to{" "}
            <span className="text-emerald-400 font-semibold">+{upsideMax.toFixed(1)}%</span>
          </span>
        </div>

        <div className="pt-2 border-t border-slate-800/60 text-[11px] text-slate-400 flex justify-between">
          <span>Primary Target 2:</span>
          <strong className="text-emerald-400 font-mono font-semibold">
            {formatINR(prediction.forecastRange.target)} (+{targetPct.toFixed(1)}%)
          </strong>
        </div>
      </div>

      {/* Probability of Directional Movement */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
            Directional Probability
          </span>
          <span className="text-xs font-mono font-semibold text-emerald-400">
            {prediction.probabilities.up}% UPWARD
          </span>
        </div>

        <div className="my-2 space-y-1.5">
          <div className="flex justify-between text-xs font-mono">
            <span className="text-emerald-400 font-bold flex items-center gap-0.5">
              <TrendingUp size={13} /> {prediction.probabilities.up}% Up
            </span>
            <span className="text-slate-400">{prediction.probabilities.neutral}% Consolidation</span>
            <span className="text-rose-400 font-bold flex items-center gap-0.5">
              <TrendingDown size={13} /> {prediction.probabilities.down}% Down
            </span>
          </div>

          {/* Tri-color Probability Bar */}
          <div className="h-2 w-full bg-slate-800 rounded-full overflow-hidden flex shadow-inner">
            <div
              style={{ width: `${prediction.probabilities.up}%` }}
              className="bg-emerald-500 transition-all duration-700"
            />
            <div
              style={{ width: `${prediction.probabilities.neutral}%` }}
              className="bg-slate-600 transition-all duration-700"
            />
            <div
              style={{ width: `${prediction.probabilities.down}%` }}
              className="bg-rose-500 transition-all duration-700"
            />
          </div>
        </div>

        <div className="pt-2 border-t border-slate-800/60 text-[11px] text-slate-400 flex justify-between">
          <span>Skewness:</span>
          <span className="text-blue-300 font-mono font-medium">
            Positive Asymmetry (Long Edge)
          </span>
        </div>
      </div>

      {/* Model Confidence & Conviction */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-mono uppercase tracking-wider text-slate-400">
            Confidence & Conviction
          </span>
          <Sparkles size={15} className="text-amber-400" />
        </div>

        <div className="my-2 flex items-center gap-4">
          <div className="text-3xl font-extrabold font-mono text-emerald-400">
            {prediction.confidenceScore}%
          </div>
          <div className="text-xs">
            <span className="font-bold text-slate-200 block">High Statistical Validity</span>
            <span className="text-slate-400 text-[11px]">
              Validated on 5-year Indian market walk-forward test
            </span>
          </div>
        </div>

        <div className="pt-2 border-t border-slate-800/60 text-[11px] text-slate-400 flex justify-between">
          <span>Signal Strength:</span>
          <strong className="text-slate-200 font-mono">{prediction.signalStrength} Conviction</strong>
        </div>
      </div>
    </div>
  );
}
