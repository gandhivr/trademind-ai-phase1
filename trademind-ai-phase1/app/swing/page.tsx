'use client';

import React from "react";
import { mockStocks, getStockPrediction } from "@/lib/mock-stocks-data";
import { useLivePrices } from "@/lib/useLivePrices";
import { PredictionCard } from "@/components/common/PredictionCard";
import { TrendingUp, Clock, ShieldCheck, Target } from "lucide-react";

const SWING_UNIVERSE = mockStocks.filter((s) => s.signal.includes("Buy"));

export default function SwingTradingPage() {
  // Live exchange prices; cards without a genuine price are skipped instead of showing fakes.
  const { stocks: priced, loading } = useLivePrices(SWING_UNIVERSE);
  const swingStocks = priced.filter((s) => s.ltp > 0);

  return (
    <div className="space-y-6">
      <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/25 text-[11px] text-amber-200">
        Prices below are live. The setup templates on this page are illustrative - for a real, evidence-based
        decision on any stock open the Prediction Studio and read its <strong>TradeMind Unified Verdict</strong>.
      </div>
      {loading && swingStocks.length === 0 && (
        <div className="text-xs text-slate-400">Loading live prices...</div>
      )}
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 text-xs font-mono text-emerald-400 uppercase tracking-widest mb-1">
          <TrendingUp size={14} />
          <span>MULTI-DAY MOMENTUM HORIZON</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Swing Trading Studio</h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Curated positional swing setups with 5 to 15-day projected duration, favorable risk-reward ratios (1:2+), and defined stop-loss thresholds.
        </p>
      </div>

      {/* Overview Metric Banner */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <div className="flex items-center gap-2 text-slate-400 text-xs font-mono">
            <Clock size={14} className="text-blue-400" />
            <span>AVERAGE HOLDING DURATION</span>
          </div>
          <span className="text-xl font-bold font-mono text-slate-100 mt-1.5 block">
            7 - 12 Trading Days
          </span>
        </div>

        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <div className="flex items-center gap-2 text-slate-400 text-xs font-mono">
            <Target size={14} className="text-emerald-400" />
            <span>AVERAGE TARGET UPSIDE</span>
          </div>
          <span className="text-xl font-bold font-mono text-emerald-400 mt-1.5 block">
            +6.8% - +14.2%
          </span>
        </div>

        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <div className="flex items-center gap-2 text-slate-400 text-xs font-mono">
            <ShieldCheck size={14} className="text-amber-400" />
            <span>AVG RISK-REWARD RATIO</span>
          </div>
          <span className="text-xl font-bold font-mono text-slate-100 mt-1.5 block">
            1 : 2.8 Minimum
          </span>
        </div>
      </div>

      {/* Swing Prediction Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {swingStocks.map((stock) => {
          const pred = getStockPrediction(stock, "swing");
          return <PredictionCard key={stock.symbol} prediction={pred} />;
        })}
      </div>
    </div>
  );
}
