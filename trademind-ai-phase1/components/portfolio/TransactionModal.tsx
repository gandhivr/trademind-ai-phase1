'use client';

import React, { useState, useEffect } from "react";
import { X, ArrowDownRight, ArrowUpRight, DollarSign, Calculator, AlertCircle } from "lucide-react";
import { formatINR } from "@/lib/formatters";
import { recordPortfolioTransaction } from "@/services/portfolioService";
import { calculateIndianTransactionCosts } from "@/services/aiService";

interface TransactionModalProps {
  isOpen: boolean;
  onClose: () => void;
  portfolioId: string;
  defaultSymbol?: string;
  onSuccess: () => void;
}

export function TransactionModal({
  isOpen,
  onClose,
  portfolioId,
  defaultSymbol = "RELIANCE",
  onSuccess,
}: TransactionModalProps) {
  const [symbol, setSymbol] = useState(defaultSymbol);
  const [exchange, setExchange] = useState<"NSE" | "BSE">("NSE");
  const [txType, setTxType] = useState<"BUY" | "SELL" | "DIVIDEND" | "SPLIT" | "BONUS">("BUY");
  const [quantity, setQuantity] = useState<number>(10);
  const [price, setPrice] = useState<number>(2500);
  const [notes, setNotes] = useState<string>("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [estimatedFees, setEstimatedFees] = useState<number>(0);

  // Auto-estimate statutory charges when price or quantity changes
  useEffect(() => {
    async function estimateCosts() {
      if (price > 0 && quantity > 0 && (txType === "BUY" || txType === "SELL")) {
        const costRes = await calculateIndianTransactionCosts({
          entry_price: price,
          exit_price: price,
          quantity: quantity,
          trading_type: "DELIVERY",
          exchange: exchange,
        });
        if (costRes?.total_costs) {
          // Half for single leg
          setEstimatedFees(Math.round((costRes.total_costs / 2) * 100) / 100);
        }
      } else {
        setEstimatedFees(0);
      }
    }
    estimateCosts();
  }, [price, quantity, txType, exchange]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      await recordPortfolioTransaction(portfolioId, {
        symbol: symbol.toUpperCase(),
        exchange: exchange,
        transaction_type: txType,
        quantity: quantity,
        price: price,
        notes: notes || undefined,
        source_type: "MANUAL",
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err?.message || "Failed to record transaction.");
    } finally {
      setLoading(false);
    }
  };

  const turnover = quantity * price;
  const netAmount = txType === "BUY" ? -(turnover + estimatedFees) : turnover - estimatedFees;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 animate-in fade-in duration-150">
      <div className="w-full max-w-lg rounded-2xl bg-[#0B1322] border border-slate-800 shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-slate-800 bg-[#090E1B]">
          <div>
            <h3 className="text-sm font-bold text-white">Record Portfolio Transaction</h3>
            <span className="text-[10px] font-mono text-slate-400">
              Audit-compliant trade entry with Indian statutory fee accounting
            </span>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <X size={16} />
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs flex items-center gap-2">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          )}

          {/* Transaction Type Buttons */}
          <div>
            <label className="text-xs font-mono text-slate-400 block mb-1.5">Transaction Type</label>
            <div className="grid grid-cols-5 gap-1.5">
              {(["BUY", "SELL", "DIVIDEND", "SPLIT", "BONUS"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTxType(t)}
                  className={`py-1.5 rounded-lg text-xs font-bold font-mono transition-all ${
                    txType === t
                      ? t === "BUY"
                        ? "bg-emerald-600 text-white"
                        : t === "SELL"
                        ? "bg-rose-600 text-white"
                        : "bg-blue-600 text-white"
                      : "bg-[#060B16] border border-slate-800 text-slate-400 hover:text-white"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          {/* Symbol & Exchange */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-mono text-slate-400 block mb-1.5">Symbol</label>
              <input
                type="text"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                placeholder="e.g. RELIANCE, TCS"
                className="w-full px-3 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500 uppercase"
                required
              />
            </div>
            <div>
              <label className="text-xs font-mono text-slate-400 block mb-1.5">Exchange</label>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as "NSE" | "BSE")}
                className="w-full px-3 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
              >
                <option value="NSE">NSE (National)</option>
                <option value="BSE">BSE (Bombay)</option>
              </select>
            </div>
          </div>

          {/* Quantity & Execution Price */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-mono text-slate-400 block mb-1.5">Quantity</label>
              <input
                type="number"
                min="1"
                step="1"
                value={quantity}
                onChange={(e) => setQuantity(Math.max(1, parseInt(e.target.value) || 1))}
                className="w-full px-3 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
                required
              />
            </div>
            <div>
              <label className="text-xs font-mono text-slate-400 block mb-1.5">
                {txType === "DIVIDEND" ? "Dividend Per Share (₹)" : "Price per share (₹)"}
              </label>
              <input
                type="number"
                min="0.01"
                step="0.05"
                value={price}
                onChange={(e) => setPrice(Math.max(0.01, parseFloat(e.target.value) || 0))}
                className="w-full px-3 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
                required
              />
            </div>
          </div>

          {/* Notes */}
          <div>
            <label className="text-xs font-mono text-slate-400 block mb-1.5">Trade Notes / Execution Thesis</label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Swing breakout above 50-EMA with 2x volume"
              className="w-full px-3 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm text-slate-200 focus:outline-none focus:border-blue-500"
            />
          </div>

          {/* Statutory Fees & Net Cash Impact Preview */}
          <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800 space-y-1.5 font-mono text-xs">
            <div className="flex justify-between text-slate-400">
              <span>Gross Turnover:</span>
              <span className="text-white font-bold">{formatINR(turnover)}</span>
            </div>
            <div className="flex justify-between text-slate-400">
              <span>Est. Statutory Taxes (STT, GST, Exch):</span>
              <span className="text-amber-400">₹{estimatedFees.toFixed(2)}</span>
            </div>
            <div className="flex justify-between border-t border-slate-800/80 pt-1.5">
              <span className="font-bold text-slate-300">Net Cash Impact:</span>
              <span className={`font-bold ${netAmount >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                {netAmount >= 0 ? `+${formatINR(netAmount)}` : `-${formatINR(Math.abs(netAmount))}`}
              </span>
            </div>
          </div>

          {/* Actions */}
          <div className="flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-mono text-slate-400 hover:text-white bg-slate-900 border border-slate-800 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className={`px-5 py-2 rounded-xl text-xs font-bold font-mono text-white transition-all shadow-lg ${
                txType === "BUY"
                  ? "bg-emerald-600 hover:bg-emerald-500 shadow-emerald-600/20"
                  : txType === "SELL"
                  ? "bg-rose-600 hover:bg-rose-500 shadow-rose-600/20"
                  : "bg-blue-600 hover:bg-blue-500 shadow-blue-600/20"
              } disabled:opacity-50`}
            >
              {loading ? "Recording..." : `Confirm ${txType}`}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
