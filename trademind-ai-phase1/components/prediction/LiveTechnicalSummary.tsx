'use client';

import React from "react";
import { TechnicalIndicator } from "@/components/common/TechnicalIndicator";
import { formatINR } from "@/lib/formatters";
import { Sliders } from "lucide-react";

type Status = "Bullish" | "Bearish" | "Neutral" | "Overbought" | "Oversold";

interface LiveTechnicalSummaryProps {
  /** `indicators` object from the backend analysis (trend / momentum / volatility / volume). */
  indicators: any;
  price: number;
}

const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** Technical indicator cards computed from REAL backend values (nothing hardcoded). */
export function LiveTechnicalSummary({ indicators, price }: LiveTechnicalSummaryProps) {
  if (!indicators) return null;
  const t = indicators.trend || {};
  const m = indicators.momentum || {};
  const v = indicators.volatility || {};
  const vol = indicators.volume || {};

  const cards: React.ComponentProps<typeof TechnicalIndicator>[] = [];

  const rsi = num(m.rsi_14);
  if (rsi !== null) {
    const status: Status = rsi >= 70 ? "Overbought" : rsi <= 30 ? "Oversold" : rsi >= 55 ? "Bullish" : rsi <= 45 ? "Bearish" : "Neutral";
    cards.push({
      name: "RSI (14)",
      value: rsi.toFixed(1),
      subValue: rsi >= 70 ? "Overbought zone" : rsi <= 30 ? "Oversold zone" : "Normal range",
      status,
      description: "Momentum oscillator: above 70 is stretched up, below 30 is stretched down.",
    });
  }

  const macd = num(t.macd), sig = num(t.macd_signal), hist = num(t.macd_hist);
  if (macd !== null && sig !== null && hist !== null) {
    cards.push({
      name: "MACD (12, 26, 9)",
      value: `${hist >= 0 ? "+" : ""}${hist.toFixed(2)}`,
      subValue: `Line: ${macd.toFixed(2)} / Signal: ${sig.toFixed(2)}`,
      status: hist > 0 ? "Bullish" : hist < 0 ? "Bearish" : "Neutral",
      description: hist > 0 ? "MACD is above its signal line." : "MACD is below its signal line.",
    });
  }

  const emas: [string, string][] = [["ema_20", "20 EMA (Short-Term)"], ["ema_50", "50 EMA (Medium-Term)"]];
  for (const [key, name] of emas) {
    const e = num(t[key]);
    if (e !== null && price > 0) {
      const above = price >= e;
      cards.push({
        name,
        value: formatINR(e, { decimals: 0 }),
        subValue: `Price is ${above ? "above" : "below"}`,
        status: above ? "Bullish" : "Bearish",
        description: above ? "Price is trading above this trend line." : "Price is trading below this trend line.",
      });
    }
  }

  const sma200 = num(t.sma_200);
  if (sma200 !== null && price > 0) {
    const above = price >= sma200;
    cards.push({
      name: "200 SMA (Long-Term)",
      value: formatINR(sma200, { decimals: 0 }),
      subValue: `Price is ${above ? "above" : "below"}`,
      status: above ? "Bullish" : "Bearish",
      description: "Long-term trend line often used to separate bull and bear phases.",
    });
  }

  const vwap = num(vol.vwap);
  if (vwap !== null && price > 0) {
    const above = price >= vwap;
    cards.push({
      name: vol.is_vwap_approximated ? "VWAP (approx., daily)" : "VWAP",
      value: formatINR(vwap, { decimals: 0 }),
      subValue: `Price is ${above ? "above" : "below"}`,
      status: above ? "Bullish" : "Bearish",
      description: vol.is_vwap_approximated ? "Approximated from daily bars, not true intraday VWAP." : "Volume-weighted average price.",
    });
  }

  const upper = num(v.bb_upper), lower = num(v.bb_lower), pctB = num(v.bb_pct_b);
  if (upper !== null && lower !== null) {
    const stance = pctB !== null ? (pctB >= 0.95 ? "Near upper band" : pctB <= 0.05 ? "Near lower band" : "Inside bands") : "Inside bands";
    cards.push({
      name: "Bollinger Bands (20,2)",
      value: stance,
      subValue: `Range: ₹${lower.toFixed(0)} - ₹${upper.toFixed(0)}`,
      status: "Neutral",
      description: "Price position inside its recent volatility envelope.",
    });
  }

  const adx = num(t.adx);
  if (adx !== null) {
    const di = num(t.plus_di) !== null && num(t.minus_di) !== null ? (t.plus_di as number) - (t.minus_di as number) : 0;
    cards.push({
      name: "ADX Trend Strength",
      value: adx.toFixed(1),
      subValue: adx >= 25 ? "Strong trend" : adx >= 20 ? "Moderate trend" : "Weak / no trend",
      status: adx < 20 ? "Neutral" : di > 0 ? "Bullish" : "Bearish",
      description: "Above 25 means a strong trend; direction comes from +DI vs -DI.",
    });
  }

  if (cards.length === 0) return null;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-1">
        <div className="flex items-center gap-2">
          <Sliders size={16} className="text-blue-400" />
          <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Multi-Indicator Technical Alignment
          </h3>
        </div>
        <span className="text-[11px] font-mono text-slate-400">Live values from daily candles</span>
      </div>
      <div className="grid grid-cols-1 min-[420px]:grid-cols-2 lg:grid-cols-4 gap-3">
        {cards.map((c) => (
          <TechnicalIndicator key={c.name} {...c} />
        ))}
      </div>
    </div>
  );
}
