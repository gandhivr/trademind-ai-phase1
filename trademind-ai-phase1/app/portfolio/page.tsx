'use client';

import React, { useState, useEffect } from "react";
import {
  BriefcaseBusiness,
  Plus,
  ArrowRight,
  TrendingUp,
  TrendingDown,
  Layers,
  History,
  PieChart,
  ShieldAlert,
  Calculator,
  Archive,
  RefreshCcw,
  CheckCircle2,
} from "lucide-react";
import { formatINR, formatPercent } from "@/lib/formatters";
import {
  fetchPortfolios,
  createPortfolio,
  fetchPortfolioTransactions,
  fetchPortfolioAllocation,
  PortfolioData,
  TransactionRecord,
  PortfolioAllocation,
} from "@/services/portfolioService";
import { TransactionModal } from "@/components/portfolio/TransactionModal";
import { RiskDashboard } from "@/components/portfolio/RiskDashboard";
import { PositionSizingCalculator } from "@/components/portfolio/PositionSizingCalculator";
import { PortfolioSummary } from "@/components/portfolio/PortfolioSummary";

export default function PortfolioPage() {
  const [portfolios, setPortfolios] = useState<PortfolioData[]>([]);
  const [selectedPortfolioId, setSelectedPortfolioId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"holdings" | "transactions" | "allocation" | "risk" | "sizing">("holdings");
  const [transactions, setTransactions] = useState<TransactionRecord[]>([]);
  const [allocation, setAllocation] = useState<PortfolioAllocation | null>(null);

  const [loading, setLoading] = useState(true);
  const [isTradeModalOpen, setIsTradeModalOpen] = useState(false);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);

  // New portfolio form state
  const [newPortName, setNewPortName] = useState("");
  const [newPortDesc, setNewPortDesc] = useState("");
  const [newPortCapital, setNewPortCapital] = useState(1000000);

  const loadData = async () => {
    setLoading(true);
    const data = await fetchPortfolios(false);
    setPortfolios(data);
    if (data.length > 0) {
      const activeId = selectedPortfolioId && data.some((p) => p.id === selectedPortfolioId)
        ? selectedPortfolioId
        : data[0].id;
      setSelectedPortfolioId(activeId);
    }
    setLoading(false);
  };

  useEffect(() => {
    loadData();
  }, []);

  const currentPortfolio = portfolios.find((p) => p.id === selectedPortfolioId) || portfolios[0];

  useEffect(() => {
    async function loadSubData() {
      if (currentPortfolio) {
        if (activeTab === "transactions") {
          const txs = await fetchPortfolioTransactions(currentPortfolio.id);
          setTransactions(txs);
        } else if (activeTab === "allocation") {
          const alloc = await fetchPortfolioAllocation(currentPortfolio.id);
          setAllocation(alloc);
        }
      }
    }
    loadSubData();
  }, [currentPortfolio, activeTab]);

  const handleCreatePortfolio = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPortName.trim()) return;
    const created = await createPortfolio({
      name: newPortName.trim(),
      description: newPortDesc.trim() || undefined,
      initial_virtual_balance: newPortCapital,
      base_currency: "INR",
    });
    if (created) {
      setNewPortName("");
      setNewPortDesc("");
      setIsCreateModalOpen(false);
      await loadData();
      setSelectedPortfolioId(created.id);
    }
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-150">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2 text-xs font-mono text-emerald-400 uppercase tracking-widest mb-1">
            <BriefcaseBusiness size={14} />
            <span>PHASE 6 INSTITUTIONAL PORTFOLIO & RISK ENGINE</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Portfolio Management</h1>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            User-isolated Indian equity portfolios with multi-asset VaR/CVaR, transaction accounting & statutory costs.
          </p>
        </div>

        <div className="flex items-center gap-2 self-start sm:self-auto">
          <button
            onClick={() => setIsCreateModalOpen(true)}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-700 transition-all"
          >
            <Plus size={14} />
            <span>New Portfolio</span>
          </button>
          {currentPortfolio && (
            <button
              onClick={() => setIsTradeModalOpen(true)}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-lg shadow-blue-600/20 transition-all"
            >
              <span>Record Trade</span>
            </button>
          )}
        </div>
      </div>

      {/* Portfolio Selector Tabs */}
      {portfolios.length > 0 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-1 scrollbar-none">
          {portfolios.map((p) => {
            const isSelected = p.id === currentPortfolio?.id;
            return (
              <button
                key={p.id}
                onClick={() => setSelectedPortfolioId(p.id)}
                className={`px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all whitespace-nowrap ${
                  isSelected
                    ? "bg-blue-600 text-white shadow-md shadow-blue-600/20"
                    : "bg-[#090F1C] text-slate-400 hover:text-slate-200 border border-slate-800"
                }`}
              >
                {p.name} ({p.base_currency})
              </button>
            );
          })}
        </div>
      )}

      {/* Top KPI Card Bar */}
      {currentPortfolio ? (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="p-3.5 rounded-xl bg-[#090F1C] border border-slate-800">
            <span className="text-[10px] font-mono uppercase text-slate-400 block">Total Portfolio Value</span>
            <span className="text-xl font-bold font-mono text-white mt-1 block">
              {formatINR(currentPortfolio.total_portfolio_value)}
            </span>
            <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Equity + Cash</span>
          </div>

          <div className="p-3.5 rounded-xl bg-[#090F1C] border border-slate-800">
            <span className="text-[10px] font-mono uppercase text-slate-400 block">Available Cash</span>
            <span className="text-xl font-bold font-mono text-emerald-400 mt-1 block">
              {formatINR(currentPortfolio.cash_balance)}
            </span>
            <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Liquid INR Margin</span>
          </div>

          <div className="p-3.5 rounded-xl bg-[#090F1C] border border-slate-800">
            <span className="text-[10px] font-mono uppercase text-slate-400 block">Invested Capital</span>
            <span className="text-xl font-bold font-mono text-slate-200 mt-1 block">
              {formatINR(currentPortfolio.total_invested)}
            </span>
            <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">{currentPortfolio.holdings_count} Holdings</span>
          </div>

          <div className="p-3.5 rounded-xl bg-[#090F1C] border border-slate-800">
            <span className="text-[10px] font-mono uppercase text-slate-400 block">Unrealized P&L</span>
            <span
              className={`text-xl font-bold font-mono mt-1 block ${
                currentPortfolio.total_unrealized_pnl >= 0 ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {currentPortfolio.total_unrealized_pnl >= 0 ? "+" : ""}
              {formatINR(currentPortfolio.total_unrealized_pnl)}
            </span>
            <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Mark-to-market</span>
          </div>

          <div className="p-3.5 rounded-xl bg-[#090F1C] border border-slate-800">
            <span className="text-[10px] font-mono uppercase text-slate-400 block">Realized P&L</span>
            <span
              className={`text-xl font-bold font-mono mt-1 block ${
                currentPortfolio.total_realized_pnl >= 0 ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {currentPortfolio.total_realized_pnl >= 0 ? "+" : ""}
              {formatINR(currentPortfolio.total_realized_pnl)}
            </span>
            <span className="text-[10px] text-slate-500 font-mono mt-0.5 block">Exits & Dividends</span>
          </div>
        </div>
      ) : (
        <PortfolioSummary />
      )}

      {/* Sub-Tabs Navigation */}
      <div className="flex items-center gap-1.5 border-b border-slate-800 pb-2">
        {[
          { key: "holdings", label: "Consolidated Holdings", icon: Layers },
          { key: "transactions", label: "Transaction Audit Trail", icon: History },
          { key: "allocation", label: "Asset Allocation", icon: PieChart },
          { key: "risk", label: "Advanced Risk Engine", icon: ShieldAlert },
          { key: "sizing", label: "Position Sizing Calculator", icon: Calculator },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as any)}
              className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-mono font-bold transition-all ${
                isActive
                  ? "bg-slate-800 text-white border border-slate-700 shadow-sm"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-900"
              }`}
            >
              <Icon size={14} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Tab 1: Consolidated Holdings */}
      {activeTab === "holdings" && currentPortfolio && (
        <div className="rounded-2xl bg-[#090F1C] border border-slate-800/80 overflow-hidden shadow-sm">
          {currentPortfolio.holdings.length === 0 ? (
            <div className="p-12 text-center text-xs font-mono text-slate-400 space-y-3">
              <p>No securities currently held in this portfolio.</p>
              <button
                onClick={() => setIsTradeModalOpen(true)}
                className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold transition-all"
              >
                Record Your First Buy Transaction
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono text-left">
                <thead>
                  <tr className="border-b border-slate-800 bg-[#060B16] text-slate-400">
                    <th className="py-3 px-4">Instrument</th>
                    <th className="py-3 px-4">Sector</th>
                    <th className="py-3 px-4 text-right">Qty</th>
                    <th className="py-3 px-4 text-right">Avg Buy Price</th>
                    <th className="py-3 px-4 text-right">LTP / Current</th>
                    <th className="py-3 px-4 text-right">Invested</th>
                    <th className="py-3 px-4 text-right">Current Value</th>
                    <th className="py-3 px-4 text-right">Unrealized P&L</th>
                    <th className="py-3 px-4 text-right">Weight %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/40">
                  {currentPortfolio.holdings.map((h) => {
                    const isProfit = h.unrealized_pnl >= 0;
                    return (
                      <tr key={h.id} className="hover:bg-slate-900/30 transition-colors">
                        <td className="py-3 px-4">
                          <span className="font-bold text-white block">{h.stock.symbol}</span>
                          <span className="text-[10px] text-slate-500 font-mono">{h.exchange}</span>
                        </td>
                        <td className="py-3 px-4 text-slate-300">{h.sector || "Diversified"}</td>
                        <td className="py-3 px-4 text-right font-bold text-white">{h.quantity}</td>
                        <td className="py-3 px-4 text-right text-slate-300">₹{h.average_buy_price.toFixed(2)}</td>
                        <td className="py-3 px-4 text-right font-bold text-white">₹{h.current_price.toFixed(2)}</td>
                        <td className="py-3 px-4 text-right text-slate-300">{formatINR(h.invested_value)}</td>
                        <td className="py-3 px-4 text-right font-bold text-white">{formatINR(h.current_value)}</td>
                        <td className={`py-3 px-4 text-right font-bold ${isProfit ? "text-emerald-400" : "text-rose-400"}`}>
                          {isProfit ? "+" : ""}
                          {formatINR(h.unrealized_pnl)}
                          <span className="block text-[10px] font-normal">
                            ({isProfit ? "+" : ""}{h.unrealized_pnl_percent.toFixed(2)}%)
                          </span>
                        </td>
                        <td className="py-3 px-4 text-right text-blue-400 font-bold">{h.weight_percent.toFixed(2)}%</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Transaction Audit Trail */}
      {activeTab === "transactions" && (
        <div className="rounded-2xl bg-[#090F1C] border border-slate-800/80 overflow-hidden shadow-sm">
          {transactions.length === 0 ? (
            <div className="p-8 text-center text-xs font-mono text-slate-400">
              No transaction history recorded for this portfolio.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono text-left">
                <thead>
                  <tr className="border-b border-slate-800 bg-[#060B16] text-slate-400">
                    <th className="py-3 px-4">Date / Time (UTC)</th>
                    <th className="py-3 px-4">Type</th>
                    <th className="py-3 px-4">Symbol</th>
                    <th className="py-3 px-4 text-right">Qty</th>
                    <th className="py-3 px-4 text-right">Price</th>
                    <th className="py-3 px-4 text-right">Gross Turnover</th>
                    <th className="py-3 px-4 text-right">Statutory Fees</th>
                    <th className="py-3 px-4 text-right">Net Cash Impact</th>
                    <th className="py-3 px-4 text-right">Realized P&L</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/40">
                  {transactions.map((tx) => {
                    const isBuy = tx.transaction_type === "BUY";
                    return (
                      <tr key={tx.id} className="hover:bg-slate-900/30 transition-colors">
                        <td className="py-3 px-4 text-slate-400 text-[11px]">
                          {new Date(tx.execution_timestamp).toLocaleString("en-IN")}
                        </td>
                        <td className="py-3 px-4">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                              isBuy
                                ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                                : tx.transaction_type === "SELL"
                                ? "bg-rose-500/20 text-rose-400 border border-rose-500/30"
                                : "bg-blue-500/20 text-blue-400 border border-blue-500/30"
                            }`}
                          >
                            {tx.transaction_type}
                          </span>
                        </td>
                        <td className="py-3 px-4 font-bold text-white">{tx.symbol}</td>
                        <td className="py-3 px-4 text-right">{tx.quantity}</td>
                        <td className="py-3 px-4 text-right">₹{tx.price.toFixed(2)}</td>
                        <td className="py-3 px-4 text-right">{formatINR(tx.quantity * tx.price)}</td>
                        <td className="py-3 px-4 text-right text-amber-400">₹{tx.total_charges.toFixed(2)}</td>
                        <td className={`py-3 px-4 text-right font-bold ${tx.net_amount >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                          {tx.net_amount >= 0 ? `+${formatINR(tx.net_amount)}` : `-${formatINR(Math.abs(tx.net_amount))}`}
                        </td>
                        <td className="py-3 px-4 text-right">
                          {tx.realized_pnl !== null && tx.realized_pnl !== undefined ? (
                            <span className={tx.realized_pnl >= 0 ? "text-emerald-400 font-bold" : "text-rose-400 font-bold"}>
                              {tx.realized_pnl >= 0 ? "+" : ""}
                              {formatINR(tx.realized_pnl)}
                            </span>
                          ) : (
                            <span className="text-slate-500">—</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Asset Allocation */}
      {activeTab === "allocation" && allocation && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* By Stock */}
          <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 space-y-3">
            <h4 className="text-xs font-bold text-slate-200 uppercase tracking-wider">Allocation by Stock</h4>
            <div className="space-y-2">
              {allocation.by_stock.map((item) => (
                <div key={item.category} className="space-y-1">
                  <div className="flex justify-between text-xs font-mono">
                    <span className="text-white font-bold">{item.category}</span>
                    <span className="text-slate-400">{item.weight_percent.toFixed(1)}%</span>
                  </div>
                  <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                    <div className="h-full bg-blue-500 rounded-full" style={{ width: `${Math.min(100, item.weight_percent)}%` }} />
                  </div>
                </div>
              ))}
              <div className="space-y-1 pt-2 border-t border-slate-800">
                <div className="flex justify-between text-xs font-mono">
                  <span className="text-emerald-400 font-bold">CASH BALANCE</span>
                  <span className="text-emerald-400 font-bold">{allocation.cash_percent.toFixed(1)}%</span>
                </div>
                <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                  <div className="h-full bg-emerald-500 rounded-full" style={{ width: `${Math.min(100, allocation.cash_percent)}%` }} />
                </div>
              </div>
            </div>
          </div>

          {/* By Sector */}
          <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 space-y-3">
            <h4 className="text-xs font-bold text-slate-200 uppercase tracking-wider">Allocation by Sector</h4>
            <div className="space-y-2">
              {allocation.by_sector.map((item) => (
                <div key={item.category} className="space-y-1">
                  <div className="flex justify-between text-xs font-mono">
                    <span className="text-white font-bold">{item.category}</span>
                    <span className="text-slate-400">{item.weight_percent.toFixed(1)}%</span>
                  </div>
                  <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                    <div className="h-full bg-purple-500 rounded-full" style={{ width: `${Math.min(100, item.weight_percent)}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* By Exchange */}
          <div className="p-5 rounded-2xl bg-[#090F1C] border border-slate-800/80 space-y-3">
            <h4 className="text-xs font-bold text-slate-200 uppercase tracking-wider">Allocation by Exchange</h4>
            <div className="space-y-2">
              {allocation.by_exchange.map((item) => (
                <div key={item.category} className="space-y-1">
                  <div className="flex justify-between text-xs font-mono">
                    <span className="text-white font-bold">{item.category}</span>
                    <span className="text-slate-400">{item.weight_percent.toFixed(1)}%</span>
                  </div>
                  <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                    <div className="h-full bg-amber-500 rounded-full" style={{ width: `${Math.min(100, item.weight_percent)}%` }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Tab 4: Advanced Risk Profile */}
      {activeTab === "risk" && currentPortfolio && (
        <RiskDashboard portfolioId={currentPortfolio.id} />
      )}

      {/* Tab 5: Position Sizing Calculator */}
      {activeTab === "sizing" && (
        <PositionSizingCalculator />
      )}

      {/* Trade Entry Modal */}
      {currentPortfolio && (
        <TransactionModal
          isOpen={isTradeModalOpen}
          onClose={() => setIsTradeModalOpen(false)}
          portfolioId={currentPortfolio.id}
          onSuccess={loadData}
        />
      )}

      {/* Create Portfolio Modal */}
      {isCreateModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl bg-[#0B1322] border border-slate-800 shadow-2xl p-5 space-y-4">
            <h3 className="text-base font-bold text-white">Create New Portfolio</h3>
            <form onSubmit={handleCreatePortfolio} className="space-y-3">
              <div>
                <label className="text-xs font-mono text-slate-400 block mb-1">Portfolio Name</label>
                <input
                  type="text"
                  value={newPortName}
                  onChange={(e) => setNewPortName(e.target.value)}
                  placeholder="e.g. Dividend Yield Portfolio"
                  className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm text-white focus:outline-none focus:border-blue-500"
                  required
                />
              </div>
              <div>
                <label className="text-xs font-mono text-slate-400 block mb-1">Description (Optional)</label>
                <input
                  type="text"
                  value={newPortDesc}
                  onChange={(e) => setNewPortDesc(e.target.value)}
                  placeholder="e.g. Focused large-cap swing strategy"
                  className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm text-white focus:outline-none focus:border-blue-500"
                />
              </div>
              <div>
                <label className="text-xs font-mono text-slate-400 block mb-1">Initial Virtual Capital (INR)</label>
                <input
                  type="number"
                  min="10000"
                  step="10000"
                  value={newPortCapital}
                  onChange={(e) => setNewPortCapital(Number(e.target.value))}
                  className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-blue-500"
                  required
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsCreateModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-mono text-slate-400 hover:text-white bg-slate-900 border border-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl text-xs font-bold font-mono text-white bg-blue-600 hover:bg-blue-500 shadow-lg shadow-blue-600/20"
                >
                  Create
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
