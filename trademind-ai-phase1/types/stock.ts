export type Exchange = "NSE" | "BSE";

export interface Stock {
  symbol: string;
  name: string;
  companyName?: string;
  exchange: Exchange;
  sector: string;
  isin?: string;
  bseScripCode?: string;
  series?: string;
  isSme?: boolean;
  listingStatus?: string;
  isSampleData?: boolean;
  /** Last traded price. 0 means NO genuine price is available (render via formatPrice => "N/A"). */
  ltp: number;
  /** Where ltp came from: LIVE / DELAYED (exchange feed), HISTORICAL (last close), DEMO, UNAVAILABLE. */
  priceStatus?: DataStatus;
  priceTimestamp?: string;
  prevClose: number;
  change: number;
  changePercent: number;
  open: number;
  high: number;
  low: number;
  volume: string;
  volumeNumeric: number;
  value: string;
  marketCap: string;
  pe: number;
  pb: number;
  roe: number;
  roce: number;
  dividendYield: number;
  eps: number;
  beta: number;
  fiftyTwoWeekHigh: number;
  fiftyTwoWeekLow: number;
  isPositive: boolean;
  signal: "Strong Buy" | "Buy" | "Neutral" | "Sell" | "Strong Sell";
  risk: "Low" | "Medium" | "High";
  targetPrice: number;
  /** false = the AI model has not analysed this stock, so signal/risk/target are placeholders and must not be shown. */
  hasModelSignal?: boolean;
  sparkline: number[];
}

export interface IndexData {
  name: string;
  symbol: string;
  value: number;
  change: number;
  changePercent: number;
  isPositive: boolean;
  high: number;
  low: number;
  note: string;
  sparkline: number[];
}

export interface CandleData {
  /** "YYYY-MM-DD" for daily+ bars, epoch seconds (IST-shifted) for intraday bars. */
  time: string | number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export type DataStatus = "LIVE" | "DELAYED" | "HISTORICAL" | "DEMO" | "UNAVAILABLE";

export interface MarketQuote {
  symbol: string;
  exchange: string;
  last_price: number;
  open_price?: number;
  high_price?: number;
  low_price?: number;
  previous_close?: number;
  change?: number;
  change_percent?: number;
  volume?: number;
  bid_price?: number;
  ask_price?: number;
  timestamp: string;
  data_status: DataStatus;
  provider: string;
}

export interface MarketStatus {
  exchange: string;
  timezone: string;
  current_time: string;
  is_open: boolean;
  session: string;
  is_trading_day: boolean;
  holiday_name?: string;
  next_open: string;
  next_close?: string;
  trading_hours: {
    pre_open: string;
    regular: string;
    post_market: string;
  };
}
