'use client';

import React, { useMemo, useState } from "react";
import { Stock, CandleData } from "@/types/stock";
import { CandlestickChart } from "@/components/common/CandlestickChart";
import { formatPrice } from "@/lib/formatters";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Sliders, Eye, EyeOff, Layers, Activity } from "lucide-react";
import { cn } from "@/lib/utils";

/** Wilder RSI. Returns null until enough data (period + 1 closes). */
function computeRSI(closes: number[], period = 14): Array<number | null> {
  const out: Array<number | null> = closes.map(() => null);
  if (closes.length <= period) return out;
  let gain = 0;
  let loss = 0;
  for (let i = 1; i <= period; i++) {
    const d = closes[i] - closes[i - 1];
    if (d >= 0) gain += d;
    else loss -= d;
  }
  let avgGain = gain / period;
  let avgLoss = loss / period;
  const rsiAt = () => (avgLoss === 0 ? (avgGain === 0 ? 50 : 100) : 100 - 100 / (1 + avgGain / avgLoss));
  out[period] = rsiAt();
  for (let i = period + 1; i < closes.length; i++) {
    const d = closes[i] - closes[i - 1];
    avgGain = (avgGain * (period - 1) + Math.max(d, 0)) / period;
    avgLoss = (avgLoss * (period - 1) + Math.max(-d, 0)) / period;
    out[i] = rsiAt();
  }
  return out;
}

function ema(values: Array<number | null>, period: number): Array<number | null> {
  const out: Array<number | null> = values.map(() => null);
  const k = 2 / (period + 1);
  let prev: number | null = null;
  let seed: number[] = [];
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (v === null) continue;
    if (prev === null) {
      seed.push(v);
      if (seed.length === period) {
        prev = seed.reduce((a, b) => a + b, 0) / period; // SMA seed
        out[i] = prev;
        seed = [];
      }
      continue;
    }
    prev = v * k + prev * (1 - k);
    out[i] = prev;
  }
  return out;
}

/** Standard MACD(12,26,9) on closes. */
function computeMACD(closes: number[], fast = 12, slow = 26, sig = 9) {
  const emaFast = ema(closes, fast);
  const emaSlow = ema(closes, slow);
  const macd = closes.map((_, i) =>
    emaFast[i] !== null && emaSlow[i] !== null ? (emaFast[i] as number) - (emaSlow[i] as number) : null
  );
  const signal = ema(macd, sig);
  return { macd, signal };
}

interface TechnicalIndicatorsPanelProps {
  stock: Stock;
  candles: CandleData[];
}

export function TechnicalIndicatorsPanel({ stock, candles }: TechnicalIndicatorsPanelProps) {
  const [activeOscillator, setActiveOscillator] = useState<"RSI" | "MACD">("RSI");
  const [showEMA20, setShowEMA20] = useState(true);
  const [showEMA50, setShowEMA50] = useState(true);
  const [showEMA200, setShowEMA200] = useState(true);
  const [showVWAP, setShowVWAP] = useState(true);
  const [showBB, setShowBB] = useState(false);

  // Classic floor pivots from the PREVIOUS completed session's real High/Low/Close.
  // (Previously used the stock card's values, which could be estimates.)
  const pivotBar = candles.length >= 2 ? candles[candles.length - 2] : candles[candles.length - 1];
  const pH = pivotBar?.high ?? 0;
  const pL = pivotBar?.low ?? 0;
  const pC = pivotBar?.close ?? 0;
  const hasPivot = pH > 0 && pL > 0 && pC > 0;
  const r1 = (v: number) => Math.round(v * 10) / 10;
  const P = hasPivot ? r1((pH + pL + pC) / 3) : 0;
  const R1 = hasPivot ? r1(2 * P - pL) : 0;
  const S1 = hasPivot ? r1(2 * P - pH) : 0;
  const R2 = hasPivot ? r1(P + (pH - pL)) : 0;
  const S2 = hasPivot ? r1(P - (pH - pL)) : 0;

  // Memoised so the chart isn't destroyed/re-created on every render (new object each time).
  const pivotLevels = useMemo(
    () => ({ stopLoss: S1, entryZone: [P, R1] as [number, number], target1: R1, target2: R2 }),
    [S1, P, R1, R2]
  );

  // REAL indicators computed from genuine candles (previously sine-wave placeholders).
  const { rsiData, macdData } = useMemo(() => {
    const closes = candles.map((c) => c.close);
    const rsiSeries = computeRSI(closes, 14);
    const { macd, signal } = computeMACD(closes, 12, 26, 9);
    const start = Math.max(0, candles.length - 25);
    const rsiOut: Array<{ time: string | number; rsi: number; overbought: number; oversold: number; mid: number }> = [];
    const macdOut: Array<{ time: string | number; macd: number; signal: number; hist: number }> = [];
    for (let i = start; i < candles.length; i++) {
      const rsi = rsiSeries[i];
      if (rsi !== null) {
        rsiOut.push({ time: candles[i].time, rsi: Math.round(rsi * 10) / 10, overbought: 70, oversold: 30, mid: 50 });
      }
      const m = macd[i];
      const s = signal[i];
      if (m !== null && s !== null) {
        macdOut.push({
          time: candles[i].time,
          macd: Math.round(m * 100) / 100,
          signal: Math.round(s * 100) / 100,
          hist: Math.round((m - s) * 100) / 100,
        });
      }
    }
    return { rsiData: rsiOut, macdData: macdOut };
  }, [candles]);

  return (
    <div className="space-y-4">
      {/* Chart Overlay Controls */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 flex items-center justify-between flex-wrap gap-2 text-xs">
        <div className="flex items-center gap-2">
          <Layers size={15} className="text-blue-400" />
          <span className="font-semibold text-slate-300">Indicator Overlays:</span>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap">
          <button
            onClick={() => setShowEMA20(!showEMA20)}
            className={cn(
              "px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors border",
              showEMA20
                ? "bg-blue-500/20 text-blue-400 border-blue-500/30"
                : "bg-slate-800/40 text-slate-400 border-slate-800"
            )}
          >
            EMA 20 {showEMA20 ? "✓" : ""}
          </button>
          <button
            onClick={() => setShowEMA50(!showEMA50)}
            className={cn(
              "px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors border",
              showEMA50
                ? "bg-emerald-500/20 text-emerald-400 border-emerald-500/30"
                : "bg-slate-800/40 text-slate-400 border-slate-800"
            )}
          >
            EMA 50 {showEMA50 ? "✓" : ""}
          </button>
          <button
            onClick={() => setShowEMA200(!showEMA200)}
            className={cn(
              "px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors border",
              showEMA200
                ? "bg-purple-500/20 text-purple-400 border-purple-500/30"
                : "bg-slate-800/40 text-slate-400 border-slate-800"
            )}
          >
            EMA 200 {showEMA200 ? "✓" : ""}
          </button>
          <button
            onClick={() => setShowVWAP(!showVWAP)}
            className={cn(
              "px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors border",
              showVWAP
                ? "bg-amber-500/20 text-amber-400 border-amber-500/30"
                : "bg-slate-800/40 text-slate-400 border-slate-800"
            )}
          >
            VWAP {showVWAP ? "✓" : ""}
          </button>
          <button
            onClick={() => setShowBB(!showBB)}
            className={cn(
              "px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors border",
              showBB
                ? "bg-cyan-500/20 text-cyan-400 border-cyan-500/30"
                : "bg-slate-800/40 text-slate-400 border-slate-800"
            )}
          >
            Bollinger Bands {showBB ? "✓" : ""}
          </button>
        </div>
      </div>

      {/* Main Candlestick Chart */}
      <CandlestickChart
        candles={candles}
        height={460}
        showVolume={true}
        showLevels={hasPivot}
        levels={pivotLevels}
      />

      {/* Support & Resistance Table Grid */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80">
        <div className="flex items-center justify-between pb-2 mb-3 border-b border-slate-800/60">
          <span className="text-xs font-bold text-slate-200 uppercase tracking-wider">
            Classic Standard Pivot Points (Daily)
          </span>
          <span className="text-[11px] font-mono text-slate-400">
            {hasPivot
              ? `Computed on previous session High: ₹${pH} / Low: ₹${pL} / Close: ₹${pC}`
              : "Unavailable - no genuine daily candles loaded"}
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-center font-mono text-xs">
          <div className="p-2 rounded bg-rose-500/10 border border-rose-500/20">
            <span className="text-[10px] text-rose-400 block font-sans">Support 2 (S2)</span>
            <span className="font-bold text-rose-300 mt-0.5 block">{formatPrice(S2)}</span>
          </div>
          <div className="p-2 rounded bg-rose-500/5 border border-rose-500/20">
            <span className="text-[10px] text-rose-400 block font-sans">Support 1 (S1)</span>
            <span className="font-bold text-rose-300 mt-0.5 block">{formatPrice(S1)}</span>
          </div>
          <div className="p-2 rounded bg-blue-500/10 border border-blue-500/20">
            <span className="text-[10px] text-blue-400 block font-sans">Pivot Point (P)</span>
            <span className="font-bold text-blue-300 mt-0.5 block">{formatPrice(P)}</span>
          </div>
          <div className="p-2 rounded bg-emerald-500/5 border border-emerald-500/20">
            <span className="text-[10px] text-emerald-400 block font-sans">Resistance 1 (R1)</span>
            <span className="font-bold text-emerald-300 mt-0.5 block">{formatPrice(R1)}</span>
          </div>
          <div className="p-2 rounded bg-emerald-500/10 border border-emerald-500/20">
            <span className="text-[10px] text-emerald-400 block font-sans">Resistance 2 (R2)</span>
            <span className="font-bold text-emerald-300 mt-0.5 block">{formatPrice(R2)}</span>
          </div>
        </div>
      </div>

      {/* Oscillator Sub-Panel: RSI & MACD */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80">
        <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
          <div className="flex items-center gap-2">
            <Activity size={15} className="text-blue-400" />
            <span className="text-xs font-bold text-slate-200 uppercase tracking-wider">
              Oscillators & Momentum Sub-Window
            </span>
          </div>

          <div className="flex items-center p-0.5 rounded-lg bg-[#060A14] border border-slate-800">
            <button
              onClick={() => setActiveOscillator("RSI")}
              className={cn(
                "px-3 py-1 rounded text-xs font-mono font-medium transition-colors",
                activeOscillator === "RSI"
                  ? "bg-blue-600 text-white font-bold"
                  : "text-slate-400 hover:text-slate-200"
              )}
            >
              RSI (14)
            </button>
            <button
              onClick={() => setActiveOscillator("MACD")}
              className={cn(
                "px-3 py-1 rounded text-xs font-mono font-medium transition-colors",
                activeOscillator === "MACD"
                  ? "bg-blue-600 text-white font-bold"
                  : "text-slate-400 hover:text-slate-200"
              )}
            >
              MACD (12, 26, 9)
            </button>
          </div>
        </div>

        {/* Chart Window */}
        <div className="h-44 w-full mt-3">
          {activeOscillator === "RSI" ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={rsiData} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
                <CartesianGrid stroke="#162033" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="time" tick={{ fill: "#64748B", fontSize: 10 }} axisLine={false} />
                <YAxis
                  domain={[10, 90]}
                  ticks={[30, 50, 70]}
                  tick={{ fill: "#64748B", fontSize: 10 }}
                  axisLine={false}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0B1220",
                    borderColor: "#1E293B",
                    borderRadius: "8px",
                    fontSize: "11px",
                    fontFamily: "monospace",
                  }}
                />
                <ReferenceLine y={70} stroke="#EF4444" strokeDasharray="3 3" label={{ value: "Overbought 70", fill: "#EF4444", fontSize: 10 }} />
                <ReferenceLine y={50} stroke="#475569" strokeDasharray="2 2" />
                <ReferenceLine y={30} stroke="#10B981" strokeDasharray="3 3" label={{ value: "Oversold 30", fill: "#10B981", fontSize: 10 }} />
                <Line type="monotone" dataKey="rsi" stroke="#60A5FA" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={macdData} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
                <CartesianGrid stroke="#162033" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="time" tick={{ fill: "#64748B", fontSize: 10 }} axisLine={false} />
                <YAxis tick={{ fill: "#64748B", fontSize: 10 }} axisLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0B1220",
                    borderColor: "#1E293B",
                    borderRadius: "8px",
                    fontSize: "11px",
                    fontFamily: "monospace",
                  }}
                />
                <ReferenceLine y={0} stroke="#475569" />
                <Bar dataKey="hist" fill="#3B82F6" opacity={0.6} />
                <Line type="monotone" dataKey="macd" stroke="#10B981" strokeWidth={1.8} dot={false} />
                <Line type="monotone" dataKey="signal" stroke="#F59E0B" strokeWidth={1.8} dot={false} />
              </ComposedChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  );
}
