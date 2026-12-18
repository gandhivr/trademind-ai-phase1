export type PredictionHorizon = "intraday" | "swing" | "positional" | "longterm";

export interface PredictionData {
  symbol: string;
  horizon: PredictionHorizon;
  horizonLabel: string;
  timeframe: string;
  currentPrice: number;
  forecastRange: {
    low: number;
    high: number;
    target: number;
    median: number;
  };
  probabilities: {
    up: number;
    down: number;
    neutral: number;
  };
  confidenceScore: number;
  modelVersion: string;
  riskClassification: "Low" | "Medium" | "High";
  signal: "Bullish" | "Bearish" | "Neutral";
  signalStrength: "Strong" | "Moderate" | "Mild";
  explanation: {
    summary: string;
    catalysts: string[];
    technicalContext: string;
    volatilityRegime: string;
    risks: string[];
  };
  levels: {
    entryZone: [number, number];
    stopLoss: number;
    target1: number;
    target2: number;
    target3: number;
    riskRewardRatio: string;
  };
  indicators: {
    rsi: { value: number; signal: "Oversold" | "Bullish" | "Neutral" | "Bearish" | "Overbought" };
    macd: { value: number; signalLine: number; histogram: number; signal: "Bullish" | "Bearish" | "Neutral" };
    ema20: { value: number; position: "Above" | "Below" };
    ema50: { value: number; position: "Above" | "Below" };
    ema200: { value: number; position: "Above" | "Below" };
    vwap: { value: number; position: "Above" | "Below" };
    bollinger: { upper: number; middle: number; lower: number; stance: "Upper Band Touch" | "Middle Channel" | "Lower Band Touch" };
    adx: { value: number; trendStrength: "Strong Trend" | "Moderate Trend" | "Weak Trend" };
  };
}
