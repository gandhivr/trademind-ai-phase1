'use client';

import React, { useState, useEffect, useMemo } from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { StockSearch } from "@/components/common/StockSearch";
import { TechnicalIndicatorsPanel } from "@/components/analysis/TechnicalIndicatorsPanel";
import { FundamentalsGrid } from "@/components/analysis/FundamentalsGrid";
import { UnifiedVerdictCard } from "@/components/prediction/UnifiedVerdictCard";
import { formatPrice, formatPercent } from "@/lib/formatters";
import { Activity, TrendingUp, ArrowUpRight, ArrowDownRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { getHistoricalCandles, overlayLiveCandle } from "@/services/marketService";
import { useLiveSelectedStock } from "@/lib/useLiveSelectedStock";
import { LivePriceBadge } from "@/components/common/LivePriceBadge";
import { getStockAnalysis, StockAnalysisData } from "@/services/aiService";
import { CandleData, DataStatus } from "@/types/stock";

export default function StockAnalysisPage() {
  const { selectedStock, setSelectedStock, exchange } = useMarketStore();
  const [apiCandles, setApiCandles] = useState<CandleData[]>([]);
  const [dataStatus, setDataStatus] = useState<DataStatus>("UNAVAILABLE");
  const [aiAnalysis, setAiAnalysis] = useState<StockAnalysisData | null>(null);
  // Keep the selected stock on the live exchange price (every agent tick).
  const liveQuote = useLiveSelectedStock();

  // Fetch genuine market quote, historical candles, and AI analysis
  useEffect(() => {
    let active = true;
    // Clear previous stock's data immediately so it is never shown against the new symbol.
    setApiCandles([]);
    setAiAnalysis(null);
    setDataStatus("UNAVAILABLE");

    async function loadData() {
      // Live price is streamed continuously by the Live Price Agent (useLiveSelectedStock).
      // Concurrently fetch candles & AI model analysis
      const [candlesRes, analysisRes] = await Promise.allSettled([
        getHistoricalCandles(selectedStock.exchange, selectedStock.symbol, "1d"),
        getStockAnalysis(selectedStock.exchange, selectedStock.symbol, "5d"),
      ]);
      if (!active) return;

      if (analysisRes.status === "fulfilled" && analysisRes.value) {
        setAiAnalysis(analysisRes.value);
      }
      // Keep REAL candles. (Previously they were unconditionally wiped here and replaced
      // with random synthetic candles, so the chart never showed real history.)
      if (candlesRes.status === "fulfilled" && candlesRes.value.candles.length > 0) {
        setApiCandles(candlesRes.value.candles);
        setDataStatus(candlesRes.value.dataStatus || "HISTORICAL");
      } else {
        setDataStatus("UNAVAILABLE");
      }
    }

    loadData().catch((err) => console.debug("Failed to load analysis data", err));
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedStock.symbol, selectedStock.exchange]);

  // No synthetic fallback: if genuine candles are unavailable the chart is empty and says so.
  // Today's daily bar follows the live price tick by tick.
  const activeCandles = useMemo(() => overlayLiveCandle(apiCandles, liveQuote), [apiCandles, liveQuote]);
  const isUp = selectedStock.isPositive;

  return (
    <div className="space-y-6">
      {/* Header & Stock Selector */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80">
        <div>
          <div className="flex items-center gap-2 text-xs font-mono text-blue-400 uppercase tracking-widest mb-1">
            <Activity size={14} />
            <span>QUANTITATIVE TECHNICAL & FUNDAMENTAL ENGINE</span>
            <span
              className={`text-[9px] px-1.5 py-0.2 rounded border ${
                dataStatus === "LIVE"
                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                  : dataStatus === "HISTORICAL"
                  ? "bg-blue-500/10 text-blue-400 border-blue-500/20"
                  : dataStatus === "DEMO"
                  ? "bg-purple-500/10 text-purple-400 border-purple-500/20"
                  : "bg-slate-800 text-slate-400 border-slate-700"
              }`}
            >
              FEED: {dataStatus}
            </span>
            <span className="text-[9px] px-1.5 py-0.2 rounded border bg-slate-800 text-slate-300 border-slate-700">
              BARS: {aiAnalysis?.candle_count || activeCandles.length}
            </span>
          </div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-extrabold text-slate-100">{selectedStock.symbol}</h1>
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
              {exchange} · {selectedStock.sector}
            </span>
          </div>
          <span className="text-xs text-slate-400 block mt-0.5">{selectedStock.name}</span>
        </div>

        {/* Search & Stock Switching */}
        <div className="w-full lg:w-80">
          <StockSearch onSelect={(s) => setSelectedStock(s)} placeholder="Switch stock..." />
        </div>

        {/* Current Quote Snapshot */}
        <div className="text-left lg:text-right">
          <div className="flex items-center lg:justify-end gap-2">
            <LivePriceBadge status={selectedStock.priceStatus} timestamp={selectedStock.priceTimestamp} />
            <span className="text-2xl font-extrabold font-mono text-slate-100">
              {formatPrice(selectedStock.ltp)}
            </span>
          </div>
          <div
            className={cn(
              "flex items-center lg:justify-end gap-1 text-xs font-mono font-semibold mt-0.5",
              isUp ? "text-emerald-400" : "text-rose-400"
            )}
          >
            {isUp ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />}
            <span>
              {isUp ? "+" : ""}
              {selectedStock.change.toFixed(2)} ({formatPercent(selectedStock.changePercent)})
            </span>
          </div>
        </div>
      </div>

      {/* Lookback Integrity & VWAP Notice Banner */}
      <div className="p-3.5 rounded-xl bg-blue-950/20 border border-blue-900/30 text-xs text-blue-300 flex items-start gap-2.5 leading-relaxed">
        <TrendingUp size={16} className="text-blue-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-blue-200">Indicator Lookback & Calculation Transparency:</strong> Technical indicators strictly adhere to mathematical observation requirements (SMA 200: 200 valid observations; SMA 50: 50 observations). VWAP computed on daily OHLCV bars is a volume-weighted typical price approximation; true intraday VWAP requires tick-level order book feeds.
        </div>
      </div>

      {/* AI Market Regime & Multi-Factor Intelligence Banner */}
      {aiAnalysis && (
        <div className="p-4 rounded-2xl bg-[#090F1C] border border-blue-500/20 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex-1 space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20 font-bold">
                REGIME: {aiAnalysis.regime?.regime || "EVALUATING"}
              </span>
              <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-purple-500/10 text-purple-400 border border-purple-500/20 font-bold">
                SIGNAL: {aiAnalysis.signal?.signal || "NEUTRAL"} (SCORE: {aiAnalysis.signal?.composite_score ?? 0})
              </span>
              {aiAnalysis.prediction && (
                <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  5D TARGET: ₹{aiAnalysis.prediction.target_range.low} – ₹{aiAnalysis.prediction.target_range.high}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-300 leading-relaxed pt-1">
              {aiAnalysis.explainability?.reasoning || aiAnalysis.regime?.description || "Market regime and technical signals calculated without lookahead bias."}
            </p>
          </div>
          {aiAnalysis.risk && (
            <div className="flex md:flex-col items-center md:items-end justify-between border-t md:border-t-0 md:border-l border-slate-800 pt-2 md:pt-0 md:pl-4 text-xs font-mono">
              <span className="text-slate-400 text-[10px]">SUGGESTED STOP (1.5x ATR):</span>
              <span className="text-rose-400 font-bold">₹{aiAnalysis.risk.suggested_stop_loss.toLocaleString("en-IN")}</span>
              <span className="text-slate-400 text-[10px] mt-0.5">1D 95% VaR: ±{aiAnalysis.risk.var_95_percent_1d}%</span>
            </div>
          )}
        </div>
      )}

      {/* Unified verdict from every engine */}
      <UnifiedVerdictCard exchange={selectedStock.exchange} symbol={selectedStock.symbol} horizon="5d" />

      {/* Technical Indicators, Overlays, Candlestick Chart & Oscillators */}
      {activeCandles.length === 0 && (
        <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 text-[11px] text-slate-400">
          Genuine chart history for {selectedStock.symbol} is not available right now. No synthetic candles are shown.
        </div>
      )}
      <TechnicalIndicatorsPanel stock={selectedStock} candles={activeCandles} />

      {/* Fundamentals & Financial Ratios */}
      <FundamentalsGrid stock={selectedStock} />
    </div>
  );
}
