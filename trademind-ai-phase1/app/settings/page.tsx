'use client';

import React, { useState } from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { Settings, ShieldCheck, RefreshCw, CheckCircle2, Moon, Sliders, Bell } from "lucide-react";
import { cn } from "@/lib/utils";

export default function SettingsPage() {
  const { exchange, setExchange, resetPaperAccount } = useMarketStore();
  const [riskTolerance, setRiskTolerance] = useState<"Conservative" | "Moderate" | "Aggressive">("Moderate");
  const [defaultTimeframe, setDefaultTimeframe] = useState("1D");
  const [notificationsEnabled, setNotificationsEnabled] = useState(true);
  const [saved, setSaved] = useState(false);

  function handleSave() {
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  }

  return (
    <div className="space-y-6 max-w-4xl">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 text-xs font-mono text-blue-400 uppercase tracking-widest mb-1">
          <Settings size={14} />
          <span>TERMINAL CONFIGURATION</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Settings & Preferences</h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Customize your trading desk layout, default exchange, and risk parameters.
        </p>
      </div>

      {/* Settings Grid */}
      <div className="space-y-4">
        {/* Exchange Preference */}
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-100">Default Exchange</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Select primary market routing for quotes and execution simulations.
            </p>
          </div>

          <div className="flex items-center p-1 rounded-lg bg-[#060A14] border border-slate-800">
            <button
              onClick={() => setExchange("NSE")}
              className={cn(
                "px-4 py-1.5 rounded text-xs font-mono font-bold transition-all",
                exchange === "NSE" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-slate-200"
              )}
            >
              NSE (National)
            </button>
            <button
              onClick={() => setExchange("BSE")}
              className={cn(
                "px-4 py-1.5 rounded text-xs font-mono font-bold transition-all",
                exchange === "BSE" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-slate-200"
              )}
            >
              BSE (Bombay)
            </button>
          </div>
        </div>

        {/* Risk Tolerance */}
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-100">Risk Profile Filter</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Tunes AI prediction confidence thresholds and stop-loss width.
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            {(["Conservative", "Moderate", "Aggressive"] as const).map((r) => (
              <button
                key={r}
                onClick={() => setRiskTolerance(r)}
                className={cn(
                  "px-3 py-1.5 rounded-lg text-xs font-medium transition-colors border",
                  riskTolerance === r
                    ? "bg-blue-600 text-white font-bold border-blue-500"
                    : "bg-slate-800/40 text-slate-400 border-slate-800 hover:text-slate-200"
                )}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        {/* Default Chart Timeframe */}
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-100">Default Chart Resolution</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Initial timeframe applied when opening charts in Analysis and Studio.
            </p>
          </div>

          <div className="flex items-center gap-1.5">
            {["5m", "15m", "1h", "1D", "1W"].map((tf) => (
              <button
                key={tf}
                onClick={() => setDefaultTimeframe(tf)}
                className={cn(
                  "px-3 py-1.5 rounded-lg text-xs font-mono font-medium transition-colors border",
                  defaultTimeframe === tf
                    ? "bg-blue-600 text-white font-bold border-blue-500"
                    : "bg-slate-800/40 text-slate-400 border-slate-800 hover:text-slate-200"
                )}
              >
                {tf}
              </button>
            ))}
          </div>
        </div>

        {/* Real-time Alerts */}
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-slate-100">In-Terminal Signal Alerts</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Receive popover alerts when high relative volume or breakout conditions trigger.
            </p>
          </div>

          <button
            onClick={() => setNotificationsEnabled(!notificationsEnabled)}
            className={cn(
              "px-3.5 py-1.5 rounded-lg text-xs font-medium transition-colors border",
              notificationsEnabled
                ? "bg-emerald-500/20 text-emerald-400 border-emerald-500/30 font-bold"
                : "bg-slate-800/40 text-slate-400 border-slate-800"
            )}
          >
            {notificationsEnabled ? "Enabled" : "Muted"}
          </button>
        </div>

        {/* Virtual Account Reset */}
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-rose-400">Reset Paper Capital</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Reset virtual balance back to ₹10,00,000 and close all open positions.
            </p>
          </div>

          <button
            onClick={() => {
              resetPaperAccount();
              alert("Paper trading account reset to ₹10,00,000 INR.");
            }}
            className="px-3.5 py-2 rounded-lg bg-rose-500/10 hover:bg-rose-600 text-rose-400 hover:text-white border border-rose-500/20 text-xs font-semibold transition-all self-start sm:self-auto cursor-pointer"
          >
            Reset to ₹10,00,000
          </button>
        </div>
      </div>

      {/* Save Button */}
      <div className="flex items-center justify-end gap-3 pt-3">
        {saved && (
          <span className="flex items-center gap-1.5 text-xs text-emerald-400 font-medium">
            <CheckCircle2 size={15} />
            <span>Preferences saved successfully</span>
          </span>
        )}
        <button
          onClick={handleSave}
          className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-lg shadow-blue-600/25 transition-all cursor-pointer"
        >
          Save Configuration
        </button>
      </div>
    </div>
  );
}
