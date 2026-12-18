"""
Complete Indian Stock Market Transaction Cost Engine.
Computes statutory taxes, regulatory fees, brokerage, and slippage for NSE & BSE equities.
Compliant with current SEBI, NSE, BSE, and Indian Stamp Act fee schedules.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, Optional


class TradingType(str, Enum):
    DELIVERY = "DELIVERY"
    INTRADAY = "INTRADAY"


class ExchangeType(str, Enum):
    NSE = "NSE"
    BSE = "BSE"


@dataclass
class CostRatesConfig:
    """Configurable tax and fee schedule for Indian equity cash transactions."""
    # Brokerage
    brokerage_delivery_pct: float = 0.0005  # 0.05% default
    brokerage_intraday_pct: float = 0.0003  # 0.03% default
    brokerage_intraday_max_inr: float = 20.0  # ₹20 cap per order

    # STT / CTT (Securities Transaction Tax)
    stt_delivery_buy_pct: float = 0.0010   # 0.10% on Buy
    stt_delivery_sell_pct: float = 0.0010  # 0.10% on Sell
    stt_intraday_buy_pct: float = 0.0      # Nil on Intraday Buy
    stt_intraday_sell_pct: float = 0.00025 # 0.025% on Intraday Sell

    # Exchange Transaction Charges
    exchange_charges_nse_pct: float = 0.0000297  # 0.00297%
    exchange_charges_bse_pct: float = 0.0000375  # 0.00375%

    # GST (Goods & Services Tax)
    gst_pct: float = 0.18  # 18% on (Brokerage + Exchange Charges + SEBI Charges)

    # SEBI Turnover Charges
    sebi_turnover_pct: float = 0.0000010  # ₹10 per crore = 0.0001%

    # Stamp Duty (Indian Stamp Act)
    stamp_duty_delivery_buy_pct: float = 0.00015  # 0.015% on Buy only
    stamp_duty_intraday_buy_pct: float = 0.00003  # 0.003% on Buy only

    # IPFT (Investor Protection Fund Trust)
    ipft_pct: float = 0.0000010  # 0.0001% on NSE

    # Slippage (market impact estimate)
    default_slippage_pct: float = 0.0005  # 0.05% per execution


@dataclass
class TradeCostBreakdown:
    """Detailed line-item fee breakdown for a single buy or sell execution."""
    side: str  # "BUY" or "SELL"
    trading_type: TradingType
    exchange: ExchangeType
    price: float
    quantity: int
    turnover: float
    brokerage: float
    stt: float
    exchange_txn_charge: float
    sebi_turnover_charge: float
    gst: float
    stamp_duty: float
    ipft_charge: float
    slippage_cost: float
    total_statutory_charges: float
    total_costs: float
    net_value: float  # Turnover + costs for BUY; Turnover - costs for SELL

    def to_dict(self) -> Dict[str, Any]:
        return {
            "side": self.side,
            "trading_type": self.trading_type.value,
            "exchange": self.exchange.value,
            "price": round(self.price, 2),
            "quantity": self.quantity,
            "turnover": round(self.turnover, 2),
            "brokerage": round(self.brokerage, 2),
            "stt": round(self.stt, 2),
            "exchange_txn_charge": round(self.exchange_txn_charge, 2),
            "sebi_turnover_charge": round(self.sebi_turnover_charge, 2),
            "gst": round(self.gst, 2),
            "stamp_duty": round(self.stamp_duty, 2),
            "ipft_charge": round(self.ipft_charge, 2),
            "slippage_cost": round(self.slippage_cost, 2),
            "total_statutory_charges": round(self.total_statutory_charges, 2),
            "total_costs": round(self.total_costs, 2),
            "net_value": round(self.net_value, 2),
        }


@dataclass
class RoundTripTradeCost:
    """Complete round-trip cost analysis comparing gross vs net profit."""
    trading_type: TradingType
    exchange: ExchangeType
    quantity: int
    entry_cost: TradeCostBreakdown
    exit_cost: TradeCostBreakdown
    gross_pnl: float
    gross_return_pct: float
    total_brokerage: float
    total_stt: float
    total_exchange_charges: float
    total_sebi_charges: float
    total_gst: float
    total_stamp_duty: float
    total_slippage: float
    total_statutory_fees: float
    total_costs: float
    net_pnl: float
    net_return_pct: float
    cost_to_turnover_pct: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trading_type": self.trading_type.value,
            "exchange": self.exchange.value,
            "quantity": self.quantity,
            "gross_pnl": round(self.gross_pnl, 2),
            "gross_return_pct": round(self.gross_return_pct, 2),
            "net_pnl": round(self.net_pnl, 2),
            "net_return_pct": round(self.net_return_pct, 2),
            "cost_breakdown": {
                "brokerage": round(self.total_brokerage, 2),
                "stt": round(self.total_stt, 2),
                "exchange_charges": round(self.total_exchange_charges, 2),
                "sebi_charges": round(self.total_sebi_charges, 2),
                "gst": round(self.total_gst, 2),
                "stamp_duty": round(self.total_stamp_duty, 2),
                "slippage": round(self.total_slippage, 2),
                "total_statutory_fees": round(self.total_statutory_fees, 2),
                "total_costs": round(self.total_costs, 2),
            },
            "cost_to_turnover_pct": round(self.cost_to_turnover_pct, 4),
            "entry": self.entry_cost.to_dict(),
            "exit": self.exit_cost.to_dict(),
        }


class IndianEquityCostCalculator:
    """
    Statutory-compliant Indian equity transaction cost calculator.
    Handles Delivery vs Intraday, NSE vs BSE, exact GST base, and Stamp Duty.
    """

    def __init__(self, config: Optional[CostRatesConfig] = None) -> None:
        self.config = config or CostRatesConfig()

    def calculate_single_leg(
        self,
        side: str,
        price: float,
        quantity: int,
        trading_type: TradingType = TradingType.DELIVERY,
        exchange: ExchangeType = ExchangeType.NSE,
        slippage_pct: Optional[float] = None,
    ) -> TradeCostBreakdown:
        side_upper = side.upper()
        if side_upper not in ("BUY", "SELL"):
            raise ValueError(f"side must be 'BUY' or 'SELL', got {side}")

        turnover = float(price * quantity)
        cfg = self.config
        slip_pct = slippage_pct if slippage_pct is not None else cfg.default_slippage_pct

        # 1. Brokerage
        if trading_type == TradingType.DELIVERY:
            brokerage = turnover * cfg.brokerage_delivery_pct
        else:  # INTRADAY
            raw_brok = turnover * cfg.brokerage_intraday_pct
            brokerage = min(raw_brok, cfg.brokerage_intraday_max_inr)

        # 2. STT (Securities Transaction Tax)
        if trading_type == TradingType.DELIVERY:
            stt_rate = cfg.stt_delivery_buy_pct if side_upper == "BUY" else cfg.stt_delivery_sell_pct
        else:
            stt_rate = cfg.stt_intraday_buy_pct if side_upper == "BUY" else cfg.stt_intraday_sell_pct
        stt = turnover * stt_rate

        # 3. Exchange Transaction Charges
        exch_rate = cfg.exchange_charges_nse_pct if exchange == ExchangeType.NSE else cfg.exchange_charges_bse_pct
        exchange_charges = turnover * exch_rate

        # 4. SEBI Turnover Charges (Buy & Sell)
        sebi_charges = turnover * cfg.sebi_turnover_pct

        # 5. GST (18% on Brokerage + Exchange charges + SEBI charges)
        gst_taxable_base = brokerage + exchange_charges + sebi_charges
        gst = gst_taxable_base * cfg.gst_pct

        # 6. Stamp Duty (Buy orders only)
        if side_upper == "BUY":
            stamp_rate = cfg.stamp_duty_delivery_buy_pct if trading_type == TradingType.DELIVERY else cfg.stamp_duty_intraday_buy_pct
            stamp_duty = turnover * stamp_rate
        else:
            stamp_duty = 0.0

        # 7. IPFT
        ipft = turnover * cfg.ipft_pct if exchange == ExchangeType.NSE else 0.0

        # 8. Slippage
        slippage_cost = turnover * slip_pct

        statutory_fees = stt + exchange_charges + sebi_charges + gst + stamp_duty + ipft
        total_costs = brokerage + statutory_fees + slippage_cost

        net_value = turnover + total_costs if side_upper == "BUY" else turnover - total_costs

        return TradeCostBreakdown(
            side=side_upper,
            trading_type=trading_type,
            exchange=exchange,
            price=price,
            quantity=quantity,
            turnover=turnover,
            brokerage=brokerage,
            stt=stt,
            exchange_txn_charge=exchange_charges,
            sebi_turnover_charge=sebi_charges,
            gst=gst,
            stamp_duty=stamp_duty,
            ipft_charge=ipft,
            slippage_cost=slippage_cost,
            total_statutory_charges=statutory_fees,
            total_costs=total_costs,
            net_value=net_value,
        )

    def calculate_round_trip(
        self,
        entry_price: float,
        exit_price: float,
        quantity: int,
        trading_type: TradingType = TradingType.DELIVERY,
        exchange: ExchangeType = ExchangeType.NSE,
        slippage_pct: Optional[float] = None,
    ) -> RoundTripTradeCost:
        entry = self.calculate_single_leg(
            side="BUY",
            price=entry_price,
            quantity=quantity,
            trading_type=trading_type,
            exchange=exchange,
            slippage_pct=slippage_pct,
        )
        exit_leg = self.calculate_single_leg(
            side="SELL",
            price=exit_price,
            quantity=quantity,
            trading_type=trading_type,
            exchange=exchange,
            slippage_pct=slippage_pct,
        )

        gross_pnl = (exit_price - entry_price) * quantity
        entry_capital = entry_price * quantity
        gross_return_pct = (gross_pnl / entry_capital) * 100.0 if entry_capital > 0 else 0.0

        total_brokerage = entry.brokerage + exit_leg.brokerage
        total_stt = entry.stt + exit_leg.stt
        total_exchange = entry.exchange_txn_charge + exit_leg.exchange_txn_charge
        total_sebi = entry.sebi_turnover_charge + exit_leg.sebi_turnover_charge
        total_gst = entry.gst + exit_leg.gst
        total_stamp = entry.stamp_duty + exit_leg.stamp_duty
        total_slippage = entry.slippage_cost + exit_leg.slippage_cost
        total_statutory = entry.total_statutory_charges + exit_leg.total_statutory_charges
        total_costs = entry.total_costs + exit_leg.total_costs

        net_pnl = gross_pnl - total_costs
        net_return_pct = (net_pnl / entry.net_value) * 100.0 if entry.net_value > 0 else 0.0
        total_turnover = entry.turnover + exit_leg.turnover
        cost_to_turnover_pct = (total_costs / total_turnover) * 100.0 if total_turnover > 0 else 0.0

        return RoundTripTradeCost(
            trading_type=trading_type,
            exchange=exchange,
            quantity=quantity,
            entry_cost=entry,
            exit_cost=exit_leg,
            gross_pnl=gross_pnl,
            gross_return_pct=gross_return_pct,
            total_brokerage=total_brokerage,
            total_stt=total_stt,
            total_exchange_charges=total_exchange,
            total_sebi_charges=total_sebi,
            total_gst=total_gst,
            total_stamp_duty=total_stamp,
            total_slippage=total_slippage,
            total_statutory_fees=total_statutory,
            total_costs=total_costs,
            net_pnl=net_pnl,
            net_return_pct=net_return_pct,
            cost_to_turnover_pct=cost_to_turnover_pct,
        )
