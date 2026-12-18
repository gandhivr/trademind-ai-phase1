import uuid
import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai_engine.portfolio_risk import PortfolioRiskEngine, PortfolioRiskResult
from app.models.market_data import MarketCandle
from app.models.portfolio import (
    Holding,
    Portfolio,
    PortfolioRiskConfig,
    PortfolioRiskHistory,
)
from app.models.stock import Stock
from app.schemas.risk import (
    PortfolioRiskResponse,
    PositionSizingRequest,
    PositionSizingResponse,
    RiskBreachItem,
    RiskConfigRequest,
    RiskConfigResponse,
)
from app.services.portfolio_service import PortfolioService


class PortfolioRiskService:
    @staticmethod
    async def get_or_create_risk_config(
        db: AsyncSession, portfolio_id: uuid.UUID, user_id: Optional[uuid.UUID] = None
    ) -> PortfolioRiskConfig:
        """Retrieves or auto-creates default risk limit configuration for portfolio with user isolation."""
        if user_id:
            p_stmt = select(Portfolio.id).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
            p_res = await db.execute(p_stmt)
            if not p_res.scalars().first():
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found or access denied.")

        stmt = select(PortfolioRiskConfig).where(PortfolioRiskConfig.portfolio_id == portfolio_id)
        res = await db.execute(stmt)
        config = res.scalars().first()
        if not config:
            config = PortfolioRiskConfig(
                portfolio_id=portfolio_id,
                max_single_stock_percent=Decimal("25.00"),
                max_sector_percent=Decimal("40.00"),
                max_drawdown_percent=Decimal("15.00"),
                max_daily_loss_percent=Decimal("5.00"),
                min_cash_percent=Decimal("10.00"),
                max_positions=15,
                max_exchange_percent=Decimal("80.00"),
                is_enabled=True,
            )
            db.add(config)
            await db.commit()
            await db.refresh(config)
        return config

    @staticmethod
    async def update_risk_config(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID, req: RiskConfigRequest
    ) -> RiskConfigResponse:
        """Updates portfolio risk limits with user ownership validation."""
        config = await PortfolioRiskService.get_or_create_risk_config(db, portfolio_id, user_id=user_id)
        config.max_single_stock_percent = req.max_single_stock_percent
        config.max_sector_percent = req.max_sector_percent
        config.max_drawdown_percent = req.max_drawdown_percent
        config.max_daily_loss_percent = req.max_daily_loss_percent
        config.min_cash_percent = req.min_cash_percent
        config.max_positions = req.max_positions
        config.max_exchange_percent = req.max_exchange_percent
        config.is_enabled = req.is_enabled

        await db.commit()
        await db.refresh(config)
        return RiskConfigResponse.model_validate(config)
        config.max_exchange_percent = req.max_exchange_percent
        config.is_enabled = req.is_enabled

        await db.commit()
        await db.refresh(config)
        return RiskConfigResponse.model_validate(config)

    @staticmethod
    async def get_portfolio_risk_metrics(
        db: AsyncSession, user_id: uuid.UUID, portfolio_id: uuid.UUID
    ) -> PortfolioRiskResponse:
        """
        Executes complete multi-asset risk calculation (Historical/Parametric VaR, CVaR, Covariance).
        Checks limit breaches and saves calculation snapshot.
        """
        p_stmt = (
            select(Portfolio)
            .options(selectinload(Portfolio.holdings).selectinload(Holding.stock))
            .where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id)
        )
        p_res = await db.execute(p_stmt)
        portfolio = p_res.scalars().first()
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found.")

        # 1. Prepare holdings payload
        holdings_payload = []
        symbols = []
        await PortfolioService._load_live_prices(db, portfolio.holdings)
        for h in portfolio.holdings:
            curr_p = float(
                PortfolioService._get_current_price(h.stock, fallback=Decimal(str(h.average_buy_price)))
            )
            holdings_payload.append({
                "symbol": h.stock.symbol,
                "exchange": h.stock.exchange,
                "quantity": h.quantity,
                "current_price": curr_p,
                "sector": h.stock.sector or "Diversified",
            })
            symbols.append(h.stock.symbol)

        cash_bal = float(portfolio.cash_balance if portfolio.cash_balance is not None else portfolio.virtual_balance)

        # 2. Query historical daily candles for all held symbols + NIFTY 50 benchmark
        price_history: Dict[str, pd.Series] = {}
        for sym in symbols:
            c_stmt = (
                select(MarketCandle.candle_timestamp, MarketCandle.close)
                .where(
                    MarketCandle.symbol == sym,
                    MarketCandle.interval == "1d",
                )
                .order_by(MarketCandle.candle_timestamp.asc())
            )
            c_res = await db.execute(c_stmt)
            rows = c_res.all()
            if rows:
                dates = [r[0] for r in rows]
                closes = [float(r[1]) for r in rows]
                price_history[sym] = pd.Series(closes, index=pd.to_datetime(dates), name=sym)

        # Benchmark query
        benchmark_history: Optional[pd.Series] = None
        b_stmt = (
            select(MarketCandle.candle_timestamp, MarketCandle.close)
            .where(
                MarketCandle.symbol.in_(["NIFTY 50", "^NSEI", "NIFTY50"]),
                MarketCandle.interval == "1d",
            )
            .order_by(MarketCandle.candle_timestamp.asc())
        )
        b_res = await db.execute(b_stmt)
        b_rows = b_res.all()
        if b_rows:
            b_dates = [r[0] for r in b_rows]
            b_closes = [float(r[1]) for r in b_rows]
            benchmark_history = pd.Series(b_closes, index=pd.to_datetime(b_dates), name="BENCHMARK")

        # 3. Calculate portfolio risk
        risk_res: PortfolioRiskResult = PortfolioRiskEngine.calculate_portfolio_risk(
            holdings=holdings_payload,
            cash_balance=cash_bal,
            price_history=price_history,
            benchmark_history=benchmark_history,
            lookback_bars=252,
        )

        # 4. Check Risk Breaches against user-configured limits
        risk_cfg = await PortfolioRiskService.get_or_create_risk_config(db, portfolio_id)
        breaches: List[RiskBreachItem] = []
        now_dt = datetime.now(timezone.utc)

        if risk_cfg.is_enabled:
            # Single stock concentration
            if risk_res.largest_position_percent > float(risk_cfg.max_single_stock_percent):
                breaches.append(
                    RiskBreachItem(
                        metric_name="SINGLE_STOCK_CONCENTRATION",
                        current_value=Decimal(str(risk_res.largest_position_percent)),
                        threshold_value=risk_cfg.max_single_stock_percent,
                        severity="WARNING" if risk_res.largest_position_percent < float(risk_cfg.max_single_stock_percent) * 1.25 else "CRITICAL",
                        message=f"Largest position {risk_res.largest_position_symbol} allocation ({risk_res.largest_position_percent:.1f}%) breaches limit of {risk_cfg.max_single_stock_percent}%.",
                        timestamp=now_dt,
                    )
                )

            # Sector concentration
            if risk_res.largest_sector_percent > float(risk_cfg.max_sector_percent):
                breaches.append(
                    RiskBreachItem(
                        metric_name="SECTOR_CONCENTRATION",
                        current_value=Decimal(str(risk_res.largest_sector_percent)),
                        threshold_value=risk_cfg.max_sector_percent,
                        severity="WARNING",
                        message=f"Sector '{risk_res.largest_sector_name}' weight ({risk_res.largest_sector_percent:.1f}%) exceeds limit of {risk_cfg.max_sector_percent}%.",
                        timestamp=now_dt,
                    )
                )

            # Minimum cash buffer
            if risk_res.cash_percent < float(risk_cfg.min_cash_percent):
                breaches.append(
                    RiskBreachItem(
                        metric_name="MINIMUM_CASH_BUFFER",
                        current_value=Decimal(str(risk_res.cash_percent)),
                        threshold_value=risk_cfg.min_cash_percent,
                        severity="WARNING",
                        message=f"Available cash ({risk_res.cash_percent:.1f}%) is below minimum required buffer of {risk_cfg.min_cash_percent}%.",
                        timestamp=now_dt,
                    )
                )

            # Maximum open positions
            if len(holdings_payload) > risk_cfg.max_positions:
                breaches.append(
                    RiskBreachItem(
                        metric_name="MAX_OPEN_POSITIONS",
                        current_value=Decimal(str(len(holdings_payload))),
                        threshold_value=Decimal(str(risk_cfg.max_positions)),
                        severity="INFO",
                        message=f"Number of holdings ({len(holdings_payload)}) exceeds maximum configured limit of {risk_cfg.max_positions}.",
                        timestamp=now_dt,
                    )
                )

            # Maximum Drawdown
            if risk_res.max_drawdown_percent is not None and risk_res.max_drawdown_percent > float(risk_cfg.max_drawdown_percent):
                breaches.append(
                    RiskBreachItem(
                        metric_name="MAX_DRAWDOWN",
                        current_value=Decimal(str(risk_res.max_drawdown_percent)),
                        threshold_value=risk_cfg.max_drawdown_percent,
                        severity="CRITICAL",
                        message=f"Historical portfolio drawdown ({risk_res.max_drawdown_percent:.1f}%) exceeds tolerance of {risk_cfg.max_drawdown_percent}%.",
                        timestamp=now_dt,
                    )
                )

        # 5. Persist Risk History Record
        history_entry = PortfolioRiskHistory(
            portfolio_id=portfolio_id,
            calculation_timestamp=now_dt,
            var_historical_95=Decimal(str(risk_res.var_historical_95)) if risk_res.var_historical_95 is not None else None,
            var_historical_99=Decimal(str(risk_res.var_historical_99)) if risk_res.var_historical_99 is not None else None,
            var_parametric_95=Decimal(str(risk_res.var_parametric_95)) if risk_res.var_parametric_95 is not None else None,
            var_parametric_99=Decimal(str(risk_res.var_parametric_99)) if risk_res.var_parametric_99 is not None else None,
            cvar_95=Decimal(str(risk_res.cvar_95)) if risk_res.cvar_95 is not None else None,
            cvar_99=Decimal(str(risk_res.cvar_99)) if risk_res.cvar_99 is not None else None,
            volatility_annualized=Decimal(str(risk_res.portfolio_volatility_annualized)) if risk_res.portfolio_volatility_annualized is not None else None,
            beta=Decimal(str(risk_res.beta_benchmark)) if risk_res.beta_benchmark is not None else None,
            sharpe_ratio=Decimal(str(risk_res.sharpe_ratio)) if risk_res.sharpe_ratio is not None else None,
            sortino_ratio=Decimal(str(risk_res.sortino_ratio)) if risk_res.sortino_ratio is not None else None,
            max_drawdown=Decimal(str(risk_res.max_drawdown_percent)) if risk_res.max_drawdown_percent is not None else None,
            hhi_concentration=Decimal(str(risk_res.position_concentration_hhi)) if risk_res.position_concentration_hhi is not None else None,
            top_position_percent=Decimal(str(risk_res.largest_position_percent)) if risk_res.largest_position_percent is not None else None,
            status=risk_res.status,
            lookback_bars=252,
            metrics_json=json.dumps({
                "breaches_count": len(breaches),
                "largest_sector": risk_res.largest_sector_name,
            }),
        )
        db.add(history_entry)
        await db.commit()

        return PortfolioRiskResponse(
            portfolio_id=portfolio_id,
            status=risk_res.status,
            observation_count=risk_res.observation_count,
            lookback_period=risk_res.lookback_period,
            data_status=risk_res.data_status,
            portfolio_exposure_percent=Decimal(str(risk_res.portfolio_exposure_percent)),
            cash_percent=Decimal(str(risk_res.cash_percent)),
            position_concentration_hhi=Decimal(str(risk_res.position_concentration_hhi)),
            largest_position_percent=Decimal(str(risk_res.largest_position_percent)),
            largest_position_symbol=risk_res.largest_position_symbol,
            sector_concentration=risk_res.sector_concentration,
            largest_sector_percent=Decimal(str(risk_res.largest_sector_percent)),
            largest_sector_name=risk_res.largest_sector_name,
            portfolio_volatility_annualized=Decimal(str(risk_res.portfolio_volatility_annualized)) if risk_res.portfolio_volatility_annualized is not None else None,
            var_historical_95=Decimal(str(risk_res.var_historical_95)) if risk_res.var_historical_95 is not None else None,
            var_historical_99=Decimal(str(risk_res.var_historical_99)) if risk_res.var_historical_99 is not None else None,
            var_parametric_95=Decimal(str(risk_res.var_parametric_95)) if risk_res.var_parametric_95 is not None else None,
            var_parametric_99=Decimal(str(risk_res.var_parametric_99)) if risk_res.var_parametric_99 is not None else None,
            cvar_95=Decimal(str(risk_res.cvar_95)) if risk_res.cvar_95 is not None else None,
            cvar_99=Decimal(str(risk_res.cvar_99)) if risk_res.cvar_99 is not None else None,
            var_inr_historical_95=Decimal(str(risk_res.var_inr_historical_95)) if risk_res.var_inr_historical_95 is not None else None,
            var_inr_historical_99=Decimal(str(risk_res.var_inr_historical_99)) if risk_res.var_inr_historical_99 is not None else None,
            max_drawdown_percent=Decimal(str(risk_res.max_drawdown_percent)) if risk_res.max_drawdown_percent is not None else None,
            beta_benchmark=Decimal(str(risk_res.beta_benchmark)) if risk_res.beta_benchmark is not None else None,
            benchmark_symbol=risk_res.benchmark_symbol,
            sharpe_ratio=Decimal(str(risk_res.sharpe_ratio)) if risk_res.sharpe_ratio is not None else None,
            sortino_ratio=Decimal(str(risk_res.sortino_ratio)) if risk_res.sortino_ratio is not None else None,
            downside_deviation=Decimal(str(risk_res.downside_deviation)) if risk_res.downside_deviation is not None else None,
            correlation_matrix=risk_res.correlation_matrix,
            active_breaches=breaches,
            assumptions_and_limitations=risk_res.assumptions_and_limitations,
        )

    @staticmethod
    def calculate_position_size(req: PositionSizingRequest) -> PositionSizingResponse:
        """Computes risk-controlled position size, separating price-only from all-in risk."""
        try:
            slippage_decimal = float(req.slippage_pct) / 100.0 if req.slippage_pct else 0.0005
            res = PortfolioRiskEngine.calculate_position_size(
                available_capital=float(req.available_capital),
                entry_price=float(req.entry_price),
                stop_loss_price=float(req.stop_loss_price),
                max_risk_percent=float(req.max_risk_percent),
                trade_direction=req.trade_direction,
                target_price=float(req.target_price) if req.target_price is not None else None,
                exchange=req.exchange,
                lot_size=req.lot_size,
                slippage_pct=slippage_decimal,
            )
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

        return PositionSizingResponse(
            trade_direction=res["trade_direction"],
            entry_price=Decimal(str(res["entry_price"])),
            stop_loss_price=Decimal(str(res["stop_loss_price"])),
            target_price=Decimal(str(res["target_price"])) if res["target_price"] is not None else None,
            max_risk_percent=Decimal(str(res["max_risk_percent"])),
            max_risk_amount_inr=Decimal(str(res["max_risk_amount_inr"])),
            price_only_quantity=res["price_only_quantity"],
            all_in_quantity=res["all_in_quantity"],
            max_permissible_quantity=res["max_permissible_quantity"],
            capital_required=Decimal(str(res["capital_required"])),
            price_only_risk_inr=Decimal(str(res["price_only_risk_inr"])),
            all_in_risk_inr=Decimal(str(res["all_in_risk_inr"])),
            max_loss_inr=Decimal(str(res["max_loss_inr"])),
            risk_reward_ratio=Decimal(str(res["risk_reward_ratio"])) if res["risk_reward_ratio"] is not None else None,
            allocation_percent=Decimal(str(res["allocation_percent"])),
            slippage_cost=Decimal(str(res["slippage_cost"])),
            statutory_charges_total=Decimal(str(res["statutory_charges_total"])),
            estimated_transaction_costs=res["estimated_transaction_costs"],
        )
