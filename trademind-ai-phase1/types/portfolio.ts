export interface PaperPosition {
  id: string;
  symbol: string;
  name: string;
  type: "BUY" | "SELL";
  qty: number;
  avgPrice: number;
  currentPrice: number;
  pnl: number;
  pnlPercent: number;
  date: string;
  /** Exchange used to mark the position to the live market price (defaults to NSE). */
  exchange?: string;
}

export interface PaperOrder {
  id: string;
  symbol: string;
  name: string;
  type: "BUY" | "SELL";
  orderType: "MARKET" | "LIMIT" | "STOP_LOSS";
  qty: number;
  price: number;
  status: "EXECUTED" | "PENDING" | "CANCELLED";
  date: string;
}
