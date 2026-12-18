export interface NewsItem {
  id: string;
  title: string;
  summary: string;
  source: string;
  category: "Market" | "Corporate" | "Macro" | "IPO" | "AI Insight";
  sentiment: "Bullish" | "Bearish" | "Neutral";
  sentimentScore: number;
  timestamp: string;
  relatedSymbols: string[];
}
