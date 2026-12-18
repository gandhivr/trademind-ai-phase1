"""Compute the production AI signal for every NSE stock (and BSE twins) on GitHub Actions.

Uses exactly the same pipeline as the live API (AIPredictionService.analyze_stock + market_signals.build_signal),
so the numbers match what the Prediction page shows. Yahoo is reachable from GitHub's runners but not from Render.
Usage: python scripts/compute_signals.py shard <i> <n>  |  merge <dir>
"""
import json
import os
import sys
import time
import warnings
from datetime import datetime, timezone

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
sys.path.insert(0, HERE)
os.environ.setdefault("SECRET_KEY", "x" * 48)
warnings.filterwarnings("ignore")

import yfinance as yf  # noqa: E402

from app.ai_engine.prediction_service import AIPredictionService  # noqa: E402
from app.services.market_signals import build_signal  # noqa: E402
from fetch_fundamentals import build_targets  # noqa: E402


def load(ticker):
    d = yf.download(ticker, period="4y", interval="1d", auto_adjust=False, progress=False)
    if d is None or d.empty:
        return None
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    d = d.reset_index().rename(columns=str.lower).rename(columns={"date": "timestamp"})
    d["timestamp"] = pd.to_datetime(d["timestamp"]).dt.tz_localize(None)
    d = d[["timestamp", "open", "high", "low", "close", "volume"]].dropna().sort_values("timestamp").reset_index(drop=True)
    return d


def cmd_shard(i, n):
    nse, _ = build_targets()
    syms = sorted(nse)
    mine = syms[i::n]
    bench = load("^NSEI")
    out, skipped = {}, 0
    t0 = time.time()
    for k, sym in enumerate(mine):
        try:
            df = load(f"{sym}.NS")
            if df is None or len(df) < 260 or float(df["close"].iloc[-1]) <= 0:
                skipped += 1
                continue
            # Skip stocks that barely trade: signals on them would be noise.
            if float(df["volume"].tail(20).median()) < 1000:
                skipped += 1
                continue
            a = AIPredictionService.analyze_stock(symbol=sym, exchange="NSE", candles_df=df, horizon="5d", benchmark_df=bench)
            a["horizon"] = "5d"
            a["timestamp"] = datetime.now(timezone.utc).isoformat()
            sig = build_signal(a)
            if sig:
                out[f"NSE:{sym}"] = sig
        except Exception as exc:
            skipped += 1
            print(sym, "error", type(exc).__name__, str(exc)[:80], flush=True)
        if k % 10 == 0:
            print(f"shard {i}: {k}/{len(mine)} ok={len(out)} skipped={skipped} {int(time.time()-t0)}s", flush=True)
    os.makedirs("sig_parts", exist_ok=True)
    json.dump(out, open(f"sig_parts/p{i}.json", "w"), separators=(",", ":"))
    print(f"shard {i} done: {len(out)} ok, {skipped} skipped of {len(mine)}")


def cmd_merge(d):
    _, bse = build_targets()
    sigs = {}
    for f in sorted(os.listdir(d)):
        sigs.update(json.load(open(os.path.join(d, f))))
    # BSE listings that are the same company as an NSE stock reuse its signal.
    for sid, t in bse.items():
        if t.endswith(".NS"):
            base = sigs.get(f"NSE:{t[:-3]}")
            if base:
                twin = dict(base)
                twin["exchange"] = "BSE"
                twin["symbol"] = sid
                sigs[f"BSE:{sid}"] = twin
    print("signals:", len(sigs), "NSE", sum(k.startswith("NSE:") for k in sigs), "BSE", sum(k.startswith("BSE:") for k in sigs))
    if len(sigs) < 500:
        sys.exit("too little data; refusing to overwrite published signals")
    json.dump({"generated_at": datetime.now(timezone.utc).isoformat(), "horizon": "5d", "signals": sigs},
              open("signals.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    cmd_shard(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == "shard" else cmd_merge(sys.argv[2])
