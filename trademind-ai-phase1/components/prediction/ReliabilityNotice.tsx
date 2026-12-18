"use client";

import { ShieldCheck, ShieldAlert, Info } from "lucide-react";

// Measured on 6 years of walk-forward, out-of-sample tests across 30 large NSE stocks
// (about 22,000 predictions per horizon). Source: accuracy_study.json on the accuracy-results branch.
const STUDY: Record<string, { overall: number; naive: number; atHigh: number; dirHit: number; note: string }> = {
  "1d": { overall: 57, naive: 41, atHigh: 62, dirHit: 59, note: "Most days are sideways, so the model rarely makes an up/down call (about 2% of days)." },
  "5d": { overall: 46, naive: 38, atHigh: 56, dirHit: 51, note: "Best balance for this model." },
  "10d": { overall: 45, naive: 38, atHigh: 53, dirHit: 51, note: "Weak signal: up/down calls are close to a coin flip." },
  "20d": { overall: 44, naive: 39, atHigh: 50, dirHit: 50, note: "Weak signal: up/down calls are close to a coin flip." },
};

type Props = {
  horizon: string; // "1d" | "5d" | "10d" | "20d"
  confidencePct: number; // model's top-class confidence, 0-100
  signal: "Bullish" | "Bearish" | "Neutral";
};

export default function ReliabilityNotice({ horizon, confidencePct, signal }: Props) {
  const s = STUDY[horizon] ?? STUDY["5d"];
  const directional = signal !== "Neutral";
  const high = confidencePct >= 55;
  const medium = confidencePct >= 45 && confidencePct < 55;

  let tone = "rose";
  let title = "Low reliability";
  let body = `Model confidence is only ${confidencePct}%. In testing, calls at this level were right about ${s.overall}% of the time at ${horizon}, and up/down direction was right ${s.dirHit}% of the time. Treat this as research, not a trade signal.`;
  let Icon = ShieldAlert;

  if (high && directional && horizon !== "20d") {
    tone = "emerald";
    title = "Higher confidence";
    body = `Model confidence is ${confidencePct}%. In testing, forecasts at 55%+ confidence were right about ${s.atHigh}% of the time at ${horizon} (random guessing is about 33%). Still not a guarantee. Check the verdict and risk before acting.`;
    Icon = ShieldCheck;
  } else if (medium || (high && !directional) || (high && horizon === "20d")) {
    tone = "amber";
    title = "Moderate reliability";
    body = `Model confidence is ${confidencePct}%. In testing, forecasts like this were right about ${s.overall}–${s.atHigh}% of the time at ${horizon}. Use it together with the verdict, news and risk checks.`;
    Icon = Info;
  }

  const styles: Record<string, string> = {
    rose: "bg-rose-500/10 border-rose-500/25 text-rose-200",
    amber: "bg-amber-500/10 border-amber-500/25 text-amber-200",
    emerald: "bg-emerald-500/10 border-emerald-500/25 text-emerald-200",
  };

  return (
    <div className={`flex items-start gap-3 p-3.5 rounded-xl border text-xs leading-relaxed ${styles[tone]}`}>
      <Icon size={18} className="shrink-0 mt-0.5" />
      <div>
        <strong>{title} ({horizon} forecast).</strong> {body}{" "}
        <span className="opacity-80">{s.note} Based on a 6-year walk-forward test of 30 large NSE stocks; smaller or illiquid stocks may behave worse.</span>
      </div>
    </div>
  );
}
