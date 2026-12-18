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

from app.ai_engine.backtesting.engine import BacktestEngine
from app.ai_engine.market_regime import detect_market_regime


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


def run_all_backtests():
    benchmark_df = load_candles("NSE", "NIFTY 50")
    print(f"Loaded NIFTY 50 benchmark candles: {len(benchmark_df)} bars", flush=True)

    test_stocks = [
        ("NSE", "RELIANCE"),
        ("NSE", "TCS"),
        ("NSE", "INFY"),
        ("NSE", "HDFCBANK"),
        ("NSE", "ICICIBANK"),
        ("NSE", "TATAMOTORS"),
        ("NSE", "BHARTIARTL"),
        ("NSE", "SBIN"),
        ("NSE", "ITC"),
        ("NSE", "COCHINSHIP"),
    ]

    strategies = ["AI_CONSENSUS", "EMA_CROSSOVER", "SUPERTREND"]
    results = []

    print("=" * 110, flush=True)
    print(f"{'Stock':<14} {'Bars':<6} {'Strategy':<16} {'Total Ret%':<11} {'B&H Ret%':<10} {'Alpha%':<9} {'Sharpe':<7} {'MaxDD%':<8} {'Trades':<7} {'WinRate%':<8}", flush=True)
    print("=" * 110, flush=True)

    for ex, sym in test_stocks:
        df = load_candles(ex, sym)
        if df.empty or len(df) < 50:
            print(f"Skipping {ex}:{sym} - only {len(df)} candles", flush=True)
            continue

        regime = detect_market_regime(df)

        for strat in strategies:
            engine = BacktestEngine(
                strategy_name=strat,
                initial_capital=100000.0,
                brokerage_pct=0.0005,
                slippage_pct=0.0005,
                stop_loss_pct=0.03,
                take_profit_pct=0.06,
                trading_type="DELIVERY",
                exchange=ex,
            )
            res = engine.run(df, benchmark_df=benchmark_df)
            if not res.get("success"):
                continue

            m = res["metrics"]
            tot_ret = m["total_return_percent"]
            bnh_ret = m["buy_and_hold_return_percent"]
            alpha = m.get("alpha_percent", 0.0)
            sharpe = m["sharpe_ratio"]
            max_dd = m["max_drawdown_percent"]
            trades = m["total_trades"]
            win_rate = m["win_rate_percent"]

            results.append({
                "symbol": sym,
                "exchange": ex,
                "strategy": strat,
                "candle_count": len(df),
                "regime": regime["regime"],
                "start_date": str(df["timestamp"].iloc[0].date()),
                "end_date": str(df["timestamp"].iloc[-1].date()),
                "metrics": m,
                "costs": res["fee_breakdown"],
            })

            print(
                f"{ex}:{sym:<9} {len(df):<6} {strat:<16} {tot_ret:>9.2f}% {bnh_ret:>9.2f}% {alpha:>8.2f}% {sharpe:>7.2f} {max_dd:>7.2f}% {trades:>6} {win_rate:>7.2f}%",
                flush=True
            )

    out_file = os.path.join(backend_dir, "multi_stock_backtest_audit.json")
    with open(out_file, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved backtesting audit across 10 stocks to: {out_file}", flush=True)


if __name__ == "__main__":
    run_all_backtests()
