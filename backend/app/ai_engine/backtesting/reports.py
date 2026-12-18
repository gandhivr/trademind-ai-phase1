"""
Backtest Report Formatting and Summaries.
"""
from typing import Dict, Any


def format_backtest_summary(results: Dict[str, Any]) -> str:
    """Produces a clean textual markdown summary of backtest results."""
    metrics = results.get("metrics", {})
    return (
        f"### Backtest Summary: {results.get('strategy_name', 'Custom')}\n"
        f"- **Total Return**: {metrics.get('total_return_percent', 0.0):+.2f}%\n"
        f"- **Sharpe Ratio**: {metrics.get('sharpe_ratio', 0.0):.2f}\n"
        f"- **Max Drawdown**: {metrics.get('max_drawdown_percent', 0.0):.2f}%\n"
        f"- **Win Rate**: {metrics.get('win_rate_percent', 0.0):.1f}% ({metrics.get('total_trades', 0)} trades)\n"
        f"- **Profit Factor**: {metrics.get('profit_factor', 0.0):.2f}\n"
    )
