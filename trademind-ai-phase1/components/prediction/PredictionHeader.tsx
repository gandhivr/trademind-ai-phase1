'use client';

import React from "react";
import { Stock } from "@/types/stock";
import { PredictionData, PredictionHorizon } from "@/types/prediction";
import { useMarketStore } from "@/store/useMarketStore";
import { mockStocks } from "@/lib/mock-stocks-data";
import { StockSearch } from "@/components/common/StockSearch";
import { getStocksByIsin, withoutPrice } from "@/services/stockService";
import { LivePriceBadge } from "@/components/common/LivePriceBadge";
import { Badge } from "@/components/common/Badge";
import { Tabs } from "@/components/common/Tabs";
import { formatINR, formatPrice, formatPercent } from "@/lib/formatters";
import { BrainCircuit, Sparkles, ShieldCheck, ArrowUpRight, ArrowDownRight, Clock } from "lucide-react";
import { cn } from "@/lib/utils";

interface PredictionHeaderProps {
  stock: Stock;
  prediction: PredictionData;
  /** True only when the forecast comes from real model output (not demo data). */
  isRealForecast?: boolean;
  onStockChange: (stock: Stock) => void;
  onHorizonChange: (horizon: PredictionHorizon) => void;
}

export function PredictionHeader({
  stock,
  prediction,
  isRealForecast = false,
  onStockChange,
  onHorizonChange,
}: PredictionHeaderProps) {
  const { exchange, setExchange } = useMarketStore();
  const currentExchange = stock.exchange || exchange;
  const isUp = stock.isPositive;
  const isBull = prediction.signal === "Bullish";
  const isBear = prediction.signal === "Bearish";

  async function handleExchangeToggle(newExchange: "NSE" | "BSE") {
    setExchange(newExchange);
    if (stock.exchange === newExchange) return;

    if (stock.isin) {
      const listings = await getStocksByIsin(stock.isin);
      const match = listings.find((s) => s.exchange === newExchange);
      if (match) {
        onStockChange(match);
        return;
      }
    }
    onStockChange({
      ...stock,
      exchange: newExchange,
    });
  }

  const horizonTabs = [
    { id: "intraday", label: "Intraday (1D)" },
    { id: "swing", label: "Swing (5-15D)" },
    { id: "positional", label: "Positional (1-3M)" },
    { id: "longterm", label: "Long Term (6-12M)" },
  ];

  return (
    <div className="space-y-4">
      {/* Top Search & Exchange Row */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 p-4 rounded-2xl bg-[#090F1C] border border-slate-800/80">
        <div className="w-full lg:w-96">
          <StockSearch onSelect={onStockChange} placeholder="Search stock for AI prediction..." />
        </div>

        {/* Quick Stock Chips */}
        <div className="flex items-center gap-1.5 overflow-x-auto py-1">
          <span className="text-[11px] font-mono text-slate-400 shrink-0">Popular:</span>
          {mockStocks.slice(0, 7).map((s) => (
            <button
              key={s.symbol}
              // Name/sector only - the sample list's built-in price must never be shown;
              // the Live Price Agent fills in the real price within moments.
              onClick={() => onStockChange(withoutPrice(s))}
              className={cn(
                "px-2.5 py-1 rounded-md text-xs font-mono font-medium transition-colors cursor-pointer shrink-0",
                stock.symbol === s.symbol
                  ? "bg-blue-600 text-white font-bold"
                  : "bg-slate-800/50 text-slate-300 hover:bg-slate-800"
              )}
            >
              {s.symbol}
            </button>
          ))}
        </div>

        {/* NSE/BSE toggle */}
        <div className="flex items-center self-start lg:self-auto p-0.5 rounded-lg bg-[#060A14] border border-slate-800">
          <button
            onClick={() => handleExchangeToggle("NSE")}
            className={cn(
              "px-3 py-1 rounded text-xs font-mono font-bold transition-all",
              currentExchange === "NSE" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-slate-200"
            )}
          >
            NSE
          </button>
          <button
            onClick={() => handleExchangeToggle("BSE")}
            className={cn(
              "px-3 py-1 rounded text-xs font-mono font-bold transition-all",
              currentExchange === "BSE" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-slate-200"
            )}
          >
            BSE
          </button>
        </div>
      </div>

      {/* Stock Quote Header & Model Metadata */}
      <div className="p-5 rounded-2xl bg-[#0A101D] border border-slate-800/80 shadow-md">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-slate-800/70">
          {/* Stock Identity */}
          <div className="flex items-center gap-3.5">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-blue-600/30 to-indigo-600/20 border border-blue-500/30 flex items-center justify-center font-extrabold text-base text-blue-300">
              {stock.symbol.slice(0, 2)}
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-xl sm:text-2xl font-extrabold text-slate-100 tracking-tight">
                  {stock.symbol}
                </h1>
                <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                  {currentExchange} · {stock.sector}
                </span>
                {isRealForecast && (
                  <>
                <Badge
                  variant={isBull ? "bullish" : isBear ? "bearish" : "neutral"}
                  size="md"
                >
                  <Sparkles size={12} />
                  <span>{prediction.signal} Signal</span>
                </Badge>
                <Badge
                  variant={
                    prediction.riskClassification === "Low"
                      ? "risk-low"
                      : prediction.riskClassification === "Medium"
                      ? "risk-med"
                      : "risk-high"
                  }
                  size="md"
                >
                  {prediction.riskClassification} Risk
                </Badge>
                  </>
                )}
              </div>
              <span className="text-xs text-slate-400 mt-0.5 block">{stock.name}</span>
            </div>
          </div>

          {/* Current LTP */}
          <div className="text-left lg:text-right">
            <div className="flex items-center lg:justify-end gap-2">
              <LivePriceBadge status={stock.priceStatus} timestamp={stock.priceTimestamp} />
              <span className="text-2xl sm:text-3xl font-extrabold font-mono text-slate-100">
                {formatPrice(stock.ltp)}
              </span>
            </div>
            <div
              className={cn(
                "flex items-center lg:justify-end gap-1 text-xs font-mono font-semibold mt-0.5",
                isUp ? "text-emerald-400" : "text-rose-400"
              )}
            >
              {isUp ? <ArrowUpRight size={15} /> : <ArrowDownRight size={15} />}
              <span>
                {isUp ? "+" : ""}
                {stock.change.toFixed(2)} ({formatPercent(stock.changePercent)})
              </span>
            </div>
          </div>
        </div>

        {/* Prediction Horizon Selector Bar & Model Metrics */}
        <div className="pt-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono uppercase tracking-wider text-slate-400">
              Prediction Horizon:
            </span>
            <Tabs
              tabs={horizonTabs}
              activeTab={prediction.horizon}
              onChange={(tabId) => onHorizonChange(tabId as PredictionHorizon)}
              size="sm"
            />
          </div>

          {/* Model Confidence & Version */}
          <div className="flex items-center gap-3 text-xs font-mono flex-wrap">
            {isRealForecast && (
              <>
            <div className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-[#070D18] border border-slate-800">
              <span className="text-slate-400">AI Confidence:</span>
              <strong className="text-emerald-400 font-bold">{prediction.confidenceScore}%</strong>
            </div>

            <div className="hidden sm:flex items-center gap-1.5 px-3 py-1 rounded-lg bg-[#070D18] border border-slate-800 text-slate-400 text-[11px]">
              <span>Model:</span>
              <span className="text-blue-300 font-semibold truncate max-w-[200px]">
                {prediction.modelVersion}
              </span>
            </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
