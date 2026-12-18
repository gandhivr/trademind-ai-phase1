import React from "react";
import { Newspaper, Sparkles, ExternalLink } from "lucide-react";
import { NewsItem } from "@/types/news";
import { Badge } from "@/components/common/Badge";
import { cn } from "@/lib/utils";

interface NewsCardProps {
  news: NewsItem;
  className?: string;
}

export function NewsCard({ news, className }: NewsCardProps) {
  const isBull = news.sentiment === "Bullish";
  const isBear = news.sentiment === "Bearish";

  return (
    <div
      className={cn(
        "p-3.5 rounded-xl bg-[#0B1220] border border-slate-800/80 hover:border-slate-700/80 transition-all flex flex-col justify-between group",
        className
      )}
    >
      <div>
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-1.5">
            <span className="text-[10px] font-semibold text-blue-400 font-mono tracking-wider">
              {news.source.toUpperCase()}
            </span>
            <span className="text-slate-600">·</span>
            <span className="text-[10px] text-slate-400">{news.timestamp}</span>
          </div>

          <Badge variant={isBull ? "bullish" : isBear ? "bearish" : "neutral"} size="sm">
            <Sparkles size={10} />
            <span>
              {news.sentiment} ({news.sentimentScore}%)
            </span>
          </Badge>
        </div>

        <h4 className="text-xs font-semibold text-slate-200 group-hover:text-blue-300 transition-colors line-clamp-2 leading-relaxed">
          {news.title}
        </h4>

        <p className="text-[11px] text-slate-400 mt-1.5 line-clamp-2 leading-normal">
          {news.summary}
        </p>
      </div>

      <div className="flex items-center justify-between mt-3 pt-2 border-t border-slate-800/60 text-[10px]">
        <div className="flex items-center gap-1.5 flex-wrap">
          {news.relatedSymbols.map((sym) => (
            <span
              key={sym}
              className="px-1.5 py-0.5 rounded bg-slate-800/60 text-slate-300 font-mono text-[9px]"
            >
              {sym}
            </span>
          ))}
        </div>

        <span className="text-slate-400 font-mono text-[9px]">{news.category}</span>
      </div>
    </div>
  );
}
