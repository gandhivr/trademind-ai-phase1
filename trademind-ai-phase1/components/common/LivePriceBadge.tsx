'use client';

import React from "react";
import { cn } from "@/lib/utils";
import { useLivePriceStore, useNow } from "@/lib/livePriceAgent";

function ageLabel(seconds: number): string {
  if (seconds < 60) return `${Math.max(0, Math.round(seconds))}s ago`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)}h ago`;
  return `${Math.round(seconds / 86400)}d ago`;
}

/**
 * Honest freshness label for a price: LIVE (exchange print < 60s old during market hours),
 * DELAYED (older print while the market is open), CLOSED (last close / market shut) or N/A.
 * The age is computed from the EXCHANGE trade time, not from when we fetched it.
 */
export function LivePriceBadge({
  status,
  timestamp,
  className,
}: {
  status?: string;
  timestamp?: string;
  className?: string;
}) {
  const now = useNow(1000);
  if (!status || status === "UNAVAILABLE") {
    return (
      <span className={cn("inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded border bg-slate-800 text-slate-400 border-slate-700", className)}>
        PRICE N/A
      </span>
    );
  }
  const age = timestamp ? (now - Date.parse(timestamp)) / 1000 : null;
  const live = status === "LIVE";
  const closed = status === "HISTORICAL";
  const label = live ? "LIVE" : closed ? "CLOSED" : status === "DEMO" ? "DEMO" : "DELAYED";
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded border",
        live
          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/25"
          : closed
          ? "bg-slate-800 text-slate-300 border-slate-700"
          : "bg-amber-500/10 text-amber-400 border-amber-500/25",
        className
      )}
      title={timestamp ? `Exchange time: ${new Date(timestamp).toLocaleString("en-IN")}` : undefined}
    >
      <span className={cn("w-1.5 h-1.5 rounded-full", live ? "bg-emerald-400 animate-pulse" : closed ? "bg-slate-400" : "bg-amber-400")} />
      {label}
      {age !== null && Number.isFinite(age) && <span className="opacity-75">· {ageLabel(age)}</span>}
    </span>
  );
}

/** State of the browser's connection to the Live Price Agent. */
export function LiveFeedIndicator({ className }: { className?: string }) {
  const connection = useLivePriceStore((s) => s.connection);
  const map: Record<string, { text: string; cls: string }> = {
    streaming: { text: "LIVE PRICE AGENT · STREAMING", cls: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" },
    polling: { text: "LIVE PRICE AGENT · POLLING", cls: "bg-blue-500/10 text-blue-400 border-blue-500/20" },
    connecting: { text: "LIVE PRICE AGENT · CONNECTING", cls: "bg-slate-800 text-slate-300 border-slate-700" },
    offline: { text: "PRICE FEED OFFLINE · LAST GOOD PRICES", cls: "bg-rose-500/10 text-rose-400 border-rose-500/20" },
    idle: { text: "LIVE PRICE AGENT · IDLE", cls: "bg-slate-800 text-slate-400 border-slate-700" },
  };
  const m = map[connection] ?? map.idle;
  return <span className={cn("text-[10px] font-mono px-2 py-0.5 rounded border", m.cls, className)}>{m.text}</span>;
}
