'use client';

import React, { useEffect, useState } from "react";
import { ShieldCheck, AlertTriangle, TrendingDown, Percent, Activity, BarChart2, CheckCircle2 } from "lucide-react";
import { formatINR, formatPercent } from "@/lib/formatters";
import { fetchPortfolioRisk, PortfolioRiskMetrics } from "@/services/portfolioService";

interface RiskDashboardProps {
  portfolioId: string;
}

export function RiskDashboard({ portfolioId }: RiskDashboardProps) {
  const [risk, setRisk] = useState<PortfolioRiskMetrics | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    async function loadRisk() {
      setLoading(true);
      const res = await fetchPortfolioRisk(portfolioId);
      setRisk(res);
      setLoading(false);
    }
    if (portfolioId) {
      loadRisk();
    }
  }, [portfolioId]);

  if (loading) {
    return (
      <div className="p-8 text-center text-xs font-mono text-slate-400 bg-[#090F1C] rounded-2xl border border-slate-800">
        Computing portfolio covariance matrices, VaR & CVaR distributions...
      </div>
    );
  }

  if (!risk) {
    return (
      <div className="p-6 text-center text-xs font-mono text-slate-400 bg-[#090F1C] rounded-2xl border border-slate-800">
        Unable to load risk profile for this portfolio.
      </div>
    );
  }

  const symbols = Object.keys(risk.correlation_matrix || {});

  return (
    <div className="space-y-6">
      {/* Active Breaches Alert Banner */}
      {risk.active_breaches && risk.active_breaches.length > 0 && (
        <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 space-y-2">
          <div className="flex items-center gap-2 text-amber-400 text-xs font-bold uppercase tracking-wider">
            <AlertTriangle size={16} />
            <span>Active Risk Limit Warnings ({risk.active_breaches.length})</span>
          </div>
          <div className="space-y-1.5 pl-6">
            {risk.active_breaches.map((b, idx) => (
              <p key={idx} className="text-xs text-amber-200/90 font-mono">
                • <strong className="text-amber-100">{b.metric_name}:</strong> {b.message}
              </p>
            ))}
          </div>
        </div>
      )}

      {/* Main Quantitative Risk Metrics Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {/* Historical VaR 95% */}
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Historical VaR (95% 1-Day)</span>
          <span className="text-xl font-bold font-mono text-rose-400 mt-1 block">
            {risk.var_historical_95 !== undefined && risk.var_historical_95 !== null
              ? `${risk.var_historical_95.toFixed(2)}%`
              : "INSUFFICIENT_DATA"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">
            {risk.var_inr_historical_95 ? `₹${risk.var_inr_historical_95.toLocaleString('en-IN')}` : "Empirical tail"}
          </span>
        </div>

        {/* Conditional VaR (Expected Shortfall) */}
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">CVaR / Expected Shortfall (95%)</span>
          <span className="text-xl font-bold font-mono text-rose-500 mt-1 block">
            {risk.cvar_95 !== undefined && risk.cvar_95 !== null
              ? `${risk.cvar_95.toFixed(2)}%`
              : "INSUFFICIENT_DATA"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Average tail loss beyond VaR</span>
        </div>

        {/* Portfolio Volatility */}
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Annualized Volatility (σ)</span>
          <span className="text-xl font-bold font-mono text-white mt-1 block">
            {risk.portfolio_volatility_annualized !== undefined && risk.portfolio_volatility_annualized !== null
              ? `${risk.portfolio_volatility_annualized.toFixed(2)}%`
              : "N/A"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">252-day annualized</span>
        </div>

        {/* Benchmark Beta */}
        <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Beta vs {risk.benchmark_symbol}</span>
          <span className="text-xl font-bold font-mono text-blue-400 mt-1 block">
            {risk.beta_benchmark !== undefined && risk.beta_benchmark !== null
              ? risk.beta_benchmark.toFixed(2)
              : "1.00"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Market co-movement</span>
        </div>
      </div>

      {/* Secondary Metrics: Parametric VaR, Drawdown, Concentration */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Parametric VaR (95%)</span>
          <span className="text-base font-bold font-mono text-slate-200 mt-1 block">
            {risk.var_parametric_95 !== undefined && risk.var_parametric_95 !== null ? `${risk.var_parametric_95.toFixed(2)}%` : "N/A"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono">Gaussian assumption</span>
        </div>

        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Max Historical Drawdown</span>
          <span className="text-base font-bold font-mono text-rose-400 mt-1 block">
            {risk.max_drawdown_percent !== undefined && risk.max_drawdown_percent !== null ? `${risk.max_drawdown_percent.toFixed(2)}%` : "N/A"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono">Historical peak-to-trough</span>
        </div>

        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Concentration (HHI)</span>
          <span className="text-base font-bold font-mono text-slate-200 mt-1 block">
            {risk.position_concentration_hhi ? risk.position_concentration_hhi.toFixed(4) : "0.0000"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono">Herfindahl index</span>
        </div>

        <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800">
          <span className="text-[10px] font-mono uppercase text-slate-400 block">Largest Asset Weight</span>
          <span className="text-base font-bold font-mono text-emerald-400 mt-1 block">
            {risk.largest_position_symbol ? `${risk.largest_position_symbol} (${risk.largest_position_percent}%)` : "None"}
          </span>
          <span className="text-[10px] text-slate-500 font-mono">Single stock risk</span>
        </div>
      </div>

      {/* Correlation Matrix Heatmap */}
      {symbols.length > 1 && (
        <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-bold text-slate-200 uppercase tracking-wider">
              Pairwise Return Correlation Matrix
            </h4>
            <span className="text-[10px] font-mono text-slate-400">Pearson correlation of daily returns</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono text-left">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 px-3">Symbol</th>
                  {symbols.map((s) => (
                    <th key={s} className="py-2 px-3 text-center">{s}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                {symbols.map((rowSym) => (
                  <tr key={rowSym} className="hover:bg-slate-900/40">
                    <td className="py-2 px-3 font-bold text-white">{rowSym}</td>
                    {symbols.map((colSym) => {
                      const val = risk.correlation_matrix[rowSym]?.[colSym] ?? 0;
                      const isSelf = rowSym === colSym;
                      const bgClass = isSelf
                        ? "bg-slate-800/40 text-slate-400"
                        : val > 0.6
                        ? "text-rose-400 bg-rose-500/10 font-bold"
                        : val < 0.2
                        ? "text-emerald-400 bg-emerald-500/10 font-bold"
                        : "text-slate-300";
                      return (
                        <td key={colSym} className={`py-2 px-3 text-center ${bgClass}`}>
                          {val.toFixed(2)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Assumptions & Disclosures Banner */}
      <div className="p-4 rounded-xl bg-[#060B16] border border-slate-800/80 space-y-2">
        <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block">
          Model Assumptions & Limitations Disclosure
        </span>
        <ul className="text-xs text-slate-400 space-y-1 list-disc pl-5 font-mono">
          {risk.assumptions_and_limitations.map((a, i) => (
            <li key={i}>{a}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
