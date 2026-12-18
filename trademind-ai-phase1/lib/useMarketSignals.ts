"use client";

import { useCallback, useEffect, useState } from "react";
import { getMarketSignals, MarketSignal } from "@/services/aiService";

/** Loads real model signals and refreshes every 2 minutes (the backend refreshes them about hourly). */
export function useMarketSignals(horizon = "5d") {
  const [signals, setSignals] = useState<MarketSignal[]>([]);
  const [universeSize, setUniverseSize] = useState(0);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  const refresh = useCallback(async () => {
    const res = await getMarketSignals(horizon);
    if (res) {
      setSignals(res.signals);
      setUniverseSize(res.universe_size);
      setFailed(false);
    } else {
      setFailed(true);
    }
    setLoading(false);
  }, [horizon]);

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

  return { signals, universeSize, loading, failed, refresh };
}
