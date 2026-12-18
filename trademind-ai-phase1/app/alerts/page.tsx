'use client';

import React, { useState, useEffect } from "react";
import {
  Bell,
  Plus,
  Play,
  Pause,
  Trash2,
  RefreshCcw,
  Check,
  CheckCircle2,
  AlertTriangle,
  Activity,
  ShieldCheck,
  Clock,
  ExternalLink,
} from "lucide-react";
import { formatINR } from "@/lib/formatters";
import {
  fetchUserAlerts,
  createUserAlert,
  fetchNotifications,
  markNotificationAsRead,
  markAllNotificationsAsRead,
  UserAlertItem,
  InAppNotification,
} from "@/services/portfolioService";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<UserAlertItem[]>([]);
  const [notifications, setNotifications] = useState<InAppNotification[]>([]);
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [activeTab, setActiveTab] = useState<"alerts" | "notifications" | "history">("alerts");
  const [triggerHistory, setTriggerHistory] = useState<any[]>([]);

  const [loading, setLoading] = useState(true);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [evaluating, setEvaluating] = useState(false);
  const [evalMessage, setEvalMessage] = useState<string | null>(null);

  // New Alert Form state
  const [alertType, setAlertType] = useState("PRICE_ABOVE");
  const [symbol, setSymbol] = useState("RELIANCE");
  const [exchange, setExchange] = useState("NSE");
  const [operator, setOperator] = useState("GT");
  const [threshold, setThreshold] = useState<number>(3000);
  const [cooldown, setCooldown] = useState<number>(60);
  const [notes, setNotes] = useState<string>("");

  const loadAlertsAndNotifs = async () => {
    setLoading(true);
    const filter = statusFilter === "ALL" ? undefined : statusFilter;
    const aList = await fetchUserAlerts(filter);
    setAlerts(aList);

    const nData = await fetchNotifications();
    setNotifications(nData.notifications);
    setUnreadCount(nData.unread_count);

    // Fetch history
    try {
      const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      const hRes = await fetch(`${API_BASE}/alerts/history?limit=50`, { headers, cache: "no-store" });
      if (hRes.ok) {
        const json = await hRes.json();
        setTriggerHistory(json.data || []);
      }
    } catch (e) {
      console.debug("Failed to fetch trigger history", e);
    }

    setLoading(false);
  };

  useEffect(() => {
    loadAlertsAndNotifs();
  }, [statusFilter]);

  const handleCreateAlert = async (e: React.FormEvent) => {
    e.preventDefault();
    const created = await createUserAlert({
      alert_type: alertType,
      symbol: symbol.toUpperCase(),
      exchange: exchange,
      condition_operator: operator,
      threshold_value: threshold,
      cooldown_minutes: cooldown,
      notes: notes || undefined,
    });
    if (created) {
      setIsCreateModalOpen(false);
      setNotes("");
      await loadAlertsAndNotifs();
    }
  };

  const handleToggle = async (id: string) => {
    try {
      const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      await fetch(`${API_BASE}/alerts/${id}/toggle`, { method: "PATCH", headers });
      await loadAlertsAndNotifs();
    } catch (e) {
      console.error(e);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      await fetch(`${API_BASE}/alerts/${id}`, { method: "DELETE", headers });
      await loadAlertsAndNotifs();
    } catch (e) {
      console.error(e);
    }
  };

  const handleEvaluateNow = async () => {
    setEvaluating(true);
    setEvalMessage(null);
    try {
      const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      const res = await fetch(`${API_BASE}/alerts/evaluate`, { method: "POST", headers });
      if (res.ok) {
        const json = await res.json();
        setEvalMessage(json.message || "Evaluation cycle complete.");
        await loadAlertsAndNotifs();
      }
    } catch (e) {
      console.error(e);
    } finally {
      setEvaluating(false);
    }
  };

  const handleMarkRead = async (id: string) => {
    await markNotificationAsRead(id);
    await loadAlertsAndNotifs();
  };

  const handleMarkAllRead = async () => {
    await markAllNotificationsAsRead();
    await loadAlertsAndNotifs();
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-150">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2 text-xs font-mono text-purple-400 uppercase tracking-widest mb-1">
            <Bell size={14} />
            <span>PHASE 6 INTELLIGENT ALERTING ENGINE</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Intelligent Alerts & Notifications</h1>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Real-time threshold alerts across price, indicators, portfolio drawdown, and data feed health.
          </p>
        </div>

        <div className="flex items-center gap-2 self-start sm:self-auto">
          <button
            onClick={handleEvaluateNow}
            disabled={evaluating}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-slate-200 text-xs font-semibold border border-slate-700 transition-all"
          >
            <RefreshCcw size={14} className={evaluating ? "animate-spin" : ""} />
            <span>{evaluating ? "Evaluating..." : "Evaluate Now"}</span>
          </button>
          <button
            onClick={() => setIsCreateModalOpen(true)}
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-white text-xs font-bold shadow-lg shadow-purple-600/20 transition-all"
          >
            <Plus size={14} />
            <span>Create Alert</span>
          </button>
        </div>
      </div>

      {evalMessage && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs flex items-center gap-2">
          <CheckCircle2 size={16} />
          <span>{evalMessage}</span>
        </div>
      )}

      {/* Main Tabs */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-2">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setActiveTab("alerts")}
            className={`px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all ${activeTab === "alerts"
              ? "bg-purple-600 text-white shadow-md shadow-purple-600/20"
              : "text-slate-400 hover:text-white"
              }`}
          >
            Alert Rules ({alerts.length})
          </button>
          <button
            onClick={() => setActiveTab("notifications")}
            className={`px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all flex items-center gap-1.5 ${activeTab === "notifications"
              ? "bg-purple-600 text-white shadow-md shadow-purple-600/20"
              : "text-slate-400 hover:text-white"
              }`}
          >
            <span>In-App Notifications</span>
            {unreadCount > 0 && (
              <span className="px-1.5 py-0.5 rounded-full text-[9px] bg-rose-500 text-white font-bold">
                {unreadCount}
              </span>
            )}
          </button>
          <button
            onClick={() => setActiveTab("history")}
            className={`px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all ${activeTab === "history"
              ? "bg-purple-600 text-white shadow-md shadow-purple-600/20"
              : "text-slate-400 hover:text-white"
              }`}
          >
            Trigger History ({triggerHistory.length})
          </button>
        </div>

        {activeTab === "alerts" && (
          <div className="flex items-center gap-1.5 text-xs font-mono">
            {["ALL", "ACTIVE", "PAUSED"].map((f) => (
              <button
                key={f}
                onClick={() => setStatusFilter(f)}
                className={`px-2.5 py-1 rounded-lg ${statusFilter === f
                  ? "bg-slate-800 text-white border border-slate-700"
                  : "text-slate-500 hover:text-slate-300"
                  }`}
              >
                {f}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Tab 1: Alert Rules List */}
      {activeTab === "alerts" && (
        <div className="rounded-2xl bg-[#090F1C] border border-slate-800/80 overflow-hidden shadow-sm">
          {alerts.length === 0 ? (
            <div className="p-12 text-center text-xs font-mono text-slate-400 space-y-3">
              <p>No active alert rules configured.</p>
              <button
                onClick={() => setIsCreateModalOpen(true)}
                className="px-4 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-white text-xs font-bold transition-all"
              >
                Create Your First Alert
              </button>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono text-left">
                <thead>
                  <tr className="border-b border-slate-800 bg-[#060B16] text-slate-400">
                    <th className="py-3 px-4">Instrument</th>
                    <th className="py-3 px-4">Alert Type</th>
                    <th className="py-3 px-4">Condition</th>
                    <th className="py-3 px-4 text-right">Threshold</th>
                    <th className="py-3 px-4 text-center">Status</th>
                    <th className="py-3 px-4 text-center">Cooldown</th>
                    <th className="py-3 px-4">Last Evaluated</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/40">
                  {alerts.map((a) => {
                    const isActive = a.status === "ACTIVE";
                    return (
                      <tr key={a.id} className="hover:bg-slate-900/30 transition-colors">
                        <td className="py-3 px-4 font-bold text-white">
                          {a.symbol ? `${a.symbol} (${a.exchange})` : "Portfolio"}
                        </td>
                        <td className="py-3 px-4 text-slate-300">
                          <span className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-purple-300 text-[10px]">
                            {a.alert_type}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-slate-400 font-bold">{a.condition_operator}</td>
                        <td className="py-3 px-4 text-right font-bold text-white">
                          {a.alert_type.includes("PERCENT") || a.alert_type.includes("DRAWDOWN")
                            ? `${Number(a.threshold_value).toFixed(2)}%`
                            : `₹${Number(a.threshold_value).toLocaleString("en-IN")}`}
                        </td>
                        <td className="py-3 px-4 text-center">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold ${isActive
                              ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                              : "bg-amber-500/20 text-amber-400 border border-amber-500/30"
                              }`}
                          >
                            {a.status}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-center text-slate-400">{a.cooldown_minutes}m</td>
                        <td className="py-3 px-4 text-slate-400 text-[11px]">
                          {a.last_evaluated_at
                            ? new Date(a.last_evaluated_at).toLocaleTimeString("en-IN")
                            : "Pending"}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            <button
                              onClick={() => handleToggle(a.id)}
                              title={isActive ? "Pause Alert" : "Activate Alert"}
                              className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors"
                            >
                              {isActive ? <Pause size={12} /> : <Play size={12} />}
                            </button>
                            <button
                              onClick={() => handleDelete(a.id)}
                              title="Delete Alert"
                              className="p-1.5 rounded-lg bg-slate-800 hover:bg-rose-900/50 text-rose-400 transition-colors"
                            >
                              <Trash2 size={12} />
                            </button>
                          </div>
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

      {/* Tab 2: In-App Notifications */}
      {activeTab === "notifications" && (
        <div className="rounded-2xl bg-[#090F1C] border border-slate-800/80 p-5 space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800">
            <span className="text-xs font-bold text-slate-200">Terminal Notifications</span>
            {unreadCount > 0 && (
              <button
                onClick={handleMarkAllRead}
                className="text-xs font-mono text-purple-400 hover:text-purple-300 flex items-center gap-1 transition-colors"
              >
                <Check size={14} />
                <span>Mark All Read</span>
              </button>
            )}
          </div>

          {notifications.length === 0 ? (
            <div className="p-8 text-center text-xs font-mono text-slate-400">
              No notifications delivered yet.
            </div>
          ) : (
            <div className="divide-y divide-slate-800/50 space-y-2">
              {notifications.map((n) => (
                <div
                  key={n.id}
                  className={`p-3.5 rounded-xl flex items-start justify-between gap-3 transition-colors ${n.is_read ? "bg-[#060B16] text-slate-400" : "bg-purple-950/20 border border-purple-500/20 text-white"
                    }`}
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold">{n.title}</span>
                      <span className="text-[10px] text-slate-500 font-mono">
                        {new Date(n.created_at).toLocaleTimeString("en-IN")}
                      </span>
                    </div>
                    <p className="text-xs text-slate-300 font-mono">{n.message}</p>
                  </div>
                  {!n.is_read && (
                    <button
                      onClick={() => handleMarkRead(n.id)}
                      className="px-2.5 py-1 rounded text-[10px] font-mono bg-purple-600/30 text-purple-300 hover:bg-purple-600 hover:text-white transition-colors"
                    >
                      Mark Read
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Trigger History */}
      {activeTab === "history" && (
        <div className="rounded-2xl bg-[#090F1C] border border-slate-800/80 overflow-hidden shadow-sm">
          {triggerHistory.length === 0 ? (
            <div className="p-8 text-center text-xs font-mono text-slate-400">
              No alert triggers recorded yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono text-left">
                <thead>
                  <tr className="border-b border-slate-800 bg-[#060B16] text-slate-400">
                    <th className="py-3 px-4">Timestamp (IST)</th>
                    <th className="py-3 px-4">Message</th>
                    <th className="py-3 px-4 text-right">Trigger Value</th>
                    <th className="py-3 px-4 text-right">Threshold</th>
                    <th className="py-3 px-4 text-center">Data Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/40">
                  {triggerHistory.map((h) => (
                    <tr key={h.id} className="hover:bg-slate-900/30 transition-colors">
                      <td className="py-3 px-4 text-slate-400 text-[11px]">
                        {new Date(h.trigger_timestamp).toLocaleString("en-IN")}
                      </td>
                      <td className="py-3 px-4 text-white font-medium">{h.message}</td>
                      <td className="py-3 px-4 text-right text-rose-400 font-bold">
                        ₹{Number(h.trigger_value).toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-right text-slate-400">
                        ₹{Number(h.threshold_value).toFixed(2)}
                      </td>
                      <td className="py-3 px-4 text-center">
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-[10px] text-slate-400 font-mono">
                          {h.data_source || "LIVE_EXCHANGE"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Create Alert Modal */}
      {isCreateModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl bg-[#0B1322] border border-slate-800 shadow-2xl p-5 space-y-4">
            <h3 className="text-base font-bold text-white">Create New Alert Rule</h3>
            <form onSubmit={handleCreateAlert} className="space-y-3">
              <div>
                <label className="text-xs font-mono text-slate-400 block mb-1">Alert Type</label>
                <select
                  value={alertType}
                  onChange={(e) => setAlertType(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-purple-500"
                >
                  <option value="PRICE_ABOVE">Price Above Threshold</option>
                  <option value="PRICE_BELOW">Price Below Threshold</option>
                  <option value="PERCENT_CHANGE">Daily % Movement</option>
                  <option value="RSI_THRESHOLD">RSI Level Threshold</option>
                  <option value="PORTFOLIO_DRAWDOWN">Portfolio Drawdown Breach</option>
                  <option value="POSITION_ALLOCATION_BREACH">Position Concentration Breach</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-mono text-slate-400 block mb-1">Symbol</label>
                  <input
                    type="text"
                    value={symbol}
                    onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                    placeholder="RELIANCE"
                    className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white uppercase focus:outline-none focus:border-purple-500"
                  />
                </div>
                <div>
                  <label className="text-xs font-mono text-slate-400 block mb-1">Exchange</label>
                  <select
                    value={exchange}
                    onChange={(e) => setExchange(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-purple-500"
                  >
                    <option value="NSE">NSE</option>
                    <option value="BSE">BSE</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-mono text-slate-400 block mb-1">Condition</label>
                  <select
                    value={operator}
                    onChange={(e) => setOperator(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-purple-500"
                  >
                    <option value="GT">Greater Than (&gt;)</option>
                    <option value="LT">Less Than (&lt;)</option>
                    <option value="GTE">Greater or Equal (&gt;=)</option>
                    <option value="LTE">Less or Equal (&lt;=)</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-mono text-slate-400 block mb-1">Threshold Value</label>
                  <input
                    type="number"
                    step="0.05"
                    value={threshold}
                    onChange={(e) => setThreshold(Number(e.target.value))}
                    className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-purple-500"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-mono text-slate-400 block mb-1">Cooldown (Minutes)</label>
                <input
                  type="number"
                  min="5"
                  max="1440"
                  value={cooldown}
                  onChange={(e) => setCooldown(Number(e.target.value))}
                  className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm font-mono text-white focus:outline-none focus:border-purple-500"
                  required
                />
              </div>

              <div>
                <label className="text-xs font-mono text-slate-400 block mb-1">Notes (Optional)</label>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Thesis or reminder"
                  className="w-full px-3.5 py-2 rounded-xl bg-[#060B16] border border-slate-800 text-sm text-white focus:outline-none focus:border-purple-500"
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
                  className="px-5 py-2 rounded-xl text-xs font-bold font-mono text-white bg-purple-600 hover:bg-purple-500 shadow-lg shadow-purple-600/20"
                >
                  Save Alert
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

