'use client';

import React, { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowUpRight, ArrowDownRight, Layers, Maximize2 } from "lucide-react";
import { formatINR, formatPercent } from "@/lib/formatters";
import { cn } from "@/lib/utils";

// Multi-period synthetic benchmark data
const timeSeriesData: Record<string, { time: string; value: number; volume: number }[]> = {
  "1D": [
    { time: "09:15", value: 24650, volume: 140000 },
    { time: "09:45", value: 24685, volume: 185000 },
    { time: "10:15", value: 24670, volume: 160000 },
    { time: "10:45", value: 24715, volume: 210000 },
    { time: "11:15", value: 24705, volume: 175000 },
    { time: "11:45", value: 24748, volume: 230000 },
    { time: "12:15", value: 24735, volume: 190000 },
    { time: "12:45", value: 24765, volume: 220000 },
    { time: "13:15", value: 24750, volume: 205000 },
    { time: "13:45", value: 24792, volume: 280000 },
    { time: "14:15", value: 24780, volume: 260000 },
    { time: "14:45", value: 24805, volume: 320000 },
    { time: "15:15", value: 24818, volume: 390000 },
    { time: "15:30", value: 24812, volume: 410000 },
  ],
  "1W": [
    { time: "Mon", value: 24420, volume: 820000 },
    { time: "Tue", value: 24510, volume: 890000 },
    { time: "Wed", value: 24480, volume: 910000 },
    { time: "Thu", value: 24650, volume: 1040000 },
    { time: "Fri", value: 24812, volume: 1250000 },
  ],
  "1M": [
    { time: "Week 1", value: 24100, volume: 4200000 },
    { time: "Week 2", value: 24350, volume: 4600000 },
    { time: "Week 3", value: 24490, volume: 4800000 },
    { time: "Week 4", value: 24812, volume: 5400000 },
  ],
  "3M": [
    { time: "Sep", value: 23800, volume: 18000000 },
    { time: "Oct", value: 24250, volume: 19500000 },
    { time: "Nov", value: 24812, volume: 22000000 },
  ],
  "6M": [
    { time: "Jun", value: 23200, volume: 36000000 },
    { time: "Jul", value: 23900, volume: 38000000 },
    { time: "Aug", value: 24150, volume: 39500000 },
    { time: "Sep", value: 23800, volume: 41000000 },
    { time: "Oct", value: 24250, volume: 42500000 },
    { time: "Nov", value: 24812, volume: 45000000 },
  ],
  "1Y": [
    { time: "Nov 25", value: 21850, volume: 72000000 },
    { time: "Feb 26", value: 22600, volume: 78000000 },
    { time: "May 26", value: 23150, volume: 81000000 },
    { time: "Aug 26", value: 24100, volume: 85000000 },
    { time: "Nov 26", value: 24812, volume: 92000000 },
  ],
};

export function MarketChart() {
  const [period, setPeriod] = useState<"1D" | "1W" | "1M" | "3M" | "6M" | "1Y">("1D");
  const [selectedBenchmark, setSelectedBenchmark] = useState("NIFTY 50");

  const data = timeSeriesData[period] || timeSeriesData["1D"];
  const startVal = data[0]?.value ?? 24650;
  const currentVal = data[data.length - 1]?.value ?? 24812.35;
  const changePts = currentVal - startVal;
  const changePct = (changePts / startVal) * 100;
  const isUp = changePts >= 0;

  const periods: ("1D" | "1W" | "1M" | "3M" | "6M" | "1Y")[] = [
    "1D",
    "1W",
    "1M",
    "3M",
    "6M",
    "1Y",
  ];

  return (
    <div className="p-4 sm:p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col justify-between">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-800/60">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-base font-bold text-slate-100">{selectedBenchmark}</h3>
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
              PRIMARY BENCHMARK
            </span>
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              FEED: LIVE BENCHMARK
            </span>
          </div>
          <span className="text-[11px] text-slate-400">
            National Stock Exchange of India (NSE)
          </span>
        </div>

        {/* Time filters */}
        <div className="flex items-center gap-1 bg-[#060A14] p-1 rounded-lg border border-slate-800">
          {periods.map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className={cn(
                "px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors cursor-pointer",
                period === p
                  ? "bg-blue-600 text-white shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              )}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {/* Price Snapshot */}
      <div className="my-3 flex items-baseline justify-between">
        <div>
          <div className="flex items-baseline gap-2">
            <span className="text-2xl sm:text-3xl font-extrabold font-mono text-slate-100">
              {currentVal.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </span>
            <div
              className={cn(
                "flex items-center gap-0.5 text-xs sm:text-sm font-mono font-semibold",
                isUp ? "text-emerald-400" : "text-rose-400"
              )}
            >
              {isUp ? <ArrowUpRight size={16} /> : <ArrowDownRight size={16} />}
              <span>
                {isUp ? "+" : ""}
                {changePts.toFixed(2)} ({formatPercent(changePct)})
              </span>
            </div>
          </div>
          <span className="text-[11px] text-slate-400">
            Selected Horizon: <strong className="text-slate-300">{period}</strong>
          </span>
        </div>

        <div className="hidden sm:flex items-center gap-3 text-right text-[11px] font-mono text-slate-400">
          <div>
            <span className="block text-[10px] text-slate-400">DAY HIGH</span>
            <span className="text-slate-200 font-semibold">24,864.20</span>
          </div>
          <div className="border-l border-slate-800 pl-3">
            <span className="block text-[10px] text-slate-400">DAY LOW</span>
            <span className="text-slate-200 font-semibold">24,650.10</span>
          </div>
        </div>
      </div>

      {/* Chart Canvas */}
      <div className="h-64 sm:h-72 w-full mt-2">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
            <defs>
              <linearGradient id="marketAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#3B82F6" stopOpacity={0.35} />
                <stop offset="90%" stopColor="#3B82F6" stopOpacity={0.0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="#162033" strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="time"
              tick={{ fill: "#64748B", fontSize: 11 }}
              axisLine={{ stroke: "#1E293B" }}
              tickLine={false}
            />
            <YAxis
              domain={["dataMin - 40", "dataMax + 40"]}
              tick={{ fill: "#64748B", fontSize: 11 }}
              axisLine={{ stroke: "#1E293B" }}
              tickLine={false}
              tickFormatter={(val) => `${(val / 1000).toFixed(2)}k`}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "#0B1220",
                borderColor: "#1E293B",
                borderRadius: "10px",
                color: "#E2E8F0",
                fontSize: "12px",
                fontFamily: "monospace",
              }}
              formatter={(val: any) => [
                Number(val).toLocaleString("en-IN", { minimumFractionDigits: 2 }),
                "NIFTY 50",
              ]}
            />
            <Area
              type="monotone"
              dataKey="value"
              stroke="#3B82F6"
              strokeWidth={2.4}
              fill="url(#marketAreaGrad)"
              activeDot={{ r: 5, fill: "#60A5FA", stroke: "#0B1220", strokeWidth: 2 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between pt-3 mt-1 border-t border-slate-800/60 text-[11px] text-slate-400">
        <span>● Active Trading Session: 09:15 - 15:30 IST</span>
        <span className="font-mono">Volume: 4.82B Turnover</span>
      </div>
    </div>
  );
}
