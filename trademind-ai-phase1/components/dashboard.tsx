'use client';

import { useMemo, useState } from "react";
import {
  Activity, ArrowDownRight, ArrowUpRight, Bell, BrainCircuit, BriefcaseBusiness,
  CandlestickChart, ChevronDown, CircleHelp, Clock3, Command, Compass, Gauge,
  LayoutDashboard, Menu, Newspaper, Search, Settings2, ShieldCheck, SlidersHorizontal,
  Sparkles, Star, TrendingUp, Wallet, X, Zap
} from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { chartData, indices, stocks } from "@/lib/demo-data";

const navItems = [
  { label: "Dashboard", icon: LayoutDashboard },
  { label: "AI Prediction Studio", icon: BrainCircuit },
  { label: "Stock Screener", icon: SlidersHorizontal },
  { label: "Intraday Scanner", icon: Zap },
  { label: "Swing Trading", icon: TrendingUp },
  { label: "Stock Analysis", icon: CandlestickChart },
  { label: "News Intelligence", icon: Newspaper },
  { label: "Watchlist", icon: Star },
  { label: "Portfolio", icon: BriefcaseBusiness },
  { label: "Paper Trading", icon: Wallet },
  { label: "Backtesting", icon: Activity },
];

export default function Dashboard() {
  const [active, setActive] = useState("Dashboard");
  const [period, setPeriod] = useState("1D");
  const [query, setQuery] = useState("");
  const [market, setMarket] = useState("NSE");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [watchlist, setWatchlist] = useState(["RELIANCE", "HDFCBANK", "INFY"]);
  const filtered = useMemo(() => stocks.filter(s => `${s.symbol} ${s.name}`.toLowerCase().includes(query.toLowerCase())), [query]);

  function toggleWatch(symbol: string) {
    setWatchlist(current => current.includes(symbol) ? current.filter(x => x !== symbol) : [...current, symbol]);
  }

  return (
    <main className="app-shell">
      {mobileOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><BrainCircuit size={21} /></div>
          <div><strong>TradeMind<span> AI</span></strong><small>MARKET INTELLIGENCE</small></div>
          <button className="icon-button mobile-close" onClick={() => setMobileOpen(false)} aria-label="Close menu"><X size={18}/></button>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="nav-list">
          {navItems.map(({ label, icon: Icon }) => (
            <button key={label} className={`nav-item ${active === label ? "active" : ""}`} onClick={() => { setActive(label); setMobileOpen(false); }}>
              <Icon size={17}/><span>{label}</span>{label === "AI Prediction Studio" && <span className="nav-new">AI</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="upgrade-card"><div className="upgrade-icon"><Sparkles size={16}/></div><strong>Your edge, evolving.</strong><p>AI insights will get smarter as validated data grows.</p><span>PHASE 1 · DEMO MODE</span></div>
          <button className="nav-item"><Settings2 size={17}/><span>Settings</span></button>
          <button className="nav-item"><CircleHelp size={17}/><span>Help & documentation</span></button>
          <div className="user-mini"><div className="avatar">TM</div><div><strong>Personal workspace</strong><small>Local demo account</small></div><ChevronDown size={15}/></div>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button menu-toggle" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={20}/></button>
            <div className="breadcrumb">Workspace <span>/</span> <strong>{active}</strong></div>
          </div>
          <div className="topbar-actions">
            <div className="market-switch"><button className={market === "NSE" ? "selected" : ""} onClick={() => setMarket("NSE")}>NSE</button><button className={market === "BSE" ? "selected" : ""} onClick={() => setMarket("BSE")}>BSE</button></div>
            <div className="market-status"><i/> Market data demo</div>
            <button className="icon-button notification" aria-label="Notifications"><Bell size={18}/><b/></button>
            <div className="avatar top-avatar">TM</div>
          </div>
        </header>

        <div className="content">
          <div className="welcome-row">
            <div><div className="eyebrow"><span className="eyebrow-dot"/> TUESDAY, 17 NOVEMBER 2026</div><h1>Market overview<span className="period-dot">.</span></h1><p className="subheading">Your market intelligence, all in one place.</p></div>
            <div className="session-pill"><Clock3 size={14}/> Illustrative session <span>·</span> Demo</div>
          </div>

          <div className="notice"><div className="notice-icon"><ShieldCheck size={17}/></div><div><strong>Demo environment</strong><span>All prices, signals and charts are illustrative sample data — not live quotes or investment recommendations.</span></div><span className="notice-tag">PHASE 1</span></div>

          <section className="section-block">
            <div className="section-heading"><div><h2>Market pulse</h2><p>Key Indian market benchmarks</p></div><button className="subtle-button">View markets <ArrowUpRight size={14}/></button></div>
            <div className="index-grid">
              {indices.map((item, i) => <div className="index-card" key={item.name}><div className="index-top"><span>{item.name}</span><span className="index-symbol">{i === 3 ? "VOLATILITY" : "INDEX"}</span></div><div className="index-value">{item.value}</div><div className={`index-change ${item.positive ? "positive" : "negative"}`}>{item.positive ? <ArrowUpRight size={14}/> : <ArrowDownRight size={14}/>} {item.change} <span>{item.note}</span></div><div className="sparkline"><div className={`sparkline-fill ${item.positive ? "up" : "down"}`}/></div></div>)}
            </div>
          </section>

          <div className="main-grid">
            <section className="panel chart-panel">
              <div className="panel-heading"><div><div className="panel-kicker">MARKET PERFORMANCE</div><h2>NIFTY 50 <span className="live-chip">DEMO</span></h2></div><button className="more-button"><span>•••</span></button></div>
              <div className="chart-price-row"><div><strong>24,812.35</strong><span className="positive"><ArrowUpRight size={14}/> +157.80 (0.64%)</span></div><div className="period-tabs">{["1D","1W","1M","3M","1Y"].map(p => <button key={p} className={period === p ? "chosen" : ""} onClick={() => setPeriod(p)}>{p}</button>)}</div></div>
              <div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chartData} margin={{ top: 12, right: 4, left: -18, bottom: 0 }}><defs><linearGradient id="marketFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#6b8cff" stopOpacity={0.25}/><stop offset="95%" stopColor="#6b8cff" stopOpacity={0}/></linearGradient></defs><CartesianGrid stroke="#202c3d" strokeDasharray="3 5" vertical={false}/><XAxis dataKey="time" tick={{ fill: "#73839a", fontSize: 10 }} axisLine={false} tickLine={false} interval={2}/><YAxis domain={["dataMin - 70","dataMax + 50"]} tick={{ fill: "#73839a", fontSize: 10 }} axisLine={false} tickLine={false} tickFormatter={(v) => `${(v/1000).toFixed(2)}k`}/><Tooltip contentStyle={{ background: "#101827", border: "1px solid #29364a", borderRadius: 10, color: "#e8eef9", fontSize: 12 }} formatter={(v) => [Number(v).toLocaleString("en-IN"), "NIFTY"]}/><Area type="monotone" dataKey="value" stroke="#7b96ff" strokeWidth={2.4} fill="url(#marketFill)" activeDot={{ r: 4, fill: "#91a7ff", stroke: "#101827", strokeWidth: 2 }}/></AreaChart></ResponsiveContainer></div>
              <div className="chart-footer"><span><i className="legend-line"/> NIFTY 50 · Sample series</span><span>Source: Local demo dataset</span></div>
            </section>

            <section className="panel sentiment-panel">
              <div className="panel-heading"><div><div className="panel-kicker">MARKET REGIME MODEL</div><h2>AI sentiment</h2></div><div className="ai-icon"><BrainCircuit size={18}/></div></div>
              <div className="sentiment-score"><div className="sentiment-ring"><div><strong>68</strong><small>/ 100</small></div></div><div><span className="sentiment-label">NEUTRAL → BULLISH</span><h3>Constructive momentum</h3><p>Illustrative demo assessment</p></div></div>
              <div className="sentiment-meter"><div/></div><div className="meter-labels"><span>Bearish</span><span>Neutral</span><span>Bullish</span></div>
              <div className="insight-box"><Sparkles size={15}/><p>Sample insight: benchmark momentum is positive, while volatility remains moderate. Wait for price and volume confirmation.</p></div>
              <div className="sentiment-foot"><span>Model status</span><strong><i/> Demo only</strong></div>
            </section>
          </div>

          <section className="section-block opportunities">
            <div className="section-heading"><div><h2>Watchlist & opportunities</h2><p>Stocks you are keeping an eye on</p></div><button className="subtle-button">Open watchlist <ArrowUpRight size={14}/></button></div>
            <div className="panel table-panel">
              <div className="table-toolbar"><div className="table-title"><Command size={15}/> My watchlist <span>{watchlist.length} symbols</span></div><label className="search-box"><Search size={15}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search stocks..." /></label></div>
              <div className="table-scroll"><table><thead><tr><th>STOCK</th><th>LAST PRICE</th><th>CHANGE</th><th>VOLUME</th><th>DEMO SIGNAL</th><th>RISK</th><th/></tr></thead><tbody>{filtered.filter(s => watchlist.includes(s.symbol)).map(s => <tr key={s.symbol}><td><div className="stock-name"><div className="stock-avatar">{s.symbol.slice(0,2)}</div><div><strong>{s.symbol}</strong><small>{s.name}</small></div></div></td><td className="numeric">₹{s.price}</td><td className={s.positive ? "positive numeric" : "negative numeric"}>{s.change}</td><td className="numeric muted-cell">{s.volume}</td><td><span className={`signal ${s.signal.toLowerCase()}`}>{s.signal}</span></td><td><span className="risk">{s.risk}</span></td><td><button className="star-button" onClick={() => toggleWatch(s.symbol)} aria-label={`Remove ${s.symbol} from watchlist`}><Star size={16} fill="#e9bd62" color="#e9bd62"/></button></td></tr>)}</tbody></table>{filtered.filter(s => watchlist.includes(s.symbol)).length === 0 && <div className="empty-state">No matching watchlist stocks. Search another symbol or add one below.</div>}</div>
              <div className="add-stock-row"><span>Quick add:</span>{stocks.filter(s => !watchlist.includes(s.symbol)).slice(0,3).map(s => <button key={s.symbol} onClick={() => toggleWatch(s.symbol)}>+ {s.symbol}</button>)}</div>
            </div>
          </section>

          <div className="bottom-grid">
            <section className="panel prediction-panel"><div className="panel-heading"><div><div className="panel-kicker">YOUR RESEARCH COPILOT</div><h2>AI Prediction Studio</h2></div><div className="ai-icon"><Sparkles size={18}/></div></div><p className="panel-description">Explore a stock with multi-factor analysis, forecast ranges and transparent risk levels.</p><div className="prediction-search"><Search size={16}/><input placeholder="Search a stock e.g. RELIANCE" /><button onClick={() => setActive("AI Prediction Studio")}>Analyze <ArrowUpRight size={14}/></button></div><div className="prediction-tags"><span><Activity size={13}/> Technicals</span><span><Newspaper size={13}/> News context</span><span><Gauge size={13}/> Risk profile</span></div></section>
            <section className="panel news-panel"><div className="panel-heading"><div><div className="panel-kicker">MARKET CONTEXT</div><h2>News intelligence</h2></div><button className="subtle-button">All news <ArrowUpRight size={14}/></button></div><div className="news-item"><div className="news-dot blue"/> <div><span className="news-meta">MARKET WRAP · SAMPLE</span><strong>Indian benchmark indices edge higher in illustrative market snapshot</strong><small>Demo headline · No live news connected</small></div></div><div className="news-item"><div className="news-dot violet"/> <div><span className="news-meta">SECTOR WATCH · SAMPLE</span><strong>Technology and banking stocks remain on the watchlist</strong><small>Demo headline · No live news connected</small></div></div></section>
          </div>

          <footer className="footer"><span>© 2026 TradeMind AI</span><span><i/> Phase 1 · Frontend prototype</span><span>Built for research, not guaranteed returns.</span></footer>
        </div>
      </section>

      <nav className="mobile-bottom-nav">
        <button className="active"><LayoutDashboard size={18}/><span>Home</span></button><button onClick={() => setActive("Stock Screener")}><Compass size={18}/><span>Discover</span></button><button onClick={() => setActive("AI Prediction Studio")}><BrainCircuit size={18}/><span>AI Studio</span></button><button onClick={() => setActive("Portfolio")}><Wallet size={18}/><span>Portfolio</span></button>
      </nav>
    </main>
  );
}
