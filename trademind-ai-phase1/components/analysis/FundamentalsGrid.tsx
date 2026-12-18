'use client';

import React from "react";
import { Stock } from "@/types/stock";
import { formatINR, formatPrice, formatPercent } from "@/lib/formatters";
import { Building2, PieChart, TrendingUp, DollarSign, BarChart3 } from "lucide-react";

interface FundamentalsGridProps {
  stock: Stock;
}

export function FundamentalsGrid({ stock }: FundamentalsGridProps) {
  // Mock quarterly financial performance
  const quarterlyData = [
    { quarter: "Q3 FY25", revenue: "₹2.41 L Cr", netProfit: "₹19,340 Cr", margin: "14.2%" },
    { quarter: "Q4 FY25", revenue: "₹2.52 L Cr", netProfit: "₹20,120 Cr", margin: "14.8%" },
    { quarter: "Q1 FY26", revenue: "₹2.58 L Cr", netProfit: "₹20,890 Cr", margin: "15.1%" },
    { quarter: "Q2 FY26", revenue: "₹2.67 L Cr", netProfit: "₹21,740 Cr", margin: "15.4%" },
  ];

  // Mock shareholding pattern
  const shareholding = [
    { category: "Promoter & Promoter Group", percentage: 50.3, color: "bg-blue-500" },
    { category: "Foreign Institutional Investors (FII)", percentage: 22.4, color: "bg-emerald-500" },
    { category: "Domestic Institutional Investors (DII)", percentage: 16.8, color: "bg-purple-500" },
    { category: "Public & Others", percentage: 10.5, color: "bg-amber-500" },
  ];

  return (
    <div className="space-y-4">
      {/* Valuation & Profitability Grid */}
      <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
          <div className="flex items-center gap-2">
            <Building2 size={16} className="text-blue-400" />
            <h3 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
              Company Fundamentals & Valuation Ratios
            </h3>
          </div>
          <span className="text-[10px] font-mono text-slate-400">Audited Financial Ratios</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="p-3 rounded-lg bg-[#060B16] border border-slate-800">
            <span className="text-[10px] text-slate-400 uppercase font-mono block">Market Cap</span>
            <span className="text-sm font-bold font-mono text-slate-100 mt-1 block">
              {stock.marketCap}
            </span>
            <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">Large Cap</span>
          </div>

          <div className="p-3 rounded-lg bg-[#060B16] border border-slate-800">
            <span className="text-[10px] text-slate-400 uppercase font-mono block">P/E Ratio</span>
            <span className="text-sm font-bold font-mono text-slate-100 mt-1 block">
              {stock.pe}x
            </span>
            <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">Sector: 32.4x</span>
          </div>

          <div className="p-3 rounded-lg bg-[#060B16] border border-slate-800">
            <span className="text-[10px] text-slate-400 uppercase font-mono block">Price to Book</span>
            <span className="text-sm font-bold font-mono text-slate-100 mt-1 block">
              {stock.pb}x
            </span>
            <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">Book: ₹1,250</span>
          </div>

          <div className="p-3 rounded-lg bg-[#060B16] border border-slate-800">
            <span className="text-[10px] text-slate-400 uppercase font-mono block">ROE / ROCE</span>
            <span className="text-sm font-bold font-mono text-emerald-400 mt-1 block">
              {stock.roe}% / {stock.roce}%
            </span>
            <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">High Capital Efficiency</span>
          </div>

          <div className="p-3 rounded-lg bg-[#060B16] border border-slate-800">
            <span className="text-[10px] text-slate-400 uppercase font-mono block">EPS (TTM)</span>
            <span className="text-sm font-bold font-mono text-slate-100 mt-1 block">
              ₹{stock.eps}
            </span>
            <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">+12.4% YoY</span>
          </div>

          <div className="p-3 rounded-lg bg-[#060B16] border border-slate-800">
            <span className="text-[10px] text-slate-400 uppercase font-mono block">Div Yield / Beta</span>
            <span className="text-sm font-bold font-mono text-slate-100 mt-1 block">
              {stock.dividendYield}% / {stock.beta}
            </span>
            <span className="text-[10px] text-slate-400 font-mono mt-0.5 block">Stable Beta Profile</span>
          </div>
        </div>

        {/* 52-Week Range Bar */}
        <div className="pt-2">
          <div className="flex justify-between text-xs font-mono text-slate-400 mb-1.5">
            <span>
              52W Low: <strong className="text-rose-400">{formatINR(stock.fiftyTwoWeekLow)}</strong>
            </span>
            <span className="text-slate-300">
              Current: <strong className="text-blue-400">{formatPrice(stock.ltp)}</strong>
            </span>
            <span>
              52W High: <strong className="text-emerald-400">{formatINR(stock.fiftyTwoWeekHigh)}</strong>
            </span>
          </div>
          {(() => {
            const range = stock.fiftyTwoWeekHigh - stock.fiftyTwoWeekLow || 1;
            const progress = Math.min(100, Math.max(0, ((stock.ltp - stock.fiftyTwoWeekLow) / range) * 100));
            return (
              <div className="relative h-2 w-full bg-slate-800 rounded-full overflow-hidden">
                <div
                  style={{ width: `${progress}%` }}
                  className="bg-gradient-to-r from-blue-600 to-emerald-400 h-full rounded-full"
                />
              </div>
            );
          })()}
        </div>
      </div>

      {/* Shareholding Pattern & Quarterly Trend */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Shareholding breakdown */}
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-3">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
            <div className="flex items-center gap-2">
              <PieChart size={16} className="text-emerald-400" />
              <h4 className="text-xs font-bold text-slate-100 uppercase tracking-wider">
                Institutional Shareholding Pattern
              </h4>
            </div>
            <span className="text-[10px] font-mono text-slate-400">Quarter Ended Sep 2026</span>
          </div>

          {/* Stacked Bar */}
          <div className="h-3 w-full bg-slate-800 rounded-full overflow-hidden flex my-2">
            {shareholding.map((sh) => (
              <div
                key={sh.category}
                style={{ width: `${sh.percentage}%` }}
                className={sh.color}
                title={`${sh.category}: ${sh.percentage}%`}
              />
            ))}
          </div>

          {/* Legend Table */}
          <div className="space-y-2 pt-1 text-xs">
            {shareholding.map((sh) => (
              <div key={sh.category} className="flex items-center justify-between text-slate-300">
                <div className="flex items-center gap-2">
                  <div className={`w-2.5 h-2.5 rounded-full ${sh.color}`} />
                  <span className="text-slate-300">{sh.category}</span>
                </div>
                <span className="font-mono font-bold text-slate-100">{sh.percentage}%</span>
              </div>
            ))}
          </div>
        </div>

        {/* Quarterly Financials */}
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-3">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
            <div className="flex items-center gap-2">
              <BarChart3 size={16} className="text-blue-400" />
              <h4 className="text-xs font-bold text-slate-100 uppercase tracking-wider">
                Quarterly Financial Performance
              </h4>
            </div>
            <span className="text-[10px] font-mono text-slate-400">Consolidated Figures</span>
          </div>

          <div className="divide-y divide-slate-800/40 text-xs font-mono">
            {quarterlyData.map((q) => (
              <div key={q.quarter} className="py-2.5 flex items-center justify-between">
                <div>
                  <span className="font-bold text-slate-200">{q.quarter}</span>
                  <span className="block text-[10px] text-slate-400">Revenue: {q.revenue}</span>
                </div>
                <div className="text-right">
                  <span className="font-semibold text-emerald-400 block">{q.netProfit}</span>
                  <span className="text-[10px] text-slate-400">Margin: {q.margin}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
