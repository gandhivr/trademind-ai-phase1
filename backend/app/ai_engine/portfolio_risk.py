"""
Advanced Quantitative Portfolio Risk Engine for Indian Equities.
Computes multi-asset Historical & Parametric VaR, CVaR (Expected Shortfall),
Covariance Matrix, Correlation Matrix, Annualized Volatility, Beta vs Benchmark (NIFTY 50),
Max Drawdown, Concentration Indices (HHI), and Downside Deviation.
Decision-support research and risk analytics only; strictly not automated trading.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from app.ai_engine.transaction_costs import (
    ExchangeType,
    IndianEquityCostCalculator,
    TradingType,
)


@dataclass
class PortfolioRiskResult:
    status: str  # SUCCESS, INSUFFICIENT_DATA, ERROR
    observation_count: int
    lookback_period: str
    data_status: str
    portfolio_exposure_percent: float
    cash_percent: float
    position_concentration_hhi: float
    largest_position_percent: float
    largest_position_symbol: Optional[str]
    sector_concentration: Dict[str, float]
    largest_sector_percent: float
    largest_sector_name: Optional[str]

    portfolio_volatility_annualized: Optional[float] = None
    var_historical_95: Optional[float] = None
    var_historical_99: Optional[float] = None
    var_parametric_95: Optional[float] = None
    var_parametric_99: Optional[float] = None
    cvar_95: Optional[float] = None
    cvar_99: Optional[float] = None
    var_inr_historical_95: Optional[float] = None
    var_inr_historical_99: Optional[float] = None
    max_drawdown_percent: Optional[float] = None
    beta_benchmark: Optional[float] = None
    benchmark_symbol: str = "NIFTY 50"
    sharpe_ratio: Optional[float] = None
    sortino_ratio: Optional[float] = None
    downside_deviation: Optional[float] = None
    correlation_matrix: Dict[str, Dict[str, float]] = field(default_factory=dict)
    assumptions_and_limitations: List[str] = field(default_factory=list)


class PortfolioRiskEngine:
    MIN_OBSERVATIONS: int = 30
    DEFAULT_LOOKBACK_BARS: int = 252
    INDIAN_RISK_FREE_RATE: float = 0.065  # 6.5% Indian 10Y G-Sec / Repo benchmark

    @staticmethod
    def calculate_portfolio_risk(
        holdings: List[Dict[str, Any]],
        cash_balance: float,
        price_history: Dict[str, pd.Series],
        benchmark_history: Optional[pd.Series] = None,
        lookback_bars: int = DEFAULT_LOOKBACK_BARS,
    ) -> PortfolioRiskResult:
        """
        Computes portfolio-level risk metrics taking full covariance and correlation into account.
        
        Args:
            holdings: List of dicts with keys: 'symbol', 'quantity', 'current_price', 'sector'
            cash_balance: Available cash in INR
            price_history: Mapping of symbol -> historical close prices series (chronological)
            benchmark_history: Historical close series for benchmark index (e.g. NIFTY 50)
            lookback_bars: Maximum historical daily bars used for covariance and VaR
        """
        # 1. Capital and Weight accounting
        total_invested = sum(h["quantity"] * h["current_price"] for h in holdings)
        total_portfolio_value = total_invested + cash_balance

        if total_portfolio_value <= 0:
            return PortfolioRiskResult(
                status="INSUFFICIENT_DATA",
                observation_count=0,
                lookback_period=f"{lookback_bars} daily bars",
                data_status="HISTORICAL",
                portfolio_exposure_percent=0.0,
                cash_percent=100.0,
                position_concentration_hhi=0.0,
                largest_position_percent=0.0,
                largest_position_symbol=None,
                sector_concentration={},
                largest_sector_percent=0.0,
                largest_sector_name=None,
                assumptions_and_limitations=["Empty or zero-valuation portfolio."],
            )

        exposure_pct = (total_invested / total_portfolio_value) * 100.0
        cash_pct = (cash_balance / total_portfolio_value) * 100.0

        # Concentration metrics
        weights_by_sym = {
            h["symbol"]: (h["quantity"] * h["current_price"]) / total_portfolio_value
            for h in holdings
            if (h["quantity"] * h["current_price"]) > 0
        }
        hhi = sum((w ** 2) for w in weights_by_sym.values())
        largest_sym, largest_pos_w = (
            max(weights_by_sym.items(), key=lambda x: x[1])
            if weights_by_sym
            else (None, 0.0)
        )

        # Sector breakdown
        sector_weights: Dict[str, float] = {}
        for h in holdings:
            sec = h.get("sector") or "Diversified"
            w = (h["quantity"] * h["current_price"]) / total_portfolio_value
            sector_weights[sec] = sector_weights.get(sec, 0.0) + w
        largest_sec, largest_sec_w = (
            max(sector_weights.items(), key=lambda x: x[1])
            if sector_weights
            else (None, 0.0)
        )

        if not holdings or total_invested <= 0:
            # All cash portfolio
            return PortfolioRiskResult(
                status="SUCCESS",
                observation_count=0,
                lookback_period=f"{lookback_bars} daily bars",
                data_status="HISTORICAL",
                portfolio_exposure_percent=0.0,
                cash_percent=100.0,
                position_concentration_hhi=0.0,
                largest_position_percent=0.0,
                largest_position_symbol=None,
                sector_concentration={},
                largest_sector_percent=0.0,
                largest_sector_name=None,
                portfolio_volatility_annualized=0.0,
                var_historical_95=0.0,
                var_historical_99=0.0,
                var_parametric_95=0.0,
                var_parametric_99=0.0,
                cvar_95=0.0,
                cvar_99=0.0,
                var_inr_historical_95=0.0,
                var_inr_historical_99=0.0,
                max_drawdown_percent=0.0,
                beta_benchmark=None,
                sharpe_ratio=None,
                sortino_ratio=None,
                downside_deviation=0.0,
                assumptions_and_limitations=["100% Cash holding. Market equity risk is zero. Sharpe and Sortino ratios are undefined for zero volatility."],
            )

        # 2. Build aligned historical return dataframe
        returns_dict = {}
        valid_symbols = []
        for h in holdings:
            sym = h["symbol"]
            series = price_history.get(sym)
            if series is not None and len(series) >= 2:
                daily_ret = series.pct_change().dropna()
                if len(daily_ret) >= PortfolioRiskEngine.MIN_OBSERVATIONS:
                    returns_dict[sym] = daily_ret.tail(lookback_bars)
                    valid_symbols.append(sym)

        if len(valid_symbols) < len(holdings) or not returns_dict:
            # Insufficient data condition
            obs_counts = [len(s) for s in returns_dict.values()] if returns_dict else [0]
            min_obs = min(obs_counts) if obs_counts else 0
            return PortfolioRiskResult(
                status="INSUFFICIENT_DATA",
                observation_count=min_obs,
                lookback_period=f"{lookback_bars} daily bars",
                data_status="INSUFFICIENT_DATA",
                portfolio_exposure_percent=round(exposure_pct, 2),
                cash_percent=round(cash_pct, 2),
                position_concentration_hhi=round(hhi, 4),
                largest_position_percent=round(largest_pos_w * 100.0, 2),
                largest_position_symbol=largest_sym,
                sector_concentration={k: round(v * 100.0, 2) for k, v in sector_weights.items()},
                largest_sector_percent=round(largest_sec_w * 100.0, 2),
                largest_sector_name=largest_sec,
                assumptions_and_limitations=[
                    f"Insufficient historical data: At least {PortfolioRiskEngine.MIN_OBSERVATIONS} daily candles required per held instrument.",
                    f"Found valid history for only {len(valid_symbols)} out of {len(holdings)} holdings.",
                    "VaR, CVaR, Beta, and Correlation require full historical alignment and are not estimated to prevent misleading numbers.",
                ],
            )

        # Merge returns on datetime index
        ret_df = pd.DataFrame(returns_dict).dropna()
        obs_count = len(ret_df)

        if obs_count < PortfolioRiskEngine.MIN_OBSERVATIONS:
            return PortfolioRiskResult(
                status="INSUFFICIENT_DATA",
                observation_count=obs_count,
                lookback_period=f"{lookback_bars} daily bars",
                data_status="INSUFFICIENT_DATA",
                portfolio_exposure_percent=round(exposure_pct, 2),
                cash_percent=round(cash_pct, 2),
                position_concentration_hhi=round(hhi, 4),
                largest_position_percent=round(largest_pos_w * 100.0, 2),
                largest_position_symbol=largest_sym,
                sector_concentration={k: round(v * 100.0, 2) for k, v in sector_weights.items()},
                largest_sector_percent=round(largest_sec_w * 100.0, 2),
                largest_sector_name=largest_sec,
                assumptions_and_limitations=[
                    f"Aligned historical observations count ({obs_count}) is below the required {PortfolioRiskEngine.MIN_OBSERVATIONS} bars threshold.",
                ],
            )

        # 3. Construct weights vector and compute aggregated portfolio return series
        w_vec = np.array([weights_by_sym.get(sym, 0.0) for sym in ret_df.columns])
        # Daily portfolio returns including cash (where cash return is modeled as 0.0):
        # R_p,t = sum(w_i * R_i,t)
        port_returns: pd.Series = ret_df.dot(w_vec)

        # 4. Volatility and Covariance
        cov_matrix = ret_df.cov()
        # Parametric portfolio daily variance: w^T * Sigma * w
        port_daily_var = float(np.dot(w_vec.T, np.dot(cov_matrix.values, w_vec)))
        port_daily_std = np.sqrt(max(0.0, port_daily_var))
        ann_vol = port_daily_std * np.sqrt(252)

        # Correlation Matrix
        corr_df = ret_df.corr().round(4)
        corr_dict = {col: corr_df[col].to_dict() for col in corr_df.columns}

        # 5. Historical Value at Risk (VaR) and CVaR (Expected Shortfall)
        # Using empirical percentile on daily portfolio returns
        var_hist_95 = float(-np.percentile(port_returns, 5.0))
        var_hist_99 = float(-np.percentile(port_returns, 1.0))

        # Expected Shortfall (CVaR): average loss when return <= -VaR
        tail_95 = port_returns[port_returns <= -var_hist_95]
        cvar_95 = float(-tail_95.mean()) if len(tail_95) > 0 else var_hist_95

        tail_99 = port_returns[port_returns <= -var_hist_99]
        cvar_99 = float(-tail_99.mean()) if len(tail_99) > 0 else var_hist_99

        var_inr_95 = var_hist_95 * total_portfolio_value
        var_inr_99 = var_hist_99 * total_portfolio_value

        # 6. Parametric VaR (Variance-Covariance method)
        # Assumes Gaussian returns: VaR = Z_alpha * sigma_p
        var_param_95 = 1.6449 * port_daily_std
        var_param_99 = 2.3263 * port_daily_std

        # 7. Max Drawdown along historical portfolio trajectory
        cum_ret = (1.0 + port_returns).cumprod()
        running_max = cum_ret.cummax()
        drawdown_series = (cum_ret - running_max) / running_max
        max_dd = float(abs(drawdown_series.min())) * 100.0

        # 8. Benchmark Beta
        beta_val = None
        if benchmark_history is not None and len(benchmark_history) >= 2:
            bench_ret = benchmark_history.pct_change().dropna()
            aligned_bench = bench_ret.reindex(port_returns.index).dropna()
            aligned_port = port_returns.reindex(aligned_bench.index).dropna()
            if len(aligned_bench) >= PortfolioRiskEngine.MIN_OBSERVATIONS:
                bench_var = float(aligned_bench.var())
                if bench_var > 1e-8:
                    cov_port_bench = float(np.cov(aligned_port, aligned_bench)[0][1])
                    beta_val = round(cov_port_bench / bench_var, 4)

        # 9. Downside Risk Indicators (Sharpe, Sortino, Downside Deviation)
        ann_return = float(port_returns.mean() * 252)
        sharpe = (
            round((ann_return - PortfolioRiskEngine.INDIAN_RISK_FREE_RATE) / ann_vol, 4)
            if ann_vol > 1e-6
            else None
        )

        negative_returns = port_returns[port_returns < 0]
        downside_dev = (
            float(np.sqrt(np.mean(negative_returns ** 2)) * np.sqrt(252))
            if len(negative_returns) > 0
            else 0.0
        )
        sortino = (
            round((ann_return - PortfolioRiskEngine.INDIAN_RISK_FREE_RATE) / downside_dev, 4)
            if downside_dev > 1e-6
            else None
        )

        assumptions = [
            f"Historical VaR & CVaR computed over {obs_count} daily trading sessions using empirical returns.",
            "Parametric VaR assumes multivariate Gaussian asset returns and constant covariance structure.",
            "Portfolio covariance matrix accounts for asset diversification and cross-correlation.",
            f"Indian Risk-Free Rate assumed at {PortfolioRiskEngine.INDIAN_RISK_FREE_RATE * 100:.1f}% per annum for Sharpe & Sortino ratios.",
            "VaR does not capture extreme black swan liquidity collapse or gap risk beyond historical observation window.",
        ]

        return PortfolioRiskResult(
            status="SUCCESS",
            observation_count=obs_count,
            lookback_period=f"{lookback_bars} daily bars",
            data_status="HISTORICAL",
            portfolio_exposure_percent=round(exposure_pct, 2),
            cash_percent=round(cash_pct, 2),
            position_concentration_hhi=round(hhi, 4),
            largest_position_percent=round(largest_pos_w * 100.0, 2),
            largest_position_symbol=largest_sym,
            sector_concentration={k: round(v * 100.0, 2) for k, v in sector_weights.items()},
            largest_sector_percent=round(largest_sec_w * 100.0, 2),
            largest_sector_name=largest_sec,
            portfolio_volatility_annualized=round(ann_vol * 100.0, 2),
            var_historical_95=round(var_hist_95 * 100.0, 2),
            var_historical_99=round(var_hist_99 * 100.0, 2),
            var_parametric_95=round(var_param_95 * 100.0, 2),
            var_parametric_99=round(var_param_99 * 100.0, 2),
            cvar_95=round(cvar_95 * 100.0, 2),
            cvar_99=round(cvar_99 * 100.0, 2),
            var_inr_historical_95=round(var_inr_95, 2),
            var_inr_historical_99=round(var_inr_99, 2),
            max_drawdown_percent=round(max_dd, 2),
            beta_benchmark=beta_val,
            benchmark_symbol="NIFTY 50",
            sharpe_ratio=sharpe,
            sortino_ratio=sortino,
            downside_deviation=round(downside_dev * 100.0, 2),
            correlation_matrix=corr_dict,
            assumptions_and_limitations=assumptions,
        )

    # -------------------------------------------------------------------------
    # Position Sizing & Risk Planning Calculator
    # -------------------------------------------------------------------------
    @staticmethod
    def calculate_position_size(
        available_capital: float,
        entry_price: float,
        stop_loss_price: float,
        max_risk_percent: float = 1.0,
        trade_direction: str = "BUY",
        target_price: Optional[float] = None,
        exchange: str = "NSE",
        lot_size: int = 1,
        slippage_pct: float = 0.0005,
    ) -> Dict[str, Any]:
        """
        Calculates maximum permissible quantity, estimated statutory costs, and risk/reward ratio.
        Distinguishes between price-only risk and all-in risk (statutory fees + slippage),
        guaranteeing that the estimated all-in loss never exceeds the configured risk budget.
        """
        if available_capital <= 0:
            raise ValueError("Available capital must be positive.")
        if entry_price <= 0:
            raise ValueError("Entry price must be positive.")
        if stop_loss_price <= 0:
            raise ValueError("Stop-loss price must be positive.")
        if lot_size <= 0:
            raise ValueError("lot_size must be a positive integer.")

        direction = trade_direction.upper()
        if direction == "BUY":
            if stop_loss_price >= entry_price:
                raise ValueError("For a BUY (Long) trade, stop-loss price must be strictly BELOW entry price.")
            if target_price is not None and target_price <= entry_price:
                raise ValueError("For a BUY (Long) trade, target price must be strictly ABOVE entry price.")
        elif direction == "SELL":
            if stop_loss_price <= entry_price:
                raise ValueError("For a SELL (Short) trade, stop-loss price must be strictly ABOVE entry price.")
            if target_price is not None and target_price >= entry_price:
                raise ValueError("For a SELL (Short) trade, target price must be strictly BELOW entry price.")
        else:
            raise ValueError("trade_direction must be BUY or SELL.")

        risk_per_share = abs(entry_price - stop_loss_price)
        max_risk_inr = available_capital * (max_risk_percent / 100.0)

        # 1. Price-only quantity (ignoring transaction costs)
        price_only_raw_qty = int(max_risk_inr / risk_per_share)
        price_only_qty = (price_only_raw_qty // lot_size) * lot_size
        max_qty_by_capital = int(available_capital / entry_price)
        price_only_qty = max(0, min(price_only_qty, max_qty_by_capital))
        price_only_risk_inr = round(price_only_qty * risk_per_share, 2)

        # 2. All-in sizing with transaction fees and slippage
        # The estimated all-in loss MUST NOT exceed the configured risk budget
        calc = IndianEquityCostCalculator()
        exch_enum = ExchangeType.BSE if exchange.upper() == "BSE" else ExchangeType.NSE
        tt_enum = TradingType.DELIVERY

        all_in_qty = price_only_qty
        cost_res = None
        while all_in_qty > 0:
            cost_res = calc.calculate_round_trip(
                entry_price=entry_price,
                exit_price=stop_loss_price,
                quantity=all_in_qty,
                trading_type=tt_enum,
                exchange=exch_enum,
                slippage_pct=slippage_pct,
            )
            all_in_loss = (all_in_qty * risk_per_share) + cost_res.total_costs
            cap_req = all_in_qty * entry_price
            if all_in_loss <= (max_risk_inr + 1e-6) and cap_req <= available_capital:
                break
            all_in_qty -= lot_size

        final_qty = max(0, all_in_qty)
        capital_required = round(final_qty * entry_price, 2)
        allocation_pct = round((capital_required / available_capital) * 100.0, 2)

        if final_qty > 0 and cost_res is not None:
            # Recompute exact costs for final_qty
            cost_res = calc.calculate_round_trip(
                entry_price=entry_price,
                exit_price=stop_loss_price,
                quantity=final_qty,
                trading_type=tt_enum,
                exchange=exch_enum,
                slippage_pct=slippage_pct,
            )
            total_fees = round(cost_res.total_costs, 2)
            slippage_cost = round(cost_res.total_slippage, 2)
            statutory_charges_total = round(total_fees - slippage_cost, 2)
            fees_dict = {
                "brokerage": round(cost_res.total_brokerage, 2),
                "stt": round(cost_res.total_stt, 2),
                "exchange_charges": round(cost_res.total_exchange_charges, 2),
                "sebi_charges": round(cost_res.total_sebi_charges, 2),
                "gst": round(cost_res.total_gst, 2),
                "stamp_duty": round(cost_res.total_stamp_duty, 2),
                "slippage": slippage_cost,
                "total_charges": total_fees,
            }
            all_in_loss_inr = round((final_qty * risk_per_share) + total_fees, 2)
        else:
            total_fees = 0.0
            slippage_cost = 0.0
            statutory_charges_total = 0.0
            all_in_loss_inr = 0.0
            fees_dict = {
                "brokerage": 0.0,
                "stt": 0.0,
                "exchange_charges": 0.0,
                "sebi_charges": 0.0,
                "gst": 0.0,
                "stamp_duty": 0.0,
                "slippage": 0.0,
                "total_charges": 0.0,
            }

        rr_ratio = None
        if target_price is not None:
            profit_per_share = abs(target_price - entry_price)
            rr_ratio = round(profit_per_share / risk_per_share, 2) if risk_per_share > 0 else None

        return {
            "trade_direction": direction,
            "entry_price": round(entry_price, 2),
            "stop_loss_price": round(stop_loss_price, 2),
            "target_price": round(target_price, 2) if target_price is not None else None,
            "max_risk_percent": round(max_risk_percent, 2),
            "max_risk_amount_inr": round(max_risk_inr, 2),
            "price_only_quantity": price_only_qty,
            "all_in_quantity": final_qty,
            "max_permissible_quantity": final_qty,
            "capital_required": capital_required,
            "price_only_risk_inr": price_only_risk_inr,
            "all_in_risk_inr": all_in_loss_inr,
            "max_loss_inr": all_in_loss_inr,
            "risk_reward_ratio": rr_ratio,
            "allocation_percent": allocation_pct,
            "slippage_cost": slippage_cost,
            "statutory_charges_total": statutory_charges_total,
            "estimated_transaction_costs": fees_dict,
        }
