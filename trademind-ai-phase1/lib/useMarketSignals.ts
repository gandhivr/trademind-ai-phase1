"use client";

import { useCallback, useEffect, useState } from "react";
import { getMarketSignals, MarketSignal, SignalQuery } from "@/services/aiService";

/** Loads real model signals and refreshes every 2 minutes. Pass a stable query (it is compared by value). */
export function useMarketSignals(query: SignalQuery = {}) {
  const [signals, setSignals] = useState<MarketSignal[]>([]);
  const [universeSize, setUniverseSize] = useState(0);
  const [matches, setMatches] = useState(0);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const key = JSON.stringify(query);

  const refresh = useCallback(async () => {
    const res = await getMarketSignals(JSON.parse(key));
    if (res) {
      setSignals(res.signals);
      setUniverseSize(res.universe_size);
      setMatches(res.count);
      setFailed(false);
    } else {
      setFailed(true);
    }
    setLoading(false);
  }, [key]);

  useEffect(() => {
    let active = true;
    const run = () => active && refresh();
    run();
    const t = setInterval(run, 120000);
    return () => {
      active = false;
      clearInterval(t);
    };
  }, [refresh]);

  return { signals, universeSize, matches, loading, failed, refresh };
}
