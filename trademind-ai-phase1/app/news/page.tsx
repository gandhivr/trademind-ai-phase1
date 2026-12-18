'use client';

import React, { useEffect, useMemo, useState } from "react";
import { ExternalLink, Loader2, Newspaper, RefreshCw, Search } from "lucide-react";
import { cn } from "@/lib/utils";
import { useMarketStore } from "@/store/useMarketStore";
import { getMarketNews, getStockNews, NewsArticle, NewsResult } from "@/services/aiService";

type Scope = "market" | "stock";
type SentimentFilter = "all" | "BULLISH" | "BEARISH" | "NEUTRAL";

function timeAgo(iso: string | null): string {
  if (!iso) return "";
  const mins = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 48) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
}

function sentimentClass(s: string) {
  if (s === "BULLISH") return "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
  if (s === "BEARISH") return "bg-rose-500/10 text-rose-400 border-rose-500/20";
  return "bg-slate-800 text-slate-400 border-slate-700";
}

function ArticleCard({ a }: { a: NewsArticle }) {
  const terms = [...a.matched_positive.map((t) => `+${t}`), ...a.matched_negative.map((t) => `−${t}`)];
  return (
    <a
      href={a.url}
      target="_blank"
      rel="noopener noreferrer nofollow"
      className="p-3.5 rounded-xl bg-[#0B1220] border border-slate-800/80 hover:border-slate-700 transition-all flex flex-col justify-between group"
    >
      <div>
        <div className="flex items-center justify-between gap-2 mb-2">
          <div className="flex items-center gap-1.5 min-w-0">
            <span className="text-[10px] font-semibold text-blue-400 font-mono tracking-wider truncate">
              {a.source.toUpperCase()}
            </span>
            <span className="text-slate-600">·</span>
            <span className="text-[10px] text-slate-400 shrink-0">{timeAgo(a.published_at)}</span>
          </div>
          <span className={cn("text-[10px] font-mono px-1.5 py-0.5 rounded border shrink-0", sentimentClass(a.sentiment))}>
            {a.sentiment} {a.sentiment_score > 0 ? "+" : ""}
            {a.sentiment_score.toFixed(2)}
          </span>
        </div>
        <h4 className="text-xs font-semibold text-slate-200 group-hover:text-blue-300 transition-colors leading-relaxed">
          {a.title}
        </h4>
      </div>
      <div className="flex items-center justify-between gap-2 mt-3 pt-2 border-t border-slate-800/60 text-[10px]">
        <span className="text-slate-500 truncate">{terms.length ? `Matched: ${terms.join(", ")}` : "No sentiment terms"}</span>
        <ExternalLink size={11} className="text-slate-500 shrink-0" />
      </div>
    </a>
  );
}

export default function NewsIntelligencePage() {
  const { selectedStock } = useMarketStore();
  const [scope, setScope] = useState<Scope>("market");
  const [sentiment, setSentiment] = useState<SentimentFilter>("all");
  const [search, setSearch] = useState("");
  const [data, setData] = useState<NewsResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setData(null);
    const req =
      scope === "market"
        ? getMarketNews(40)
        : getStockNews(selectedStock.exchange, selectedStock.symbol, 40);
    req.then((res) => {
      if (!active) return;
      setData(res);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [scope, selectedStock.exchange, selectedStock.symbol, reloadKey]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data?.articles ?? []).filter((a) => {
      if (sentiment !== "all" && a.sentiment !== sentiment) return false;
      if (q && !a.title.toLowerCase().includes(q) && !a.source.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [data, sentiment, search]);

  const overall = data?.sentiment ?? "NEUTRAL";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-xs font-mono text-blue-400 uppercase tracking-widest mb-1">
            <Newspaper size={14} />
            <span>LIVE NEWS INTELLIGENCE</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white">News Intelligence Wire</h1>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Real headlines from the last {data?.lookback_days ?? 14} days, scored with a transparent finance
            sentiment lexicon. This sentiment feeds the TradeMind Unified Verdict.
          </p>
        </div>
        <button
          onClick={() => setReloadKey((k) => k + 1)}
          className="self-start sm:self-auto flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 text-xs text-slate-200 hover:bg-slate-700 cursor-pointer"
        >
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      {/* Scope + summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="p-3 rounded-xl bg-[#090F1C] border border-slate-800/80 flex gap-1.5">
          {(["market", "stock"] as Scope[]).map((s) => (
            <button
              key={s}
              onClick={() => setScope(s)}
              className={cn(
                "flex-1 px-2.5 py-1.5 rounded text-xs font-medium transition-colors cursor-pointer",
                scope === s ? "bg-blue-600 text-white font-bold" : "bg-slate-800/40 text-slate-400 hover:text-slate-200"
              )}
            >
              {s === "market" ? "Indian Market" : `${selectedStock.symbol} news`}
            </button>
          ))}
        </div>
        <div className="p-3 rounded-xl bg-[#090F1C] border border-slate-800/80 flex items-center justify-between text-xs">
          <span className="text-slate-400">Overall sentiment</span>
          <span className={cn("font-mono px-2 py-0.5 rounded border", sentimentClass(overall))}>
            {overall} {data ? `${data.sentiment_score > 0 ? "+" : ""}${data.sentiment_score.toFixed(2)}` : ""}
          </span>
        </div>
        <div className="p-3 rounded-xl bg-[#090F1C] border border-slate-800/80 flex items-center justify-around text-xs font-mono">
          <span className="text-emerald-400">▲ {data?.counts.bullish ?? 0}</span>
          <span className="text-slate-400">■ {data?.counts.neutral ?? 0}</span>
          <span className="text-rose-400">▼ {data?.counts.bearish ?? 0}</span>
        </div>
      </div>

      {/* Filters */}
      <div className="p-4 rounded-xl bg-[#090F1C] border border-slate-800/80 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="relative w-full sm:w-72">
          <Search size={14} className="absolute left-3 top-3 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search headlines or sources..."
            className="w-full bg-[#060B16] border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
          />
        </div>
        <div className="flex items-center gap-1.5 overflow-x-auto">
          {(["all", "BULLISH", "BEARISH", "NEUTRAL"] as SentimentFilter[]).map((s) => (
            <button
              key={s}
              onClick={() => setSentiment(s)}
              className={cn(
                "px-2.5 py-1 rounded text-xs font-medium transition-colors cursor-pointer shrink-0",
                sentiment === s ? "bg-blue-600 text-white font-bold" : "bg-slate-800/40 text-slate-400 hover:text-slate-200"
              )}
            >
              {s === "all" ? "All" : s.charAt(0) + s.slice(1).toLowerCase()}
            </button>
          ))}
        </div>
      </div>

      {/* Content */}
      {loading ? (
        <div className="flex items-center gap-2 text-xs text-slate-400 p-6">
          <Loader2 size={16} className="animate-spin text-blue-400" /> Fetching live headlines...
        </div>
      ) : !data || data.status === "UNAVAILABLE" ? (
        <div className="p-6 rounded-xl bg-[#090F1C] border border-slate-800 text-xs text-slate-400">
          The live news feed is unreachable right now. No placeholder news is shown.
        </div>
      ) : filtered.length === 0 ? (
        <div className="p-6 rounded-xl bg-[#090F1C] border border-slate-800 text-xs text-slate-400">
          No headlines match the current filters.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((a) => (
            <ArticleCard key={a.url || a.title} a={a} />
          ))}
        </div>
      )}

      {data?.source && <p className="text-[10px] text-slate-500">Source: {data.source}</p>}
    </div>
  );
}
