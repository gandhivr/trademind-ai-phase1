import os
import sys
import json
import sqlite3
import pandas as pd
import numpy as np

# Ensure backend root is in sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.ai_engine.feature_engineering import extract_features, create_target_labels
from app.ai_engine.model_evaluation import compute_evaluation_metrics
from app.ai_engine.config import HORIZON_DAYS
from app.ai_engine.market_regime import detect_market_regime
from app.ai_engine.models import (
    NaiveBaselineModel,
    LogisticRegressionModel,
    RandomForestPredictionModel,
    GradientBoostingPredictionModel,
    TradeMindEnsembleModel,
    StackingConsensusModel,
)


def load_candles(exchange: str, symbol: str) -> pd.DataFrame:
    db_path = os.path.join(backend_dir, "trademind.db")
    conn = sqlite3.connect(db_path)
    query = """
        SELECT candle_timestamp as timestamp, open, high, low, close, volume
        FROM market_candles
        WHERE exchange = ? AND symbol = ? AND interval = '1d'
        ORDER BY candle_timestamp ASC
    """
    df = pd.read_sql_query(query, conn, params=(exchange, symbol))
    conn.close()
    if df.empty:
        return df
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna().reset_index(drop=True)
    return df


def run_evaluation_for_symbol_horizon(exchange: str, symbol: str, horizon: str = "5d"):
    df = load_candles(exchange, symbol)
    if df.empty or len(df) < 60:
        return {"error": f"Insufficient candles ({len(df)}) for {exchange}:{symbol}"}

    regime = detect_market_regime(df)

    X = extract_features(df)
    ret_series, y = create_target_labels(df, horizon=horizon)
    clean_mask = ~y.isna()
    X_clean = X.loc[clean_mask].reset_index(drop=True)
    y_clean = y.loc[clean_mask].reset_index(drop=True).astype(int)
    ret_clean = ret_series.loc[clean_mask].reset_index(drop=True).values

    n = len(X_clean)
    train_n = int(n * 0.70)
    embargo = HORIZON_DAYS.get(horizon, 5)

    X_train = X_clean.iloc[: train_n - embargo]
    y_train = y_clean.iloc[: train_n - embargo]
    X_test = X_clean.iloc[train_n:]
    y_test = y_clean.iloc[train_n:].values
    ret_test = ret_clean[train_n:]

    models = [
        NaiveBaselineModel(horizon=horizon),
        LogisticRegressionModel(horizon=horizon),
        RandomForestPredictionModel(horizon=horizon),
        GradientBoostingPredictionModel(horizon=horizon),
        TradeMindEnsembleModel(horizon=horizon),
        StackingConsensusModel(horizon=horizon),
    ]

    model_metrics = {}
    for m in models:
        if isinstance(m, StackingConsensusModel):
            m.fit_out_of_fold(X_train, y_train)
        else:
            m.fit(X_train, y_train)

        preds = m.predict(X_test)
        probas = m.predict_proba(X_test)
        met = compute_evaluation_metrics(
            y_true=y_test,
            y_pred=preds,
            y_proba=probas,
            actual_returns=ret_test,
        )
        model_metrics[m.model_name] = met

    # Analysis of Reliance specifically
    label_distribution = {
        "DOWN (-1)": int(np.sum(y_test == -1)),
        "SIDEWAYS (0)": int(np.sum(y_test == 0)),
        "UP (1)": int(np.sum(y_test == 1)),
        "total_test_bars": len(y_test),
    }

    return {
        "symbol": symbol,
        "exchange": exchange,
        "horizon": horizon,
        "total_bars": len(df),
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "embargo_bars": embargo,
        "regime": regime["regime"],
        "adx": regime["adx"],
        "label_distribution": label_distribution,
        "models": model_metrics,
    }


def main():
    test_symbols = [
        ("NSE", "RELIANCE"),
        ("NSE", "TCS"),
        ("NSE", "INFY"),
        ("NSE", "HDFCBANK"),
        ("NSE", "ICICIBANK"),
        ("NSE", "TATAMOTORS"),
        ("NSE", "NIFTY 50"),
    ]

    all_results = {}
    print("=" * 80, flush=True)
    print("TRADEMIND AI - MULTI-SYMBOL STACKING & BASELINE WALK-FORWARD VALIDATION", flush=True)
    print("=" * 80, flush=True)

    for ex, sym in test_symbols:
        all_results[f"{ex}:{sym}"] = {}
        for h in ["1d", "5d", "10d", "20d"]:
            res = run_evaluation_for_symbol_horizon(ex, sym, horizon=h)
            if "error" in res:
                print(f"[{ex}:{sym} {h}] Error: {res['error']}", flush=True)
                continue
            all_results[f"{ex}:{sym}"][h] = res
            stack_m = res["models"].get("StackingConsensusModel", {})
            naive_m = res["models"].get("NaiveBaseline", {})
            ens_m = res["models"].get("TradeMindEnsemble", {})
            print(
                f"[{ex}:{sym:<10} {h:>3}] Regime: {res['regime']:<12} | "
                f"Stacking Acc: {stack_m.get('accuracy', 0):.2%} | F1: {stack_m.get('f1_macro', 0):.4f} | "
                f"Brier: {stack_m.get('brier_score', 0):.4f} | ECE: {stack_m.get('ece', 0):.2%} | "
                f"DirAcc: {stack_m.get('directional_accuracy', 0):.2%} vs Naive: {naive_m.get('directional_accuracy', 0):.2%}",
                flush=True,
            )

    output_path = os.path.join(backend_dir, "multi_symbol_evaluation_report.json")
    with open(output_path, "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"\nSaved full multi-symbol validation report to: {output_path}")


if __name__ == "__main__":
    main()
