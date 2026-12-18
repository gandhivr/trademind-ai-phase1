import pandas as pd
import numpy as np
import pytest
from app.ai_engine.portfolio_risk import PortfolioRiskEngine


def test_zero_volatility_sharpe_sortino_undefined():
    """Proves that when returns have zero variance / zero volatility, Sharpe and Sortino ratios are None (not 0.0)."""
    # 50 days of completely constant price (zero variance)
    dates = pd.date_range("2026-01-01", periods=50, freq="B")
    prices = pd.Series([1000.0] * 50, index=dates)

    holdings = [{"symbol": "FLAT_STOCK", "quantity": 10, "current_price": 1000.0, "sector": "Fixed Income"}]
    res = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=holdings,
        cash_balance=0.0,
        price_history={"FLAT_STOCK": prices},
    )

    assert res.status == "SUCCESS"
    assert res.portfolio_volatility_annualized == 0.0
    # Must be None when volatility is zero, NEVER silently 0.0
    assert res.sharpe_ratio is None
    assert res.sortino_ratio is None


def test_100_percent_cash_portfolio():
    """Proves that a 100% cash portfolio has None for market beta, Sharpe, and Sortino."""
    res = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=[],
        cash_balance=500000.0,
        price_history={},
    )

    assert res.portfolio_exposure_percent == 0.0
    assert res.cash_percent == 100.0
    assert res.position_concentration_hhi == 0.0
    assert res.beta_benchmark is None
    assert res.sharpe_ratio is None
    assert res.sortino_ratio is None
    assert res.max_drawdown_percent in (0.0, None)


def test_negative_return_sharpe_ratio():
    """Validates that underperforming portfolio has mathematically accurate negative Sharpe ratio."""
    dates = pd.date_range("2026-01-01", periods=60, freq="B")
    # Downward trending prices with volatility
    np.random.seed(42)
    daily_noise = np.random.normal(-0.002, 0.01, 60)
    price_levels = 1000.0 * np.cumprod(1.0 + daily_noise)
    prices = pd.Series(price_levels, index=dates)

    holdings = [{"symbol": "DOWN_STOCK", "quantity": 100, "current_price": float(price_levels[-1]), "sector": "Tech"}]
    res = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=holdings,
        cash_balance=0.0,
        price_history={"DOWN_STOCK": prices},
    )

    assert res.status == "SUCCESS"
    assert res.portfolio_volatility_annualized > 0.0
    assert res.sharpe_ratio is not None
    # Annual return < 6.5% risk-free rate produces strictly negative Sharpe ratio
    assert res.sharpe_ratio < 0.0


def test_hhi_concentration_index():
    """Validates Herfindahl-Hirschman Index (HHI) for position concentration."""
    dates = pd.date_range("2026-01-01", periods=40, freq="B")
    s1 = pd.Series([100.0 + i for i in range(40)], index=dates)
    s2 = pd.Series([200.0 + i for i in range(40)], index=dates)

    # 1. Single stock 100% -> HHI = 1.0 (10,000 on 10k scale)
    h_single = [{"symbol": "S1", "quantity": 10, "current_price": 100.0, "sector": "Auto"}]
    res_single = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=h_single, cash_balance=0.0, price_history={"S1": s1}
    )
    assert res_single.position_concentration_hhi == 1.0

    # 2. Two equal holdings 50% each -> HHI = 0.5^2 + 0.5^2 = 0.50
    h_two = [
        {"symbol": "S1", "quantity": 10, "current_price": 100.0, "sector": "Auto"},
        {"symbol": "S2", "quantity": 5, "current_price": 200.0, "sector": "Bank"},
    ]
    res_two = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=h_two, cash_balance=0.0, price_history={"S1": s1, "S2": s2}
    )
    assert round(res_two.position_concentration_hhi, 2) == 0.50


def test_extreme_market_crash_drawdown_and_var():
    """Validates maximum drawdown and VaR in an extreme market crash scenario (-20% drop)."""
    dates = pd.date_range("2026-01-01", periods=50, freq="B")
    # 30 flat bars at 1000, then crash over 5 days to 800 (-20% drawdown)
    prices_list = [1000.0] * 30 + [950.0, 900.0, 850.0, 800.0] + [800.0] * 16
    prices = pd.Series(prices_list, index=dates)

    holdings = [{"symbol": "CRASH_STOCK", "quantity": 10, "current_price": 800.0, "sector": "Energy"}]
    res = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=holdings,
        cash_balance=0.0,
        price_history={"CRASH_STOCK": prices},
    )

    assert res.status == "SUCCESS"
    # Max drawdown must capture 20% peak-to-trough drop
    assert res.max_drawdown_percent >= 20.0
    # 95% Historical VaR must reflect tail loss
    assert res.var_historical_95 is not None
    assert res.var_historical_95 > 0.0
    # CVaR (Expected Shortfall) must be >= VaR
    assert res.cvar_95 >= res.var_historical_95
