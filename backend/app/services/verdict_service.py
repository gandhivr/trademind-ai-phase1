"""Verdict Service - gathers every evidence source and runs the Unified Verdict Engine.

Evidence (all genuine data, nothing synthetic):
  * live quote                 -> MarketDataService
  * AI analysis (model, indicators, signal factors, risk) -> AIService (unchanged core)
  * ~13 months of daily candles -> price-history statistics + strategy backtest
  * real recent headlines      -> NewsService
  * NIFTY 50 market regime     -> AIService
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import json
import logging
from typing import Any, Dict, Optional

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_engine.backtesting.engine import BacktestEngine
from app.ai_engine.verdict_engine import build_verdict
from app.core.redis import cache_service
from app.services.fundamentals_service import get_fundamentals
from app.models.stock import Stock
from app.services.ai_service import AIService
from app.services.market_data.calendar import IST
from app.services.market_data.service import MarketDataService
from app.services.news_service import NewsService

logger = logging.getLogger(__name__)

VERDICT_CACHE_TTL = 120
HISTORY_DAYS = 400  # ~ 13 months of trading days for 1Y returns + 200-DMA + backtest


def _run_backtest(df: pd.DataFrame, exchange: str) -> Optional[Dict[str, Any]]:
    """Runs the existing AI_CONSENSUS backtest (default costs) on the last year of candles."""
    if df is None or len(df) < 60:
        return None
    try:
        engine = BacktestEngine(
            strategy_name="AI_CONSENSUS",
            initial_capital=100000.0,
            stop_loss_pct=0.05,
            take_profit_pct=0.12,
            trading_type="DELIVERY",
            exchange=exchange.upper() if exchange.upper() in ("NSE", "BSE") else "NSE",
        )
        return engine.run(df.tail(260).reset_index(drop=True))
    except Exception as e:  # pragma: no cover - evidence source is optional
        logger.info("Verdict backtest failed: %s", e)
        return None


class VerdictService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.ai = AIService(db=db)
        self.market = MarketDataService(db=db)

    async def get_verdict(self, exchange: str, symbol: str, horizon: str = "5d") -> Dict[str, Any]:
        ex = exchange.upper()
        sym = symbol.upper()
        cache_key = f"verdict:{ex}:{sym}:{horizon}"
        cached = await cache_service.get(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                pass

        stock = (
            await self.db.execute(select(Stock).where(Stock.symbol == sym, Stock.exchange == ex))
        ).scalars().first()
        if stock is None:
            return {
                "symbol": sym,
                "exchange": ex,
                "status": "UNAVAILABLE",
                "verdict": "NO_VERDICT",
                "headline": f"{sym} on {ex} was not found in the stock master.",
                "components": [],
            }
        company_name = stock.company_name or stock.name

        # News is network-only (no DB) -> fetch concurrently with the DB-bound steps.
        news_task = asyncio.create_task(NewsService.get_stock_news(sym, company_name))
        fund_task = asyncio.create_task(get_fundamentals(ex, sym))

        quote_resp = await self.market.get_quote(ex, sym)
        quote = quote_resp.model_dump(mode="json") if quote_resp else None

        # Long history first (it refreshes stored candles, which the AI analysis then reuses).
        history_df, history_status = await self.ai._fetch_candle_dataframe(ex, sym, "1d", days=HISTORY_DAYS)
        analysis = await self.ai.get_stock_analysis(ex, sym, horizon=horizon)
        try:
            regime = await self.ai.get_market_regime()
        except Exception as e:
            logger.info("Market regime unavailable for verdict: %s", e)
            regime = None

        backtest = await asyncio.to_thread(_run_backtest, history_df, ex)

        try:
            news = await asyncio.wait_for(news_task, timeout=12)
        except Exception as e:
            logger.info("News unavailable for verdict %s: %s", sym, e)
            news = None

        try:
            fundamentals = await asyncio.wait_for(fund_task, timeout=15)
        except Exception as e:
            logger.info("Fundamentals unavailable for verdict %s: %s", sym, e)
            fundamentals = None

        result = build_verdict(
            symbol=sym,
            exchange=ex,
            company_name=company_name,
            quote=quote,
            analysis=analysis,
            history_df=history_df,
            backtest=backtest,
            news=news,
            market_regime=regime,
            horizon=horizon,
            fundamentals=fundamentals,
        )
        result["fundamentals"] = fundamentals
        result["data_sources"] = {
            "price": (quote or {}).get("data_status", "UNAVAILABLE"),
            "price_provider": (quote or {}).get("provider"),
            "candles": history_status,
            "candle_count": int(len(history_df)) if history_df is not None else 0,
            "ai_analysis": (analysis or {}).get("status"),
            "news": (news or {}).get("status", "UNAVAILABLE"),
            "market_regime": "AVAILABLE" if regime else "UNAVAILABLE",
            "fundamentals": (fundamentals or {}).get("status", "UNAVAILABLE"),
        }
        if backtest and backtest.get("success"):
            result["backtest_summary"] = {
                "strategy": "AI_CONSENSUS",
                "period_bars": len(backtest.get("equity_curve") or []),
                "metrics": {
                    k: backtest["metrics"].get(k)
                    for k in (
                        "total_return_percent", "buy_and_hold_return_percent", "win_rate_percent",
                        "profit_factor", "max_drawdown_percent", "total_trades", "sharpe_ratio",
                    )
                },
            }

        try:
            await cache_service.set(cache_key, json.dumps(result, default=str), VERDICT_CACHE_TTL)
        except Exception:
            pass
        return result
