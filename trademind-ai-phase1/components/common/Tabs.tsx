'use client';

import React from "react";
import { cn } from "@/lib/utils";

interface TabsProps {
  tabs: { id: string; label: string; icon?: React.ComponentType<{ size?: number; className?: string }> }[];
  activeTab: string;
  onChange: (tabId: string) => void;
  className?: string;
  size?: "sm" | "md";
}

export function Tabs({ tabs, activeTab, onChange, className, size = "md" }: TabsProps) {
  const isSm = size === "sm";

  return (
    <div
      className={cn(
        "inline-flex items-center gap-1 p-1 bg-[#090F1C] border border-slate-800/80 rounded-lg select-none max-w-full overflow-x-auto",
        className
      )}
    >
      {tabs.map((tab) => {
        const Icon = tab.icon;
        const isActive = activeTab === tab.id;
        return (
          <button
            key={tab.id}
            onClick={() => onChange(tab.id)}
            className={cn(
              "flex items-center gap-1.5 font-medium rounded transition-all duration-150 cursor-pointer whitespace-nowrap shrink-0",
              isSm ? "px-2.5 py-1 text-xs" : "px-3.5 py-1.5 text-xs",
              isActive
                ? "bg-blue-600/20 text-blue-400 border border-blue-500/30 shadow-sm"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/40 border border-transparent"
            )}
          >
            {Icon && <Icon size={isSm ? 13 : 15} className={isActive ? "text-blue-400" : "text-slate-400"} />}
            <span>{tab.label}</span>
          </button>
        );
      })}
    </div>
  );
}
