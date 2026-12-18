import { MarketOverview } from "@/components/dashboard/MarketOverview";
import { MarketChart } from "@/components/dashboard/MarketChart";
import { SentimentWidget } from "@/components/dashboard/SentimentWidget";
import { TopOpportunities } from "@/components/dashboard/TopOpportunities";
import { WatchlistWidget } from "@/components/dashboard/WatchlistWidget";
import { NewsFeed } from "@/components/dashboard/NewsFeed";
import { ShieldCheck, Sparkles, TrendingUp, Compass, BrainCircuit, ArrowUpRight } from "lucide-react";
import Link from "next/link";

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      {/* Welcome & Terminal Session Status Banner */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-2">
        <div>
          <div className="flex items-center gap-2 text-xs font-mono text-blue-400 uppercase tracking-widest mb-1">
            <span className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
            <span>TRADE DESK · NSE/BSE REAL-TIME ANALYTICS</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            Institutional Market Terminal
          </h1>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            High-frequency Indian equity forecasting, intraday signals, and multivariate machine learning models.
          </p>
        </div>

        {/* Phase 1 Demo Badge & Quick Action */}
        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-300 text-xs">
            <ShieldCheck size={16} className="text-amber-400 shrink-0" />
            <span>Phase 1 Simulated Environment</span>
          </div>

          <Link
            href="/prediction"
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-lg shadow-blue-600/25 transition-all"
          >
            <BrainCircuit size={15} />
            <span>AI Studio</span>
          </Link>
        </div>
      </div>

      {/* A. Market Overview Benchmarks */}
      <MarketOverview />

      {/* B & C. Market Performance Chart + AI Market Sentiment */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2">
          <MarketChart />
        </div>
        <div className="lg:col-span-1">
          <SentimentWidget />
        </div>
      </div>

      {/* D. Top Market Opportunities Table */}
      <TopOpportunities />

      {/* E & F. Watchlist + News Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <WatchlistWidget />
        <NewsFeed />
      </div>

      {/* Terminal Footer */}
      <div className="pt-6 border-t border-slate-800/60 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-400">
        <span>© 2026 TradeMind AI · Institutional Quantitative Architecture</span>
        <div className="flex items-center gap-3 text-[11px] font-mono">
          <span>Latency: ~14ms</span>
          <span>•</span>
          <span>Feed: Simulated NSE L2 Depth</span>
          <span>•</span>
          <span className="text-emerald-400">Status: Optimal</span>
        </div>
      </div>
    </div>
  );
}
