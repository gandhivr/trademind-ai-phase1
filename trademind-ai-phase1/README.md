# TradeMind AI — Institutional Indian Stock Market Prediction Studio (Phase 1)

TradeMind AI is a dark fintech trading terminal and quantitative stock analytics platform built specifically for Indian markets (NSE & BSE equities and indices). It provides algorithmic price forecasting, multi-timeframe pattern detection, technical indicator alignment, news intelligence sentiment analysis, and simulated paper order execution.

---

## 🌟 Key Features

### 1. Institutional Dark Terminal Design
- Designed with Bloomberg / TradingView / Zerodha Kite institutional ergonomics.
- Deep navy/charcoal background (`#070B14`, `#090F1C`), subtle borders (`border-slate-800`), electric blue accents (`#3B82F6`), positive emerald gains (`#10B981`), and negative crimson cuts (`#EF4444`).
- Inter font typography, tabular monetary formatting, and compact desktop & mobile layouts.

### 2. Desktop & Mobile Navigation (12 Full Routes)
1. **Dashboard (`/`)**: Real-time benchmarks (NIFTY 50, BANK NIFTY, SENSEX, INDIA VIX), multi-period interactive benchmark chart, AI Market Sentiment gauge, Top Opportunities table, Watchlist, and News Intelligence.
2. **AI Prediction Studio (`/prediction`)**: Flagship screen featuring forecast price ranges, directional probabilities, confidence score (%), multi-horizon tabs (Intraday, Swing, Positional, Long-term), interactive candlestick chart with projected target levels (Entry Zone, Stop-Loss, Targets 1/2/3), and Explainable AI (XAI) feature attribution.
3. **Stock Screener (`/screener`)**: Multi-metric filtering by sector, valuation (P/E, P/B), AI conviction, and price momentum.
4. **Intraday Scanner (`/scanner`)**: High-frequency pattern discovery for Breakouts, Volume Surges (>2.5x), RSI Momentum, VWAP Crossovers, EMA Golden Crosses, and High RVOL.
5. **Swing Trading (`/swing`)**: Curated multi-day momentum trade setups with defined risk-reward ratios (1:2.5+), target zones, and stop losses.
6. **Stock Analysis (`/analysis`)**: Deep dive technical oscillator panel (RSI 14, MACD 12/26/9), overlay toggles (EMA 20/50/200, VWAP, Bollinger Bands), classic Daily Pivot Points (S1/S2/P/R1/R2), and audited corporate fundamentals (ROE, ROCE, P/E, EPS, institutional shareholding pattern).
7. **News Intelligence (`/news`)**: Natural language financial wire with real-time AI sentiment scoring (Bullish / Neutral / Bearish).
8. **Watchlist (`/watchlist`)**: Multi-list tracker with instant symbol search, quick add/remove, and mini-sparklines.
9. **Portfolio (`/portfolio`)**: Consolidated account view with Total Portfolio Value, Available Cash, Invested Margin, and Unrealized P&L.
10. **Paper Trading (`/paper-trading`)**: Interactive order execution pad with ₹10,00,000 INR demo capital, supporting Market and Limit Buy/Sell orders, active position tracking, and simulated order book history.
11. **Strategy Backtesting (`/backtesting`)**: Walk-forward strategy validation simulator testing EMA Golden Crosses, RSI Mean Reversion, and VWAP Volatility Breakouts against historical regimes.
12. **Settings (`/settings`)**: Exchange preference (NSE/BSE), risk tolerance calibration, and demo capital reset.

### 3. Top Navigation & Global Search
- **Global Stock Search**: Trigger via `Ctrl + K` or `Cmd + K` or search bar to instantly query and jump to any Indian stock.
- **NSE / BSE Switcher**: Instant exchange toggle synced across all components via Zustand.
- **Simulated Feed Indicator**: Clear notification that the application operates in demo mode.
- **Notifications Popover**: In-terminal alert stream for breakout signals and model updates.

### 4. Interactive Charting
- **TradingView Lightweight Charts v5**: High-performance canvas-based candlestick rendering, responsive resizing, volume histogram sub-series, crosshair inspection, and target price lines.
- **Recharts Area & Multi-Composed Charts**: Benchmark area fills, RSI oscillator bands, and MACD divergence histograms.

---

## 🛠️ Technology Stack

- **Framework**: Next.js 15 (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS, PostCSS, clsx, tailwind-merge
- **Icons**: Lucide React
- **Charting**: TradingView Lightweight Charts (`lightweight-charts`), Recharts
- **State Management**: Zustand
- **Font**: Inter (`next/font/google`)

---

## 📁 Project Architecture

```
├── app/
│   ├── layout.tsx             # Root layout with Inter font and AppShell
│   ├── globals.css            # Dark fintech styling tokens and utilities
│   ├── page.tsx               # Main Institutional Dashboard
│   ├── prediction/page.tsx    # Flagship AI Prediction Studio
│   ├── analysis/page.tsx      # Stock Technical & Fundamental Analysis
│   ├── scanner/page.tsx       # Intraday Algorithmic Scanner
│   ├── screener/page.tsx      # Multi-Factor Stock Screener
│   ├── swing/page.tsx         # Swing Trading Setups
│   ├── news/page.tsx          # News Intelligence Wire
│   ├── watchlist/page.tsx     # Watchlist Management
│   ├── portfolio/page.tsx     # Portfolio & Holdings Overview
│   ├── paper-trading/page.tsx # Paper Trading Terminal
│   ├── backtesting/page.tsx   # Strategy Backtesting Lab
│   └── settings/page.tsx      # Preferences & Demo Capital Reset
├── components/
│   ├── layout/                # Sidebar, TopNav, MobileNav, GlobalSearchModal, NotificationDropdown
│   ├── dashboard/             # MarketOverview, MarketChart, SentimentWidget, TopOpportunities, WatchlistWidget, NewsFeed
│   ├── prediction/            # PredictionHeader, PredictionOverview, AIExplanationCard, TechnicalSummary
│   ├── analysis/              # TechnicalIndicatorsPanel, FundamentalsGrid
│   ├── scanner/               # ScannerResultsTable
│   ├── portfolio/             # OrderModal, PortfolioSummary, PositionsTable
│   ├── charts/                # TradingViewLightweightChart, MiniSparkline
│   └── common/                # MarketCard, StockSearch, StockTable, PredictionCard, TechnicalIndicator, NewsCard, WatchlistCard, RiskRewardCard, Badge, Modal, Tabs
├── lib/
│   ├── formatters.ts          # Indian Rupee (₹), Lakhs, Crores & % formatters
│   ├── mock-stocks-data.ts    # Comprehensive Indian equities, indices, and predictions dataset
│   └── utils.ts               # Classnames helper (cn)
├── store/
│   └── useMarketStore.ts      # Global Zustand store for exchange, watchlist, paper trades, search
└── types/                     # Clean TypeScript definitions for stocks, predictions, scanner, news, portfolio
```

---

## 🚀 Getting Started

### 1. Prerequisites
- Node.js 20.9+ recommended (Node.js 22+ supported)
- npm or pnpm

### 2. Installation
```bash
# Clone or navigate to the repository
cd trademind-ai-phase1/trademind-ai-phase1

# Install all dependencies
npm install
```

### 3. Running the Development Server
```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your web browser.

### 4. Building for Production
```bash
npm run build
npm run start
```

---

## ⚠️ Important Disclaimer (Phase 1)
TradeMind AI Phase 1 is a frontend prototype with rich local simulated data for user interface and workflow evaluation. No real live market broker feed or real AI predictions are included in this phase. Do not use this prototype for real financial trading decisions.
