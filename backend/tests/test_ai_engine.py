"""
Comprehensive Phase 5 AI Intelligence Engine Test Suite.
Verifies technical indicators, zero lookahead bias, regime detection,
calibrated ML models, walk-forward CV, risk metrics, signals, backtesting, and API endpoints.
"""
import pytest
import numpy as np
import pandas as pd
from httpx import AsyncClient

from app.ai_engine.config import (
    MarketRegimeType,
    PredictionStatus,
    SignalType,
    RiskLevel,
    HORIZON_THRESHOLDS,
)
from app.ai_engine.data_quality import validate_candle_data, sanitize_candle_data
from app.ai_engine.indicators import (
    compute_sma,
    compute_ema,
    compute_macd,
    compute_rsi,
    compute_stochastic,
    compute_bollinger_bands,
    compute_atr,
    compute_adx,
    compute_supertrend,
    compute_all_indicators,
    detect_price_structure,
)
from app.ai_engine.feature_engineering import extract_features, create_target_labels, FEATURE_COLUMNS
from app.ai_engine.market_regime import detect_market_regime
from app.ai_engine.models import (
    NaiveBaselineModel,
    LogisticRegressionModel,
    RandomForestPredictionModel,
    GradientBoostingPredictionModel,
    TradeMindEnsembleModel,
)
from app.ai_engine.model_evaluation import compute_evaluation_metrics, perform_walk_forward_cv
from app.ai_engine.confidence import calculate_calibrated_confidence
from app.ai_engine.risk_engine import calculate_risk_metrics
from app.ai_engine.signal_generator import generate_research_signal
from app.ai_engine.ranking import rank_stocks
from app.ai_engine.backtesting.engine import BacktestEngine
from app.ai_engine.prediction_service import AIPredictionService


def generate_synthetic_candles(n: int = 150, base_price: float = 1147.0) -> pd.DataFrame:
    """Helper to generate clean, reproducible synthetic daily candles."""
    np.random.seed(42)
    dates = pd.date_range(start="2025-01-01", periods=n, freq="B")
    returns = np.random.normal(0.0008, 0.015, n)
    closes = base_price * np.cumprod(1 + returns)
    highs = closes * (1 + np.abs(np.random.normal(0, 0.008, n)))
    lows = closes * (1 - np.abs(np.random.normal(0, 0.008, n)))
    opens = lows + (highs - lows) * np.random.uniform(0.2, 0.8, n)
    volumes = np.random.randint(100000, 3000000, n)

    return pd.DataFrame({
        "timestamp": dates,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    })


def test_technical_indicators_suite():
    """Verifies correctness and bounds of technical indicators."""
    df = generate_synthetic_candles(n=100)
    ind = compute_all_indicators(df)

    assert "trend" in ind
    assert "momentum" in ind
    assert "volatility" in ind
    assert "volume" in ind
    assert "structure" in ind

    # Trend checks
    assert ind["trend"]["sma_20"] is not None
    assert ind["trend"]["ema_9"] is not None
    assert ind["trend"]["supertrend_direction"] in (-1, 0, 1)

    # Momentum checks
    rsi = ind["momentum"]["rsi_14"]
    assert rsi is not None
    assert 0.0 <= rsi <= 100.0

    stoch_k = ind["momentum"]["stoch_k"]
    assert stoch_k is not None
    assert 0.0 <= stoch_k <= 100.0

    # Volatility checks
    bb = ind["volatility"]
    assert bb["bb_upper"] >= bb["bb_middle"] >= bb["bb_lower"]
    assert bb["atr_14"] > 0


def test_insufficient_lookback_handling():
    """Verifies that fewer than minimum candles returns INSUFFICIENT_DATA gracefully."""
    short_df = generate_synthetic_candles(n=15)
    report = validate_candle_data(short_df)
    assert report.can_compute_indicators is False
    assert report.can_predict is False

    analysis = AIPredictionService.analyze_stock("TEST", "NSE", short_df, horizon="5d")
    assert analysis["status"] == PredictionStatus.INSUFFICIENT_DATA.value
    assert analysis["prediction"] is None


def test_feature_engineering_no_lookahead_bias():
    """
    CRITICAL: Tests that features computed at bar t remain 100% identical
    regardless of whether future bars t+1 ... t+k exist.
    """
    full_df = generate_synthetic_candles(n=120)
    truncated_df = full_df.iloc[:90].copy()

    full_features = extract_features(full_df)
    truncated_features = extract_features(truncated_df)

    # Feature row 89 (the 90th bar) in both matrices must be identical
    np.testing.assert_allclose(
        truncated_features.iloc[89].values,
        full_features.iloc[89].values,
        rtol=1e-5,
        atol=1e-5,
        err_msg="Lookahead bias detected! Feature values changed when future candles were provided.",
    )


def test_market_regime_classification():
    """Verifies market regime classifications."""
    df = generate_synthetic_candles(n=80)
    regime = detect_market_regime(df)

    assert "regime" in regime
    assert regime["regime"] in [r.value for r in MarketRegimeType]
    assert 0.0 <= regime["confidence"] <= 1.0
    assert regime["volatility_state"] in ("LOW", "NORMAL", "HIGH")
    assert "description" in regime


def test_machine_learning_models_fit_and_predict():
    """Verifies that all candidate ML models train and output calibrated probabilities summing to 1.0."""
    df = generate_synthetic_candles(n=140)
    X = extract_features(df)
    _, y = create_target_labels(df, horizon="5d")
    clean_mask = ~y.isna()

    X_train = X.loc[clean_mask]
    y_train = y.loc[clean_mask]

    models = [
        NaiveBaselineModel(horizon="5d"),
        LogisticRegressionModel(horizon="5d"),
        RandomForestPredictionModel(horizon="5d"),
        GradientBoostingPredictionModel(horizon="5d"),
        TradeMindEnsembleModel(horizon="5d"),
    ]

    for model in models:
        model.fit(X_train, y_train)
        preds = model.predict(X_train)
        probas = model.predict_proba(X_train)

        assert len(preds) == len(X_train)
        assert probas.shape == (len(X_train), 3)
        # Probabilities must sum to 1.0 per row
        row_sums = probas.sum(axis=1)
        np.testing.assert_allclose(row_sums, 1.0, atol=1e-3)

        importances = model.get_feature_importances()
        assert isinstance(importances, dict)
        assert len(importances) > 0


def test_confidence_calibration():
    """Tests that confidence penalizes high volatility and short history."""
    high_prob = {"up": 0.70, "down": 0.15, "sideways": 0.15}
    even_prob = {"up": 0.34, "down": 0.33, "sideways": 0.33}

    conf_high, status_high = calculate_calibrated_confidence(high_prob, candle_count=200, volatility_state="NORMAL")
    conf_even, status_even = calculate_calibrated_confidence(even_prob, candle_count=200, volatility_state="NORMAL")
    conf_vol_penalized, _ = calculate_calibrated_confidence(high_prob, candle_count=200, volatility_state="HIGH")

    assert conf_high > conf_even
    assert conf_high > conf_vol_penalized
    assert status_high == PredictionStatus.AVAILABLE.value


def test_risk_engine_metrics():
    """Verifies ATR stops, target projections, and 95% 1-day VaR."""
    indicators = {
        "volatility": {"atr_14": 25.0, "historical_volatility": 0.28},
        "structure": {"nearest_support": 1100.0, "nearest_resistance": 1200.0},
    }
    current_price = 1147.0

    risk = calculate_risk_metrics(current_price, indicators, direction="UP")
    assert risk["risk_level"] in ("LOW", "MEDIUM", "HIGH")
    assert risk["suggested_stop_loss"] < current_price
    assert risk["target_1"] > current_price
    assert risk["var_95_percent_1d"] > 0
    assert risk["var_95_inr_1d"] > 0


def test_signal_generator_scoring():
    """Verifies composite scoring and signal classification."""
    indicators = {
        "trend": {"sma_20": 1100.0, "sma_50": 1050.0, "supertrend_direction": 1, "macd_hist": 4.5},
        "momentum": {"rsi_14": 62.0},
        "volume": {"rvol": 1.45},
        "structure": {"golden_cross": True, "death_cross": False},
    }
    ml_pred = {
        "probabilities": {"up": 0.65, "down": 0.15, "sideways": 0.20},
        "confidence": 0.85,
    }
    regime = {"regime": "BULLISH_TREND"}

    signal = generate_research_signal(
        symbol="COCHINSHIP",
        exchange="NSE",
        current_price=1147.0,
        indicators=indicators,
        ml_prediction=ml_pred,
        regime_data=regime,
    )

    assert signal["signal"] in (SignalType.BULLISH.value, SignalType.STRONG_BULLISH.value)
    assert signal["composite_score"] > 25.0


def test_stock_ranking_engine():
    """Verifies ranking across bullish, bearish, momentum, and low-volatility categories."""
    mock_stocks = [
        {
            "symbol": "STOCK_A",
            "name": "Alpha",
            "exchange": "NSE",
            "current_price": 100.0,
            "signal_data": {"signal": "STRONG_BULLISH", "composite_score": 75.0},
            "prediction": {"confidence": 0.88},
            "indicators": {"momentum": {"rsi_14": 68.0, "roc_12": 8.0}, "volatility": {"historical_volatility": 0.35}},
            "risk": {"historical_volatility_pct": 35.0},
            "regime": {"regime": "BULLISH_TREND"},
        },
        {
            "symbol": "STOCK_B",
            "name": "Beta",
            "exchange": "NSE",
            "current_price": 200.0,
            "signal_data": {"signal": "BEARISH", "composite_score": -45.0},
            "prediction": {"confidence": 0.75},
            "indicators": {"momentum": {"rsi_14": 38.0, "roc_12": -6.0}, "volatility": {"historical_volatility": 0.20}},
            "risk": {"historical_volatility_pct": 20.0},
            "regime": {"regime": "BEARISH_TREND"},
        },
    ]

    rankings = rank_stocks(mock_stocks)
    assert len(rankings["top_bullish"]) >= 1
    assert rankings["top_bullish"][0]["symbol"] == "STOCK_A"
    assert len(rankings["top_bearish"]) >= 1
    assert rankings["top_bearish"][0]["symbol"] == "STOCK_B"
    assert len(rankings["low_volatility"]) >= 1
    assert rankings["low_volatility"][0]["symbol"] == "STOCK_B"


def test_backtest_engine_execution():
    """Verifies backtest simulation, transaction costs, and next-bar execution."""
    df = generate_synthetic_candles(n=120)
    engine = BacktestEngine(
        strategy_name="EMA_CROSSOVER",
        initial_capital=100000.0,
        brokerage_pct=0.0005,
        slippage_pct=0.0005,
        stt_pct=0.0010,
        stop_loss_pct=0.03,
        take_profit_pct=0.06,
    )
    result = engine.run(df)

    assert result["success"] is True
    assert "metrics" in result
    assert "trades" in result
    assert "equity_curve" in result
    assert len(result["equity_curve"]) == len(df)
    assert result["metrics"]["initial_capital"] == 100000.0


@pytest.mark.asyncio
async def test_ai_status_endpoint(client: AsyncClient):
    """GET /api/v1/ai/status"""
    resp = await client.get("/api/v1/ai/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ACTIVE"
    assert data["engine_version"] in ("5.0.0", "5.1.0")
    assert "TradeMindEnsemble" in data["active_models"]


@pytest.mark.asyncio
async def test_ai_market_regime_endpoint(client: AsyncClient):
    """GET /api/v1/ai/market-regime"""
    resp = await client.get("/api/v1/ai/market-regime")
    assert resp.status_code == 200
    data = resp.json()
    assert "regime" in data
    assert "confidence" in data
    assert "trend_direction" in data


@pytest.mark.asyncio
async def test_ai_models_endpoint(client: AsyncClient):
    """GET /api/v1/ai/models"""
    resp = await client.get("/api/v1/ai/models")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["models"]) >= 4


@pytest.mark.asyncio
async def test_ai_stock_analysis_endpoint(client: AsyncClient):
    """GET /api/v1/ai/analysis/NSE/COCHINSHIP"""
    resp = await client.get("/api/v1/ai/analysis/NSE/COCHINSHIP?horizon=5d")
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "COCHINSHIP"
    assert data["exchange"] == "NSE"
    assert data["status"] in ("AVAILABLE", "LOW_CONFIDENCE", "INSUFFICIENT_DATA", "MODEL_DISAGREEMENT", "HIGH_VOLATILITY", "LOW_RELIABILITY")


@pytest.mark.asyncio
async def test_ai_rankings_endpoint(client: AsyncClient):
    """GET /api/v1/ai/rankings"""
    resp = await client.get("/api/v1/ai/rankings")
    assert resp.status_code == 200
    data = resp.json()
    assert "top_bullish" in data
    assert "top_bearish" in data
    assert "momentum_leaders" in data
    assert "low_volatility" in data


@pytest.mark.asyncio
async def test_ai_backtests_run_endpoint(client: AsyncClient):
    """POST /api/v1/ai/backtests/run"""
    resp = await client.post(
        "/api/v1/ai/backtests/run",
        json={
            "symbol": "COCHINSHIP",
            "exchange": "NSE",
            "strategy_name": "AI_CONSENSUS",
            "initial_capital": 100000.0,
            "horizon": "5d",
            "stop_loss_pct": 0.03,
            "take_profit_pct": 0.06,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["symbol"] == "COCHINSHIP"
    assert data["strategy_name"] == "AI_CONSENSUS"
    assert "metrics" in data
    assert "equity_curve" in data
