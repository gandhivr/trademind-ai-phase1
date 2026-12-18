"""
AI Service Orchestration Layer for TradeMind AI Phase 5.
Connects FastAPI route handlers, database persistence, Redis caching,
MarketDataService candle ingestion, and the Quantitative AI Engine.
"""
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
import uuid

import numpy as np
import pandas as pd
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import cache_service
from app.models.ai_engine import (
    AIModel,
    AIModelVersion,
    ModelTrainingRun,
    StockPredictionRecord,
    PredictionOutcome,
    AISignalHistory,
    BacktestRun,
    BacktestTrade,
)
from app.models.stock import Stock
from app.schemas.ai import (
    StockAnalysisResponse,
    MarketRegimeResponse,
    IndicatorsResponse,
    StockRankingsResponse,
    BacktestRequest,
    BacktestResponse,
    AIHealthResponse,
)
from app.services.market_data.service import MarketDataService
from app.services.market_data.calendar import IST
from app.ai_engine import (
    AIPredictionService,
    BacktestEngine,
    rank_stocks,
    detect_market_regime,
    compute_all_indicators,
)
from app.ai_engine.config import PredictionStatus, HORIZON_DAYS

logger = logging.getLogger(__name__)

# One model fit at a time (small free-tier CPU/RAM) and a cache that matches daily-bar data.
_ANALYSIS_LOCK = asyncio.Lock()
ANALYSIS_CACHE_TTL_SECONDS = 3600  # daily-candle analysis only changes once a day
_BENCHMARK_CACHE: Dict[str, Any] = {}

POPULAR_UNIVERSE = [
    ("NSE", "RELIANCE"),
    ("NSE", "TCS"),
    ("NSE", "HDFCBANK"),
    ("NSE", "INFY"),
    ("NSE", "ICICIBANK"),
    ("NSE", "TATAMOTORS"),
    ("NSE", "BHARTIARTL"),
    ("NSE", "SBIN"),
    ("NSE", "COCHINSHIP"),
    ("NSE", "ITC"),
    ("NSE", "KOTAKBANK"),
    ("NSE", "LT"),
    ("NSE", "AXISBANK"),
    ("NSE", "BAJFINANCE"),
    ("NSE", "MARUTI"),
    ("NSE", "SUNPHARMA"),
    ("NSE", "TITAN"),
    ("NSE", "TATASTEEL"),
    ("NSE", "WIPRO"),
    ("NSE", "NTPC"),
]


class AIService:
    """
    Main business service coordinating Phase 5 AI Intelligence Engine operations.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.market_data_service = MarketDataService(db=db)

    async def _fetch_candle_dataframe(
        self,
        exchange: str,
        symbol: str,
        interval: str = "1d",
        days: int = 180,
    ) -> Tuple[pd.DataFrame, str]:
        """
        Retrieves historical candles from MarketDataService and converts to DataFrame.
        Returns (DataFrame, data_status).
        """
        # Timezone-aware IST "now". (A naive utcnow() was previously re-labelled as IST,
        # shifting the window 5h30m into the past and dropping today's bar.)
        to_date = datetime.now(IST)
        from_date = to_date - timedelta(days=days)

        candles_resp = await self.market_data_service.get_historical_candles(
            exchange=exchange,
            symbol=symbol,
            interval=interval,
            from_date=from_date,
            to_date=to_date,
        )

        if not candles_resp or not candles_resp.candles:
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"]), "UNAVAILABLE"

        records = [
            {
                "timestamp": c.timestamp,
                "open": float(c.open),
                "high": float(c.high),
                "low": float(c.low),
                "close": float(c.close),
                "volume": int(c.volume),
            }
            for c in candles_resp.candles
        ]
        df = pd.DataFrame(records)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values(by="timestamp").reset_index(drop=True)
        return df, candles_resp.data_status

    async def _get_benchmark_df(self) -> Optional[pd.DataFrame]:
        """NIFTY 50 daily candles (cached 6 h) so features can include relative strength / market trend."""
        import time as _time

        hit = _BENCHMARK_CACHE.get("nifty")
        if hit and _time.time() - hit[0] < 6 * 3600:
            return hit[1]
        try:
            df, _ = await self._fetch_candle_dataframe("NSE", "NIFTY 50", interval="1d", days=900)
        except Exception as exc:
            logger.info("Benchmark fetch failed: %s", exc)
            return None
        if df is None or df.empty or len(df) < 60:
            return None
        _BENCHMARK_CACHE["nifty"] = (_time.time(), df)
        return df

    async def get_stock_analysis(
        self,
        exchange: str,
        symbol: str,
        horizon: str = "5d",
    ) -> Dict[str, Any]:
        """
        Executes technical indicators, market regime, risk metrics, ML ensemble,
        and explainability for a target Indian equity.
        """
        ex = exchange.upper()
        sym = symbol.upper()
        cache_key = f"ai:analysis:{ex}:{sym}:{horizon}"

        cached = await cache_service.get(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                pass

        # 1. Verify stock exists in master catalog
        stock_stmt = select(Stock).where(Stock.symbol == sym, Stock.exchange == ex)
        stock_res = await self.db.execute(stock_stmt)
        stock_record = stock_res.scalars().first()

        if not stock_record:
            return {
                "symbol": sym,
                "exchange": ex,
                "status": PredictionStatus.UNAVAILABLE.value,
                "data_status": "UNAVAILABLE",
                "message": f"Instrument '{sym}' on '{ex}' was not found in the verified stock master catalog.",
                "current_price": None,
                "horizon": horizon,
                "candle_count": 0,
                "indicators": None,
                "regime": None,
                "prediction": None,
                "risk": None,
                "signal": None,
                "explainability": None,
            }

        # 2. Fetch ~2.5 years of daily candles. A longer history gives the models many more
        # labelled training samples (220 days left under 150 after indicator warm-up).
        # A BSE listing of a company that also trades on NSE is priced from its NSE twin (same ISIN):
        # the feed has thin or stale history for many .BO tickers but full history for the NSE one.
        fetch_ex, fetch_sym = ex, sym
        if ex == "BSE" and stock_record.isin:
            twin = (
                await self.db.execute(
                    select(Stock).where(Stock.exchange == "NSE", Stock.isin == stock_record.isin)
                    .order_by(Stock.listing_status.asc())
                )
            ).scalars().first()
            if twin:
                fetch_ex, fetch_sym = "NSE", twin.symbol.upper()
        df, data_status = await self._fetch_candle_dataframe(fetch_ex, fetch_sym, interval="1d", days=900)

        # 3. Run Quantitative AI Pipeline.
        # CPU-heavy (scikit-learn): run it off the event loop, one at a time. Running it inline
        # froze the whole server, so health checks timed out and the host kept restarting it.
        benchmark_df = await self._get_benchmark_df()
        async with _ANALYSIS_LOCK:
            analysis = await asyncio.to_thread(
                AIPredictionService.analyze_stock,
                symbol=sym,
                exchange=ex,
                candles_df=df,
                horizon=horizon,
                benchmark_df=benchmark_df,
            )
        analysis["data_status"] = data_status
        if data_status == "DEMO":
            analysis["message"] = "Notice: Analysis based on synthetic demo candles. Live broker exchange connection required for genuine feed."

        # 3. If valid stock record exists, persist prediction & signal for historical audit
        if analysis.get("status") == PredictionStatus.AVAILABLE.value and analysis.get("prediction"):
            try:
                stock_stmt = select(Stock).where(Stock.symbol == sym, Stock.exchange == ex)
                stock_res = await self.db.execute(stock_stmt)
                stock_record = stock_res.scalars().first()

                pred_data = analysis["prediction"]
                sig_data = analysis.get("signal_data", {})
                risk_data = analysis.get("risk", {})

                if stock_record:
                    # Record prediction
                    rec = StockPredictionRecord(
                        stock_id=stock_record.id,
                        symbol=sym,
                        exchange=ex,
                        horizon=horizon,
                        predicted_direction=pred_data["direction"],
                        probability_up=pred_data["probabilities"]["up"],
                        probability_down=pred_data["probabilities"]["down"],
                        probability_sideways=pred_data["probabilities"]["sideways"],
                        confidence_score=pred_data["confidence"],
                        status=analysis["status"],
                        current_price=Decimal(str(pred_data["current_price"])),
                        target_price_low=Decimal(str(pred_data["target_range"]["low"])),
                        target_price_high=Decimal(str(pred_data["target_range"]["high"])),
                        expected_return_pct=Decimal(str(pred_data["expected_change_percent"])),
                        suggested_stop_loss=Decimal(str(risk_data.get("suggested_stop_loss", 0))),
                        risk_level=risk_data.get("risk_level", "MEDIUM"),
                        model_name="TradeMindEnsemble",
                        model_version="1.0.0",
                        market_regime=analysis.get("regime", {}).get("regime", "UNKNOWN"),
                        features_snapshot=pred_data.get("top_features", []),
                        explainability_summary=analysis.get("explainability", {}),
                        target_date=datetime.utcnow() + timedelta(days=HORIZON_DAYS.get(horizon, 5)),
                    )
                    self.db.add(rec)

                    # Record signal
                    sig_rec = AISignalHistory(
                        stock_id=stock_record.id,
                        symbol=sym,
                        exchange=ex,
                        signal_type=sig_data.get("signal", "NEUTRAL"),
                        composite_score=sig_data.get("composite_score", 0.0),
                        trend_score=sig_data.get("trend_score", 0.0),
                        momentum_score=sig_data.get("momentum_score", 0.0),
                        volume_score=sig_data.get("volume_score", 0.0),
                        model_score=sig_data.get("ai_model_score", 0.0),
                        key_drivers=sig_data.get("key_drivers", []),
                        market_regime=analysis.get("regime", {}).get("regime", "UNKNOWN"),
                    )
                    self.db.add(sig_rec)
                    await self.db.commit()
            except Exception as e:
                logger.warning("Error saving prediction record: %s", e)
                await self.db.rollback()

        # Cache result for 60 seconds
        try:
            await cache_service.set(cache_key, json.dumps(analysis, default=str), ANALYSIS_CACHE_TTL_SECONDS)
        except Exception:
            pass

        return analysis

    async def get_market_regime(self) -> Dict[str, Any]:
        """Classifies the overall Indian benchmark market regime (NIFTY 50)."""
        df, _ = await self._fetch_candle_dataframe("NSE", "NIFTY 50", interval="1d", days=120)
        if df.empty or len(df) < 30:
            # Fallback to RELIANCE as high-beta proxy if NIFTY candles unavailable
            df, _ = await self._fetch_candle_dataframe("NSE", "RELIANCE", interval="1d", days=120)

        regime = detect_market_regime(df)
        regime["benchmark_symbol"] = "NIFTY 50"
        return regime

    async def get_stock_rankings(self) -> Dict[str, Any]:
        """Ranks top Indian universe equities across Bullish, Bearish, Momentum, and Low Volatility."""
        cache_key = "ai:stock_rankings:top_universe"
        cached = await cache_service.get(cache_key)
        if cached:
            try:
                return json.loads(cached)
            except Exception:
                pass

        analyses: List[Dict[str, Any]] = []
        for ex, sym in POPULAR_UNIVERSE:
            try:
                res = await self.get_stock_analysis(ex, sym, horizon="5d")
                if res.get("status") in (PredictionStatus.AVAILABLE.value, PredictionStatus.LOW_CONFIDENCE.value):
                    res["name"] = sym
                    analyses.append(res)
            except Exception as e:
                logger.debug("Failed ranking evaluation for %s: %s", sym, e)

        rankings = rank_stocks(analyses)

        try:
            await cache_service.set(cache_key, json.dumps(rankings, default=str), 120)
        except Exception:
            pass

        return rankings

    async def run_backtest(
        self,
        request: BacktestRequest,
        user_id: Optional[uuid.UUID] = None,
    ) -> Dict[str, Any]:
        """
        Executes a historical backtest for a given symbol and trading strategy.
        Persists run and trades to database.
        """
        df, _ = await self._fetch_candle_dataframe(request.exchange, request.symbol, interval="1d", days=365)

        # Fetch benchmark index for relative performance comparison
        benchmark_sym = "NIFTY 50" if request.exchange.upper() == "NSE" else "SENSEX"
        benchmark_df, _ = await self._fetch_candle_dataframe(request.exchange, benchmark_sym, interval="1d", days=365)
        if benchmark_df is not None and (benchmark_df.empty or len(benchmark_df) != len(df)):
            benchmark_df = None

        trading_type = getattr(request, "trading_type", "DELIVERY")

        engine = BacktestEngine(
            strategy_name=request.strategy_name,
            initial_capital=request.initial_capital,
            brokerage_pct=request.brokerage_pct,
            slippage_pct=request.slippage_pct,
            stt_pct=request.stt_pct,
            stop_loss_pct=request.stop_loss_pct,
            take_profit_pct=request.take_profit_pct,
            trading_type=trading_type,
            exchange=request.exchange,
        )

        result = engine.run(df, benchmark_df=benchmark_df)
        if not result.get("success"):
            return result

        metrics = result["metrics"]

        # Persist to DB
        backtest_id = uuid.uuid4()
        try:
            run_rec = BacktestRun(
                id=backtest_id,
                user_id=user_id,
                strategy_name=request.strategy_name,
                symbol=request.symbol.upper(),
                exchange=request.exchange.upper(),
                timeframe="1d",
                start_date=df["timestamp"].iloc[0].to_pydatetime() if not df.empty else datetime.utcnow(),
                end_date=df["timestamp"].iloc[-1].to_pydatetime() if not df.empty else datetime.utcnow(),
                initial_capital=Decimal(str(request.initial_capital)),
                final_capital=Decimal(str(metrics.get("final_capital", request.initial_capital))),
                total_return_pct=Decimal(str(metrics.get("total_return_percent", 0.0))),
                cagr_pct=Decimal(str(metrics.get("cagr_percent", 0.0))),
                sharpe_ratio=Decimal(str(metrics.get("sharpe_ratio", 0.0))),
                sortino_ratio=Decimal(str(metrics.get("sortino_ratio", 0.0))),
                max_drawdown_pct=Decimal(str(metrics.get("max_drawdown_percent", 0.0))),
                win_rate_pct=Decimal(str(metrics.get("win_rate_percent", 0.0))),
                profit_factor=Decimal(str(metrics.get("profit_factor", 0.0))),
                total_trades=metrics.get("total_trades", 0),
                brokerage_pct=Decimal(str(request.brokerage_pct)),
                slippage_pct=Decimal(str(request.slippage_pct)),
                equity_curve_json=result["equity_curve"],
                performance_summary=metrics,
                status="COMPLETED",
            )
            self.db.add(run_rec)

            for t in result["trades"]:
                tr_rec = BacktestTrade(
                    backtest_id=backtest_id,
                    symbol=request.symbol.upper(),
                    trade_type=t["trade_type"],
                    entry_date=datetime.fromisoformat(t["entry_date"]) if "T" in t["entry_date"] else datetime.strptime(t["entry_date"][:10], "%Y-%m-%d"),
                    exit_date=datetime.fromisoformat(t["exit_date"]) if t.get("exit_date") and "T" in t["exit_date"] else (datetime.strptime(t["exit_date"][:10], "%Y-%m-%d") if t.get("exit_date") else None),
                    entry_price=Decimal(str(t["entry_price"])),
                    exit_price=Decimal(str(t["exit_price"])) if t.get("exit_price") is not None else None,
                    quantity=t["shares"],
                    gross_pnl=Decimal(str(t["gross_pnl"])),
                    fees_paid=Decimal(str(t["fees"])),
                    net_pnl=Decimal(str(t["net_pnl"])),
                    return_pct=Decimal(str(t["return_percent"])),
                    exit_reason=t["exit_reason"],
                    holding_period_bars=t["holding_bars"],
                )
                self.db.add(tr_rec)

            await self.db.commit()
            result["id"] = str(backtest_id)
        except Exception as e:
            logger.warning("Error persisting backtest: %s", e)
            await self.db.rollback()
            result["id"] = str(backtest_id)

        return result

    async def get_backtests_history(self, limit: int = 15) -> List[Dict[str, Any]]:
        """Fetches historical backtest runs."""
        stmt = select(BacktestRun).order_by(desc(BacktestRun.created_at)).limit(limit)
        res = await self.db.execute(stmt)
        runs = res.scalars().all()
        return [
            {
                "id": str(r.id),
                "strategy_name": r.strategy_name,
                "symbol": r.symbol,
                "exchange": r.exchange,
                "total_return_pct": float(r.total_return_pct or 0.0),
                "sharpe_ratio": float(r.sharpe_ratio or 0.0),
                "max_drawdown_pct": float(r.max_drawdown_pct or 0.0),
                "win_rate_pct": float(r.win_rate_pct or 0.0),
                "total_trades": r.total_trades,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]

    async def get_backtest_by_id(self, backtest_id: str) -> Optional[Dict[str, Any]]:
        """Fetches single backtest run with detailed trades and equity curve."""
        try:
            bid = uuid.UUID(backtest_id)
        except Exception:
            return None

        stmt = select(BacktestRun).where(BacktestRun.id == bid)
        res = await self.db.execute(stmt)
        run = res.scalars().first()
        if not run:
            return None

        # Fetch trades
        tr_stmt = select(BacktestTrade).where(BacktestTrade.backtest_id == bid).order_by(BacktestTrade.entry_date)
        tr_res = await self.db.execute(tr_stmt)
        trades = tr_res.scalars().all()

        return {
            "id": str(run.id),
            "symbol": run.symbol,
            "exchange": run.exchange,
            "strategy_name": run.strategy_name,
            "initial_capital": float(run.initial_capital),
            "final_capital": float(run.final_capital or run.initial_capital),
            "metrics": run.performance_summary or {},
            "equity_curve": run.equity_curve_json or [],
            "trades": [
                {
                    "entry_date": t.entry_date.isoformat() if t.entry_date else None,
                    "exit_date": t.exit_date.isoformat() if t.exit_date else None,
                    "trade_type": t.trade_type,
                    "entry_price": float(t.entry_price),
                    "exit_price": float(t.exit_price) if t.exit_price else None,
                    "shares": t.quantity,
                    "gross_pnl": float(t.gross_pnl or 0),
                    "fees": float(t.fees_paid or 0),
                    "net_pnl": float(t.net_pnl or 0),
                    "return_percent": float(t.return_pct or 0),
                    "holding_bars": t.holding_period_bars,
                    "exit_reason": t.exit_reason,
                }
                for t in trades
            ],
            "executed_at": run.created_at.isoformat() if run.created_at else None,
        }
