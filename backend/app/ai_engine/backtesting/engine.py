"""
Historical Backtesting Engine for TradeMind AI Phase 5.
Simulates trading strategies with realistic Indian equity transaction costs,
next-bar execution, stop-loss/take-profit triggers, and equity curve generation.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
import numpy as np
import pandas as pd

from app.ai_engine.config import (
    DEFAULT_INITIAL_CAPITAL,
    DEFAULT_BROKERAGE_PCT,
    DEFAULT_SLIPPAGE_PCT,
    DEFAULT_STT_PCT,
)
from app.ai_engine.data_quality import sanitize_candle_data
from app.ai_engine.indicators import (
    compute_sma,
    compute_ema,
    compute_macd,
    compute_rsi,
    compute_supertrend,
    compute_atr,
)
from app.ai_engine.backtesting.metrics import compute_backtest_metrics
from app.ai_engine.transaction_costs import (
    IndianEquityCostCalculator,
    CostRatesConfig,
    TradingType,
    ExchangeType,
    TradeCostBreakdown,
)


@dataclass
class TradeRecord:
    entry_index: int
    entry_date: str
    entry_price: float
    exit_index: Optional[int] = None
    exit_date: Optional[str] = None
    exit_price: Optional[float] = None
    shares: int = 0
    trade_type: str = "LONG"
    gross_pnl: float = 0.0
    brokerage_fee: float = 0.0
    stt_fee: float = 0.0
    exchange_fee: float = 0.0
    gst_fee: float = 0.0
    stamp_duty_fee: float = 0.0
    sebi_fee: float = 0.0
    slippage_cost: float = 0.0
    total_statutory_fees: float = 0.0
    total_fees: float = 0.0
    net_pnl: float = 0.0
    return_pct: float = 0.0
    holding_bars: int = 0
    exit_reason: str = "HOLDING"


class BacktestEngine:
    """
    Simulates trading rules bar-by-bar to eliminate lookahead bias.
    Integrates comprehensive Indian equity transaction costs and volume liquidity limits.
    """

    def __init__(
        self,
        strategy_name: str = "AI_CONSENSUS",
        initial_capital: float = DEFAULT_INITIAL_CAPITAL,
        brokerage_pct: float = DEFAULT_BROKERAGE_PCT,
        slippage_pct: float = DEFAULT_SLIPPAGE_PCT,
        stt_pct: float = DEFAULT_STT_PCT,
        stop_loss_pct: Optional[float] = 0.03,  # 3% stop loss default
        take_profit_pct: Optional[float] = 0.06,  # 6% take profit default
        trading_type: str = "DELIVERY",
        exchange: str = "NSE",
    ) -> None:
        self.strategy_name = strategy_name.upper()
        self.initial_capital = initial_capital
        self.brokerage_pct = brokerage_pct
        self.slippage_pct = slippage_pct
        self.stt_pct = stt_pct
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.trading_type = TradingType.INTRADAY if trading_type.upper() == "INTRADAY" else TradingType.DELIVERY
        self.exchange = ExchangeType.BSE if exchange.upper() == "BSE" else ExchangeType.NSE

        cost_cfg = CostRatesConfig(
            brokerage_delivery_pct=brokerage_pct,
            brokerage_intraday_pct=min(brokerage_pct, 0.0003),
            default_slippage_pct=slippage_pct,
        )
        self.cost_calculator = IndianEquityCostCalculator(config=cost_cfg)

    def run(
        self,
        df: pd.DataFrame,
        benchmark_df: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """
        Executes backtest over historical candles DataFrame.
        """
        df_clean = sanitize_candle_data(df)
        n = len(df_clean)
        if n < 30:
            return {
                "success": False,
                "error": "Insufficient candle history for backtesting (minimum 30 bars required).",
            }

        # 1. Compute Indicators
        close = df_clean["close"]
        open_p = df_clean["open"]
        high = df_clean["high"]
        low = df_clean["low"]
        timestamps = df_clean["timestamp"].astype(str).tolist()

        ema_9 = compute_ema(close, 9)
        ema_21 = compute_ema(close, 21)
        macd_line, sig_line, _ = compute_macd(close)
        rsi = compute_rsi(close, 14)
        _, st_dir = compute_supertrend(high, low, close, 10, 3.0)
        atr = compute_atr(high, low, close, 14)

        # 2. Generate Signals Series
        buy_signals = np.zeros(n, dtype=bool)
        sell_signals = np.zeros(n, dtype=bool)

        for i in range(25, n):
            if self.strategy_name == "EMA_CROSSOVER":
                # Buy when 9 crosses above 21
                if ema_9.iloc[i - 1] <= ema_21.iloc[i - 1] and ema_9.iloc[i] > ema_21.iloc[i]:
                    buy_signals[i] = True
                elif ema_9.iloc[i - 1] >= ema_21.iloc[i - 1] and ema_9.iloc[i] < ema_21.iloc[i]:
                    sell_signals[i] = True

            elif self.strategy_name == "RSI_MEAN_REVERSION":
                # Buy when RSI was oversold (< 35) and crosses above 35
                if rsi.iloc[i - 1] < 35 and rsi.iloc[i] >= 35:
                    buy_signals[i] = True
                elif rsi.iloc[i] > 65:
                    sell_signals[i] = True

            elif self.strategy_name == "SUPERTREND":
                if st_dir.iloc[i - 1] == -1 and st_dir.iloc[i] == 1:
                    buy_signals[i] = True
                elif st_dir.iloc[i - 1] == 1 and st_dir.iloc[i] == -1:
                    sell_signals[i] = True

            elif self.strategy_name == "MACD_MOMENTUM":
                if macd_line.iloc[i - 1] <= sig_line.iloc[i - 1] and macd_line.iloc[i] > sig_line.iloc[i]:
                    buy_signals[i] = True
                elif macd_line.iloc[i - 1] >= sig_line.iloc[i - 1] and macd_line.iloc[i] < sig_line.iloc[i]:
                    sell_signals[i] = True

            else:  # AI_CONSENSUS / Default Multi-Factor
                # Buy on positive trend + momentum alignment
                is_bull_trend = close.iloc[i] > ema_21.iloc[i]
                is_good_mom = 48 <= rsi.iloc[i] <= 68
                is_macd_up = macd_line.iloc[i] > sig_line.iloc[i]
                if is_bull_trend and is_good_mom and is_macd_up:
                    buy_signals[i] = True
                elif close.iloc[i] < ema_21.iloc[i] or rsi.iloc[i] > 75 or rsi.iloc[i] < 42:
                    sell_signals[i] = True

        # 3. Simulate Bar-by-Bar Execution
        cash = self.initial_capital
        holding_shares = 0
        holding_bars_total = 0
        current_trade: Optional[TradeRecord] = None
        completed_trades: List[TradeRecord] = []
        equity_points: List[Dict[str, Any]] = []

        volumes = df_clean["volume"] if "volume" in df_clean.columns else pd.Series(1000000, index=df_clean.index)

        # Aggregate fee totals
        agg_brokerage = 0.0
        agg_stt = 0.0
        agg_exchange = 0.0
        agg_sebi = 0.0
        agg_gst = 0.0
        agg_stamp = 0.0
        agg_slippage = 0.0

        for i in range(n):
            curr_bar_date = timestamps[i]
            curr_open = float(open_p.iloc[i])
            curr_high = float(high.iloc[i])
            curr_low = float(low.iloc[i])
            curr_close = float(close.iloc[i])
            curr_vol = int(volumes.iloc[i]) if not pd.isna(volumes.iloc[i]) else 500000

            if holding_shares > 0:
                holding_bars_total += 1

            # Check Stop Loss / Take Profit on active position
            if current_trade is not None:
                entry_px = current_trade.entry_price
                sl_price = entry_px * (1.0 - self.stop_loss_pct) if self.stop_loss_pct else 0.0
                tp_price = entry_px * (1.0 + self.take_profit_pct) if self.take_profit_pct else 9999999.0

                exit_triggered = False
                exit_price = curr_close
                exit_reason = "SIGNAL_EXIT"

                # NO LOOK-AHEAD: sell signals are computed from a bar's CLOSE, so they can only
                # be acted on at the NEXT bar's open (same rule as entries below). A pending
                # signal exit executes at this bar's open, before any intraday stop/target.
                if i > 0 and sell_signals[i - 1] and i - 1 >= current_trade.entry_index:
                    exit_triggered = True
                    exit_price = curr_open
                    exit_reason = "SIGNAL_EXIT"
                elif self.stop_loss_pct and curr_low <= sl_price:
                    exit_triggered = True
                    exit_price = min(curr_open, sl_price)  # Slippage gap check
                    exit_reason = "STOP_LOSS"
                elif self.take_profit_pct and curr_high >= tp_price:
                    exit_triggered = True
                    exit_price = max(curr_open, tp_price)
                    exit_reason = "TAKE_PROFIT"
                elif i == n - 1:
                    exit_triggered = True
                    exit_price = curr_close
                    exit_reason = "END_OF_DATA"

                if exit_triggered:
                    exit_calc = self.cost_calculator.calculate_single_leg(
                        side="SELL",
                        price=exit_price,
                        quantity=holding_shares,
                        trading_type=self.trading_type,
                        exchange=self.exchange,
                        slippage_pct=self.slippage_pct,
                    )

                    gross_val = exit_calc.turnover
                    exit_fees = exit_calc.total_costs
                    net_val = gross_val - exit_fees
                    cash += net_val

                    current_trade.exit_index = i
                    current_trade.exit_date = curr_bar_date
                    current_trade.exit_price = round(exit_price, 2)
                    current_trade.gross_pnl = round(gross_val - (current_trade.shares * current_trade.entry_price), 2)
                    
                    # Accumulate exit fees
                    current_trade.brokerage_fee += exit_calc.brokerage
                    current_trade.stt_fee += exit_calc.stt
                    current_trade.exchange_fee += exit_calc.exchange_txn_charge
                    current_trade.gst_fee += exit_calc.gst
                    current_trade.sebi_fee += exit_calc.sebi_turnover_charge
                    current_trade.stamp_duty_fee += exit_calc.stamp_duty
                    current_trade.slippage_cost += exit_calc.slippage_cost
                    current_trade.total_statutory_fees += exit_calc.total_statutory_charges
                    current_trade.total_fees += exit_fees

                    current_trade.net_pnl = round(current_trade.gross_pnl - current_trade.total_fees, 2)
                    current_trade.return_pct = round((current_trade.net_pnl / (current_trade.shares * current_trade.entry_price)) * 100.0, 2)
                    current_trade.holding_bars = i - current_trade.entry_index
                    current_trade.exit_reason = exit_reason

                    # Add to aggregates
                    agg_brokerage += current_trade.brokerage_fee
                    agg_stt += current_trade.stt_fee
                    agg_exchange += current_trade.exchange_fee
                    agg_sebi += current_trade.sebi_fee
                    agg_gst += current_trade.gst_fee
                    agg_stamp += current_trade.stamp_duty_fee
                    agg_slippage += current_trade.slippage_cost

                    completed_trades.append(current_trade)
                    holding_shares = 0
                    current_trade = None

            # Check Entry: Signal triggered on previous bar (i-1), enters on current bar Open (i)
            if current_trade is None and i > 0 and buy_signals[i - 1] and i < n - 1:
                exec_price = curr_open * (1.0 + self.slippage_pct)
                alloc_capital = cash * 0.95  # Allocate 95% of available cash
                raw_shares = int(alloc_capital / exec_price)
                
                # Liquidity & volume participation constraint (max 10% of bar volume)
                vol_limit = max(10, int(curr_vol * 0.10)) if curr_vol > 0 else raw_shares
                num_shares = min(raw_shares, vol_limit)

                if num_shares > 0:
                    entry_calc = self.cost_calculator.calculate_single_leg(
                        side="BUY",
                        price=exec_price,
                        quantity=num_shares,
                        trading_type=self.trading_type,
                        exchange=self.exchange,
                        slippage_pct=self.slippage_pct,
                    )
                    total_outflow = entry_calc.net_value  # turnover + costs

                    if cash >= total_outflow:
                        cash -= total_outflow
                        holding_shares = num_shares
                        current_trade = TradeRecord(
                            entry_index=i,
                            entry_date=curr_bar_date,
                            entry_price=round(exec_price, 2),
                            shares=num_shares,
                            brokerage_fee=entry_calc.brokerage,
                            stt_fee=entry_calc.stt,
                            exchange_fee=entry_calc.exchange_txn_charge,
                            gst_fee=entry_calc.gst,
                            stamp_duty_fee=entry_calc.stamp_duty,
                            sebi_fee=entry_calc.sebi_turnover_charge,
                            slippage_cost=entry_calc.slippage_cost,
                            total_statutory_fees=entry_calc.total_statutory_charges,
                            total_fees=entry_calc.total_costs,
                        )

            # Record Bar-End Equity
            portfolio_equity = cash + (holding_shares * curr_close)
            equity_points.append({
                "date": curr_bar_date,
                "equity": round(portfolio_equity, 2),
                "cash": round(cash, 2),
                "holding_value": round(holding_shares * curr_close, 2),
            })

        # 4. Generate Performance Metrics
        equity_series = pd.Series([e["equity"] for e in equity_points])
        trade_returns = [t.return_pct / 100.0 for t in completed_trades]

        benchmark_series = None
        if benchmark_df is not None and not benchmark_df.empty:
            if len(benchmark_df) == len(equity_series):
                benchmark_series = benchmark_df["close"].reset_index(drop=True)
            else:
                try:
                    df_ts = pd.to_datetime(df_clean["timestamp"])
                    bm_ts = pd.to_datetime(benchmark_df["timestamp"])
                    bm_temp = pd.DataFrame({"timestamp": bm_ts, "bench_close": pd.to_numeric(benchmark_df["close"], errors="coerce")}).dropna().sort_values("timestamp")
                    df_temp = pd.DataFrame({"timestamp": df_ts}).sort_values("timestamp")
                    merged = pd.merge_asof(df_temp, bm_temp, on="timestamp", direction="nearest")
                    benchmark_series = merged["bench_close"].ffill().bfill().reset_index(drop=True)
                except Exception:
                    benchmark_series = None

        exposure_pct = (holding_bars_total / float(n)) * 100.0 if n > 0 else 0.0
        bnh_return_pct = ((float(close.iloc[-1]) - float(close.iloc[0])) / float(close.iloc[0])) * 100.0 if n > 0 else 0.0

        metrics = compute_backtest_metrics(
            equity_curve=equity_series,
            trade_returns=trade_returns,
            benchmark_curve=benchmark_series,
            exposure_pct=exposure_pct,
            buy_and_hold_return_pct=bnh_return_pct,
        )

        formatted_trades = [
            {
                "entry_date": t.entry_date,
                "exit_date": t.exit_date,
                "trade_type": t.trade_type,
                "entry_price": t.entry_price,
                "exit_price": t.exit_price,
                "shares": t.shares,
                "gross_pnl": t.gross_pnl,
                "fees": round(t.total_fees, 2),
                "net_pnl": t.net_pnl,
                "return_percent": t.return_pct,
                "holding_bars": t.holding_bars,
                "exit_reason": t.exit_reason,
                "fee_breakdown": {
                    "brokerage": round(t.brokerage_fee, 2),
                    "stt": round(t.stt_fee, 2),
                    "exchange_charges": round(t.exchange_fee, 2),
                    "gst": round(t.gst_fee, 2),
                    "stamp_duty": round(t.stamp_duty_fee, 2),
                    "sebi_charges": round(t.sebi_fee, 2),
                    "slippage": round(t.slippage_cost, 2),
                },
            }
            for t in completed_trades
        ]

        total_costs_all = agg_brokerage + agg_stt + agg_exchange + agg_sebi + agg_gst + agg_stamp + agg_slippage

        fee_breakdown = {
            "brokerage": round(agg_brokerage, 2),
            "stt": round(agg_stt, 2),
            "exchange_charges": round(agg_exchange, 2),
            "sebi_charges": round(agg_sebi, 2),
            "gst": round(agg_gst, 2),
            "stamp_duty": round(agg_stamp, 2),
            "slippage": round(agg_slippage, 2),
            "total_statutory_fees": round(agg_stt + agg_exchange + agg_sebi + agg_gst + agg_stamp, 2),
            "total_costs": round(total_costs_all, 2),
        }
        metrics["total_fees"] = round(total_costs_all, 2)
        metrics["fee_breakdown"] = fee_breakdown

        return {
            "success": True,
            "strategy_name": self.strategy_name,
            "metrics": metrics,
            "trades": formatted_trades,
            "equity_curve": equity_points,
            "fee_breakdown": fee_breakdown,
            "sample_bars": n,
        }
