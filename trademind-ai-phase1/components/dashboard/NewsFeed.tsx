'use client';

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Newspaper, ArrowRight, Sparkles, ExternalLink } from "lucide-react";
import { getMarketNews, NewsResult } from "@/services/aiService";
import { cn } from "@/lib/utils";

function timeAgo(iso: string | null): string {
  if (!iso) return "";
  const mins = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  return hrs < 48 ? `${hrs}h ago` : `${Math.round(hrs / 24)}d ago`;
}

export function NewsFeed() {
  const [news, setNews] = useState<NewsResult | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    getMarketNews(12).then((res) => {
      if (!active) return;
      setNews(res);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  const articles = news?.articles.slice(0, 4) ?? [];

  return (
    <div className="p-4 sm:p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 shadow-sm flex flex-col justify-between">
      <div>
        <div className="flex items-center justify-between pb-3 border-b border-slate-800/60">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-blue-500/10 border border-blue-500/20 text-blue-400 flex items-center justify-center">
              <Newspaper size={16} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-slate-100">News Intelligence</h3>
                <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
                  LIVE SENTIMENT
                </span>
              </div>
              <span className="text-[10px] text-slate-400">Real Indian market headlines</span>
            </div>
          </div>

          <Link
            href="/news"
            className="text-xs text-blue-400 hover:text-blue-300 font-medium inline-flex items-center gap-1 transition-colors"
          >
            <span>All Wire</span>
            <ArrowRight size={13} />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-3.5">
          {loading ? (
            <p className="text-xs text-slate-500 col-span-full py-6 text-center">Fetching live headlines...</p>
          ) : articles.length === 0 ? (
            <p className="text-xs text-slate-500 col-span-full py-6 text-center">
              Live news feed unavailable right now. No placeholder news is shown.
            </p>
          ) : (
            articles.map((a) => (
              <a
                key={a.url || a.title}
                href={a.url}
                target="_blank"
                rel="noopener noreferrer nofollow"
                className="p-3.5 rounded-xl bg-[#0B1220] border border-slate-800/80 hover:border-slate-700 transition-all group"
              >
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="text-[10px] font-semibold text-blue-400 font-mono tracking-wider truncate">
                    {a.source.toUpperCase()} · <span className="text-slate-400">{timeAgo(a.published_at)}</span>
                  </span>
                  <span
                    className={cn(
                      "text-[10px] font-mono px-1.5 py-0.5 rounded border shrink-0",
                      a.sentiment === "BULLISH"
                        ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                        : a.sentiment === "BEARISH"
                        ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                        : "bg-slate-800 text-slate-400 border-slate-700"
                    )}
                  >
                    {a.sentiment}
                  </span>
                </div>
                <h4 className="text-xs font-semibold text-slate-200 group-hover:text-blue-300 line-clamp-3 leading-relaxed">
                  {a.title}
                </h4>
                <ExternalLink size={10} className="text-slate-600 mt-2" />
              </a>
            ))
          )}
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-slate-800/60 flex items-center justify-between text-[11px] text-slate-400">
        <span className="flex items-center gap-1">
          <Sparkles size={12} className="text-blue-400" />
          <span>
            Market mood: <strong className="text-slate-200">{news?.sentiment ?? "—"}</strong>
          </span>
        </span>
        <span className="font-mono text-slate-500">Source: Google News RSS</span>
      </div>
    </div>
  );
}
