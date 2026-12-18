"""
Independent Comprehensive Audit Tests for Indian Equity Transaction Cost Engine.
Verifies compliance with SEBI, NSE, BSE, Indian Stamp Act, and GST regulations.
"""
import pytest
from app.ai_engine.transaction_costs import (
    IndianEquityCostCalculator,
    CostRatesConfig,
    TradingType,
    ExchangeType,
    RoundTripTradeCost,
)


class TestTransactionCostAudit:
    """Rigorous mathematical verification of Indian statutory tax and fee arithmetic."""

    def test_delivery_roundtrip_nse_statutory_and_brokerage(self):
        """
        Verify Delivery: 100 shares bought at ₹1,000 and sold at ₹1,050 on NSE.
        Buy turnover: ₹100,000. Sell turnover: ₹105,000. Total: ₹205,000.
        """
        calc = IndianEquityCostCalculator()
        res = calc.calculate_round_trip(
            entry_price=1000.0,
            exit_price=1050.0,
            quantity=100,
            trading_type=TradingType.DELIVERY,
            exchange=ExchangeType.NSE,
        )

        # 1. Gross PnL
        assert res.gross_pnl == 5000.00
        assert round(res.gross_return_pct, 2) == 5.00

        # 2. Brokerage (0.05% each leg)
        assert round(res.total_brokerage, 2) == 102.50

        # 3. STT (0.10% on both Buy and Sell)
        assert round(res.total_stt, 2) == 205.00

        # 4. Exchange Txn Charge (NSE: 0.00297%)
        # 100,000 * 0.0000297 = 2.97; 105,000 * 0.0000297 = 3.1185. Total: 6.0885
        assert round(res.total_exchange_charges, 2) == 6.09

        # 5. SEBI Turnover Fee (₹10/crore = 0.0001% both legs: 0.205 -> 0.20)
        assert round(res.total_sebi_charges, 2) == 0.20

        # 6. Stamp Duty (0.015% on BUY ONLY)
        # Buy leg: 100,000 * 0.00015 = 15.00; Sell leg: 0.00
        assert round(res.entry_cost.stamp_duty, 2) == 15.00
        assert round(res.exit_cost.stamp_duty, 2) == 0.00
        assert round(res.total_stamp_duty, 2) == 15.00

        # 7. GST: 18% on (Brokerage + Exchange Charges + SEBI Fees). NEVER on STT or Stamp Duty!
        taxable_base = res.total_brokerage + res.total_exchange_charges + res.total_sebi_charges
        expected_gst = taxable_base * 0.18
        assert abs(res.total_gst - expected_gst) < 0.05
        assert round(res.total_gst, 2) == 19.58

        # 8. Slippage (0.05% each leg = ₹50 buy + ₹52.50 sell = ₹102.50)
        assert round(res.total_slippage, 2) == 102.50

        # 9. Total Statutory Fees (STT + Exchange + SEBI + GST + Stamp Duty + IPFT)
        # Note: Slippage is strictly excluded from statutory fees!
        assert round(res.total_statutory_fees, 2) == 246.08

        # 10. Total Costs (Brokerage + Statutory + Slippage)
        assert round(res.total_costs, 2) == 451.08

        # 11. Net PnL
        assert round(res.net_pnl, 2) == 4548.92
        assert round(res.net_return_pct, 2) in (4.54, 4.55)

    def test_intraday_roundtrip_nse_statutory_rules(self):
        """
        Verify Intraday:
        - STT: NIL on Buy, 0.025% on Sell only!
        - Stamp Duty: 0.003% on Buy only!
        - Brokerage cap: ₹20 max per order.
        """
        calc = IndianEquityCostCalculator()
        res = calc.calculate_round_trip(
            entry_price=1000.0,
            exit_price=1010.0,
            quantity=500,  # Turnover Buy: 500k, Sell: 505k
            trading_type=TradingType.INTRADAY,
            exchange=ExchangeType.NSE,
        )

        # STT on Intraday Buy must be exactly 0
        assert res.entry_cost.stt == 0.0
        # STT on Intraday Sell: 505,000 * 0.025% = 126.25
        assert round(res.exit_cost.stt, 2) == 126.25
        assert round(res.total_stt, 2) == 126.25

        # Stamp duty on Intraday: 0.003% on Buy only
        assert round(res.entry_cost.stamp_duty, 2) == 15.00  # 500,000 * 0.00003
        assert res.exit_cost.stamp_duty == 0.0

        # Brokerage capped at ₹20 per leg
        assert res.entry_cost.brokerage == 20.00
        assert res.exit_cost.brokerage == 20.00
        assert res.total_brokerage == 40.00

    def test_bse_vs_nse_rates_differentiation(self):
        """Verify BSE transaction charge rate (0.00375%) vs NSE (0.00297%)."""
        calc = IndianEquityCostCalculator()
        nse_res = calc.calculate_round_trip(
            entry_price=1000.0,
            exit_price=1000.0,
            quantity=100,
            trading_type=TradingType.DELIVERY,
            exchange=ExchangeType.NSE,
        )
        bse_res = calc.calculate_round_trip(
            entry_price=1000.0,
            exit_price=1000.0,
            quantity=100,
            trading_type=TradingType.DELIVERY,
            exchange=ExchangeType.BSE,
        )

        # BSE exchange charges must be strictly greater than NSE
        assert bse_res.total_exchange_charges > nse_res.total_exchange_charges
        assert round(nse_res.total_exchange_charges, 2) == 5.94  # 200,000 * 0.00297%
        assert round(bse_res.total_exchange_charges, 2) == 7.50  # 200,000 * 0.00375%

    def test_configurable_and_date_aware_rates(self):
        """Verify custom CostRatesConfig allows overriding rates for historical or future regimes."""
        custom_cfg = CostRatesConfig(
            brokerage_delivery_pct=0.0002,  # 0.02% discounted
            gst_pct=0.12,                   # 12% hypothetical GST rate
            default_slippage_pct=0.0002,
        )
        custom_calc = IndianEquityCostCalculator(config=custom_cfg)
        res = custom_calc.calculate_round_trip(
            entry_price=1000.0,
            exit_price=1000.0,
            quantity=100,
            trading_type=TradingType.DELIVERY,
            exchange=ExchangeType.NSE,
        )
        assert round(res.total_brokerage, 2) == 40.00  # 200,000 * 0.0002
        assert round(res.total_slippage, 2) == 40.00

    def test_slippage_never_in_statutory_fees(self):
        """Verify slippage is NEVER included in total_statutory_fees."""
        calc = IndianEquityCostCalculator()
        res = calc.calculate_round_trip(
            entry_price=500.0,
            exit_price=520.0,
            quantity=100,
            trading_type=TradingType.DELIVERY,
            exchange=ExchangeType.NSE,
        )
        statutory_sum = (
            res.total_stt +
            res.total_exchange_charges +
            res.total_sebi_charges +
            res.total_gst +
            res.total_stamp_duty +
            res.entry_cost.ipft_charge +
            res.exit_cost.ipft_charge
        )
        assert round(res.total_statutory_fees, 2) == round(statutory_sum, 2)
        assert res.total_slippage > 0
        assert res.total_statutory_fees < res.total_costs
