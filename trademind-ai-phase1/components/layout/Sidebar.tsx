'use client';

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  BrainCircuit,
  SlidersHorizontal,
  Zap,
  TrendingUp,
  CandlestickChart,
  Newspaper,
  Star,
  BriefcaseBusiness,
  Wallet,
  Activity,
  Settings,
  Sparkles,
  ShieldCheck,
  X,
  Bell,
} from "lucide-react";
import { cn } from "@/lib/utils";

export const navigationItems = [
  { label: "Dashboard", href: "/", icon: LayoutDashboard },
  { label: "AI Prediction Studio", href: "/prediction", icon: BrainCircuit, tag: "AI", tagColor: "bg-blue-500/20 text-blue-400 border-blue-500/30" },
  { label: "Stock Screener", href: "/screener", icon: SlidersHorizontal },
  { label: "Intraday Scanner", href: "/scanner", icon: Zap, tag: "HOT", tagColor: "bg-amber-500/20 text-amber-400 border-amber-500/30" },
  { label: "Swing Trading", href: "/swing", icon: TrendingUp },
  { label: "Stock Analysis", href: "/analysis", icon: CandlestickChart },
  { label: "News Intelligence", href: "/news", icon: Newspaper },
  { label: "Watchlist", href: "/watchlist", icon: Star },
  { label: "Portfolio", href: "/portfolio", icon: BriefcaseBusiness },
  { label: "Alerts & Risk", href: "/alerts", icon: Bell, tag: "P6", tagColor: "bg-purple-500/20 text-purple-400 border-purple-500/30" },
  { label: "Paper Trading", href: "/paper-trading", icon: Wallet, tag: "₹10L", tagColor: "bg-emerald-500/20 text-emerald-400 border-emerald-500/30" },
  { label: "Backtesting", href: "/backtesting", icon: Activity },
  { label: "Settings", href: "/settings", icon: Settings },
];

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
}

export function Sidebar({ isOpen, onClose }: SidebarProps) {
  const pathname = usePathname();

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 backdrop-blur-sm lg:hidden transition-opacity"
          onClick={onClose}
        />
      )}

      <aside
        className={cn(
          "fixed top-0 bottom-0 left-0 z-50 flex w-64 flex-col border-r border-slate-800/80 bg-[#070C17] px-4 py-5 transition-transform duration-200 lg:translate-x-0 lg:static lg:z-auto",
          isOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        {/* Brand Header */}
        <div className="flex items-center justify-between pb-5 px-2 border-b border-slate-800/60">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 text-white shadow-lg shadow-blue-500/25 group-hover:shadow-blue-500/40 transition-shadow">
              <BrainCircuit size={20} />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-white flex items-center gap-1">
                TradeMind <span className="text-blue-400">AI</span>
              </span>
              <span className="block text-[9px] font-mono tracking-widest text-slate-400 uppercase">
                Institutional Studio
              </span>
            </div>
          </Link>

          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 lg:hidden"
            aria-label="Close menu"
          >
            <X size={18} />
          </button>
        </div>

        {/* Section Label */}
        <div className="mt-4 mb-2 px-2 text-[10px] font-mono uppercase tracking-wider text-slate-400">
          Terminal Navigation
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 space-y-1 overflow-y-auto pr-1">
          {navigationItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);

            return (
              <Link
                key={item.label}
                href={item.href}
                onClick={onClose}
                className={cn(
                  "flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all group",
                  isActive
                    ? "bg-blue-600/15 text-blue-400 border border-blue-500/30 font-semibold shadow-sm"
                    : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/40 border border-transparent"
                )}
              >
                <div className="flex items-center gap-2.5">
                  <Icon
                    size={16}
                    className={cn(
                      "transition-colors",
                      isActive ? "text-blue-400" : "text-slate-500 group-hover:text-slate-300"
                    )}
                  />
                  <span>{item.label}</span>
                </div>

                {item.tag && (
                  <span
                    className={cn(
                      "text-[9px] font-mono font-bold px-1.5 py-0.2 rounded border",
                      item.tagColor
                    )}
                  >
                    {item.tag}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        {/* Bottom Card - Phase 1 Notice */}
        <div className="mt-auto pt-4 border-t border-slate-800/60">
          <div className="p-3 rounded-xl bg-gradient-to-br from-[#0F1829] to-[#0A101C] border border-slate-800">
            <div className="flex items-center gap-2 mb-1.5">
              <ShieldCheck size={14} className="text-amber-400" />
              <span className="text-[11px] font-bold text-slate-200">Phase 1 Prototype</span>
            </div>
            <p className="text-[10px] text-slate-400 leading-normal">
              Indian markets simulation with demo models. No real capital risk.
            </p>
            <div className="mt-2 flex items-center justify-between text-[9px] font-mono text-slate-400">
              <span>NSE / BSE DEMO</span>
              <span className="text-emerald-400">● LIVE READY</span>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
