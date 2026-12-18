import pytest
import numpy as np
import pandas as pd
from httpx import AsyncClient

from app.ai_engine.transaction_costs import (
    IndianEquityCostCalculator,
    TradingType,
    ExchangeType,
    CostRatesConfig,
)
from app.ai_engine.models.stacking import (
    StackingConsensusModel,
    compute_expected_calibration_error,
    compute_model_disagreement,
)
from app.services.market_data.providers.live_exchange_provider import LiveExchangeProvider
from app.services.market_data.data_ingestion import DataIngestionService


# =====================================================================
# 1. Indian Equity Statutory Cost Calculator Tests
# =====================================================================

class TestIndianEquityCostCalculator:
    def test_delivery_round_trip_arithmetic(self):
        """
        Verify delivery trade of 100 shares at ₹1,000 buy and ₹1,050 sell on NSE.
        Turnover: Buy ₹1,00,000 | Sell ₹1,05,000 | Total ₹2,05,000
        """
        calc = IndianEquityCostCalculator()
        res = calc.calculate_round_trip(
            entry_price=1000.0,
            exit_price=1050.0,
            quantity=100,
            trading_type=TradingType.DELIVERY,
            exchange=ExchangeType.NSE,
            slippage_pct=0.0005,
        )

        # Gross PnL
        assert res.gross_pnl == 5000.0
        assert res.gross_return_pct == 5.0

        # STT: 0.10% on both legs -> ₹100 buy + ₹105 sell = ₹205.00
        assert round(res.total_stt, 2) == 205.00

        # Brokerage: 0.05% on both legs -> ₹50 buy + ₹52.50 sell = ₹102.50
        assert round(res.total_brokerage, 2) == 102.50

        # Stamp duty: 0.015% on buy only -> ₹15.00
        assert round(res.total_stamp_duty, 2) == 15.00

        # Exchange charges NSE: 0.00297% -> Buy ₹2.97, Sell ₹3.12 -> Total ₹6.09
        assert round(res.total_exchange_charges, 2) == 6.09

        # SEBI charges: ₹10/crore -> Buy ₹0.10, Sell ₹0.10 -> Total ₹0.20
        assert round(res.total_sebi_charges, 2) == 0.20

        # GST: 18% on (Brokerage + Exchange + SEBI)
        assert round(res.total_gst, 2) == 19.58

        # Slippage: 0.05% on both legs -> ₹50 buy + ₹52.50 sell = ₹102.50
        assert round(res.total_slippage, 2) == 102.50

        # Statutory fees total: STT (205) + Exchange (6.09) + SEBI (0.20) + GST (19.58) + Stamp (15) = ₹246.08
        assert round(res.total_statutory_fees, 2) == 246.08

        # Total costs = Statutory (246.08) + Brokerage (102.50) + Slippage (102.50) = ₹451.08
        assert round(res.total_costs, 2) == 451.08

        # Net PnL = 5000.0 - 451.08 = 4548.92
        assert round(res.net_pnl, 2) == 4548.92
        assert round(res.net_return_pct, 2) == 4.54

    def test_intraday_round_trip_arithmetic(self):
        """
        Verify intraday trade of 100 shares at ₹1,000 buy and ₹1,050 sell on NSE.
        STT: 0.025% on sell only = ₹26.25
        Brokerage: min(0.03%, ₹20) on both legs = ₹20 buy + ₹20 sell = ₹40.00
        Stamp duty: 0.003% on buy only = ₹3.00
        """
        calc = IndianEquityCostCalculator()
        res = calc.calculate_round_trip(
            entry_price=1000.0,
            exit_price=1050.0,
            quantity=100,
            trading_type=TradingType.INTRADAY,
            exchange=ExchangeType.NSE,
            slippage_pct=0.0005,
        )

        # STT on sell only
        assert res.total_stt == 26.25
        # Brokerage capped at ₹20 per executed order
        assert res.total_brokerage == 40.00
        # Stamp duty 0.003% on buy
        assert res.total_stamp_duty == 3.00
        # Total costs significantly lower than delivery
        assert res.total_costs < 200.0

    def test_bse_vs_nse_exchange_charges(self):
        """BSE exchange transaction charge is 0.00375% vs NSE 0.00297%."""
        calc = IndianEquityCostCalculator()
        nse_res = calc.calculate_single_leg("BUY", 1000.0, 100, TradingType.DELIVERY, ExchangeType.NSE)
        bse_res = calc.calculate_single_leg("BUY", 1000.0, 100, TradingType.DELIVERY, ExchangeType.BSE)

        assert round(nse_res.exchange_txn_charge, 2) == 2.97
        assert round(bse_res.exchange_txn_charge, 2) == 3.75


# =====================================================================
# 2. Stacking Meta-Learner, Calibration & Disagreement Tests
# =====================================================================

class TestStackingConsensusModel:
    @pytest.fixture
    def synthetic_dataset(self):
        np.random.seed(42)
        n = 150
        df = pd.DataFrame({
            "feat_1": np.random.randn(n),
            "feat_2": np.random.randn(n),
            "feat_3": np.random.randn(n),
            "feat_4": np.random.randn(n),
        })
        # 3-class target: -1 (down), 0 (sideways), 1 (up)
        y = pd.Series(np.random.choice([-1, 0, 1], size=n, p=[0.3, 0.4, 0.3]))
        return df, y

    def test_oof_fitting_and_calibration(self, synthetic_dataset):
        X, y = synthetic_dataset
        model = StackingConsensusModel(horizon="5d", blend_mode=False)
        model.fit_out_of_fold(X, y, n_splits=3)

        assert model.is_fitted
        assert model.is_meta_fitted
        assert model.oof_brier_score is not None
        assert model.oof_ece is not None
        assert 0.0 <= model.oof_ece <= 1.0

        # Predict proba shape
        probs = model.predict_proba(X.iloc[:5])
        assert probs.shape == (5, 3)
        np.testing.assert_allclose(probs.sum(axis=1), np.ones(5), atol=1e-5)

    def test_disagreement_detection(self):
        # Perfect agreement
        p_agree = np.array([[0.1, 0.2, 0.7]])
        score_agree = compute_model_disagreement(p_agree, p_agree, p_agree)
        assert score_agree == 0.0

        # Total disagreement
        p1 = np.array([[0.9, 0.05, 0.05]])
        p2 = np.array([[0.05, 0.9, 0.05]])
        p3 = np.array([[0.05, 0.05, 0.9]])
        score_disagree = compute_model_disagreement(p1, p2, p3)
        assert score_disagree > 0.4

    def test_disagreement_safety_fallback(self, synthetic_dataset):
        X, y = synthetic_dataset
        model = StackingConsensusModel(horizon="5d")
        model.fit_out_of_fold(X, y, n_splits=3)

        # Force models to disagree artificially to test safety mechanism
        model.rf.predict_proba = lambda x: np.array([[0.9, 0.05, 0.05]])
        model.gb.predict_proba = lambda x: np.array([[0.05, 0.9, 0.05]])
        model.lr.predict_proba = lambda x: np.array([[0.05, 0.05, 0.9]])

        res = model.evaluate_inference_with_safety(
            current_features=X.iloc[:1],
            current_price=1000.0,
            volatility_state="NORMAL",
            candle_count=120,
        )

        assert res["reliability_status"] == "MODEL_DISAGREEMENT"
        # Must fall back to neutral hold (SIDEWAYS) when models diverge
        assert res["direction"] == "SIDEWAYS"

    def test_insufficient_data_status(self):
        model = StackingConsensusModel(horizon="5d")
        # Unfitted model
        res = model.evaluate_inference_with_safety(
            current_features=pd.DataFrame(),
            current_price=1000.0,
            candle_count=20,
        )
        assert res["reliability_status"] == "INSUFFICIENT_DATA"
        assert res["direction"] == "SIDEWAYS"


# =====================================================================
# 3. Market Data Ingestion & Quality Checks Tests
# =====================================================================

class TestDataIngestionQuality:
    def test_yahoo_index_ticker_resolution(self):
        provider = LiveExchangeProvider()
        assert provider._format_ticker("NSE", "NIFTY 50") == "^NSEI"
        assert provider._format_ticker("BSE", "SENSEX") == "^BSESN"
        assert provider._format_ticker("NSE", "RELIANCE") == "RELIANCE.NS"
        assert provider._format_ticker("BSE", "532540") == "TCS.BO"

    def test_clean_dataframe_anomalies(self):
        raw_candles = [
            {"open": 100.0, "high": 105.0, "low": 95.0, "close": 102.0},
            {"open": 102.0, "high": 90.0, "low": 95.0, "close": 98.0},  # high < low
            {"open": 102.0, "high": 105.0, "low": -10.0, "close": 98.0}, # low <= 0
            {"open": 102.0, "high": 106.0, "low": 100.0, "close": 104.0},
        ]
        valid = []
        anomalies = []
        for c in raw_candles:
            o, h, l, cl = float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"])
            if o <= 0 or h <= 0 or l <= 0 or cl <= 0 or h < l or h < max(o, cl) or l > min(o, cl):
                anomalies.append(c)
            else:
                valid.append(c)
        assert len(valid) == 2
        assert len(anomalies) == 2


# =====================================================================
# 4. Phase 5.1 FastAPI Endpoint Verification
# =====================================================================

import asyncio
from app.api.routes.ai import get_ai_status, calculate_transaction_costs, get_data_coverage
from app.schemas.ai import TransactionCostRequest


class MockQueryResult:
    def scalar(self):
        return 12244

    def all(self):
        return [("NSE", "RELIANCE", "1d", "HISTORICAL", 740, "2023-11-20", "2026-11-18")]


class MockAsyncDB:
    async def execute(self, stmt):
        return MockQueryResult()


def test_ai_status_endpoint():
    mock_db = MockAsyncDB()
    data = asyncio.run(get_ai_status(db=mock_db))
    assert data.engine_version == "5.1.0"
    assert "StackingConsensusModel" in data.active_models
    assert data.candle_count_total == 12244
    assert data.transaction_cost_engine == "IndianEquityCostCalculator_SEBI_Compliant"


def test_transaction_cost_calculate_endpoint():
    req = TransactionCostRequest(
        entry_price=1000.0,
        exit_price=1050.0,
        quantity=100,
        trading_type="DELIVERY",
        exchange="NSE",
    )
    data = asyncio.run(calculate_transaction_costs(req=req))
    assert data["gross_pnl"] == 5000.0
    assert data["cost_breakdown"]["stt"] == 205.0
    assert data["cost_breakdown"]["total_costs"] == 451.08


def test_data_coverage_endpoint():
    mock_db = MockAsyncDB()
    data = asyncio.run(get_data_coverage(db=mock_db))
    assert data["symbols_count"] == 1
    assert data["total_candles"] == 740
    assert len(data["coverage"]) == 1
