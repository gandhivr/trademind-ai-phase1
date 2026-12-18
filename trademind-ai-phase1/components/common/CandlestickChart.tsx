'use client';

import React from "react";
import dynamic from "next/dynamic";
import { CandleData } from "@/types/stock";

const DynamicTVChart = dynamic(
  () =>
    import("@/components/charts/TradingViewLightweightChart").then(
      (mod) => mod.TradingViewLightweightChart
    ),
  {
    ssr: false,
    loading: () => (
      <div className="w-full h-[400px] rounded-xl bg-[#080E1B] border border-slate-800 flex items-center justify-center text-slate-500 font-mono text-xs">
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full border-2 border-blue-500 border-t-transparent animate-spin" />
          <span>Initializing TradingView Lightweight Charts Engine...</span>
        </div>
      </div>
    ),
  }
);

interface CandlestickChartProps {
  candles: CandleData[];
  levels?: {
    entryZone?: [number, number];
    stopLoss?: number;
    target1?: number;
    target2?: number;
    target3?: number;
  };
  height?: number;
  showVolume?: boolean;
  showLevels?: boolean;
  onTimeframeChange?: (tf: string) => void;
  selectedTimeframe?: string;
  className?: string;
}

export function CandlestickChart(props: CandlestickChartProps) {
  return <DynamicTVChart {...props} />;
}
