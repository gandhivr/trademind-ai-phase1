'use client';

import React, { useState } from "react";
import { Calculator, ArrowRight, ShieldAlert, Info, CheckCircle2 } from "lucide-react";
import { formatINR } from "@/lib/formatters";
import { calculatePositionSize, PositionSizingResult } from "@/services/portfolioService";

export function PositionSizingCalculator() {
  const [availableCapital, setAvailableCapital] = useState<number>(500000);
  const [tradeDirection, setTradeDirection] = useState<"BUY" | "SELL">("BUY");
  const [entryPrice, setEntryPrice] = useState<number>(2500);
  const [stopLossPrice, setStopLossPrice] = useState<number>(2420);
  const [targetPrice, setTargetPrice] = useState<number>(2740);
  const [maxRiskPercent, setMaxRiskPercent] = useState<number>(1.0);
  const [exchange, setExchange] = useState<"NSE" | "BSE">("NSE");

  const [loading, setLoading] = useState<boolean>(false);
  const [result, setResult] = useState<PositionSizingResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleCalculate = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const res = await calculatePositionSize({
        available_capital: availableCapital,
        entry_price: entryPrice,
        stop_loss_price: stopLossPrice,
        max_risk_percent: maxRiskPercent,
        trade_direction: tradeDirection,
        target_price: targetPrice > 0 ? targetPrice : undefined,
        exchange: exchange,
      });

      if (res) {
        setResult(res);
      } else {
        setError("Calculation returned no result. Verify your inputs.");
      }
    } catch (err: any) {
      setError(err?.message || "Failed to calculate position size.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-6 rounded-2xl bg-[#090F1C] border border-slate-800/80 space-y-6">
      {/* Title */}
      <div className="flex items-center justify-between pb-4 border-b border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400 flex items-center justify-center">
            <Calculator size={18} />
          </div>
          <div>
            <h3 className="text-base font-bold text-white">Manual Position Sizing & Risk Planner</h3>
            <p className="text-xs text-slate-400">
              Calculate mathematically permissible quantities and Indian statutory fee impact before trade entry.
            </p>
          </div>
        </div>
      </div>

      {/* Form Grid */}
      <form onSubmit={handleCalculate} className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Available Capital */}
        <div>
          <label className="text-xs font-mono text-slate-400 block mb-1.5">
            Available Capital (INR)
          </label>
          <input
            type="number"
            min="1000"
            step="1000"
            value={availableCapital}
            onChange={(e) => setAvailableCapital(Number(e.target.value))}
            className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
            required
          />
        </div>

        {/* Direction */}
        <div>
          <label className="text-xs font-mono text-slate-400 block mb-1.5">
            Trade Direction
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                setTradeDirection("BUY");
                if (stopLossPrice >= entryPrice) setStopLossPrice(entryPrice * 0.95);
              }}
              className={`flex-1 py-2 rounded-xl text-xs font-bold transition-all ${
                tradeDirection === "BUY"
                  ? "bg-emerald-600 text-white shadow-lg shadow-emerald-600/20"
                  : "bg-slate-900 border border-slate-800 text-slate-400 hover:text-white"
              }`}
            >
              BUY (Long)
            </button>
            <button
              type="button"
              onClick={() => {
                setTradeDirection("SELL");
                if (stopLossPrice <= entryPrice) setStopLossPrice(entryPrice * 1.05);
              }}
              className={`flex-1 py-2 rounded-xl text-xs font-bold transition-all ${
                tradeDirection === "SELL"
                  ? "bg-rose-600 text-white shadow-lg shadow-rose-600/20"
                  : "bg-slate-900 border border-slate-800 text-slate-400 hover:text-white"
              }`}
            >
              SELL (Short)
            </button>
          </div>
        </div>

        {/* Exchange */}
        <div>
          <label className="text-xs font-mono text-slate-400 block mb-1.5">
            Exchange
          </label>
          <select
            value={exchange}
            onChange={(e) => setExchange(e.target.value as "NSE" | "BSE")}
            className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
          >
            <option value="NSE">National Stock Exchange (NSE)</option>
            <option value="BSE">Bombay Stock Exchange (BSE)</option>
          </select>
        </div>

        {/* Entry Price */}
        <div>
          <label className="text-xs font-mono text-slate-400 block mb-1.5">
            Entry Price (₹)
          </label>
          <input
            type="number"
            min="0.05"
            step="0.05"
            value={entryPrice}
            onChange={(e) => setEntryPrice(Number(e.target.value))}
            className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
            required
          />
        </div>

        {/* Stop Loss Price */}
        <div>
          <label className="text-xs font-mono text-slate-400 block mb-1.5">
            Stop-Loss Price (₹)
          </label>
          <input
            type="number"
            min="0.05"
            step="0.05"
            value={stopLossPrice}
            onChange={(e) => setStopLossPrice(Number(e.target.value))}
            className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
            required
          />
        </div>

        {/* Target Price */}
        <div>
          <label className="text-xs font-mono text-slate-400 block mb-1.5">
            Target Price (₹, Optional)
          </label>
          <input
            type="number"
            min="0.05"
            step="0.05"
            value={targetPrice}
            onChange={(e) => setTargetPrice(Number(e.target.value))}
            className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
          />
        </div>

        {/* Max Risk % */}
        <div className="md:col-span-3 flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2">
          <div className="flex-1">
            <div className="flex justify-between text-xs font-mono text-slate-400 mb-1">
              <span>Risk Budget (% of Account Capital)</span>
              <span className="text-blue-400 font-bold">{maxRiskPercent}% = {formatINR(availableCapital * (maxRiskPercent / 100))}</span>
            </div>
            <input
              type="range"
              min="0.25"
              max="5.0"
              step="0.25"
              value={maxRiskPercent}
              onChange={(e) => setMaxRiskPercent(Number(e.target.value))}
              className="w-full accent-blue-500"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold font-mono transition-all shadow-lg shadow-blue-600/20"
          >
            {loading ? "Computing..." : "Calculate Size & Costs"}
          </button>
        </div>
      </form>

      {/* Error Banner */}
      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs flex items-center gap-2">
          <ShieldAlert size={16} />
          <span>{error}</span>
        </div>
      )}

      {/* Result Card */}
      {result && (
        <div className="p-5 rounded-2xl bg-[#060B16] border border-slate-800 space-y-5 animate-in fade-in duration-150">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800/80">
              <span className="text-[10px] font-mono uppercase text-slate-400 block">Permissible Qty</span>
              <span className="text-xl font-bold font-mono text-emerald-400 mt-1 block">
                {result.max_permissible_quantity} shares
              </span>
              <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Risk-bounded</span>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800/80">
              <span className="text-[10px] font-mono uppercase text-slate-400 block">Capital Required</span>
              <span className="text-xl font-bold font-mono text-white mt-1 block">
                {formatINR(result.capital_required)}
              </span>
              <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">
                {result.allocation_percent}% of capital
              </span>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800/80">
              <span className="text-[10px] font-mono uppercase text-slate-400 block">Max Planned Loss</span>
              <span className="text-xl font-bold font-mono text-rose-400 mt-1 block">
                {formatINR(result.max_loss_inr)}
              </span>
              <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Incl. roundtrip fees</span>
            </div>

            <div className="p-3 rounded-xl bg-slate-900/60 border border-slate-800/80">
              <span className="text-[10px] font-mono uppercase text-slate-400 block">Risk / Reward</span>
              <span className="text-xl font-bold font-mono text-blue-400 mt-1 block">
                {result.risk_reward_ratio ? `1 : ${result.risk_reward_ratio}` : "N/A"}
              </span>
              <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Target to Stop</span>
            </div>
          </div>

          {/* Fee Breakdown */}
          <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80">
            <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider mb-2.5">
              Estimated Indian Statutory Cost Breakdown (Round-Trip Delivery)
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs font-mono">
              <div className="text-slate-400">Brokerage: <span className="text-white">₹{result.estimated_transaction_costs.brokerage || 0}</span></div>
              <div className="text-slate-400">STT (0.10%): <span className="text-white">₹{result.estimated_transaction_costs.stt || 0}</span></div>
              <div className="text-slate-400">Exchange Fee: <span className="text-white">₹{result.estimated_transaction_costs.exchange_charges || 0}</span></div>
              <div className="text-slate-400">SEBI Charges: <span className="text-white">₹{result.estimated_transaction_costs.sebi_charges || 0}</span></div>
              <div className="text-slate-400">GST (18%): <span className="text-white">₹{result.estimated_transaction_costs.gst || 0}</span></div>
              <div className="text-slate-400">Stamp Duty (0.015%): <span className="text-white">₹{result.estimated_transaction_costs.stamp_duty || 0}</span></div>
              <div className="text-slate-400">Estimated Slippage: <span className="text-white">₹{result.estimated_transaction_costs.slippage || 0}</span></div>
              <div className="text-emerald-400 font-bold">Total Friction: <span>₹{result.estimated_transaction_costs.total_charges || 0}</span></div>
            </div>
          </div>

          <p className="text-[11px] text-slate-500 italic">
            * {result.disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
