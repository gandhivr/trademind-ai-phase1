'use client';

import React, { useState } from "react";
import { useMarketStore } from "@/store/useMarketStore";
import { useLiveSelectedStock } from "@/lib/useLiveSelectedStock";
import { LivePriceBadge } from "@/components/common/LivePriceBadge";
import { PortfolioSummary } from "@/components/portfolio/PortfolioSummary";
import { PositionsTable } from "@/components/portfolio/PositionsTable";
import { StockSearch } from "@/components/common/StockSearch";
import { formatINR, formatPrice } from "@/lib/formatters";
import { Wallet, ShoppingCart, CheckCircle2, History, AlertTriangle } from "lucide-react";
import { cn } from "@/lib/utils";

export default function PaperTradingPage() {
  const { paperBalance, executeOrder, orders, selectedStock, setSelectedStock } = useMarketStore();
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [orderType, setOrderType] = useState<"MARKET" | "LIMIT">("MARKET");
  const [qty, setQty] = useState(25);
  const [price, setPrice] = useState(selectedStock.ltp);
  const [feedback, setFeedback] = useState<{ success: boolean; message: string } | null>(null);
  // MARKET orders fill at the live exchange price streamed by the Live Price Agent.
  useLiveSelectedStock();

  const effectivePrice = orderType === "MARKET" ? selectedStock.ltp : price;
  const totalCost = qty * effectivePrice;
  const isAffordable = side === "SELL" || totalCost <= paperBalance;

  function handleSubmit() {
    const res = executeOrder({
      symbol: selectedStock.symbol,
      name: selectedStock.name,
      type: side,
      orderType,
      qty,
      price: effectivePrice,
      exchange: selectedStock.exchange,
    });
    setFeedback(res);
    setTimeout(() => setFeedback(null), 3000);
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 text-xs font-mono text-emerald-400 uppercase tracking-widest mb-1">
          <Wallet size={14} />
          <span>SIMULATED INDIAN BROKERAGE GATEWAY</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Paper Trading Terminal</h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Practice trading NSE/BSE equities with ₹10,00,000 virtual capital without financial risk.
        </p>
      </div>

      {/* Portfolio Overview Banner */}
      <PortfolioSummary />

      {/* Main Terminal Grid: Order Form + Order Book/History */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Order Form Card */}
        <div className="lg:col-span-1 p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
            <h3 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
              Order Execution Pad
            </h3>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
              SIMULATED L2
            </span>
          </div>

          {/* Instrument Selector */}
          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1.5">
              Select Instrument:
            </label>
            <StockSearch
              onSelect={(s) => {
                setSelectedStock(s);
                setPrice(s.ltp);
              }}
              placeholder="Search stock..."
            />
            <div className="flex items-center justify-between mt-2 px-2 text-xs">
              <span className="text-slate-400 font-mono">Current LTP:</span>
              <span className="flex items-center gap-2">
                <LivePriceBadge status={selectedStock.priceStatus} timestamp={selectedStock.priceTimestamp} />
                <strong className="text-slate-100 font-mono">{formatPrice(selectedStock.ltp)}</strong>
              </span>
            </div>
          </div>

          {/* Buy / Sell Buttons */}
          <div className="grid grid-cols-2 gap-2 p-1 rounded-lg bg-[#060B16] border border-slate-800">
            <button
              onClick={() => setSide("BUY")}
              className={cn(
                "py-2 rounded font-bold text-xs transition-colors",
                side === "BUY" ? "bg-emerald-600 text-white" : "text-slate-400 hover:text-slate-200"
              )}
            >
              BUY / LONG
            </button>
            <button
              onClick={() => setSide("SELL")}
              className={cn(
                "py-2 rounded font-bold text-xs transition-colors",
                side === "SELL" ? "bg-rose-600 text-white" : "text-slate-400 hover:text-slate-200"
              )}
            >
              SELL / SHORT
            </button>
          </div>

          {/* Quantity & Price */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-mono text-slate-400 mb-1">Quantity:</label>
              <input
                type="number"
                min={1}
                value={qty}
                onChange={(e) => setQty(Math.max(1, parseInt(e.target.value) || 1))}
                className="w-full bg-[#060B16] border border-slate-800 rounded-lg p-2 text-xs font-mono text-slate-100 focus:outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono text-slate-400 mb-1">Price (₹):</label>
              <input
                type="number"
                step="0.05"
                value={orderType === "MARKET" ? selectedStock.ltp : price}
                disabled={orderType === "MARKET"}
                onChange={(e) => setPrice(parseFloat(e.target.value) || selectedStock.ltp)}
                className="w-full bg-[#060B16] border border-slate-800 rounded-lg p-2 text-xs font-mono text-slate-100 focus:outline-none"
              />
            </div>
          </div>

          {/* Order Details Preview */}
          <div className="p-3 rounded-lg bg-[#060B16] border border-slate-800 text-xs font-mono space-y-1">
            <div className="flex justify-between text-slate-400">
              <span>Order Value:</span>
              <strong className="text-slate-100">{formatINR(totalCost)}</strong>
            </div>
            <div className="flex justify-between text-slate-400">
              <span>Account Balance:</span>
              <span className="text-emerald-400">{formatINR(paperBalance)}</span>
            </div>
          </div>

          {/* Feedback Banner */}
          {feedback && (
            <div
              className={cn(
                "p-2.5 rounded-lg text-xs flex items-center gap-2",
                feedback.success
                  ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                  : "bg-rose-500/10 text-rose-400 border border-rose-500/20"
              )}
            >
              {feedback.success ? <CheckCircle2 size={15} /> : <AlertTriangle size={15} />}
              <span>{feedback.message}</span>
            </div>
          )}

          {/* Submit */}
          <button
            onClick={handleSubmit}
            disabled={!isAffordable}
            className={cn(
              "w-full py-3 rounded-xl font-bold text-xs tracking-wider uppercase transition-all cursor-pointer",
              side === "BUY"
                ? "bg-emerald-600 hover:bg-emerald-500 text-white"
                : "bg-rose-600 hover:bg-rose-500 text-white",
              !isAffordable && "opacity-50 cursor-not-allowed"
            )}
          >
            Transmit {side} Order ({selectedStock.symbol})
          </button>
        </div>

        {/* Order History Log */}
        <div className="lg:col-span-2 p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-3">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
            <div className="flex items-center gap-2">
              <History size={16} className="text-blue-400" />
              <h3 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
                Simulated Execution Log
              </h3>
            </div>
            <span className="text-[11px] font-mono text-slate-400">
              {orders.length} Executed Orders
            </span>
          </div>

          <div className="overflow-x-auto max-h-96">
            <table className="w-full text-left border-collapse whitespace-nowrap text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800/80 text-[11px] font-semibold text-slate-400 uppercase bg-[#060A14]">
                  <th className="py-2.5 px-3">Order ID</th>
                  <th className="py-2.5 px-3">Time</th>
                  <th className="py-2.5 px-3">Symbol</th>
                  <th className="py-2.5 px-3 text-center">Side</th>
                  <th className="py-2.5 px-3 text-right">Qty</th>
                  <th className="py-2.5 px-3 text-right">Price</th>
                  <th className="py-2.5 px-3 text-right">Total</th>
                  <th className="py-2.5 px-3 text-center">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/40">
                {orders.map((ord) => (
                  <tr key={ord.id} className="hover:bg-slate-800/30">
                    <td className="py-2 px-3 text-slate-400">{ord.id}</td>
                    <td className="py-2 px-3 text-slate-400">{ord.date}</td>
                    <td className="py-2 px-3 font-sans font-bold text-slate-200">{ord.symbol}</td>
                    <td className="py-2 px-3 text-center">
                      <span
                        className={cn(
                          "px-1.5 py-0.2 rounded text-[10px] font-bold",
                          ord.type === "BUY"
                            ? "bg-emerald-500/10 text-emerald-400"
                            : "bg-rose-500/10 text-rose-400"
                        )}
                      >
                        {ord.type}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-right text-slate-200">{ord.qty}</td>
                    <td className="py-2 px-3 text-right text-slate-200">
                      {formatINR(ord.price)}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-100 font-bold">
                      {formatINR(ord.qty * ord.price)}
                    </td>
                    <td className="py-2 px-3 text-center">
                      <span className="px-1.5 py-0.2 rounded bg-emerald-500/10 text-emerald-400 text-[10px]">
                        {ord.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Active Positions */}
      <PositionsTable />
    </div>
  );
}
