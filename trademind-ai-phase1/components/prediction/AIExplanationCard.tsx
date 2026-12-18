'use client';

import React from "react";
import { PredictionData } from "@/types/prediction";
import { BrainCircuit, CheckCircle2, AlertTriangle, ShieldCheck, Activity } from "lucide-react";

interface AIExplanationCardProps {
  prediction: PredictionData;
}

export function AIExplanationCard({ prediction }: AIExplanationCardProps) {
  const { explanation } = prediction;

  return (
    <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400 flex items-center justify-center">
            <BrainCircuit size={17} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-100">AI Deep Factor Explanation</h3>
            <span className="text-[10px] text-slate-400 font-mono">
              Explainable AI (XAI) Feature Attribution
            </span>
          </div>
        </div>

        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
          MULTIVARIATE DEEP LEARNING
        </span>
      </div>

      {/* Narrative Synthesis */}
      <div className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800 text-xs text-slate-300 leading-relaxed">
        <p className="font-medium">{explanation.summary}</p>
        <p className="mt-2 text-slate-400 text-[11px]">{explanation.technicalContext}</p>
      </div>

      {/* Grid: Catalysts & Risks */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Core Bullish Catalysts */}
        <div className="p-3.5 rounded-xl bg-emerald-950/10 border border-emerald-500/20 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-400">
            <CheckCircle2 size={15} />
            <span>Key Quantitative Catalysts</span>
          </div>
          <ul className="space-y-1.5 text-xs text-slate-300">
            {explanation.catalysts.map((cat, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="text-emerald-400 font-mono font-bold text-[11px] mt-0.5">
                  0{idx + 1}.
                </span>
                <span className="text-slate-300 text-[11px] leading-snug">{cat}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Risk Constraints & Invalidation */}
        <div className="p-3.5 rounded-xl bg-rose-950/10 border border-rose-500/20 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-rose-400">
            <AlertTriangle size={15} />
            <span>Risk Factors & Thesis Invalidation</span>
          </div>
          <ul className="space-y-1.5 text-xs text-slate-300">
            {explanation.risks.map((risk, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="text-rose-400 font-mono font-bold text-[11px] mt-0.5">
                  !
                </span>
                <span className="text-slate-300 text-[11px] leading-snug">{risk}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Volatility Regime */}
      <div className="flex items-center gap-2 p-3 rounded-lg bg-[#070D1A] border border-slate-800 text-[11px] text-slate-400">
        <Activity size={14} className="text-blue-400 shrink-0" />
        <span>
          <strong className="text-slate-200">Volatility Regime:</strong> {explanation.volatilityRegime}
        </span>
      </div>
    </div>
  );
}
