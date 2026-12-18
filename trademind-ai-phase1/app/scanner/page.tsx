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
          <span>REAL-TIME PATTERN DISCOVERY</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
          Intraday Opportunity Scanner
        </h1>
        <p className="text-xs sm:text-sm text-slate-400 mt-1">
          Detect momentum bursts, institutional order volume, moving average crossovers, and high relative volume across Indian equities.
        </p>
      </div>

      {/* Main Scanner Table & Filters */}
      <ScannerResultsTable />
    </div>
  );
}
