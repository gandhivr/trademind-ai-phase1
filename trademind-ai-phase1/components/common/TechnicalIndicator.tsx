import React from "react";
import { Badge } from "@/components/common/Badge";
import { cn } from "@/lib/utils";

interface TechnicalIndicatorProps {
  name: string;
  value: string | number;
  subValue?: string;
  status: "Bullish" | "Bearish" | "Neutral" | "Overbought" | "Oversold";
  description?: string;
  className?: string;
}

export function TechnicalIndicator({
  name,
  value,
  subValue,
  status,
  description,
  className,
}: TechnicalIndicatorProps) {
  const badgeVariant =
    status === "Bullish" || status === "Oversold"
      ? "bullish"
      : status === "Bearish" || status === "Overbought"
      ? "bearish"
      : "neutral";

  return (
    <div
      className={cn(
        "p-3 rounded-lg bg-[#0A101C] border border-slate-800/80 hover:border-slate-700/80 transition-colors flex flex-col justify-between",
        className
      )}
    >
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">{name}</span>
        <Badge variant={badgeVariant} size="sm">
          {status}
        </Badge>
      </div>

      <div className="my-2">
        <span className="text-base font-bold font-mono text-slate-100">{value}</span>
        {subValue && <span className="text-[10px] text-slate-400 block font-mono mt-0.5">{subValue}</span>}
      </div>

      {description && <p className="text-[10px] text-slate-400 line-clamp-1">{description}</p>}
    </div>
  );
}
