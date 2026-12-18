"""
AI Intelligence Engine Endpoints for TradeMind AI Phase 5.
Includes technical indicators, market regime detection, multi-model predictions,
signals, rankings, and historical backtesting.
"""
from datetime import datetime
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.schemas.ai import (
    StockAnalysisResponse,
    MarketRegimeResponse,
    StockRankingsResponse,
    AISignalResponse,
    BacktestRequest,
    BacktestResponse,
    AIHealthResponse,
    DataSyncRequest,
    DataSyncResponse,
    ModelComparisonResponse,
    TransactionCostRequest,
)
from app.services.ai_service import AIService
from app.services.auth_service import get_current_user_optional
from app.services.market_data.data_ingestion import DataIngestionService
from app.ai_engine.transaction_costs import (
    IndianEquityCostCalculator,
    TradingType,
    ExchangeType,
    RoundTripTradeCost,
)
from app.models.market_data import MarketCandle, MarketDataGap
from sqlalchemy import func, select

router = APIRouter(prefix="/ai", tags=["AI Prediction & Technical Analysis"])


@router.get("/status", response_model=AIHealthResponse)
async def get_ai_status(db: AsyncSession = Depends(get_db)):
    """Returns status and configuration of the Phase 5.1 Quantitative AI Engine."""
    stmt = select(func.count(MarketCandle.id))
    candle_count = (await db.execute(stmt)).scalar() or 0

    return AIHealthResponse(
        status="ACTIVE",
        engine_version="5.1.0",
        active_models=[
            "NaiveBaseline",
            "LogisticRegression",
            "RandomForest",
            "GradientBoosting",
            "TradeMindEnsemble",
            "StackingConsensusModel",
        ],
        supported_horizons=["1d", "5d", "10d", "20d"],
        transaction_cost_engine="IndianEquityCostCalculator_SEBI_Compliant",
        candle_count_total=int(candle_count),
        timestamp=datetime.utcnow(),
    )


@router.get("/market-regime", response_model=MarketRegimeResponse)
async def get_market_regime(
    db: AsyncSession = Depends(get_db),
):
    """Detects current Indian market regime using NIFTY 50 benchmark."""
    service = AIService(db=db)
    res = await service.get_market_regime()
    return MarketRegimeResponse(**res)


@router.get("/analysis/{exchange}/{symbol}", response_model=StockAnalysisResponse)
async def get_stock_analysis(
    exchange: str,
    symbol: str,
    horizon: str = Query("5d", pattern="^(1d|5d|10d|20d)$"),
    db: AsyncSession = Depends(get_db),
):
    """
    Complete quantitative analysis suite for a target stock:
    - Technical indicators (Trend, Momentum, Volatility, Volume, Price Structure)
    - Market regime classification
    - Calibrated ML consensus direction & probabilities
    - Stop loss & price target risk parameters
    - Multi-factor research signal
    - Attribution and explainability
    """
    service = AIService(db=db)
    res = await service.get_stock_analysis(exchange, symbol, horizon=horizon)
    return StockAnalysisResponse(
        symbol=res["symbol"],
        exchange=res["exchange"],
        status=res["status"],
        message=res.get("message"),
        current_price=res.get("current_price"),
        horizon=res.get("horizon", horizon),
        candle_count=res.get("candle_count", 0),
        indicators=res.get("indicators") or None,
        regime=res.get("regime") or None,
        prediction=res.get("prediction") or None,
        risk=res.get("risk") or None,
        signal=res.get("signal_data") or None,
        explainability=res.get("explainability") or None,
    )


@router.get("/verdict/{exchange}/{symbol}")
async def get_stock_verdict(
    exchange: str,
    symbol: str,
    horizon: str = Query("5d", pattern="^(1d|5d|10d|20d)$"),
    db: AsyncSession = Depends(get_db),
):
    """
    TradeMind Unified Verdict: ONE explainable BUY / HOLD / SELL call that combines
    the AI model, technical chart signals, 1-year price history, a strategy backtest,
    real news sentiment and the NIFTY 50 market regime - with per-source scores,
    reasons for/against, conflicts, confidence and an ATR-based risk plan.
    """
    from app.services.verdict_service import VerdictService

    return await VerdictService(db=db).get_verdict(exchange, symbol, horizon=horizon)


@router.get("/prediction/{exchange}/{symbol}")
async def get_stock_prediction(
    exchange: str,
    symbol: str,
    horizon: str = Query("5d", pattern="^(1d|5d|10d|20d)$"),
    db: AsyncSession = Depends(get_db),
):
    """Returns machine-learning consensus prediction, probabilities, and confidence."""
    service = AIService(db=db)
    res = await service.get_stock_analysis(exchange, symbol, horizon=horizon)
    return {
        "symbol": res["symbol"],
        "exchange": res["exchange"],
        "status": res["status"],
        "current_price": res.get("current_price"),
        "prediction": res.get("prediction"),
        "risk": res.get("risk"),
        "explainability": res.get("explainability"),
    }


@router.get("/indicators/{exchange}/{symbol}")
async def get_stock_indicators(
    exchange: str,
    symbol: str,
    db: AsyncSession = Depends(get_db),
):
    """Returns technical indicator snapshot for an equity."""
    service = AIService(db=db)
    res = await service.get_stock_analysis(exchange, symbol, horizon="5d")
    return {
        "symbol": res["symbol"],
        "exchange": res["exchange"],
        "current_price": res.get("current_price"),
        "indicators": res.get("indicators", {}),
        "structure": res.get("indicators", {}).get("structure", {}),
        "candle_count": res.get("candle_count", 0),
    }


@router.get("/market-signals")
async def get_market_signals(
    horizon: str = Query("5d", pattern="^(1d|5d|10d|20d)$"),
    symbols: Optional[str] = Query(None, description="Comma-separated symbols to look up"),
    exchange: Optional[str] = Query(None, pattern="^(NSE|BSE)$"),
    direction: Optional[str] = Query(None, pattern="^(UP|DOWN|SIDEWAYS)$"),
    min_confidence: int = Query(0, ge=0, le=100),
    setup: Optional[str] = Query(None, max_length=40),
    sort: str = Query("confidence", pattern="^(confidence|rvol)$"),
    limit: int = Query(60, ge=1, le=500),
    with_setup: bool = Query(False),
    min_market_cap: float = Query(0, ge=0, description="Minimum market cap in INR"),
):
    """Real model signals for every analysed stock (daily all-stock snapshot + fresher live analyses)."""
    from app.services.analysis_warmer import WARM_UNIVERSE
    from app.services.market_signals import query_signals

    syms = [x.strip() for x in symbols.split(",") if x.strip()][:200] if symbols else None
    res = await query_signals(WARM_UNIVERSE, horizon, syms, exchange, direction, min_confidence, setup, sort, limit, with_setup, min_market_cap)
    return {
        "count": res["matches"],
        "total_analysed": res["total_analysed"],
        "universe_size": res["total_analysed"],
        "horizon": horizon,
        "signals": res["signals"],
        "snapshot_generated_at": res["snapshot_generated_at"],
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/signals")
async def get_universe_signals(
    db: AsyncSession = Depends(get_db),
):
    """Returns latest multi-factor research signals across popular Indian equities."""
    service = AIService(db=db)
    rankings = await service.get_stock_rankings()
    # Flatten top bullish and bearish into signals list
    signals = []
    for s in rankings.get("top_bullish", []):
        signals.append(s)
    for s in rankings.get("top_bearish", []):
        signals.append(s)
    return {
        "count": len(signals),
        "signals": signals,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/rankings", response_model=StockRankingsResponse)
async def get_stock_rankings(
    db: AsyncSession = Depends(get_db),
):
    """
    Ranks top Indian universe equities across:
    - Top Bullish
    - Top Bearish
    - Momentum Leaders
    - Low Volatility Candidates
    """
    service = AIService(db=db)
    res = await service.get_stock_rankings()
    return StockRankingsResponse(
        top_bullish=res.get("top_bullish", []),
        top_bearish=res.get("top_bearish", []),
        momentum_leaders=res.get("momentum_leaders", []),
        low_volatility=res.get("low_volatility", []),
    )


@router.post("/backtests/run", response_model=BacktestResponse)
async def run_backtest(
    req: BacktestRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    """
    Executes a historical backtest for a strategy with realistic Indian equity costs:
    - Brokerage (0.05%)
    - Slippage (0.05%)
    - STT (0.10%)
    - Next-bar execution
    """
    service = AIService(db=db)
    uid = current_user.id if current_user else None
    res = await service.run_backtest(request=req, user_id=uid)
    if not res.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=res.get("error", "Failed to execute backtest."),
        )

    return BacktestResponse(
        id=res.get("id"),
        symbol=req.symbol.upper(),
        exchange=req.exchange.upper(),
        strategy_name=req.strategy_name,
        initial_capital=req.initial_capital,
        metrics=res["metrics"],
        trades=res["trades"],
        equity_curve=res["equity_curve"],
        fee_breakdown=res.get("fee_breakdown"),
        sample_bars=res.get("sample_bars", 0),
        executed_at=datetime.utcnow(),
    )


@router.get("/backtests")
async def get_backtest_runs(
    db: AsyncSession = Depends(get_db),
):
    """Lists recent historical backtest runs."""
    service = AIService(db=db)
    runs = await service.get_backtests_history(limit=20)
    return {"runs": runs, "count": len(runs)}


@router.get("/backtests/{backtest_id}")
async def get_backtest_by_id(
    backtest_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieves full details, trades, and equity curve of a specific backtest."""
    service = AIService(db=db)
    res = await service.get_backtest_by_id(backtest_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Backtest {backtest_id} not found.",
        )
    return res


@router.get("/models")
async def get_ai_models():
    """Lists registered quantitative models and their configurations."""
    return {
        "models": [
            {
                "name": "StackingConsensusModel",
                "display_name": "Out-of-Fold Stacking Meta-Learner",
                "type": "STACKING",
                "description": "Stacking meta-learner trained on out-of-fold cross-validated predictions with Platt scaling calibration and disagreement safety fallback.",
                "is_default": True,
                "supported_horizons": ["1d", "5d", "10d", "20d"],
            },
            {
                "name": "TradeMindEnsemble",
                "display_name": "Multi-Model Consensus Ensemble",
                "type": "ENSEMBLE",
                "description": "Weighted combination of Random Forest (45%), Gradient Boosting (40%), and Logistic Regression (15%).",
                "is_default": False,
                "supported_horizons": ["1d", "5d", "10d", "20d"],
            },
            {
                "name": "RandomForest",
                "display_name": "Calibrated Random Forest",
                "type": "RANDOM_FOREST",
                "description": "100-tree ensemble with Sigmoid Platt scaling and Gini feature importances.",
                "is_default": False,
                "supported_horizons": ["1d", "5d", "10d", "20d"],
            },
            {
                "name": "GradientBoosting",
                "display_name": "Histogram Gradient Boosting",
                "type": "GRADIENT_BOOSTING",
                "description": "Early-stopping gradient boosted decision trees for non-linear pattern recognition.",
                "is_default": False,
                "supported_horizons": ["1d", "5d", "10d", "20d"],
            },
            {
                "name": "NaiveBaseline",
                "display_name": "Momentum Baseline Heuristic",
                "type": "BASELINE",
                "description": "Momentum persistence benchmark for quantitative model comparison.",
                "is_default": False,
                "supported_horizons": ["1d", "5d", "10d", "20d"],
            },
        ]
    }


@router.post("/transaction-costs/calculate")
async def calculate_transaction_costs(req: TransactionCostRequest):
    """
    Computes statutory Indian equity cash trade fee breakdown:
    Brokerage, STT, Exchange transaction charges, SEBI charges, GST (18%), Stamp duty, and Slippage.
    """
    calc = IndianEquityCostCalculator()
    res = calc.calculate_round_trip(
        entry_price=req.entry_price,
        exit_price=req.exit_price,
        quantity=req.quantity,
        trading_type=TradingType[req.trading_type.upper()],
        exchange=ExchangeType[req.exchange.upper()],
        slippage_pct=req.slippage_pct or 0.0005,
    )
    return res.to_dict()


@router.get("/data/coverage")
async def get_data_coverage(db: AsyncSession = Depends(get_db)):
    """Returns database candle coverage, date ranges, and gaps across all symbols."""
    stmt = (
        select(
            MarketCandle.exchange,
            MarketCandle.symbol,
            MarketCandle.interval,
            MarketCandle.data_status,
            func.count(MarketCandle.id).label("count"),
            func.min(MarketCandle.candle_timestamp).label("earliest"),
            func.max(MarketCandle.candle_timestamp).label("latest"),
        )
        .group_by(
            MarketCandle.exchange,
            MarketCandle.symbol,
            MarketCandle.interval,
            MarketCandle.data_status,
        )
        .order_by(MarketCandle.exchange, MarketCandle.symbol)
    )
    res = await db.execute(stmt)
    rows = res.all()

    gap_stmt = select(func.count(MarketDataGap.id))
    total_gaps = (await db.execute(gap_stmt)).scalar() or 0

    coverage = [
        {
            "exchange": r[0],
            "symbol": r[1],
            "interval": r[2],
            "data_status": r[3],
            "candle_count": r[4],
            "classification": "FULL_HISTORY" if r[4] >= 200 else ("PARTIAL_HISTORY" if r[4] > 0 else "INSUFFICIENT_DATA"),
            "earliest_date": str(r[5]) if r[5] else None,
            "latest_date": str(r[6]) if r[6] else None,
        }
        for r in rows
    ]
    return {
        "symbols_count": len(rows),
        "total_candles": sum(r[4] for r in rows),
        "total_gaps_logged": total_gaps,
        "full_history_count": sum(1 for r in rows if r[4] >= 200),
        "partial_history_count": sum(1 for r in rows if 0 < r[4] < 200),
        "coverage": coverage,
    }


@router.post("/data/sync", response_model=DataSyncResponse)
async def sync_market_data(
    req: DataSyncRequest,
    db: AsyncSession = Depends(get_db),
):
    """Triggers multi-year historical candle ingestion and quality verification."""
    ingestion = DataIngestionService(db=db)
    targets = None
    if req.symbols:
        targets = [(req.exchange.upper(), s.upper()) for s in req.symbols]

    res = await ingestion.sync_universe(pairs=targets, interval=req.interval, years=req.years)
    return DataSyncResponse(
        status=res["status"],
        synced_symbols=res["successful_symbols"],
        total_candles_inserted=res["total_inserted"],
        total_candles_updated=res["total_updated"],
        gaps_detected=res["total_gaps_logged"],
        anomalies_detected=res["total_anomalies_flagged"],
        message=f"Sync completed in {res['duration_seconds']}s. Inserted: {res['total_inserted']}, Updated: {res['total_updated']}.",
        timestamp=datetime.utcnow(),
    )


@router.get("/models/comparison/{exchange}/{symbol}", response_model=ModelComparisonResponse)
async def get_models_comparison(
    exchange: str,
    symbol: str,
    horizon: str = Query("5d", pattern="^(1d|5d|10d|20d)$"),
    db: AsyncSession = Depends(get_db),
):
    """
    Evaluates and compares all AI models on actual historical data for target equity:
    - NaiveBaseline
    - LogisticRegression
    - RandomForest
    - GradientBoosting
    - TradeMindEnsemble
    - StackingConsensusModel
    Returns accuracy, balanced accuracy, F1, Brier score, ECE, Log loss, and directional accuracy.
    """
    from app.ai_engine.models import (
        NaiveBaselineModel,
        LogisticRegressionModel,
        RandomForestPredictionModel,
        GradientBoostingPredictionModel,
        TradeMindEnsembleModel,
        StackingConsensusModel,
    )
    from app.ai_engine.feature_engineering import extract_features, create_target_labels
    from app.ai_engine.model_evaluation import compute_evaluation_metrics
    from app.ai_engine.config import HORIZON_DAYS

    import asyncio
    import json as _json
    from app.core.redis import cache_service
    from app.services.ai_service import _ANALYSIS_LOCK

    cache_key = f"ai:comparison:{exchange.upper()}:{symbol.upper()}:{horizon}"
    cached = await cache_service.get(cache_key)
    if cached:
        try:
            return ModelComparisonResponse(**_json.loads(cached))
        except Exception:
            pass

    service = AIService(db=db)
    df, _ = await service._fetch_candle_dataframe(exchange, symbol, interval="1d", days=900)
    if df.empty or len(df) < 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient candles for {symbol} to run multi-model evaluation.",
        )

    benchmark_df = await service._get_benchmark_df()

    def _evaluate():
        X = extract_features(df, benchmark_df=benchmark_df)
        ret_series, y = create_target_labels(df, horizon=horizon)
        clean_mask = ~y.isna()
        X_clean = X.loc[clean_mask].reset_index(drop=True)
        y_clean = y.loc[clean_mask].reset_index(drop=True).astype(int)
        ret_clean = ret_series.loc[clean_mask].reset_index(drop=True).values

        n = len(X_clean)
        train_n = int(n * 0.70)
        embargo = HORIZON_DAYS.get(horizon, 5)

        X_train = X_clean.iloc[: train_n - embargo]
        y_train = y_clean.iloc[: train_n - embargo]
        X_test = X_clean.iloc[train_n:]
        y_test = y_clean.iloc[train_n:].values
        ret_test = ret_clean[train_n:]

        model_instances = [
            NaiveBaselineModel(horizon=horizon),
            LogisticRegressionModel(horizon=horizon),
            RandomForestPredictionModel(horizon=horizon),
            GradientBoostingPredictionModel(horizon=horizon),
            TradeMindEnsembleModel(horizon=horizon),
            StackingConsensusModel(horizon=horizon, blend_mode=False),  # learned meta-learner, for comparison
        ]

        results = []
        for m in model_instances:
            if isinstance(m, StackingConsensusModel):
                m.fit_out_of_fold(X_train, y_train)
            else:
                m.fit(X_train, y_train)

            preds = m.predict(X_test)
            probas = m.predict_proba(X_test)
            met = compute_evaluation_metrics(
                y_true=y_test,
                y_pred=preds,
                y_proba=probas,
                actual_returns=ret_test,
            )
            met["model_name"] = m.model_name
            results.append(met)
        return results, train_n, embargo, len(X_train), len(X_test)

    # CPU-heavy scikit-learn work: off the event loop, one at a time (keeps /health responsive).
    async with _ANALYSIS_LOCK:
        results, train_n, embargo, n_train, n_test = await asyncio.to_thread(_evaluate)

    best_f1_model = max(results, key=lambda x: x.get("f1_macro", 0))["model_name"]
    best_brier_model = min(results, key=lambda x: x.get("brier_score", 999))["model_name"]

    start_date = str(df["timestamp"].iloc[0].date())
    end_date = str(df["timestamp"].iloc[-1].date())

    train_start = str(df["timestamp"].iloc[0].date())
    train_end = str(df["timestamp"].iloc[train_n - embargo - 1].date()) if train_n - embargo > 0 else train_start
    test_start = str(df["timestamp"].iloc[train_n].date()) if train_n < len(df) else end_date
    test_end = str(df["timestamp"].iloc[-1].date())

    response = ModelComparisonResponse(
        symbol=symbol.upper(),
        exchange=exchange.upper(),
        horizon=horizon,
        sample_size=n_test,
        train_samples=n_train,
        test_samples=n_test,
        date_range={"start": start_date, "end": end_date},
        train_date_range={"start": train_start, "end": train_end},
        test_date_range={"start": test_start, "end": test_end},
        models=results,
        best_model_by_f1=best_f1_model,
        best_model_by_brier=best_brier_model,
        timestamp=datetime.utcnow(),
    )
    try:
        await cache_service.set(cache_key, response.model_dump_json(), 6 * 3600)
    except Exception:
        pass
    return response



@router.get("/fundamentals/{exchange}/{symbol}")
async def get_company_fundamentals(exchange: str, symbol: str):
    """Valuation, quality, growth, leverage, analyst consensus and next earnings date (never estimated)."""
    from app.services.fundamentals_service import get_fundamentals

    return await get_fundamentals(exchange, symbol)
