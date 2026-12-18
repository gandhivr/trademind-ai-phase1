'use client';

import React, { useMemo } from "react";
import Link from "next/link";
import { TrendingUp, Clock, ShieldCheck, Target, Sparkles, Info } from "lucide-react";
import { useMarketSignals } from "@/lib/useMarketSignals";
import { useMarketStore } from "@/store/useMarketStore";
import { Badge } from "@/components/common/Badge";
import { formatPrice } from "@/lib/formatters";
import { quoteKey, useLiveQuotes } from "@/lib/livePriceAgent";

export default function SwingTradingPage() {
  const { signals, universeSize, loading, failed } = useMarketSignals({ direction: "UP", minConfidence: 45, limit: 60, exchange: "NSE", minMarketCap: 1e11 });
  const { setSelectedStockBySymbol } = useMarketStore();

  // Swing candidates: the model leans UP with at least moderate confidence. Nothing here is invented.
  const candidates = useMemo(
    () =>
      signals
        .filter((s) => s.direction === "UP" && s.confidence >= 45)
        .sort((a, b) => b.confidence - a.confidence),
    [signals]
  );
  const quotes = useLiveQuotes(candidates.map((c) => quoteKey("NSE", c.symbol)));

  const upsides = candidates
    .filter((c) => c.price && c.target_1)
    .map((c) => ((c.target_1! - c.price!) / c.price!) * 100);
  const rrs = candidates.map((c) => c.risk_reward).filter((x): x is number => typeof x === "number" && x > 0);
  const avg = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null);
  const avgUp = avg(upsides);
  const avgRR = avg(rrs);

  return (
    <div className="space-y-6">
      <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/25 text-[11px] text-amber-200 flex gap-2">
        <Info size={14} className="shrink-0 mt-0.5" />
        <span>
          These are real model outputs (5-day horizon, daily candles), not guarantees. In a 6-year test, up/down calls at 55%+
          confidence were right about 56% of the time. Always check the full Prediction Studio verdict before acting.
        </span>
      </div>

      <div>
        <div className="flex items-center gap-2 text-xs font-mono text-emerald-400 uppercase tracking-widest mb-1">
          <TrendingUp size={14} />
          <span>MULTI-DAY MOMENTUM HORIZON</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Swing Trading Studio</h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Stocks (large companies above about ₹10,000 crore market cap, where the model was tested) where the AI model leans up over the next 5 trading days with 45%+ confidence, strongest first, with its own stop-loss and target levels.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <div className="flex items-center gap-2 text-slate-400 text-xs font-mono">
            <Clock size={14} className="text-blue-400" />
            <span>MODEL HORIZON</span>
          </div>
          <span className="text-xl font-bold font-mono text-slate-100 mt-1.5 block">5 Trading Days</span>
        </div>
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <div className="flex items-center gap-2 text-slate-400 text-xs font-mono">
            <Target size={14} className="text-emerald-400" />
            <span>AVG TARGET 1 UPSIDE (LIVE SETUPS)</span>
          </div>
          <span className="text-xl font-bold font-mono text-emerald-400 mt-1.5 block">
            {avgUp !== null ? `+${avgUp.toFixed(1)}%` : "N/A"}
          </span>
        </div>
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <div className="flex items-center gap-2 text-slate-400 text-xs font-mono">
            <ShieldCheck size={14} className="text-amber-400" />
            <span>AVG RISK-REWARD (LIVE SETUPS)</span>
          </div>
          <span className="text-xl font-bold font-mono text-slate-100 mt-1.5 block">
            {avgRR !== null ? `1 : ${avgRR.toFixed(1)}` : "N/A"}
          </span>
        </div>
      </div>

      {candidates.length === 0 ? (
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 text-xs text-slate-400">
          {loading
            ? "Loading real model signals..."
            : failed
            ? "Backend is waking up or offline. Reload in a minute."
            : signals.length === 0
            ? `No analyses are ready yet. They appear as the daily job and server finish - try again in a few minutes.`
            : `No stock currently passes the swing filter (model leans UP with 45%+ confidence). Waiting is a valid decision.`}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {candidates.map((c) => {
            const q = quotes[quoteKey("NSE", c.symbol)];
            const live = q && q.data_status !== "UNAVAILABLE" ? Number(q.last_price) : 0;
            const price = live > 0 ? live : c.price ?? 0;
            return (
              <div key={c.symbol} className="p-4 rounded-2xl bg-[#090F1C] border border-slate-800/80 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-bold text-slate-100">{c.symbol}</div>
                    <div className="text-[11px] font-mono text-slate-400">NSE · {formatPrice(price)}</div>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge variant="bullish" size="sm">{c.signal}</Badge>
                    <span className="text-[10px] font-mono text-slate-400">{c.confidence}% confidence</span>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-2 text-center text-[11px] font-mono">
                  <div className="p-2 rounded bg-rose-500/10 border border-rose-500/20">
                    <div className="text-slate-400">Stop</div>
                    <div className="text-rose-300 font-semibold">{c.stop_loss ? formatPrice(c.stop_loss) : "N/A"}</div>
                  </div>
                  <div className="p-2 rounded bg-emerald-500/10 border border-emerald-500/20">
                    <div className="text-slate-400">Target 1</div>
                    <div className="text-emerald-300 font-semibold">{c.target_1 ? formatPrice(c.target_1) : "N/A"}</div>
                  </div>
                  <div className="p-2 rounded bg-emerald-500/10 border border-emerald-500/20">
                    <div className="text-slate-400">Target 2</div>
                    <div className="text-emerald-300 font-semibold">{c.target_2 ? formatPrice(c.target_2) : "N/A"}</div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5 text-[10px] font-mono">
                  {c.rsi !== null && <span className="px-2 py-0.5 rounded bg-slate-800/60 text-slate-300">RSI {c.rsi.toFixed(0)}</span>}
                  {c.risk_reward ? <span className="px-2 py-0.5 rounded bg-slate-800/60 text-slate-300">R:R 1:{c.risk_reward}</span> : null}
                  {c.atr_percent ? <span className="px-2 py-0.5 rounded bg-slate-800/60 text-slate-300">ATR {c.atr_percent}%</span> : null}
                  {c.setups.map((t) => (
                    <span key={t} className="px-2 py-0.5 rounded bg-blue-500/10 text-blue-300 border border-blue-500/20">{t}</span>
                  ))}
                </div>
                <Link
                  href="/prediction"
                  onClick={() => setSelectedStockBySymbol(c.symbol)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded text-[11px] font-medium bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 border border-blue-500/30"
                >
                  <Sparkles size={11} />
                  <span>Full verdict</span>
                </Link>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
