"""
Backtesting Portfolio and Position State Tracker.
"""
from typing import Dict, Any, List


class PortfolioTracker:
    """Tracks cash, active positions, and unrealized P&L during backtest simulation."""

    def __init__(self, initial_capital: float = 100000.0) -> None:
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: Dict[str, Dict[str, Any]] = {}
        self.history: List[Dict[str, Any]] = []

    def total_value(self, current_prices: Dict[str, float]) -> float:
        pos_val = sum(
            pos["shares"] * current_prices.get(sym, pos["entry_price"])
            for sym, pos in self.positions.items()
        )
        return self.cash + pos_val
