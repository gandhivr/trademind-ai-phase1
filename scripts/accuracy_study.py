"""Walk-forward accuracy study of the production forecast model (run on GitHub Actions: Yahoo works there).

For each stock x horizon the model is re-trained on an expanding window and tested on the next block it
has never seen (with an embargo gap), so every test prediction is genuinely out-of-sample.
Usage: python scripts/accuracy_study.py shard <i> <n>   |   python scripts/accuracy_study.py merge <dir>
"""
import json
import os
import sys
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("SECRET_KEY", "x" * 48)
warnings.filterwarnings("ignore")

import yfinance as yf  # noqa: E402

from app.ai_engine.config import HORIZON_DAYS  # noqa: E402
from app.ai_engine.feature_engineering import create_target_labels, extract_features  # noqa: E402
from app.ai_engine.models.baseline import NaiveBaselineModel  # noqa: E402
from app.ai_engine.models.stacking import StackingConsensusModel  # noqa: E402

STOCKS = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "BHARTIARTL", "SBIN", "ITC", "LT", "HINDUNILVR",
    "KOTAKBANK", "AXISBANK", "MARUTI", "SUNPHARMA", "TITAN", "BAJFINANCE", "ASIANPAINT", "WIPRO", "ONGC",
    "NTPC", "POWERGRID", "TATASTEEL", "HAL", "BEL", "COCHINSHIP", "HCLTECH", "M&M", "ADANIPORTS", "DRREDDY", "CIPLA",
]
HORIZONS = ["1d", "5d", "10d", "20d"]
CONF_BINS = [0.0, 0.40, 0.45, 0.50, 0.55]


def load(ticker):
    d = yf.download(ticker, period="6y", interval="1d", auto_adjust=False, progress=False)
    if d is None or d.empty:
        return None
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    d = d.reset_index().rename(columns=str.lower).rename(columns={"date": "timestamp"})
    d["timestamp"] = pd.to_datetime(d["timestamp"]).dt.tz_localize(None)
    d = d[["timestamp", "open", "high", "low", "close", "volume"]].dropna().sort_values("timestamp").reset_index(drop=True)
    return d


def walk_forward(df, bench, horizon):
    X = extract_features(df, benchmark_df=bench)
    ret, y = create_target_labels(df, horizon=horizon)
    m = ~y.isna()
    X = X.loc[m].reset_index(drop=True)
    y = y.loc[m].reset_index(drop=True).astype(int)
    ret = ret.loc[m].reset_index(drop=True).values
    n = len(X)
    emb = HORIZON_DAYS[horizon]
    start, block = int(n * 0.5), 120
    rows = []
    t = start
    while t < n:
        end = min(t + block, n)
        tr = slice(0, t - emb)
        te = slice(t, end)
        if t - emb < 200 or end - t < 20:
            break
        model = StackingConsensusModel(horizon=horizon, blend_mode=True)
        model.fit_out_of_fold(X.iloc[tr], y.iloc[tr])
        proba = model.predict_proba(X.iloc[te])
        naive = NaiveBaselineModel(horizon=horizon)
        naive.fit(X.iloc[tr], y.iloc[tr])
        npred = naive.predict(X.iloc[te])
        classes = np.array([-1, 0, 1])
        pred = classes[np.argmax(proba, axis=1)]
        for k in range(end - t):
            rows.append((int(y.iloc[t + k]), int(pred[k]), float(proba[k].max()), float(ret[t + k]), int(npred[k]), proba[k].tolist()))
        t = end
    return rows


def summarize(rows):
    if not rows:
        return None
    yt = np.array([r[0] for r in rows]); yp = np.array([r[1] for r in rows])
    conf = np.array([r[2] for r in rows]); rets = np.array([r[3] for r in rows]); nv = np.array([r[4] for r in rows])
    P = np.array([r[5] for r in rows]); idx = np.searchsorted([-1, 0, 1], yt)
    onehot = np.eye(3)[idx]
    out = {
        "n": int(len(rows)),
        "accuracy": float((yt == yp).mean()),
        "naive_accuracy": float((yt == nv).mean()),
        "brier": float(((P - onehot) ** 2).sum(axis=1).mean()),
        "class_share": {str(c): float((yt == c).mean()) for c in (-1, 0, 1)},
    }
    mv = yp != 0
    out["directional_calls"] = int(mv.sum())
    out["directional_hit_rate"] = float((np.sign(rets[mv]) == yp[mv]).mean()) if mv.any() else None
    out["avg_return_following_signal"] = float((rets[mv] * yp[mv]).mean()) if mv.any() else None
    bins = {}
    for th in CONF_BINS:
        s = conf >= th
        bins[str(th)] = {"n": int(s.sum()), "accuracy": float((yt[s] == yp[s]).mean()) if s.sum() >= 20 else None}
    out["by_confidence"] = bins
    return out


def cmd_shard(i, n):
    bench = load("^NSEI")
    mine = STOCKS[i::n]
    res = {}
    for sym in mine:
        df = load(f"{sym}.NS")
        if df is None or len(df) < 700:
            print(sym, "not enough data", flush=True)
            continue
        res[sym] = {"candles": len(df), "from": str(df.timestamp.iloc[0].date()), "to": str(df.timestamp.iloc[-1].date())}
        for h in HORIZONS:
            try:
                s = summarize(walk_forward(df, bench, h))
            except Exception as exc:
                print(sym, h, "error", exc, flush=True)
                s = None
            res[sym][h] = s
            if s:
                print(f"{sym} {h}: acc {s['accuracy']:.3f} naive {s['naive_accuracy']:.3f} brier {s['brier']:.3f} n={s['n']}", flush=True)
    os.makedirs("study_parts", exist_ok=True)
    json.dump(res, open(f"study_parts/s{i}.json", "w"))


def cmd_merge(d):
    allr = {}
    for f in sorted(os.listdir(d)):
        allr.update(json.load(open(os.path.join(d, f))))
    overall = {}
    for h in HORIZONS:
        items = [(s, v[h]) for s, v in allr.items() if v.get(h)]
        if not items:
            continue
        w = np.array([x[1]["n"] for x in items], float)
        avg = lambda key: float(np.average([x[1][key] for x in items], weights=w))
        beats = sum(1 for _, x in items if x["accuracy"] > x["naive_accuracy"])
        conf = {}
        for th in map(str, CONF_BINS):
            pts = [(x["by_confidence"][th]["n"], x["by_confidence"][th]["accuracy"]) for _, x in items if x["by_confidence"][th]["accuracy"] is not None]
            if pts:
                conf[th] = {"n": int(sum(p[0] for p in pts)), "accuracy": float(np.average([p[1] for p in pts], weights=[p[0] for p in pts]))}
        dh = [(x["directional_calls"], x["directional_hit_rate"]) for _, x in items if x["directional_hit_rate"] is not None]
        overall[h] = {
            "stocks": len(items), "test_predictions": int(w.sum()),
            "accuracy": avg("accuracy"), "naive_accuracy": avg("naive_accuracy"), "brier": avg("brier"),
            "stocks_beating_naive": beats,
            "directional_hit_rate": float(np.average([p[1] for p in dh], weights=[p[0] for p in dh])) if dh else None,
            "by_confidence": conf,
        }
    json.dump({"generated_at": datetime.now(timezone.utc).isoformat(), "overall": overall, "stocks": allr}, open("accuracy_study.json", "w"), indent=1)
    print(json.dumps(overall, indent=1))


if __name__ == "__main__":
    cmd_shard(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == "shard" else cmd_merge(sys.argv[2])
