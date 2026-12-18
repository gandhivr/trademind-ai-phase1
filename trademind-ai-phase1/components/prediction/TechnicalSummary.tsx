'use client';

import React from "react";
import { PredictionData } from "@/types/prediction";
import { TechnicalIndicator } from "@/components/common/TechnicalIndicator";
import { formatINR } from "@/lib/formatters";
import { Sliders, Gauge } from "lucide-react";

interface TechnicalSummaryProps {
  prediction: PredictionData;
}

export function TechnicalSummary({ prediction }: TechnicalSummaryProps) {
  const { indicators } = prediction;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sliders size={16} className="text-blue-400" />
          <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Multi-Indicator Technical Alignment
          </h3>
        </div>
        <span className="text-[11px] font-mono text-slate-400">
          Daily Timeframe Algorithmic Stance
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-4 gap-3">
        {/* RSI */}
        <TechnicalIndicator
          name="RSI (14)"
          value={indicators.rsi.value.toFixed(1)}
          subValue="Momentum Zone"
          status={indicators.rsi.signal}
          description="Oscillator indicates healthy expansion without exhaustion."
        />

        {/* MACD */}
        <TechnicalIndicator
          name="MACD (12, 26, 9)"
          value={`+${indicators.macd.histogram}`}
          subValue={`Line: ${indicators.macd.value} / Signal: ${indicators.macd.signalLine}`}
          status={indicators.macd.signal}
          description="Histogram is positive with upward expanding divergence."
        />

        {/* 20 EMA */}
        <TechnicalIndicator
          name="20 EMA (Short-Term)"
          value={formatINR(indicators.ema20.value, { decimals: 0 })}
          subValue={`Position: ${indicators.ema20.position}`}
          status="Bullish"
          description="Price is trading above 20 EMA dynamic trend guide."
        />

        {/* 50 EMA */}
        <TechnicalIndicator
          name="50 EMA (Medium-Term)"
          value={formatINR(indicators.ema50.value, { decimals: 0 })}
          subValue={`Position: ${indicators.ema50.position}`}
          status="Bullish"
          description="Golden support baseline holding on weekly tests."
        />

        {/* 200 EMA */}
        <TechnicalIndicator
          name="200 EMA (Long-Term)"
          value={formatINR(indicators.ema200.value, { decimals: 0 })}
          subValue={`Position: ${indicators.ema200.position}`}
          status="Bullish"
          description="Structural macro bull market regime confirmed."
        />

        {/* VWAP */}
        <TechnicalIndicator
          name="Volume Weighted Avg"
          value={formatINR(indicators.vwap.value, { decimals: 0 })}
          subValue={`Position: ${indicators.vwap.position}`}
          status="Bullish"
          description="Buyers dominating above benchmark intraday average."
        />

        {/* Bollinger Bands */}
        <TechnicalIndicator
          name="Bollinger Bands (20,2)"
          value={indicators.bollinger.stance}
          subValue={`Bandwidth: ₹${indicators.bollinger.lower} - ₹${indicators.bollinger.upper}`}
          status="Neutral"
          description="Volatility expansion underway following band squeeze."
        />

        {/* ADX */}
        <TechnicalIndicator
          name="ADX Trend Strength"
          value={indicators.adx.value.toFixed(1)}
          subValue={indicators.adx.trendStrength}
          status="Bullish"
          description="Strong directional index value above 25."
        />
      </div>
    </div>
  );
}
