'use client';

import React from "react";
import { ScannerResultsTable } from "@/components/scanner/ScannerResultsTable";
import { Zap, ShieldCheck } from "lucide-react";

export default function IntradayScannerPage() {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 text-xs font-mono text-amber-400 uppercase tracking-widest mb-1">
          <Zap size={14} />
          <span>AI SETUP DISCOVERY</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
          Opportunity Scanner
        </h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Setups found by real indicators (RSI, EMA crosses, volume, resistance) on daily candles, with the AI model signal and its confidence. Covers NSE companies above about ₹10,000 crore market cap (where the model was tested), strongest first.
        </p>
      </div>

      {/* Main Scanner Table & Filters */}
      <ScannerResultsTable />
    </div>
  );
}
