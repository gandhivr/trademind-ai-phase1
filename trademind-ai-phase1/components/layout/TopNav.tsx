'use client';

import React from "react";
import { Search, Menu, Command, Wallet, TrendingUp } from "lucide-react";
import { useMarketStore } from "@/store/useMarketStore";
import { NotificationDropdown } from "./NotificationDropdown";
import { formatCompactINR } from "@/lib/formatters";
import { cn } from "@/lib/utils";

interface TopNavProps {
  onMobileMenuToggle: () => void;
}

export function TopNav({ onMobileMenuToggle }: TopNavProps) {
  const { exchange, setExchange, toggleSearch, paperBalance } = useMarketStore();

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-slate-800/80 bg-[#070C18]/90 px-4 sm:px-6 backdrop-blur-md">
      {/* Left: Mobile Toggle & Global Search */}
      <div className="flex items-center gap-3">
        <button
          onClick={onMobileMenuToggle}
          className="p-2 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 lg:hidden"
          aria-label="Open sidebar menu"
        >
          <Menu size={20} />
        </button>

        {/* Global Search Button */}
        <button
          onClick={toggleSearch}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#0B1322] border border-slate-800 hover:border-slate-700 text-slate-400 hover:text-slate-200 transition-colors w-44 sm:w-72"
        >
          <Search size={15} className="text-slate-400 shrink-0" />
          <span className="text-xs truncate">Search symbols or stocks...</span>
          <div className="ml-auto hidden sm:flex items-center gap-0.5 text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
            <Command size={10} />
            <span>K</span>
          </div>
        </button>
      </div>

      {/* Right Actions */}
      <div className="flex items-center gap-2.5 sm:gap-4">
        {/* NSE/BSE Market Switcher */}
        <div className="flex items-center p-0.5 rounded-lg bg-[#0B1220] border border-slate-800">
          <button
            onClick={() => setExchange("NSE")}
            className={cn(
              "px-2.5 py-1 rounded text-[11px] font-mono font-bold transition-all",
              exchange === "NSE"
                ? "bg-blue-600 text-white shadow-sm"
                : "text-slate-400 hover:text-slate-200"
            )}
          >
            NSE
          </button>
          <button
            onClick={() => setExchange("BSE")}
            className={cn(
              "px-2.5 py-1 rounded text-[11px] font-mono font-bold transition-all",
              exchange === "BSE"
                ? "bg-blue-600 text-white shadow-sm"
                : "text-slate-400 hover:text-slate-200"
            )}
          >
            BSE
          </button>
        </div>

        {/* Market Status Demo Indicator */}
        <div className="hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-500/10 border border-amber-500/20 text-amber-400 text-[11px] font-mono">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-amber-500"></span>
          </span>
          <span>DEMO MARKET</span>
        </div>

        {/* Paper Balance Badge */}
        <div className="hidden sm:flex items-center gap-1.5 px-3 py-1 rounded-lg bg-[#0E1729] border border-slate-800 text-slate-200 text-xs">
          <Wallet size={13} className="text-blue-400" />
          <span className="text-[11px] text-slate-400">Paper:</span>
          <span className="font-mono font-semibold text-emerald-400">
            {formatCompactINR(paperBalance)}
          </span>
        </div>

        {/* Notifications Dropdown */}
        <NotificationDropdown />

        {/* User Profile */}
        <div className="flex items-center gap-2 pl-2 border-l border-slate-800/80">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-indigo-700 flex items-center justify-center font-bold text-xs text-white shadow-md">
            TM
          </div>
          <div className="hidden lg:block text-left">
            <span className="text-xs font-semibold text-slate-200 block leading-tight">
              Pro Trader
            </span>
            <span className="text-[10px] text-slate-400 block font-mono">Institutional Tier</span>
          </div>
        </div>
      </div>
    </header>
  );
}
