"""Purge market data that cannot be verified as genuine.

Before the live-price fix, the LIVE provider silently fell back to SYNTHETIC sandbox prices
whenever the exchange feed failed - and stored them labelled as real (LIVE_EXCHANGE /
HISTORICAL). This script finds and removes such rows:

  * market_quotes  - ALL stored quotes are removed (they are only a cache/log; the live
                     feed repopulates them). Use --keep-quotes to skip.
  * market_candles - every (symbol, exchange) daily series is compared against the live
                     feed: if its latest close is not within 4% of any genuine close of the
                     last month, or the feed has no such instrument, the series is removed
                     (it will be re-downloaded from the real feed on next use).

Usage (from the backend directory):
    python scripts/purge_untrusted_market_data.py            # dry run - report only
    python scripts/purge_untrusted_market_data.py --apply    # delete (make a backup first!)
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from typing import List, Optional

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.services.market_data.providers.live_exchange_provider import LiveExchangeProvider  # noqa: E402

TOLERANCE = 0.04


def feed_closes(provider: LiveExchangeProvider, client: httpx.Client, exchange: str, symbol: str) -> Optional[List[float]]:
    ticker = provider._format_ticker(exchange, symbol)
    r = client.get(provider._chart_url(ticker), params={"range": "1mo", "interval": "1d"})
    if r.status_code != 200:
        return None
    res = (r.json().get("chart") or {}).get("result") or []
    if not res:
        return None
    closes = ((res[0].get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    return [float(x) for x in closes if x]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="trademind.db")
    ap.add_argument("--apply", action="store_true", help="actually delete (default: dry run)")
    ap.add_argument("--keep-quotes", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    provider = LiveExchangeProvider()
    bad_series = []
    with httpx.Client(timeout=10, headers=provider.HEADERS) as client:
        rows = conn.execute(
            """SELECT symbol, exchange, COUNT(*),
                      (SELECT close FROM market_candles m2 WHERE m2.symbol=m.symbol AND m2.exchange=m.exchange
                         AND m2.interval='1d' ORDER BY candle_timestamp DESC LIMIT 1)
               FROM market_candles m WHERE interval='1d' GROUP BY symbol, exchange"""
        ).fetchall()
        for sym, ex, n, last_close in rows:
            closes = feed_closes(provider, client, ex, sym)
            if not closes:
                status = "UNVERIFIABLE (feed has no such instrument)"
            elif min(abs(float(last_close) / c - 1.0) for c in closes) > TOLERANCE:
                status = f"MISMATCH (stored {last_close} vs feed {closes[-1]:.2f})"
            else:
                print(f"  OK          {ex}:{sym} ({n} bars)")
                continue
            print(f"  REMOVE      {ex}:{sym} ({n} bars) - {status}")
            bad_series.append((sym, ex))

    n_quotes = conn.execute("SELECT COUNT(*) FROM market_quotes").fetchone()[0]
    print(f"\nCandle series to remove: {len(bad_series)}")
    print(f"Stored quotes to remove: {0 if args.keep_quotes else n_quotes}")

    if not args.apply:
        print("\nDry run - nothing deleted. Re-run with --apply (after backing up the DB).")
        return
    with conn:
        for sym, ex in bad_series:
            conn.execute("DELETE FROM market_candles WHERE symbol=? AND exchange=?", (sym, ex))
        if not args.keep_quotes:
            conn.execute("DELETE FROM market_quotes")
    print("Deleted.")


if __name__ == "__main__":
    main()
