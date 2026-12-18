'use client';

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  BrainCircuit,
  CheckCircle2,
  Gauge,
  History,
  Landmark,
  Loader2,
  Newspaper,
  RefreshCw,
  Scale,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { getStockVerdict, StockVerdict, VerdictComponent, VerdictLabel } from "@/services/aiService";
import { formatPrice } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface UnifiedVerdictCardProps {
  exchange: string;
  symbol: string;
  horizon?: string; // 1d | 5d | 10d | 20d
}

const VERDICT_STYLE: Record<VerdictLabel, { text: string; ring: string; bg: string; label: string }> = {
  STRONG_BUY: { text: "text-emerald-300", ring: "border-emerald-400/50", bg: "bg-emerald-500/15", label: "STRONG BUY" },
  BUY: { text: "text-emerald-400", ring: "border-emerald-500/40", bg: "bg-emerald-500/10", label: "BUY" },
  HOLD: { text: "text-amber-300", ring: "border-amber-500/40", bg: "bg-amber-500/10", label: "HOLD" },
  SELL: { text: "text-rose-400", ring: "border-rose-500/40", bg: "bg-rose-500/10", label: "SELL" },
  STRONG_SELL: { text: "text-rose-300", ring: "border-rose-400/50", bg: "bg-rose-500/15", label: "STRONG SELL" },
  NO_VERDICT: { text: "text-slate-300", ring: "border-slate-600", bg: "bg-slate-800/40", label: "NO VERDICT" },
};

const COMPONENT_ICON: Record<VerdictComponent["key"], React.ElementType> = {
  ai_model: BrainCircuit,
  technical: BarChart3,
  price_history: History,
  news: Newspaper,
  backtest: Activity,
  market: Landmark,
  fundamentals: Scale,
};

function ScoreBar({ score }: { score: number | null }) {
  if (score === null) {
    return <div className="h-1.5 w-full rounded-full bg-slate-800" />;
  }
  const pct = Math.min(50, Math.abs(score) / 2); // 0..50% of the bar from the centre
  const positive = score >= 0;
  return (
    <div className="relative h-1.5 w-full rounded-full bg-slate-800 overflow-hidden" aria-hidden>
      <div className="absolute left-1/2 top-0 h-full w-px bg-slate-600" />
      <div
        className={cn("absolute top-0 h-full", positive ? "bg-emerald-500" : "bg-rose-500")}
        style={positive ? { left: "50%", width: `${pct}%` } : { right: "50%", width: `${pct}%` }}
      />
    </div>
  );
}

function stanceClass(stance: string) {
  if (stance === "BULLISH") return "text-emerald-400 bg-emerald-500/10 border-emerald-500/20";
  if (stance === "BEARISH") return "text-rose-400 bg-rose-500/10 border-rose-500/20";
  if (stance === "NEUTRAL") return "text-amber-300 bg-amber-500/10 border-amber-500/20";
  return "text-slate-400 bg-slate-800 border-slate-700";
}

/**
 * TradeMind Unified Verdict: one explainable BUY / HOLD / SELL decision that combines the
 * AI model, chart technicals, 1-year price history, a strategy backtest, real news and the
 * market regime. Every source is shown with its own score so the decision is auditable.
 */
export function UnifiedVerdictCard({ exchange, symbol, horizon = "5d" }: UnifiedVerdictCardProps) {
  const [verdict, setVerdict] = useState<StockVerdict | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setFailed(false);
    setVerdict(null); // never show the previous stock's verdict
    getStockVerdict(exchange, symbol, horizon).then((v) => {
      if (!active) return;
      setVerdict(v);
      setFailed(!v);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [exchange, symbol, horizon, reloadKey]);

  if (loading) {
    return (
      <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 flex items-center gap-3 text-xs text-slate-400">
        <Loader2 size={18} className="animate-spin text-blue-400" />
        <span>
          Building the TradeMind verdict for <strong className="text-slate-200">{symbol}</strong>: AI model,
          chart signals, price history, backtest, live news and market regime...{" "}
          <span className="text-slate-500">The first analysis of a stock trains the model live and can take 1-2 minutes; repeat views are instant.</span>
        </span>
      </div>
    );
  }

  if (failed || !verdict) {
    return (
      <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 flex items-center justify-between gap-3 text-xs text-slate-400">
        <div className="flex items-center gap-2">
          <XCircle size={16} className="text-rose-400" />
          <span>The verdict engine is unreachable right now. No verdict is shown rather than a guess.</span>
        </div>
        <button
          onClick={() => setReloadKey((k) => k + 1)}
          className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-800 text-slate-200 hover:bg-slate-700 cursor-pointer"
        >
          <RefreshCw size={12} /> Retry
        </button>
      </div>
    );
  }

  const style = VERDICT_STYLE[verdict.verdict] ?? VERDICT_STYLE.NO_VERDICT;
  const rp = verdict.risk_plan;

  return (
    <section
      aria-label={`TradeMind verdict for ${symbol}`}
      className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm space-y-5"
    >
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800/60">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400 flex items-center justify-center">
            <Scale size={18} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-100">TradeMind Unified Verdict</h3>
            <span className="text-[10px] text-slate-400 font-mono">
              AI model · charts · 1Y history · backtest · news · market regime — {verdict.horizon} horizon
            </span>
          </div>
        </div>
        <button
          onClick={() => setReloadKey((k) => k + 1)}
          className="self-start md:self-auto flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-800/60 text-[11px] text-slate-300 hover:bg-slate-700 cursor-pointer"
        >
          <RefreshCw size={12} /> Refresh
        </button>
      </div>

      {/* Verdict + score */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className={cn("p-4 rounded-xl border flex flex-col justify-center", style.bg, style.ring)}>
          <span className="text-[10px] uppercase tracking-widest text-slate-400 font-mono">Verdict</span>
          <span className={cn("text-3xl font-extrabold tracking-tight", style.text)}>{style.label}</span>
          {verdict.score !== null && (
            <span className="text-xs font-mono text-slate-300 mt-1">
              Score {verdict.score > 0 ? "+" : ""}
              {verdict.score.toFixed(0)} / 100
            </span>
          )}
        </div>
        <div className="p-4 rounded-xl bg-[#060B16] border border-slate-800 flex flex-col justify-center gap-2">
          <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-slate-400 font-mono">
            <Gauge size={12} /> Confidence
          </div>
          <div className="flex items-end gap-2">
            <span className="text-2xl font-bold text-slate-100">{Math.round(verdict.confidence)}%</span>
            {verdict.agreement !== undefined && (
              <span className="text-[11px] text-slate-400 mb-1">
                agreement {(verdict.agreement * 100).toFixed(0)}% · coverage {((verdict.coverage ?? 0) * 100).toFixed(0)}%
              </span>
            )}
          </div>
          <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
            <div className="h-full bg-blue-500" style={{ width: `${Math.min(100, verdict.confidence)}%` }} />
          </div>
        </div>
        <div className="p-4 rounded-xl bg-[#060B16] border border-slate-800 text-xs text-slate-300 leading-relaxed flex items-center">
          {verdict.headline}
        </div>
      </div>

      {/* Evidence sources */}
      {verdict.components.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Evidence by source</h4>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {verdict.components.map((c) => {
              const Icon = COMPONENT_ICON[c.key] ?? Activity;
              return (
                <div key={c.key} className="p-3.5 rounded-xl bg-[#060B16] border border-slate-800 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <Icon size={14} className="text-blue-400 shrink-0" />
                      <span className="text-xs font-semibold text-slate-200 truncate">{c.label}</span>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <span className="text-[10px] font-mono text-slate-500">w {Math.round(c.weight * 100)}%</span>
                      <span className={cn("text-[10px] font-mono px-1.5 py-0.5 rounded border", stanceClass(c.stance))}>
                        {c.available && c.score !== null ? `${c.score > 0 ? "+" : ""}${c.score.toFixed(0)}` : "N/A"}
                      </span>
                    </div>
                  </div>
                  <ScoreBar score={c.available ? c.score : null} />
                  <p className="text-[11px] text-slate-400 leading-snug">{c.summary}</p>
                  {c.signals.length > 0 && (
                    <ul className="space-y-0.5">
                      {c.signals.slice(0, 3).map((s, i) => (
                        <li key={i} className="text-[10.5px] text-slate-500 leading-snug line-clamp-2">
                          • {s}
                        </li>
                      ))}
                    </ul>
                  )}
                  {c.available && (
                    <span className="text-[10px] font-mono text-slate-500">
                      source confidence {(c.confidence * 100).toFixed(0)}%
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Reasons */}
      {(verdict.reasons_for.length > 0 || verdict.reasons_against.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-3.5 rounded-xl bg-emerald-950/10 border border-emerald-500/20 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-400">
              <CheckCircle2 size={15} /> Supporting the verdict (bullish)
            </div>
            {verdict.reasons_for.length === 0 ? (
              <p className="text-[11px] text-slate-500">No source is meaningfully bullish.</p>
            ) : (
              <ul className="space-y-1.5">
                {verdict.reasons_for.map((r, i) => (
                  <li key={i} className="text-[11px] text-slate-300 leading-snug">
                    <strong className="text-emerald-300">{r.component}</strong>{" "}
                    <span className="font-mono text-emerald-500">(+{r.impact.toFixed(1)})</span>: {r.text}
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="p-3.5 rounded-xl bg-rose-950/10 border border-rose-500/20 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-rose-400">
              <AlertTriangle size={15} /> Against (bearish)
            </div>
            {verdict.reasons_against.length === 0 ? (
              <p className="text-[11px] text-slate-500">No source is meaningfully bearish.</p>
            ) : (
              <ul className="space-y-1.5">
                {verdict.reasons_against.map((r, i) => (
                  <li key={i} className="text-[11px] text-slate-300 leading-snug">
                    <strong className="text-rose-300">{r.component}</strong>{" "}
                    <span className="font-mono text-rose-500">({r.impact.toFixed(1)})</span>: {r.text}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {verdict.conflicts.length > 0 && (
        <div className="flex items-start gap-2 p-3 rounded-lg bg-amber-500/5 border border-amber-500/20 text-[11px] text-amber-200">
          <AlertTriangle size={14} className="shrink-0 mt-0.5" />
          <span>
            <strong>Sources disagree.</strong> {verdict.conflicts.join(" · ")} — confidence has been reduced accordingly.
          </span>
        </div>
      )}

      {/* Risk plan */}
      {rp && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-center">
          {[
            { label: "Risk level", value: rp.risk_level ?? "—" },
            { label: "Stop-loss", value: formatPrice(rp.suggested_stop_loss) },
            { label: "Target 1", value: formatPrice(rp.target_1) },
            { label: "Target 2", value: formatPrice(rp.target_2) },
            { label: "Reward : Risk", value: rp.risk_reward_ratio ? `${rp.risk_reward_ratio} : 1` : "—" },
          ].map((x) => (
            <div key={x.label} className="p-2.5 rounded-lg bg-[#060B16] border border-slate-800">
              <span className="block text-[10px] text-slate-500 uppercase tracking-wider">{x.label}</span>
              <span className="block text-xs font-bold font-mono text-slate-100 mt-0.5">{x.value}</span>
            </div>
          ))}
        </div>
      )}

      {/* Data provenance + disclaimer */}
      <div className="space-y-2 pt-1">
        {verdict.data_sources && (
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(verdict.data_sources)
              .filter(([k]) => k !== "price_provider")
              .map(([k, v]) => (
                <span
                  key={k}
                  className="text-[10px] font-mono px-1.5 py-0.5 rounded border bg-slate-900 border-slate-800 text-slate-400"
                >
                  {k.replace(/_/g, " ")}: {String(v ?? "—")}
                </span>
              ))}
          </div>
        )}
        <div className="flex items-start gap-2 text-[10.5px] text-slate-500 leading-snug">
          <ShieldAlert size={13} className="shrink-0 mt-0.5 text-amber-400/70" />
          <span>{verdict.disclaimer}</span>
        </div>
      </div>
    </section>
  );
}
