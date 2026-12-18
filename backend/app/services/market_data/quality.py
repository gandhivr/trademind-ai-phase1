"""Market Data Quality and Validation Engine.

Enforces structural validity, detects anomalies, detects stale quotes,
and evaluates data status labels (LIVE, DELAYED, HISTORICAL, DEMO, UNAVAILABLE).
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional
from app.services.market_data.calendar import IST, is_market_open, to_ist


@dataclass
class ValidationResult:
    is_valid: bool
    data_status: str  # LIVE, DELAYED, HISTORICAL, DEMO, UNAVAILABLE
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    normalized_data: Optional[Dict[str, Any]] = None


class MarketDataQualityEngine:
    """Validates quotes, candles, and market ticks before persistence and distribution."""

    # Maximum age for a quote to be considered LIVE during market hours (seconds)
    LIVE_QUOTE_MAX_AGE_SECONDS = 60
    # Price jump tolerance for intraday candles (e.g. 20% single candle spike)
    MAX_CANDLE_PERCENT_SPIKE = Decimal("25.0")
    # Timestamp future tolerance (clock drift buffer in seconds)
    FUTURE_TOLERANCE_SECONDS = 300

    @classmethod
    def validate_candle(
        cls,
        open_p: Decimal,
        high_p: Decimal,
        low_p: Decimal,
        close_p: Decimal,
        volume: int,
        candle_timestamp: datetime,
        interval: str = "1d",
        provider: str = "KITE",
        allow_demo: bool = False,
    ) -> ValidationResult:
        """Validate candle OHLCV integrity and boundary constraints."""
        errors: List[str] = []
        warnings: List[str] = []

        # 1. Non-negative / positive price checks
        if open_p <= Decimal("0"):
            errors.append(f"Invalid open price: {open_p} <= 0")
        if high_p <= Decimal("0"):
            errors.append(f"Invalid high price: {high_p} <= 0")
        if low_p <= Decimal("0"):
            errors.append(f"Invalid low price: {low_p} <= 0")
        if close_p <= Decimal("0"):
            errors.append(f"Invalid close price: {close_p} <= 0")

        # 2. Volume check
        if volume < 0:
            errors.append(f"Invalid negative volume: {volume}")

        # 3. High / Low boundary integrity
        if high_p < low_p:
            errors.append(f"Integrity violation: high ({high_p}) < low ({low_p})")
        if high_p < max(open_p, close_p):
            errors.append(f"Integrity violation: high ({high_p}) < max(open, close)")
        if low_p > min(open_p, close_p):
            errors.append(f"Integrity violation: low ({low_p}) > min(open, close)")

        # 4. Future timestamp check
        now_ist = datetime.now(IST)
        ts_ist = to_ist(candle_timestamp)
        if ts_ist > now_ist + timedelta(seconds=cls.FUTURE_TOLERANCE_SECONDS):
            errors.append(f"Timestamp in future: {ts_ist.isoformat()} > {now_ist.isoformat()}")

        # 5. Outlier price jump check (warning)
        if open_p > Decimal("0"):
            pct_move = abs((close_p - open_p) / open_p) * Decimal("100")
            if pct_move > cls.MAX_CANDLE_PERCENT_SPIKE:
                warnings.append(
                    f"Abnormal price move detected: {pct_move:.2f}% (open={open_p}, close={close_p})"
                )

        # 6. Determine data status
        if provider.upper() in ("SANDBOX", "MOCK", "DEMO") or allow_demo:
            data_status = "DEMO"
        else:
            data_status = "HISTORICAL"

        return ValidationResult(
            is_valid=len(errors) == 0,
            data_status=data_status,
            errors=errors,
            warnings=warnings,
            normalized_data={
                "open": open_p,
                "high": high_p,
                "low": low_p,
                "close": close_p,
                "volume": max(0, volume),
                "timestamp": ts_ist,
                "interval": interval,
            },
        )

    @classmethod
    def validate_quote(
        cls,
        last_price: Decimal,
        timestamp: datetime,
        open_price: Optional[Decimal] = None,
        high_price: Optional[Decimal] = None,
        low_price: Optional[Decimal] = None,
        previous_close: Optional[Decimal] = None,
        volume: Optional[int] = None,
        provider: str = "KITE",
        allow_demo: bool = False,
    ) -> ValidationResult:
        """Validate stock quote tick and assign appropriate data status."""
        errors: List[str] = []
        warnings: List[str] = []

        if last_price <= Decimal("0"):
            errors.append(f"Invalid last_price: {last_price} <= 0")

        if high_price is not None and low_price is not None and high_price < low_price:
            errors.append(f"Quote high ({high_price}) < low ({low_price})")

        now_ist = datetime.now(IST)
        ts_ist = to_ist(timestamp)

        # Check future timestamp
        if ts_ist > now_ist + timedelta(seconds=cls.FUTURE_TOLERANCE_SECONDS):
            errors.append(f"Quote timestamp in future: {ts_ist.isoformat()} > {now_ist.isoformat()}")

        # Determine Data Status
        if provider.upper() in ("SANDBOX", "MOCK", "DEMO") or allow_demo:
            data_status = "DEMO"
        else:
            # For real provider (e.g. KITE, UPSTOX):
            age_seconds = (now_ist - ts_ist).total_seconds()
            market_is_open = is_market_open(now_ist)

            if market_is_open:
                if age_seconds <= cls.LIVE_QUOTE_MAX_AGE_SECONDS:
                    data_status = "LIVE"
                else:
                    data_status = "DELAYED"
                    warnings.append(f"Quote delayed by {int(age_seconds)}s during market hours")
            else:
                # Outside market hours, genuine quotes are closed-market / historical
                data_status = "HISTORICAL"

        # Auto-compute change and change_percent if previous_close is present
        change: Optional[Decimal] = None
        change_pct: Optional[Decimal] = None
        if previous_close and previous_close > Decimal("0"):
            change = last_price - previous_close
            change_pct = round((change / previous_close) * Decimal("100"), 2)

        return ValidationResult(
            is_valid=len(errors) == 0,
            data_status=data_status,
            errors=errors,
            warnings=warnings,
            normalized_data={
                "last_price": last_price,
                "open_price": open_price,
                "high_price": high_price,
                "low_price": low_price,
                "previous_close": previous_close,
                "change": change,
                "change_percent": change_pct,
                "volume": volume,
                "timestamp": ts_ist,
                "data_status": data_status,
            },
        )
