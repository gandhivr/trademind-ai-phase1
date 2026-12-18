import { create } from "zustand";
import { Exchange, Stock } from "@/types/stock";
import { PredictionHorizon } from "@/types/prediction";
import { PaperPosition, PaperOrder } from "@/types/portfolio";
import { mockStocks } from "@/lib/mock-stocks-data";
import { withoutPrice } from "@/services/stockService";

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  time: string;
  type: "signal" | "alert" | "system";
  read: boolean;
}

interface MarketState {
  // Exchange Selection
  exchange: Exchange;
  setExchange: (exchange: Exchange) => void;

  // Selected Stock
  selectedStock: Stock;
  setSelectedStock: (stock: Stock) => void;
  setSelectedStockBySymbol: (symbol: string) => void;

  // AI Prediction Settings
  horizon: PredictionHorizon;
  setHorizon: (horizon: PredictionHorizon) => void;

  // Timeframe
  timeframe: string;
  setTimeframe: (tf: string) => void;

  // Watchlist
  watchlist: string[];
  addToWatchlist: (symbol: string) => void;
  removeFromWatchlist: (symbol: string) => void;
  toggleWatchlist: (symbol: string) => void;
  isInWatchlist: (symbol: string) => boolean;

  // Global Search Modal
  isSearchOpen: boolean;
  setIsSearchOpen: (open: boolean) => void;
  toggleSearch: () => void;

  // Notifications
  notifications: NotificationItem[];
  unreadCount: number;
  markAllNotificationsAsRead: () => void;

  // Paper Trading State
  paperBalance: number;
  positions: PaperPosition[];
  orders: PaperOrder[];
  executeOrder: (params: {
    symbol: string;
    name: string;
    type: "BUY" | "SELL";
    orderType: "MARKET" | "LIMIT" | "STOP_LOSS";
    qty: number;
    price: number;
    exchange?: string;
  }) => { success: boolean; message: string };
  /** Re-value open positions at live prices (keys "EXCHANGE:SYMBOL"). */
  markToMarket: (prices: Record<string, number>) => void;
  closePosition: (positionId: string) => void;
  resetPaperAccount: () => void;
}

export const useMarketStore = create<MarketState>((set, get) => ({
  exchange: "NSE",
  setExchange: (exchange) => set({ exchange }),

  // RELIANCE default. Price fields start empty ("N/A") until the live quote loads -
  // the mock file's static sample price must never be displayed as a real price.
  selectedStock: withoutPrice(mockStocks[0]),
  setSelectedStock: (stock) => set({ selectedStock: stock }),
  setSelectedStockBySymbol: (symbol) => {
    const found = mockStocks.find((s) => s.symbol.toUpperCase() === symbol.toUpperCase());
    if (found) {
      set({ selectedStock: withoutPrice(found) });
    }
  },

  horizon: "swing",
  setHorizon: (horizon) => set({ horizon }),

  timeframe: "1D",
  setTimeframe: (timeframe) => set({ timeframe }),

  watchlist: ["COCHINSHIP", "RELIANCE", "TCS", "HDFCBANK", "INFY", "TMPV"],
  addToWatchlist: (symbol) =>
    set((state) => ({
      watchlist: state.watchlist.includes(symbol) ? state.watchlist : [...state.watchlist, symbol],
    })),
  removeFromWatchlist: (symbol) =>
    set((state) => ({
      watchlist: state.watchlist.filter((s) => s !== symbol),
    })),
  toggleWatchlist: (symbol) =>
    set((state) => ({
      watchlist: state.watchlist.includes(symbol)
        ? state.watchlist.filter((s) => s !== symbol)
        : [...state.watchlist, symbol],
    })),
  isInWatchlist: (symbol) => get().watchlist.includes(symbol),

  isSearchOpen: false,
  setIsSearchOpen: (open) => set({ isSearchOpen: open }),
  toggleSearch: () => set((state) => ({ isSearchOpen: !state.isSearchOpen })),

  notifications: [
    {
      id: "n-1",
      title: "Breakout Alert: RELIANCE",
      message: "RIL broke multi-week resistance at ₹2,940 with 1.8x volume surge.",
      time: "10m ago",
      type: "signal",
      read: false,
    },
    {
      id: "n-2",
      title: "AI Confidence Update: TATAMOTORS",
      message: "Model confidence increased to 88% on positive delivery volume.",
      time: "25m ago",
      type: "alert",
      read: false,
    },
    {
      id: "n-3",
      title: "Scanner Trigger: ZOMATO",
      message: "High RVOL (3.4x) & RSI momentum crossover detected.",
      time: "45m ago",
      type: "signal",
      read: false,
    },
    {
      id: "n-4",
      title: "Paper Trading Capital",
      message: "Virtual capital of ₹10,00,000 ready for simulated execution.",
      time: "2h ago",
      type: "system",
      read: true,
    },
  ],
  unreadCount: 3,
  markAllNotificationsAsRead: () =>
    set((state) => ({
      notifications: state.notifications.map((n) => ({ ...n, read: true })),
      unreadCount: 0,
    })),

  // Paper Trading initialized with ₹10,00,000 demo capital
  paperBalance: 1000000,
  positions: [
    {
      id: "pos-1",
      symbol: "RELIANCE",
      name: "Reliance Industries Ltd",
      type: "BUY",
      qty: 100,
      avgPrice: 1345.0,
      currentPrice: 1367.0,
      pnl: (1367.0 - 1345.0) * 100,
      pnlPercent: ((1367.0 - 1345.0) / 1345.0) * 100,
      date: "14 Nov 2026",
    },
    {
      id: "pos-2",
      symbol: "COCHINSHIP",
      name: "Cochin Shipyard Ltd",
      type: "BUY",
      qty: 100,
      avgPrice: 1120.0,
      currentPrice: 1147.0,
      pnl: (1147.0 - 1120.0) * 100,
      pnlPercent: ((1147.0 - 1120.0) / 1120.0) * 100,
      date: "15 Nov 2026",
    },
  ],
  orders: [
    {
      id: "ord-1",
      symbol: "RELIANCE",
      name: "Reliance Industries Ltd",
      type: "BUY",
      orderType: "MARKET",
      qty: 100,
      price: 1345.0,
      status: "EXECUTED",
      date: "14 Nov 2026 10:15",
    },
    {
      id: "ord-2",
      symbol: "COCHINSHIP",
      name: "Cochin Shipyard Ltd",
      type: "BUY",
      orderType: "MARKET",
      qty: 100,
      price: 1120.0,
      status: "EXECUTED",
      date: "15 Nov 2026 11:30",
    },
  ],

  markToMarket: (prices) => {
    const state = get();
    let changed = false;
    const positions = state.positions.map((p) => {
      const live = prices[`${(p.exchange || "NSE").toUpperCase()}:${p.symbol.toUpperCase()}`];
      if (!(live > 0) || live === p.currentPrice) return p;
      changed = true;
      // Long gains when price rises; a short gains when it falls.
      const perShare = p.type === "BUY" ? live - p.avgPrice : p.avgPrice - live;
      return {
        ...p,
        currentPrice: live,
        pnl: Math.round(perShare * p.qty * 100) / 100,
        pnlPercent: p.avgPrice > 0 ? (perShare / p.avgPrice) * 100 : 0,
      };
    });
    if (changed) set({ positions });
  },

  executeOrder: ({ symbol, name, type, orderType, qty, price, exchange }) => {
    const state = get();
    const totalCost = qty * price;

    if (!Number.isFinite(price) || price <= 0) {
      return {
        success: false,
        message: `No genuine market price is available for ${symbol}. Orders cannot be filled at an unknown price.`,
      };
    }
    if (!Number.isFinite(qty) || qty <= 0) {
      return { success: false, message: "Quantity must be greater than zero." };
    }

    if (type === "BUY" && totalCost > state.paperBalance) {
      return {
        success: false,
        message: `Insufficient margin. Required: ₹${totalCost.toLocaleString("en-IN")}, Available: ₹${state.paperBalance.toLocaleString("en-IN")}`,
      };
    }

    const orderId = `ord-${Date.now()}`;
    const newOrder: PaperOrder = {
      id: orderId,
      symbol,
      name,
      type,
      orderType,
      qty,
      price,
      status: "EXECUTED",
      date: new Date().toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }),
    };

    let updatedPositions = [...state.positions];
    let updatedBalance = state.paperBalance;

    if (type === "BUY") {
      updatedBalance -= totalCost;
      const existingPos = updatedPositions.find((p) => p.symbol === symbol && p.type === "BUY");
      if (existingPos) {
        const totalQty = existingPos.qty + qty;
        const totalVal = existingPos.avgPrice * existingPos.qty + totalCost;
        existingPos.avgPrice = Math.round((totalVal / totalQty) * 100) / 100;
        existingPos.qty = totalQty;
        existingPos.pnl = (existingPos.currentPrice - existingPos.avgPrice) * totalQty;
        existingPos.pnlPercent = ((existingPos.currentPrice - existingPos.avgPrice) / existingPos.avgPrice) * 100;
      } else {
        updatedPositions.push({
          id: `pos-${Date.now()}`,
          symbol,
          name,
          exchange: exchange || "NSE",
          type: "BUY",
          qty,
          avgPrice: price,
          currentPrice: price,
          pnl: 0,
          pnlPercent: 0,
          date: new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }),
        });
      }
    } else {
      // SELL
      const existingPos = updatedPositions.find((p) => p.symbol === symbol && p.type === "BUY");
      if (existingPos) {
        if (qty > existingPos.qty) {
          return {
            success: false,
            message: `Cannot sell more than held quantity (${existingPos.qty} shares).`,
          };
        }
        updatedBalance += totalCost;
        if (qty === existingPos.qty) {
          updatedPositions = updatedPositions.filter((p) => p.id !== existingPos.id);
        } else {
          existingPos.qty -= qty;
          existingPos.pnl = (existingPos.currentPrice - existingPos.avgPrice) * existingPos.qty;
          existingPos.pnlPercent = ((existingPos.currentPrice - existingPos.avgPrice) / existingPos.avgPrice) * 100;
        }
      } else {
        // Short sell
        updatedBalance += totalCost;
        updatedPositions.push({
          id: `pos-${Date.now()}`,
          symbol,
          name,
          exchange: exchange || "NSE",
          type: "SELL",
          qty,
          avgPrice: price,
          currentPrice: price,
          pnl: 0,
          pnlPercent: 0,
          date: new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }),
        });
      }
    }

    set({
      paperBalance: updatedBalance,
      positions: updatedPositions,
      orders: [newOrder, ...state.orders],
    });

    return {
      success: true,
      message: `Executed ${type} ${qty} shares of ${symbol} at ₹${price.toLocaleString("en-IN")}`,
    };
  },

  closePosition: (positionId) => {
    const state = get();
    const pos = state.positions.find((p) => p.id === positionId);
    if (!pos) return;

    // Closing a long SELLS shares (cash in); closing a short BUYS them back (cash out).
    // Previously both cases added cash, so short round-trips inflated the balance.
    const closeValue = pos.qty * pos.currentPrice;
    const cashDelta = pos.type === "BUY" ? closeValue : -closeValue;
    set({
      paperBalance: state.paperBalance + cashDelta,
      positions: state.positions.filter((p) => p.id !== positionId),
      orders: [
        {
          id: `ord-${Date.now()}`,
          symbol: pos.symbol,
          name: pos.name,
          type: pos.type === "BUY" ? "SELL" : "BUY",
          orderType: "MARKET",
          qty: pos.qty,
          price: pos.currentPrice,
          status: "EXECUTED",
          date: new Date().toLocaleDateString("en-IN", {
            day: "numeric",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
          }),
        },
        ...state.orders,
      ],
    });
  },

  resetPaperAccount: () =>
    set({
      paperBalance: 1000000,
      positions: [],
      orders: [],
    }),
}));
