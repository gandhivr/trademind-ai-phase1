'use client';

import React, { useEffect, useState } from "react";
import { Modal } from "@/components/common/Modal";
import { Stock } from "@/types/stock";
import { useMarketStore } from "@/store/useMarketStore";
import { formatINR } from "@/lib/formatters";
import { ShoppingCart, ShieldCheck, CheckCircle2, AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

interface OrderModalProps {
  isOpen: boolean;
  onClose: () => void;
  stock: Stock;
}

export function OrderModal({ isOpen, onClose, stock }: OrderModalProps) {
  const { paperBalance, executeOrder } = useMarketStore();
  const [orderType, setOrderType] = useState<"MARKET" | "LIMIT" | "STOP_LOSS">("MARKET");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [qty, setQty] = useState(10);
  const [price, setPrice] = useState(stock.ltp);
  const [feedback, setFeedback] = useState<{ success: boolean; message: string } | null>(null);
  // Each time the modal opens, start LIMIT orders from the current live price.
  useEffect(() => {
    if (isOpen) setPrice(stock.ltp);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  // MARKET orders fill at the CURRENT live price (stock.ltp is kept live by the Live Price
  // Agent); previously they filled at the price captured when this modal was first created.
  const effectivePrice = orderType === "MARKET" ? stock.ltp : price;
  const totalCost = qty * effectivePrice;
  const isAffordable = side === "SELL" || totalCost <= paperBalance;

  function handleOrder() {
    const res = executeOrder({
      symbol: stock.symbol,
      name: stock.name,
      type: side,
      orderType,
      qty,
      price: effectivePrice,
      exchange: stock.exchange,
    });

    setFeedback(res);

    if (res.success) {
      setTimeout(() => {
        setFeedback(null);
        onClose();
      }, 1200);
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Simulated Paper Order · ${stock.symbol}`}
      description="Execute risk-free virtual orders against realistic simulated liquidity."
      maxWidth="md"
    >
      <div className="space-y-4">
        {/* Buy / Sell Selector */}
        <div className="grid grid-cols-2 gap-2 p-1 rounded-lg bg-[#070D18] border border-slate-800">
          <button
            onClick={() => setSide("BUY")}
            className={cn(
              "py-2 rounded-md font-bold text-xs tracking-wider transition-all",
              side === "BUY"
                ? "bg-emerald-600 text-white shadow-md shadow-emerald-500/20"
                : "text-slate-400 hover:text-slate-200"
            )}
          >
            BUY / LONG
          </button>
          <button
            onClick={() => setSide("SELL")}
            className={cn(
              "py-2 rounded-md font-bold text-xs tracking-wider transition-all",
              side === "SELL"
                ? "bg-rose-600 text-white shadow-md shadow-rose-500/20"
                : "text-slate-400 hover:text-slate-200"
            )}
          >
            SELL / SHORT
          </button>
        </div>

        {/* Order Type Tabs */}
        <div className="flex items-center gap-2 text-xs">
          {(["MARKET", "LIMIT", "STOP_LOSS"] as const).map((ot) => (
            <button
              key={ot}
              onClick={() => setOrderType(ot)}
              className={cn(
                "px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors border",
                orderType === ot
                  ? "bg-blue-600/20 text-blue-400 border-blue-500/30 font-bold"
                  : "bg-slate-800/40 text-slate-400 border-slate-800 hover:text-slate-200"
              )}
            >
              {ot}
            </button>
          ))}
        </div>

        {/* Quantity & Price Fields */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1">
              Quantity (Shares):
            </label>
            <input
              type="number"
              min={1}
              value={qty}
              onChange={(e) => setQty(Math.max(1, parseInt(e.target.value) || 1))}
              className="w-full bg-[#070D18] border border-slate-800 rounded-lg p-2.5 text-sm font-mono text-slate-100 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-[11px] font-mono text-slate-400 mb-1">
              Order Price (₹):
            </label>
            <input
              type="number"
              step="0.05"
              disabled={orderType === "MARKET"}
              value={orderType === "MARKET" ? stock.ltp : price}
              onChange={(e) => setPrice(parseFloat(e.target.value) || stock.ltp)}
              className={cn(
                "w-full border rounded-lg p-2.5 text-sm font-mono text-slate-100 focus:outline-none",
                orderType === "MARKET"
                  ? "bg-slate-900/60 border-slate-800 text-slate-400 cursor-not-allowed"
                  : "bg-[#070D18] border-slate-800 focus:border-blue-500"
              )}
            />
          </div>
        </div>

        {/* Margin Summary */}
        <div className="p-3 rounded-lg bg-[#070D18] border border-slate-800 text-xs space-y-1.5 font-mono">
          <div className="flex justify-between text-slate-400">
            <span>Required Margin:</span>
            <strong className="text-slate-100">{formatINR(totalCost)}</strong>
          </div>
          <div className="flex justify-between text-slate-400">
            <span>Available Balance:</span>
            <span className="text-emerald-400">{formatINR(paperBalance)}</span>
          </div>
        </div>

        {/* Feedback Message */}
        {feedback && (
          <div
            className={cn(
              "p-2.5 rounded-lg text-xs flex items-center gap-2",
              feedback.success
                ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                : "bg-rose-500/10 text-rose-400 border border-rose-500/20"
            )}
          >
            {feedback.success ? <CheckCircle2 size={15} /> : <AlertCircle size={15} />}
            <span>{feedback.message}</span>
          </div>
        )}

        {/* Submit Button */}
        <button
          onClick={handleOrder}
          disabled={!isAffordable}
          className={cn(
            "w-full py-3 rounded-xl font-bold text-sm tracking-wide shadow-lg transition-all cursor-pointer flex items-center justify-center gap-2",
            side === "BUY"
              ? "bg-emerald-600 hover:bg-emerald-500 text-white shadow-emerald-600/20"
              : "bg-rose-600 hover:bg-rose-500 text-white shadow-rose-600/20",
            !isAffordable && "opacity-50 cursor-not-allowed"
          )}
        >
          <ShoppingCart size={16} />
          <span>
            Execute {side} {qty} Shares of {stock.symbol}
          </span>
        </button>
      </div>
    </Modal>
  );
}
