"""
Backtesting Performance Metrics for TradeMind AI Phase 5.
Computes CAGR, Sharpe, Sortino, Calmar, Max Drawdown, Win Rate, and Benchmark Alpha.
"""
from typing import Dict, List, Any, Optional
import numpy as np
import pandas as pd

from app.ai_engine.config import DEFAULT_RISK_FREE_RATE


def compute_backtest_metrics(
    equity_curve: pd.Series,
    trade_returns: List[float],
    benchmark_curve: Optional[pd.Series] = None,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
    exposure_pct: float = 0.0,
    buy_and_hold_return_pct: float = 0.0,
) -> Dict[str, Any]:
    """
    Computes professional quantitative performance metrics.
    """
    if equity_curve.empty or len(equity_curve) < 2:
        return {}

    initial_capital = float(equity_curve.iloc[0])
    final_capital = float(equity_curve.iloc[-1])
    total_net_profit = final_capital - initial_capital
    total_return_pct = (total_net_profit / initial_capital) * 100.0

    # Daily returns
    daily_returns = equity_curve.pct_change().dropna()
    trading_days = len(daily_returns)

    # Annualized CAGR
    years = max(trading_days / 252.0, 1.0 / 252.0)
    cagr = ((final_capital / initial_capital) ** (1.0 / years) - 1.0) * 100.0

    # Drawdown series
    running_max = equity_curve.cummax()
    drawdown_series = (equity_curve - running_max) / running_max
    max_drawdown_pct = float(abs(drawdown_series.min())) * 100.0

    # Sharpe Ratio
    daily_rf = risk_free_rate / 252.0
    excess_returns = daily_returns - daily_rf
    mean_excess = excess_returns.mean()
    std_returns = daily_returns.std()
    sharpe_ratio = float((mean_excess / std_returns) * np.sqrt(252)) if std_returns > 0 else 0.0

    # Sortino Ratio (downside deviation)
    downside_returns = daily_returns[daily_returns < 0]
    downside_std = downside_returns.std()
    sortino_ratio = float((mean_excess / downside_std) * np.sqrt(252)) if downside_std > 0 else 0.0

    # Calmar Ratio: CAGR / Max Drawdown
    calmar_ratio = round(cagr / max_drawdown_pct, 2) if max_drawdown_pct > 0 else 0.0

    # Trade Statistics
    total_trades = len(trade_returns)
    if total_trades > 0:
        winning_trades = [r for r in trade_returns if r > 0]
        losing_trades = [r for r in trade_returns if r < 0]
        win_rate = (len(winning_trades) / total_trades) * 100.0

        gross_profit = sum(winning_trades)
        gross_loss = abs(sum(losing_trades))
        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_profit > 0 else 1.0)
        avg_trade_pct = round(float(np.mean(trade_returns)) * 100.0, 2)
    else:
        win_rate = 0.0
        profit_factor = 0.0
        avg_trade_pct = 0.0

    # Benchmark Comparison
    benchmark_return_pct = 0.0
    alpha = 0.0
    if benchmark_curve is not None and not benchmark_curve.empty and len(benchmark_curve) >= 2:
        b_init = float(benchmark_curve.iloc[0])
        b_final = float(benchmark_curve.iloc[-1])
        benchmark_return_pct = round(((b_final - b_init) / b_init) * 100.0, 2)
        alpha = round(total_return_pct - benchmark_return_pct, 2)

    return {
        "initial_capital": round(initial_capital, 2),
        "final_capital": round(final_capital, 2),
        "total_net_profit": round(total_net_profit, 2),
        "total_return_percent": round(total_return_pct, 2),
        "cagr_percent": round(cagr, 2),
        "max_drawdown_percent": round(max_drawdown_pct, 2),
        "sharpe_ratio": round(sharpe_ratio, 2),
        "sortino_ratio": round(sortino_ratio, 2),
        "calmar_ratio": calmar_ratio,
        "total_trades": total_trades,
        "win_rate_percent": round(win_rate, 2),
        "profit_factor": profit_factor,
        "average_trade_percent": avg_trade_pct,
        "exposure_percent": round(exposure_pct, 2),
        "buy_and_hold_return_percent": round(buy_and_hold_return_pct, 2),
        "benchmark_return_percent": benchmark_return_pct,
        "alpha_percent": alpha,
    }
