'use client';

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Compass,
  BrainCircuit,
  BriefcaseBusiness,
  Menu,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface MobileNavProps {
  onOpenMenu: () => void;
}

export function MobileNav({ onOpenMenu }: MobileNavProps) {
  const pathname = usePathname();

  const navs = [
    { label: "Home", href: "/", icon: LayoutDashboard },
    { label: "Discover", href: "/scanner", icon: Compass },
    { label: "AI Studio", href: "/prediction", icon: BrainCircuit, isHighlight: true },
    { label: "Portfolio", href: "/portfolio", icon: BriefcaseBusiness },
  ];

  return (
    <nav className="fixed bottom-0 left-0 right-0 z-40 flex h-16 items-center justify-around border-t border-slate-800 bg-[#070C18]/95 px-2 backdrop-blur-lg lg:hidden">
      {navs.map((item) => {
        const Icon = item.icon;
        const isActive =
          item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);

        return (
          <Link
            key={item.label}
            href={item.href}
            className={cn(
              "flex flex-col items-center justify-center gap-1 text-[10px] font-medium transition-colors w-14 py-1",
              isActive
                ? "text-blue-400 font-semibold"
                : "text-slate-400 hover:text-slate-200"
            )}
          >
            <div
              className={cn(
                "p-1 rounded-lg transition-all",
                item.isHighlight && isActive
                  ? "bg-blue-600 text-white shadow-md shadow-blue-500/30"
                  : item.isHighlight
                  ? "bg-blue-600/20 text-blue-400"
                  : ""
              )}
            >
              <Icon size={18} />
            </div>
            <span>{item.label}</span>
          </Link>
        );
      })}

      <button
        onClick={onOpenMenu}
        className="flex flex-col items-center justify-center gap-1 text-[10px] font-medium text-slate-400 hover:text-slate-200 w-14 py-1"
      >
        <div className="p-1">
          <Menu size={18} />
        </div>
        <span>More</span>
      </button>
    </nav>
  );
}
