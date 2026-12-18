'use client';

import React, { useState, useMemo, useEffect } from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { getStockPrediction } from "@/lib/mock-stocks-data";
import { PredictionHeader } from "@/components/prediction/PredictionHeader";
import { PredictionOverview } from "@/components/prediction/PredictionOverview";
import { AIExplanationCard } from "@/components/prediction/AIExplanationCard";
import { LiveTechnicalSummary } from "@/components/prediction/LiveTechnicalSummary";
import { RiskRewardCard } from "@/components/common/RiskRewardCard";
import { CandlestickChart } from "@/components/common/CandlestickChart";
import { OrderModal } from "@/components/portfolio/OrderModal";
import { PredictionHorizon } from "@/types/prediction";
import ReliabilityNotice from "@/components/prediction/ReliabilityNotice";
import { CandleData, DataStatus, Stock } from "@/types/stock";
import { ShieldAlert, ShoppingCart, Sparkles, TrendingUp, Info } from "lucide-react";
import { getHistoricalCandles, overlayLiveCandle } from "@/services/marketService";
import { useLiveSelectedStock } from "@/lib/useLiveSelectedStock";
import { getStockAnalysis, StockAnalysisData } from "@/services/aiService";
import { ModelValidationComparison } from "@/components/prediction/ModelValidationComparison";
import { UnifiedVerdictCard } from "@/components/prediction/UnifiedVerdictCard";

export default function PredictionStudioPage() {
  const { selectedStock, setSelectedStock, horizon, setHorizon } = useMarketStore();
  const [selectedTimeframe, setSelectedTimeframe] = useState("1D");
  const [isOrderModalOpen, setIsOrderModalOpen] = useState(false);
  const [apiCandles, setApiCandles] = useState<CandleData[]>([]);
  const [dataStatus, setDataStatus] = useState<DataStatus>("UNAVAILABLE");
  const [aiAnalysis, setAiAnalysis] = useState<StockAnalysisData | null>(null);
  // Keep the selected stock on the live exchange price (every agent tick).
  const liveQuote = useLiveSelectedStock();

  // Fetch genuine market quotes, historical candles, and AI analysis
  useEffect(() => {
    let active = true;
    // Never show the previous stock's candles / AI levels against a newly selected symbol.
    setApiCandles([]);
    setAiAnalysis(null);
    setDataStatus("UNAVAILABLE");

    async function loadData() {
      const intervalMap: Record<string, string> = {
        "1D": "1d",
        "1W": "1w",
        "1M": "1M",
        "5m": "5m",
        "15m": "15m",
        "1h": "1h",
      };
      const interval = intervalMap[selectedTimeframe] || "1d";

      const horizonMap: Record<string, string> = {
        intraday: "1d",
        swing: "5d",
        positional: "10d",
        longterm: "20d",
      };
      const aiHorizon = horizonMap[horizon] || "5d";

      // Live price: streamed continuously by the Live Price Agent (useLiveSelectedStock below),
      // not fetched once and frozen as before.

      // Concurrently fetch historical candles & AI model analysis
      const [candlesRes, analysisRes] = await Promise.allSettled([
        getHistoricalCandles(selectedStock.exchange, selectedStock.symbol, interval),
        getStockAnalysis(selectedStock.exchange, selectedStock.symbol, aiHorizon),
      ]);
      if (!active) return;

      if (analysisRes.status === "fulfilled" && analysisRes.value) {
        setAiAnalysis(analysisRes.value);
      }
      // Keep REAL candles (they used to be wiped and replaced by random ones right here).
      if (candlesRes.status === "fulfilled" && candlesRes.value.candles.length > 0) {
        setApiCandles(candlesRes.value.candles);
        setDataStatus(candlesRes.value.dataStatus || "HISTORICAL");
      } else {
        setDataStatus("UNAVAILABLE");
      }
    }

    loadData().catch((err) => console.debug("Failed to load prediction data", err));
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedStock.symbol, selectedStock.exchange, selectedTimeframe, horizon]);

  // Generate dynamic prediction model for selected stock & horizon, merging Phase 5 backend AI
  const prediction = useMemo(() => {
    // Use the best real price available: live quote, else the backend's current price.
    const realPrice =
      selectedStock.ltp > 0 ? selectedStock.ltp : aiAnalysis?.current_price && aiAnalysis.current_price > 0 ? aiAnalysis.current_price : 0;
    const base = getStockPrediction({ ...selectedStock, ltp: realPrice }, horizon);
    if (!aiAnalysis || !aiAnalysis.prediction) return base;

    const p = aiAnalysis.prediction;
    const r = aiAnalysis.risk;
    const exp = aiAnalysis.explainability;

    return {
      ...base,
      forecastRange: {
        low: p.target_range.low,
        high: p.target_range.high,
        target: Math.round(((p.target_range.low + p.target_range.high) / 2) * 100) / 100,
        median: realPrice,
      },
      probabilities: {
        up: Math.round(p.probabilities.up * 100),
        down: Math.round(p.probabilities.down * 100),
        neutral: Math.round(p.probabilities.sideways * 100),
      },
      confidenceScore: Math.round(p.confidence * 100),
      modelVersion: "StackingConsensusModel-v5.1 (OOF Calibrated Meta-Learner)",
      signal: p.direction === "UP" ? ("Bullish" as const) : p.direction === "DOWN" ? ("Bearish" as const) : ("Neutral" as const),
      levels: {
        ...base.levels,
        stopLoss: r?.suggested_stop_loss ? Math.round(r.suggested_stop_loss * 100) / 100 : base.levels.stopLoss,
        target1: r?.target_1 ? Math.round(r.target_1 * 100) / 100 : base.levels.target1,
        target2: r?.target_2 ? Math.round(r.target_2 * 100) / 100 : base.levels.target2,
        riskRewardRatio: r?.risk_reward_ratio ? `${r.risk_reward_ratio}:1` : base.levels.riskRewardRatio,
      },
      explanation: {
        summary: exp?.reasoning || base.explanation.summary,
        catalysts: exp?.positive_factors && exp.positive_factors.length > 0 ? exp.positive_factors : base.explanation.catalysts,
        technicalContext: `Regime: ${aiAnalysis.regime?.regime || 'NORMAL'} | Trend: ${aiAnalysis.regime?.trend_direction || 'NEUTRAL'} | Volatility: ${aiAnalysis.regime?.volatility_state || 'NORMAL'}`,
        volatilityRegime: aiAnalysis.regime?.regime || base.explanation.volatilityRegime,
        risks: exp?.negative_factors && exp.negative_factors.length > 0 ? exp.negative_factors : base.explanation.risks,
      },
    };
  }, [selectedStock, horizon, aiAnalysis]);

  // Forecast sections are only shown when they come from real model output and a real price.
  // Otherwise the page would fall back to hardcoded demo numbers (or ₹0 / NaN).
  const hasRealForecast =
    !!aiAnalysis?.prediction &&
    Number.isFinite(prediction.currentPrice) &&
    prediction.currentPrice > 0 &&
    Number.isFinite(prediction.forecastRange.low) &&
    Number.isFinite(prediction.forecastRange.high);
  const unavailableMessage =
    aiAnalysis?.message ||
    (aiAnalysis
      ? `AI forecast is ${aiAnalysis.status.toLowerCase().replace("_", " ")} for this stock and horizon.`
      : "Waiting for live price and AI model output. If this does not load, the backend may be offline or waking up.");

  // No synthetic fallback candles: an empty chart is shown when genuine history is unavailable.
  // Today's daily bar follows the live price tick by tick.
  const activeCandles = useMemo(() => overlayLiveCandle(apiCandles, liveQuote), [apiCandles, liveQuote]);

  return (
    <div className="space-y-6">
      {/* Top Disclaimer Banner */}
      <div className="flex items-start sm:items-center gap-3 p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/25 text-amber-300 text-xs leading-relaxed">
        <ShieldAlert size={18} className="text-amber-400 shrink-0 mt-0.5 sm:mt-0" />
        <div className="flex-1">
          <strong className="text-amber-200">Phase 4 Market Data Transparency Notice:</strong> All forecasts, target zones, win-rates and signals are illustrative quantitative prototypes. Market price bars distinguish between live exchange data, historical candles, and synthetic prototypes.
        </div>
      </div>

      {/* Honest reliability notice from the model itself */}
      {aiAnalysis && aiAnalysis.status !== "AVAILABLE" && aiAnalysis.prediction && (
        <div className="flex items-start gap-3 p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/25 text-rose-200 text-xs leading-relaxed">
          <ShieldAlert size={18} className="text-rose-400 shrink-0 mt-0.5" />
          <div>
            <strong className="text-rose-100">Low model reliability ({aiAnalysis.status.replace(/_/g, " ").toLowerCase()}).</strong>{" "}
            The model is not confident in this forecast, so treat it as research only and do not trade on it alone.
          </div>
        </div>
      )}

      {/* Stock Selection & Horizon Header */}
      <PredictionHeader
        stock={selectedStock}
        prediction={prediction}
        isRealForecast={hasRealForecast}
        onStockChange={(stock: Stock) => setSelectedStock(stock)}
        onHorizonChange={(h: PredictionHorizon) => setHorizon(h)}
      />

      {/* ONE decision from every engine: AI model, charts, history, backtest, news, market */}
      <UnifiedVerdictCard
        exchange={selectedStock.exchange}
        symbol={selectedStock.symbol}
        horizon={
          ({ intraday: "1d", swing: "5d", positional: "10d", longterm: "20d" } as Record<string, string>)[horizon] || "5d"
        }
      />

      {hasRealForecast && (
        <ReliabilityNotice
          horizon={({ intraday: "1d", swing: "5d", positional: "10d", longterm: "20d" } as Record<string, string>)[horizon] || "5d"}
          confidencePct={prediction.confidenceScore}
          signal={prediction.signal}
        />
      )}

      {hasRealForecast ? (
        <PredictionOverview prediction={prediction} />
      ) : (
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 flex items-start gap-3 text-xs text-slate-400">
          <Info size={18} className="text-amber-400 shrink-0 mt-0.5" />
          <div>
            <strong className="text-slate-200 block mb-0.5">Forecast unavailable for {selectedStock.symbol}</strong>
            {unavailableMessage}
          </div>
        </div>
      )}

      {/* Main Interactive Candlestick Chart with AI Overlays */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2 sm:gap-3">
            <div className="flex items-center gap-2">
              <TrendingUp size={16} className="text-blue-400" />
              <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
                Interactive Candlestick Engine & Prediction Levels
              </h3>
            </div>
            {/* Explicit Data Status & Candle Count Pills */}
            <div className="flex items-center gap-1.5">
              <span
                className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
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
              <span className="text-[10px] font-mono px-2 py-0.5 rounded border bg-slate-800 text-slate-300 border-slate-700">
                BARS: {aiAnalysis?.candle_count || activeCandles.length}
              </span>
            </div>
          </div>

          {/* Quick Paper Trade Trigger */}
          <button
            onClick={() => setIsOrderModalOpen(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold shadow-md shadow-emerald-600/20 transition-all cursor-pointer"
          >
            <ShoppingCart size={14} />
            <span>Place Paper Trade</span>
          </button>
        </div>

        <CandlestickChart
          candles={activeCandles}
          levels={prediction.levels}
          height={480}
          showVolume={true}
          showLevels={hasRealForecast}
          selectedTimeframe={selectedTimeframe}
          onTimeframeChange={(tf) => setSelectedTimeframe(tf)}
        />
      </div>

      {hasRealForecast && (
        <>
          {/* Execution Target Zones & Risk-Reward Ratio */}
          <RiskRewardCard
            currentPrice={prediction.currentPrice}
            entryZone={prediction.levels.entryZone}
            stopLoss={prediction.levels.stopLoss}
            target1={prediction.levels.target1}
            target2={prediction.levels.target2}
            target3={prediction.levels.target3}
            riskRewardRatio={prediction.levels.riskRewardRatio}
          />

          {/* Real indicator values from the backend (not demo numbers) */}
          <LiveTechnicalSummary indicators={aiAnalysis?.indicators} price={prediction.currentPrice} />

          {/* AI Deep Factor Explanation */}
          <AIExplanationCard prediction={prediction} />
        </>
      )}

      {/* Phase 5.1 Walk-Forward Multi-Model Validation & Calibration Engine */}
      <ModelValidationComparison
        exchange={selectedStock.exchange}
        symbol={selectedStock.symbol}
        horizon={
          {
            intraday: "1d",
            swing: "5d",
            positional: "10d",
            longterm: "20d",
          }[horizon] || "5d"
        }
        prediction={aiAnalysis?.prediction}
      />

      {/* Paper Order Modal */}
      <OrderModal
        isOpen={isOrderModalOpen}
        onClose={() => setIsOrderModalOpen(false)}
        stock={selectedStock}
      />
    </div>
  );
}
