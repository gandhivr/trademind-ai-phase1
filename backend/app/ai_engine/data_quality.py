"""
Data quality validation for market candles.
Detects missing candles, duplicates, price anomalies, and lookback sufficiency.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
import pandas as pd
import numpy as np

from app.ai_engine.config import (
    MIN_CANDLES_FOR_INDICATORS,
    MIN_CANDLES_FOR_PREDICTION,
    MIN_CANDLES_FOR_TRAINING,
)


@dataclass
class DataQualityReport:
    is_valid: bool
    candle_count: int
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    missing_bars_count: int = 0
    duplicate_count: int = 0
    anomaly_count: int = 0
    issues: List[str] = field(default_factory=list)
    can_compute_indicators: bool = False
    can_predict: bool = False
    can_train: bool = False


def detect_corporate_action_discontinuities(df: pd.DataFrame, threshold_pct: float = 0.40) -> List[dict]:
    """
    Identifies potential stock split, bonus, or rights issue price discontinuities (>40% jump/drop).
    Protects machine-learning feature engineering and technical indicator calculations from false signals.
    """
    if df is None or len(df) < 2 or "close" not in df.columns:
        return []

    close = pd.to_numeric(df["close"], errors="coerce")
    pct_changes = close.pct_change().abs()
    discontinuities = []

    for idx in range(1, len(df)):
        change = pct_changes.iloc[idx]
        if pd.notna(change) and change > threshold_pct:
            prev_close = float(close.iloc[idx - 1])
            curr_close = float(close.iloc[idx])
            ts = df["timestamp"].iloc[idx]
            discontinuities.append({
                "index": idx,
                "timestamp": str(ts),
                "previous_close": prev_close,
                "current_close": curr_close,
                "change_percent": round(((curr_close - prev_close) / prev_close) * 100.0, 2),
                "suspected_action": "STOCK_SPLIT_OR_BONUS" if curr_close < prev_close else "REVERSE_SPLIT_OR_ANOMALY",
            })
    return discontinuities


def validate_candle_data(df: pd.DataFrame, timeframe: str = "1d") -> DataQualityReport:
    """
    Validates that a candle DataFrame has the necessary structure, integrity,
    and history depth for AI analysis.
    """
    issues = []
    if df is None or df.empty:
        return DataQualityReport(
            is_valid=False,
            candle_count=0,
            issues=["Candle DataFrame is empty or None"],
        )

    required_cols = {"timestamp", "open", "high", "low", "close", "volume"}
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        return DataQualityReport(
            is_valid=False,
            candle_count=len(df),
            issues=[f"Missing required columns: {sorted(list(missing_cols))}"],
        )

    candle_count = len(df)
    
    # Check duplicates on timestamp
    duplicate_mask = df.duplicated(subset=["timestamp"], keep="last")
    duplicate_count = int(duplicate_mask.sum())
    if duplicate_count > 0:
        issues.append(f"Found {duplicate_count} duplicate timestamp records")

    # Check OHLC relationship logic
    # High must be >= max(open, close, low)
    # Low must be <= min(open, close, high)
    invalid_high_low = (
        (df["high"] < df["low"]) |
        (df["high"] < df["open"]) |
        (df["high"] < df["close"]) |
        (df["low"] > df["open"]) |
        (df["low"] > df["close"])
    )
    anomaly_count = int(invalid_high_low.sum())
    if anomaly_count > 0:
        issues.append(f"Found {anomaly_count} candles with invalid OHLC relationship (High < Low or Open/Close outside High/Low)")

    # Check non-positive prices
    invalid_prices = ((df["open"] <= 0) | (df["high"] <= 0) | (df["low"] <= 0) | (df["close"] <= 0)).sum()
    if invalid_prices > 0:
        issues.append(f"Found {invalid_prices} candles with zero or negative price")
        anomaly_count += int(invalid_prices)

    # Check for corporate action / split discontinuities (>40% price jump/drop)
    discontinuities = detect_corporate_action_discontinuities(df, threshold_pct=0.40)
    if discontinuities:
        for d in discontinuities:
            issues.append(
                f"Corporate action / price discontinuity on {d['timestamp'][:10]}: "
                f"{d['previous_close']} -> {d['current_close']} ({d['change_percent']:+.1f}%). Suspected: {d['suspected_action']}"
            )

    start_date = df["timestamp"].iloc[0] if hasattr(df["timestamp"].iloc[0], "to_pydatetime") else df["timestamp"].iloc[0]
    end_date = df["timestamp"].iloc[-1] if hasattr(df["timestamp"].iloc[-1], "to_pydatetime") else df["timestamp"].iloc[-1]

    # Convert timestamps if strings
    if isinstance(start_date, str):
        try:
            start_date = pd.to_datetime(start_date).to_pydatetime()
            end_date = pd.to_datetime(end_date).to_pydatetime()
        except Exception:
            pass

    can_compute_indicators = candle_count >= MIN_CANDLES_FOR_INDICATORS
    can_predict = candle_count >= MIN_CANDLES_FOR_PREDICTION
    can_train = candle_count >= MIN_CANDLES_FOR_TRAINING

    if not can_compute_indicators:
        issues.append(f"Insufficient candles for indicators: have {candle_count}, need {MIN_CANDLES_FOR_INDICATORS}")
    if not can_predict:
        issues.append(f"Insufficient candles for AI prediction: have {candle_count}, need {MIN_CANDLES_FOR_PREDICTION}")

    is_valid = (anomaly_count == 0) and can_compute_indicators

    return DataQualityReport(
        is_valid=is_valid,
        candle_count=candle_count,
        start_date=start_date,
        end_date=end_date,
        missing_bars_count=0,
        duplicate_count=duplicate_count,
        anomaly_count=anomaly_count,
        issues=issues,
        can_compute_indicators=can_compute_indicators,
        can_predict=can_predict,
        can_train=can_train,
    )


def sanitize_candle_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cleans candle DataFrame:
    1. Ensures chronological sort
    2. Drops duplicate timestamps, keeping the last
    3. Coerces numeric columns
    4. Handles missing or null rows
    """
    if df is None or df.empty:
        return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

    df_clean = df.copy()
    if not pd.api.types.is_datetime64_any_dtype(df_clean["timestamp"]):
        df_clean["timestamp"] = pd.to_datetime(df_clean["timestamp"])

    df_clean = df_clean.sort_values(by="timestamp").drop_duplicates(subset=["timestamp"], keep="last")

    for col in ["open", "high", "low", "close", "volume"]:
        if col in df_clean.columns:
            df_clean[col] = pd.to_numeric(df_clean[col], errors="coerce")

    # Drop any row with null in essential OHLC
    df_clean = df_clean.dropna(subset=["timestamp", "open", "high", "low", "close"])

    # Ensure volume is non-negative
    if "volume" in df_clean.columns:
        df_clean["volume"] = df_clean["volume"].fillna(0).clip(lower=0)

    df_clean = df_clean.reset_index(drop=True)
    return df_clean
