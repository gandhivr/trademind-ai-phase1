'use client';

import React, { useEffect, useMemo, useState } from "react";
import { MarketCard } from "@/components/common/MarketCard";
import { LiveFeedIndicator } from "@/components/common/LivePriceBadge";
import { TrendingUp } from "lucide-react";
import { getMarketStatus } from "@/services/marketService";
import { IndexData, MarketStatus } from "@/types/stock";
import { useLiveQuotes, useLivePriceStore } from "@/lib/livePriceAgent";

// Benchmarks kept live by the backend agent (always pinned there).
const INDEX_KEYS = ["NSE:NIFTY 50", "NSE:NIFTY BANK", "BSE:SENSEX", "NSE:INDIA VIX"];

export function MarketOverview() {
  const [marketStatus, setMarketStatus] = useState<MarketStatus | null>(null);
  const quotes = useLiveQuotes(INDEX_KEYS);
  const history = useLivePriceStore((s) => s.history);

  useEffect(() => {
    let mounted = true;
    const load = () => getMarketStatus().then((s) => mounted && s && setMarketStatus(s));
    load();
    const t = setInterval(load, 60_000);
    return () => {
      mounted = false;
      clearInterval(t);
    };
  }, []);

  // Only genuine index values are shown. (Previously the cards started with - and fell back
  // to - hard-coded sample index values whenever the API took more than 3 seconds.)
  const indices: IndexData[] = useMemo(
    () =>
      INDEX_KEYS.flatMap((key) => {
        const q = quotes[key];
        const value = q ? Number(q.last_price) : 0;
        if (!q || q.data_status === "UNAVAILABLE" || !(value > 0)) return [];
        const change = Number(q.change ?? 0);
        const name = key.split(":")[1];
        return [
          {
            name,
            symbol: key,
            value,
            change,
            changePercent: Number(q.change_percent ?? 0),
            isPositive: change >= 0,
            high: Number(q.high_price ?? value),
            low: Number(q.low_price ?? value),
            note: `${q.exchange} · ${q.data_status === "HISTORICAL" ? "LAST CLOSE" : q.data_status}`,
            // Real session ticks seen by the agent (starts at previous close).
            sparkline: history[key] ?? [],
          },
        ];
      }),
    [quotes, history]
  );
  const waiting = INDEX_KEYS.every((k) => !quotes[k]);

  return (
    <section className="space-y-3">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <TrendingUp size={16} className="text-blue-400" />
          <h2 className="text-sm font-semibold tracking-wide uppercase text-slate-300">
            Market Benchmarks & Volatility
          </h2>
        </div>
        <div className="flex items-center gap-2">
          {marketStatus && (
            <span
              className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                marketStatus.is_open
                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                  : "bg-amber-500/10 text-amber-400 border-amber-500/20"
              }`}
            >
              ● {marketStatus.session} ({marketStatus.is_open ? "MARKET OPEN" : "MARKET CLOSED"})
            </span>
          )}
          <LiveFeedIndicator />
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {indices.map((idx) => (
          <MarketCard key={idx.name} index={idx} />
        ))}
        {indices.length === 0 && (
          <div className="col-span-full p-4 rounded-xl border border-slate-800 text-xs text-slate-400 font-mono">
            {waiting ? "Connecting to live index feed..." : "Live index data unavailable right now (no sample values shown)."}
          </div>
        )}
      </div>
    </section>
  );
}
