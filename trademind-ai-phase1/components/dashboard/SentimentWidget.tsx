'use client';

import React from "react";
import { BrainCircuit, Sparkles, TrendingUp, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/common/Badge";

export function SentimentWidget() {
  const score = 74; // Bullish score 0 - 100
  const stance = "Bullish";

  return (
    <div className="p-4 sm:p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col justify-between">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400 flex items-center justify-center">
            <BrainCircuit size={17} />
          </div>
          <div>
            <h3 className="text-xs font-semibold text-slate-200 uppercase tracking-wider">
              AI Market Sentiment
            </h3>
            <span className="text-[10px] text-slate-400 font-mono">Regime Analysis Engine</span>
          </div>
        </div>

        <Badge variant="bullish" size="sm">
          <Sparkles size={11} />
          <span>Bullish Trend</span>
        </Badge>
      </div>

      {/* Sentiment Gauge & Score */}
      <div className="my-4 flex items-center gap-5">
        {/* Circular Gauge */}
        <div className="relative flex items-center justify-center w-20 h-20 shrink-0">
          <svg className="w-full h-full transform -rotate-90" viewBox="0 0 36 36">
            <path
              className="text-slate-800"
              strokeWidth="3.5"
              stroke="currentColor"
              fill="none"
              d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
            />
            <path
              className="text-emerald-400 transition-all duration-1000 ease-out"
              strokeDasharray={`${score}, 100`}
              strokeWidth="3.5"
              strokeLinecap="round"
              stroke="currentColor"
              fill="none"
              d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
            />
          </svg>
          <div className="absolute flex flex-col items-center justify-center text-center">
            <span className="text-lg font-bold font-mono text-slate-100">{score}</span>
            <span className="text-[8px] font-mono text-slate-400">/ 100</span>
          </div>
        </div>

        {/* Text Breakdown */}
        <div className="flex-1 min-w-0">
          <span className="text-[10px] uppercase font-mono font-bold text-emerald-400 tracking-wider">
            Constructive Momentum
          </span>
          <h4 className="text-sm font-bold text-slate-100 mt-0.5">
            Broad-Market Accumulation
          </h4>
          <p className="text-[11px] text-slate-400 mt-1 line-clamp-2 leading-relaxed">
            NIFTY 50 maintains higher-low structure. Low India VIX (13.4) indicates controlled option implied volatility.
          </p>
        </div>
      </div>

      {/* Three Metric Bars */}
      <div className="space-y-2 py-3 border-y border-slate-800/60 text-[11px] font-mono">
        <div>
          <div className="flex justify-between text-slate-400 mb-1">
            <span>FII / DII Institutional Flow</span>
            <span className="text-emerald-400 font-semibold">+₹2,840 Cr (Net Buy)</span>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
            <div className="bg-emerald-500 h-full rounded-full" style={{ width: "78%" }} />
          </div>
        </div>

        <div>
          <div className="flex justify-between text-slate-400 mb-1">
            <span>Market Breadth (Advance/Decline)</span>
            <span className="text-blue-400 font-semibold">1.82 (Positive)</span>
          </div>
          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
            <div className="bg-blue-500 h-full rounded-full" style={{ width: "65%" }} />
          </div>
        </div>
      </div>

      {/* AI Narrative Box */}
      <div className="mt-3 p-3 rounded-xl bg-blue-950/20 border border-blue-500/20 text-[11px] text-slate-300 flex items-start gap-2">
        <Sparkles size={14} className="text-blue-400 shrink-0 mt-0.5" />
        <p className="leading-relaxed">
          <strong className="text-blue-300">AI Narrative:</strong> Benchmark indices are holding comfortably above the 20-day Exponential Moving Average. Energy, Banking, and IT lead sector rotation while smallcaps show healthy consolidation.
        </p>
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between pt-3 mt-2 text-[10px] text-slate-400 border-t border-slate-800/60">
        <span>Model: TradeMind Sentiment-v3.1</span>
        <span className="font-mono text-emerald-400">High Conviction</span>
      </div>
    </div>
  );
}
