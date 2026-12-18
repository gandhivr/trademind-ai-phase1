export type ScannerCategory =
  | "all"
  | "breakout"
  | "volume_surge"
  | "rsi_momentum"
  | "vwap_cross"
  | "ema_cross"
  | "high_rvol"
  | "bullish_setups"
  | "bearish_setups";

export interface ScannerResult {
  symbol: string;
  name: string;
  sector: string;
  ltp: number;
  changePercent: number;
  isPositive: boolean;
  volume: string;
  rvol: number;
  signal: "Strong Buy" | "Buy" | "Neutral" | "Sell" | "Strong Sell";
  matchedFilters: string[];
  risk: "Low" | "Medium" | "High";
  timeAgo: string;
}
