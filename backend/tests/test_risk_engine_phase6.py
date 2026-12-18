import pytest
import numpy as np
import pandas as pd
from httpx import AsyncClient

from app.ai_engine.portfolio_risk import PortfolioRiskEngine, PortfolioRiskResult


def test_portfolio_risk_math_calculations():
    # Construct synthetic correlated 2-asset historical returns over 100 days
    np.random.seed(42)
    n_days = 100
    dates = pd.date_range("2026-01-01", periods=n_days, freq="B")

    # Generate asset price paths
    ret_a = np.random.normal(0.0005, 0.015, n_days)
    ret_b = np.random.normal(0.0008, 0.020, n_days)
    bench_ret = np.random.normal(0.0004, 0.012, n_days)

    prices_a = pd.Series(100.0 * np.cumprod(1 + ret_a), index=dates)
    prices_b = pd.Series(500.0 * np.cumprod(1 + ret_b), index=dates)
    bench_prices = pd.Series(20000.0 * np.cumprod(1 + bench_ret), index=dates)

    holdings = [
        {"symbol": "STOCK_A", "quantity": 100, "current_price": float(prices_a.iloc[-1]), "sector": "Technology"},
        {"symbol": "STOCK_B", "quantity": 40, "current_price": float(prices_b.iloc[-1]), "sector": "Energy"},
    ]
    cash = 20000.0

    res = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=holdings,
        cash_balance=cash,
        price_history={"STOCK_A": prices_a, "STOCK_B": prices_b},
        benchmark_history=bench_prices,
        lookback_bars=n_days,
    )

    assert res.status == "SUCCESS"
    assert res.observation_count >= 90
    assert res.portfolio_exposure_percent > 0
    assert res.cash_percent > 0
    assert res.position_concentration_hhi > 0
    assert res.largest_position_percent > 0
    assert res.portfolio_volatility_annualized is not None and res.portfolio_volatility_annualized > 0

    # VaR and CVaR tests
    assert res.var_historical_95 is not None and res.var_historical_95 > 0
    assert res.var_historical_99 is not None and res.var_historical_99 >= res.var_historical_95
    assert res.cvar_95 is not None and res.cvar_95 >= res.var_historical_95
    assert res.cvar_99 is not None and res.cvar_99 >= res.cvar_95

    # Parametric VaR
    assert res.var_parametric_95 is not None and res.var_parametric_95 > 0
    assert res.var_parametric_99 is not None and res.var_parametric_99 > res.var_parametric_95

    # Max Drawdown and Beta
    assert res.max_drawdown_percent is not None and res.max_drawdown_percent >= 0
    assert res.beta_benchmark is not None
    assert "STOCK_A" in res.correlation_matrix


def test_insufficient_data_handling():
    # Only 10 days of data (< MIN_OBSERVATIONS = 30)
    dates = pd.date_range("2026-01-01", periods=10, freq="B")
    prices_a = pd.Series(np.linspace(100, 110, 10), index=dates)

    holdings = [
        {"symbol": "NEW_LISTING", "quantity": 100, "current_price": 110.0, "sector": "Tech"},
    ]
    res = PortfolioRiskEngine.calculate_portfolio_risk(
        holdings=holdings,
        cash_balance=10000.0,
        price_history={"NEW_LISTING": prices_a},
        lookback_bars=10,
    )

    assert res.status == "INSUFFICIENT_DATA"
    assert res.var_historical_95 is None
    assert res.cvar_95 is None
    assert len(res.assumptions_and_limitations) > 0


def test_position_sizing_calculator_logic():
    # 1. Valid BUY sizing
    # Capital = 100,000, Risk = 1%, Entry = 1000, SL = 950 (Risk = 50/sh)
    # Risk budget = 1000. Max qty = 1000 / 50 = 20 shares
    res = PortfolioRiskEngine.calculate_position_size(
        available_capital=100000.0,
        entry_price=1000.0,
        stop_loss_price=950.0,
        max_risk_percent=1.0,
        trade_direction="BUY",
        target_price=1150.0,
        exchange="NSE",
        lot_size=1,
    )
    assert res["price_only_quantity"] == 20
    assert res["all_in_quantity"] <= 20
    assert res["max_permissible_quantity"] == res["all_in_quantity"]
    assert res["all_in_risk_inr"] <= 1000.0  # All-in loss never exceeds risk budget
    assert res["max_loss_inr"] <= 1000.0
    assert res["risk_reward_ratio"] == 3.0  # (1150-1000)/(1000-950) = 150/50 = 3.0
    assert res["estimated_transaction_costs"]["total_charges"] > 0

    # 2. Invalid BUY sizing (SL >= Entry) must raise ValueError
    with pytest.raises(ValueError):
        PortfolioRiskEngine.calculate_position_size(
            available_capital=100000.0,
            entry_price=1000.0,
            stop_loss_price=1050.0,  # Invalid for long
            max_risk_percent=1.0,
            trade_direction="BUY",
        )

    # 3. Valid SELL sizing
    res_sell = PortfolioRiskEngine.calculate_position_size(
        available_capital=100000.0,
        entry_price=1000.0,
        stop_loss_price=1050.0,  # Valid for short
        max_risk_percent=1.0,
        trade_direction="SELL",
        target_price=900.0,
    )
    assert res_sell["price_only_quantity"] == 20
    assert res_sell["all_in_quantity"] <= 20
    assert res_sell["all_in_risk_inr"] <= 1000.0
    assert res_sell["risk_reward_ratio"] == 2.0


@pytest.mark.asyncio
async def test_risk_api_endpoints(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # Create portfolio and buy RELIANCE
    create_p = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Risk Engine API Portfolio", "initial_virtual_balance": 500000.00},
    )
    p_id = create_p.json()["data"]["id"]

    await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={"symbol": "RELIANCE", "exchange": "NSE", "transaction_type": "BUY", "quantity": 50, "price": 2500.00},
    )

    # 1. GET Risk Metrics
    risk_resp = await client.get(f"/api/v1/risk/portfolio/{p_id}", headers=headers)
    assert risk_resp.status_code == 200
    r_data = risk_resp.json()["data"]
    assert "portfolio_exposure_percent" in r_data
    assert "cash_percent" in r_data
    assert "position_concentration_hhi" in r_data

    # 2. GET and UPDATE Risk Limits
    lim_resp = await client.get(f"/api/v1/risk/portfolio/{p_id}/limits", headers=headers)
    assert lim_resp.status_code == 200
    assert float(lim_resp.json()["data"]["max_single_stock_percent"]) == 25.0

    up_lim = await client.put(
        f"/api/v1/risk/portfolio/{p_id}/limits",
        headers=headers,
        json={
            "max_single_stock_percent": 30.00,
            "max_sector_percent": 50.00,
            "max_drawdown_percent": 20.00,
            "max_daily_loss_percent": 4.00,
            "min_cash_percent": 15.00,
            "max_positions": 10,
            "max_exchange_percent": 90.00,
            "is_enabled": True,
        },
    )
    assert up_lim.status_code == 200
    assert float(up_lim.json()["data"]["max_single_stock_percent"]) == 30.00

    # 3. Position Sizing API
    ps_resp = await client.post(
        "/api/v1/risk/position-size",
        headers=headers,
        json={
            "available_capital": 250000.00,
            "entry_price": 1200.00,
            "stop_loss_price": 1140.00,
            "max_risk_percent": 1.5,
            "trade_direction": "BUY",
            "target_price": 1380.00,
            "exchange": "NSE",
        },
    )
    assert ps_resp.status_code == 200
    ps_data = ps_resp.json()["data"]
    assert ps_data["max_permissible_quantity"] > 0
    assert float(ps_data["risk_reward_ratio"]) == 3.0
