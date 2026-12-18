'use client';

/**
 * TradeMind Live Price Agent - browser side.
 *
 * ONE connection per browser tab feeds every price on the site:
 *   - Components subscribe to the symbols they show (ref-counted). The union of all
 *     subscriptions is streamed from the backend agent over Server-Sent Events
 *     (`/market/stream`): a snapshot immediately, then only the symbols whose price changed.
 *   - If the stream fails repeatedly it falls back to polling the batch endpoint every 10s
 *     and retries the stream every 60s.
 *   - Merge rules (accuracy): a genuine price is NEVER replaced by "unavailable", and an older
 *     exchange print never overwrites a newer one. Nothing is ever estimated or invented.
 *
 * Previously each widget polled on its own every 30s (or fetched once and froze), and one
 * failed poll replaced every good price on that widget with N/A.
 */
import { useEffect, useMemo, useState } from "react";
import { create } from "zustand";
import { MarketQuote } from "@/types/stock";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
const POLL_MS = 10_000;
const STREAM_RETRY_MS = 60_000;
const MAX_STREAM_FAILURES = 3;
const HISTORY_POINTS = 60;

export type FeedConnection = "idle" | "connecting" | "streaming" | "polling" | "offline";

interface LivePriceState {
  quotes: Record<string, MarketQuote>;
  /** Session tick history per symbol (genuine prices only) - used for live sparklines. */
  history: Record<string, number[]>;
  connection: FeedConnection;
  lastMessageAt: number | null;
  marketOpen: boolean | null;
}

export const useLivePriceStore = create<LivePriceState>(() => ({
  quotes: {},
  history: {},
  connection: "idle",
  lastMessageAt: null,
  marketOpen: null,
}));

export const quoteKey = (exchange: string | undefined, symbol: string) =>
  `${(exchange || "NSE").toUpperCase()}:${symbol.toUpperCase()}`;

const priceOf = (q: MarketQuote | undefined) => (q ? Number(q.last_price) : 0);
const isGood = (q: MarketQuote | undefined) => !!q && q.data_status !== "UNAVAILABLE" && priceOf(q) > 0;

export function mergeQuotes(incoming: MarketQuote[]) {
  const state = useLivePriceStore.getState();
  let quotes: Record<string, MarketQuote> | null = null;
  let history: Record<string, number[]> | null = null;

  for (const q of incoming) {
    if (!q || !q.symbol) continue;
    const k = quoteKey(q.exchange, q.symbol);
    const prev = (quotes ?? state.quotes)[k];

    if (!isGood(q)) {
      if (isGood(prev)) continue; // keep the last genuine price, never blank it
      if (prev) continue;
      quotes ??= { ...state.quotes };
      quotes[k] = q; // known-unavailable (UI shows N/A instead of "loading")
      continue;
    }
    if (isGood(prev) && prev!.timestamp && q.timestamp && Date.parse(q.timestamp) < Date.parse(prev!.timestamp)) {
      continue; // older exchange print - ignore
    }
    quotes ??= { ...state.quotes };
    quotes[k] = q;

    const p = priceOf(q);
    const h = (history ?? state.history)[k] ?? [];
    if (h[h.length - 1] !== p) {
      history ??= { ...state.history };
      const seed = h.length === 0 && Number(q.previous_close) > 0 ? [Number(q.previous_close)] : h;
      history[k] = [...seed, p].slice(-HISTORY_POINTS);
    }
  }

  useLivePriceStore.setState({
    ...(quotes ? { quotes } : {}),
    ...(history ? { history } : {}),
    lastMessageAt: Date.now(),
  });
}

class LivePriceClient {
  private refs = new Map<string, number>();
  private es: EventSource | null = null;
  private activeKeys = "";
  private failures = 0;
  private syncTimer: ReturnType<typeof setTimeout> | null = null;
  private pollTimer: ReturnType<typeof setInterval> | null = null;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;

  subscribe(keys: string[]): () => void {
    const unique = Array.from(new Set(keys.filter(Boolean).map((k) => k.toUpperCase())));
    for (const k of unique) this.refs.set(k, (this.refs.get(k) ?? 0) + 1);
    this.scheduleSync();
    return () => {
      for (const k of unique) {
        const n = (this.refs.get(k) ?? 1) - 1;
        if (n <= 0) this.refs.delete(k);
        else this.refs.set(k, n);
      }
      this.scheduleSync();
    };
  }

  /** Force an immediate refresh (e.g. a "Refresh" button). */
  async refreshNow(): Promise<void> {
    await this.pollOnce();
  }

  private setConnection(connection: FeedConnection) {
    if (useLivePriceStore.getState().connection !== connection) useLivePriceStore.setState({ connection });
  }

  private scheduleSync() {
    if (this.syncTimer) clearTimeout(this.syncTimer);
    // Debounce: a page mounting 10 widgets results in ONE (re)connection.
    this.syncTimer = setTimeout(() => this.sync(), 200);
  }

  private sync(force = false) {
    const keys = Array.from(this.refs.keys()).sort();
    const joined = keys.join(",");
    if (!force && joined === this.activeKeys && (this.es || this.pollTimer)) return;
    this.teardown();
    this.activeKeys = joined;
    if (keys.length === 0) {
      this.setConnection("idle");
      return;
    }
    if (typeof EventSource === "undefined" || this.failures >= MAX_STREAM_FAILURES) {
      this.startPolling();
    } else {
      this.openStream(keys);
    }
  }

  private openStream(keys: string[]) {
    this.setConnection("connecting");
    const url = `${API_BASE_URL}/market/stream?symbols=${encodeURIComponent(keys.join(","))}`;
    const es = new EventSource(url);
    const onData = (e: MessageEvent) => {
      this.failures = 0;
      this.setConnection("streaming");
      try {
        mergeQuotes(JSON.parse(e.data));
      } catch (err) {
        console.debug("LivePriceAgent: bad stream payload", err);
      }
    };
    es.addEventListener("snapshot", onData as EventListener);
    es.addEventListener("ticks", onData as EventListener);
    es.addEventListener("heartbeat", ((e: MessageEvent) => {
      this.failures = 0;
      this.setConnection("streaming");
      try {
        const beat = JSON.parse(e.data);
        useLivePriceStore.setState({ lastMessageAt: Date.now(), marketOpen: !!beat.market_open });
      } catch {
        /* ignore */
      }
    }) as EventListener);
    es.onerror = () => {
      this.failures += 1;
      if (this.failures >= MAX_STREAM_FAILURES) {
        es.close();
        this.es = null;
        this.startPolling();
      } else {
        this.setConnection("connecting"); // EventSource reconnects by itself
      }
    };
    this.es = es;
  }

  private async pollOnce() {
    const keys = Array.from(this.refs.keys());
    if (keys.length === 0) return;
    try {
      const res = await fetch(`${API_BASE_URL}/market/quotes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ symbols: keys }),
        cache: "no-store",
        signal: AbortSignal.timeout(15_000),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      mergeQuotes(Object.values(data.quotes || {}) as MarketQuote[]);
      if (!this.es) this.setConnection("polling");
    } catch (err) {
      console.debug("LivePriceAgent: poll failed (keeping last good prices)", err);
      if (!this.es) this.setConnection("offline");
    }
  }

  private startPolling() {
    this.setConnection("polling");
    this.pollOnce();
    this.pollTimer = setInterval(() => this.pollOnce(), POLL_MS);
    this.retryTimer = setTimeout(() => {
      this.failures = 0; // give the stream another chance
      this.sync(true);
    }, STREAM_RETRY_MS);
  }

  private teardown() {
    if (this.es) {
      this.es.close();
      this.es = null;
    }
    if (this.pollTimer) clearInterval(this.pollTimer);
    if (this.retryTimer) clearTimeout(this.retryTimer);
    this.pollTimer = null;
    this.retryTimer = null;
  }
}

export const livePriceClient: LivePriceClient | null = typeof window !== "undefined" ? new LivePriceClient() : null;

/** Live quotes for a set of "EX:SYM" keys (undefined = not received yet). */
export function useLiveQuotes(keys: string[]): Record<string, MarketQuote | undefined> {
  const joined = Array.from(new Set(keys.map((k) => k.toUpperCase()))).sort().join(",");
  useEffect(() => {
    if (!livePriceClient || !joined) return;
    return livePriceClient.subscribe(joined.split(","));
  }, [joined]);
  const quotes = useLivePriceStore((s) => s.quotes);
  return useMemo(() => {
    const out: Record<string, MarketQuote | undefined> = {};
    for (const k of joined ? joined.split(",") : []) out[k] = quotes[k];
    return out;
  }, [quotes, joined]);
}

/** Live quote for one instrument. */
export function useLiveQuote(exchange: string | undefined, symbol: string | undefined): MarketQuote | undefined {
  const key = symbol ? quoteKey(exchange, symbol) : "";
  useEffect(() => {
    if (!livePriceClient || !key) return;
    return livePriceClient.subscribe([key]);
  }, [key]);
  return useLivePriceStore((s) => (key ? s.quotes[key] : undefined));
}

export function useLiveHistory(key: string): number[] {
  return useLivePriceStore((s) => s.history[key.toUpperCase()]) ?? EMPTY;
}
const EMPTY: number[] = [];

/** Re-renders every `ms` so "updated 5s ago" labels stay truthful. */
export function useNow(ms = 1000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(t);
  }, [ms]);
  return now;
}
