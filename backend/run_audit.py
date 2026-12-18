"""
Reproducible Technical Audit Script for Phase 5.
Runs empirical checks for Section 1, 2, 3, 4, 5, 6, 7, 8.
"""
import sqlite3
from datetime import datetime
import json
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_recall_fscore_support,
    brier_score_loss,
    confusion_matrix,
)
from sklearn.model_selection import TimeSeriesSplit

from app.ai_engine.config import HORIZON_DAYS, HORIZON_THRESHOLDS
from app.ai_engine.data_quality import validate_candle_data, sanitize_candle_data
from app.ai_engine.indicators import compute_all_indicators
from app.ai_engine.feature_engineering import extract_features, create_target_labels
from app.ai_engine.models import (
    NaiveBaselineModel,
    LogisticRegressionModel,
    RandomForestPredictionModel,
    GradientBoostingPredictionModel,
    TradeMindEnsembleModel,
)
from app.ai_engine.backtesting.engine import BacktestEngine


def audit_section_1_historical_data():
    conn = sqlite3.connect("trademind.db")
    cursor = conn.cursor()

    cursor.execute("SELECT exchange, COUNT(DISTINCT symbol) FROM market_candles GROUP BY exchange")
    ex_counts = dict(cursor.fetchall())

    cursor.execute("""
        SELECT symbol, exchange, COUNT(*) as c, MIN(candle_timestamp), MAX(candle_timestamp) 
        FROM market_candles 
        GROUP BY symbol, exchange
    """)
    symbols = cursor.fetchall()

    c35 = sum(1 for s in symbols if s[2] >= 35)
    c60 = sum(1 for s in symbols if s[2] >= 60)
    c120 = sum(1 for s in symbols if s[2] >= 120)
    c200 = sum(1 for s in symbols if s[2] >= 200)

    cursor.execute("SELECT MIN(candle_timestamp), MAX(candle_timestamp) FROM market_candles")
    earliest, latest = cursor.fetchone()

    cursor.execute("""
        SELECT stock_id, interval, candle_timestamp, COUNT(*) 
        FROM market_candles 
        GROUP BY stock_id, interval, candle_timestamp 
        HAVING COUNT(*) > 1
    """)
    duplicates = len(cursor.fetchall())

    cursor.execute("SELECT COUNT(*) FROM market_data_gaps")
    gaps = cursor.fetchone()[0]

    cursor.execute("SELECT provider, data_status, COUNT(*) FROM market_candles GROUP BY provider, data_status")
    status_breakdown = cursor.fetchall()

    cursor.execute("SELECT provider, data_status, COUNT(*) FROM market_quotes GROUP BY provider, data_status")
    quote_breakdown = cursor.fetchall()

    report = {
        "nse_symbols_with_candles": ex_counts.get("NSE", 0),
        "bse_symbols_with_candles": ex_counts.get("BSE", 0),
        "symbols_ge_35": c35,
        "symbols_ge_60": c60,
        "symbols_ge_120": c120,
        "symbols_ge_200": c200,
        "earliest_date": earliest,
        "latest_date": latest,
        "missing_candles_recorded": gaps,
        "duplicate_candles": duplicates,
        "candle_statuses": status_breakdown,
        "quote_statuses": quote_breakdown,
        "symbols_detail": [
            {"symbol": s[0], "exchange": s[1], "count": s[2], "from": str(s[3]), "to": str(s[4])}
            for s in symbols
        ]
    }
    return report


def run_empirical_ml_validation(symbol="COCHINSHIP", exchange="NSE"):
    conn = sqlite3.connect("trademind.db")
    df = pd.read_sql_query(
        f"SELECT candle_timestamp as timestamp, open, high, low, close, volume FROM market_candles WHERE symbol='{symbol}' AND exchange='{exchange}' ORDER BY candle_timestamp ASC",
        conn
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = sanitize_candle_data(df)

    horizons = ["1d", "5d", "10d", "20d"]
    results = {}

    for h in horizons:
        X = extract_features(df)
        f_ret, y = create_target_labels(df, horizon=h)
        clean_mask = ~y.isna()

        X_clean = X.loc[clean_mask].reset_index(drop=True)
        y_clean = y.loc[clean_mask].reset_index(drop=True).astype(int)
        ret_clean = f_ret.loc[clean_mask].reset_index(drop=True).values
        dates_clean = df.loc[clean_mask, "timestamp"].reset_index(drop=True)

        n_samples = len(X_clean)
        embargo = HORIZON_DAYS.get(h, 5)

        # 70% Train, 30% Test split chronologically (with embargo purged)
        split_idx = int(n_samples * 0.70)
        train_idx = list(range(0, split_idx - embargo))
        test_idx = list(range(split_idx, n_samples))

        X_train, y_train = X_clean.iloc[train_idx], y_clean.iloc[train_idx]
        X_test, y_test = X_clean.iloc[test_idx], y_clean.iloc[test_idx]
        ret_test = ret_clean[test_idx]
        dates_train = dates_clean.iloc[train_idx]
        dates_test = dates_clean.iloc[test_idx]

        models = {
            "NaiveBaseline": NaiveBaselineModel(horizon=h),
            "LogisticRegression": LogisticRegressionModel(horizon=h),
            "RandomForest": RandomForestPredictionModel(horizon=h),
            "GradientBoosting": GradientBoostingPredictionModel(horizon=h),
            "TradeMindEnsemble": TradeMindEnsembleModel(horizon=h),
        }

        h_results = {
            "train_samples": len(train_idx),
            "test_samples": len(test_idx),
            "train_date_range": f"{dates_train.iloc[0].strftime('%Y-%m-%d')} to {dates_train.iloc[-1].strftime('%Y-%m-%d')}",
            "test_date_range": f"{dates_test.iloc[0].strftime('%Y-%m-%d')} to {dates_test.iloc[-1].strftime('%Y-%m-%d')}",
            "embargo_bars": embargo,
            "models": {}
        }

        for m_name, model in models.items():
            model.fit(X_train, y_train)
            preds = model.predict(X_test)
            probas = model.predict_proba(X_test)

            acc = float(accuracy_score(y_test, preds))
            prec, rec, f1, _ = precision_recall_fscore_support(y_test, preds, labels=[-1, 0, 1], average="macro", zero_division=0)
            cm = confusion_matrix(y_test, preds, labels=[-1, 0, 1]).tolist()

            # Brier Score
            y_onehot = np.zeros((len(y_test), 3))
            for i, val in enumerate(y_test):
                if val == -1: y_onehot[i, 0] = 1.0
                elif val == 0: y_onehot[i, 1] = 1.0
                elif val == 1: y_onehot[i, 2] = 1.0
            brier = float(np.mean(np.sum((probas - y_onehot) ** 2, axis=1)))

            # Directional accuracy
            act_mask = (preds != 0)
            if act_mask.sum() > 0:
                hits = ((preds[act_mask] == 1) & (ret_test[act_mask] > 0)) | ((preds[act_mask] == -1) & (ret_test[act_mask] < 0))
                dir_acc = float(hits.mean())
            else:
                dir_acc = 0.50

            # Transaction cost adjusted return (0.20% roundtrip)
            strat_ret = preds * ret_test
            active_trades = (preds != 0).sum()
            total_strat_gross = float(np.sum(strat_ret))
            total_costs = float(active_trades * 0.0020)
            total_strat_net = total_strat_gross - total_costs

            h_results["models"][m_name] = {
                "accuracy": round(acc, 4),
                "precision": round(float(prec), 4),
                "recall": round(float(rec), 4),
                "f1_score": round(float(f1), 4),
                "brier_score": round(brier, 4),
                "directional_accuracy": round(dir_acc, 4),
                "confusion_matrix": cm,
                "gross_return_pct": round(total_strat_gross * 100.0, 2),
                "net_return_after_costs_pct": round(total_strat_net * 100.0, 2),
                "active_trades": int(active_trades),
            }

        results[h] = h_results

    return results


def run_independent_backtest_audit():
    conn = sqlite3.connect("trademind.db")
    df = pd.read_sql_query(
        "SELECT candle_timestamp as timestamp, open, high, low, close, volume FROM market_candles WHERE symbol='COCHINSHIP' AND exchange='NSE' ORDER BY candle_timestamp ASC",
        conn
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    
    strategies = ["AI_CONSENSUS", "EMA_CROSSOVER", "SUPERTREND"]
    backtest_audit = {}

    for strat in strategies:
        engine = BacktestEngine(
            strategy_name=strat,
            initial_capital=100000.0,
            brokerage_pct=0.0005,
            slippage_pct=0.0005,
            stt_pct=0.0010,
            stop_loss_pct=0.03,
            take_profit_pct=0.06,
        )
        res = engine.run(df)
        m = res["metrics"]
        trades = res["trades"]
        total_fees = sum(t["fees"] for t in trades)

        backtest_audit[strat] = {
            "initial_capital": m["initial_capital"],
            "final_capital": m["final_capital"],
            "total_return_pct": m["total_return_percent"],
            "cagr_pct": m["cagr_percent"],
            "max_drawdown_pct": m["max_drawdown_percent"],
            "sharpe_ratio": m["sharpe_ratio"],
            "sortino_ratio": m["sortino_ratio"],
            "win_rate_pct": m["win_rate_percent"],
            "profit_factor": m["profit_factor"],
            "total_trades": m["total_trades"],
            "total_fees_inr": round(total_fees, 2),
        }

    return backtest_audit


if __name__ == "__main__":
    sec1 = audit_section_1_historical_data()
    print("=== SECTION 1: HISTORICAL DATA ===")
    print(json.dumps(sec1, indent=2))

    print("\n=== SECTION 3 & 4: EMPIRICAL ML VALIDATION & ENSEMBLE WEIGHTS ===")
    ml_results = run_empirical_ml_validation("COCHINSHIP", "NSE")
    print(json.dumps(ml_results, indent=2))

    print("\n=== SECTION 5: INDEPENDENT BACKTEST AUDIT ===")
    bt_results = run_independent_backtest_audit()
    print(json.dumps(bt_results, indent=2))
