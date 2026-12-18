"""
Feature Engineering Pipeline for TradeMind AI Phase 5.
Extracts normalized quantitative features from OHLCV and indicators.
Strictly avoids look-ahead bias: row i uses only information up to bar i.
"""
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
import pandas as pd

from app.ai_engine.config import HORIZON_DAYS, HORIZON_THRESHOLDS
from app.ai_engine.indicators import (
    compute_sma,
    compute_ema,
    compute_macd,
    compute_rsi,
    compute_stochastic,
    compute_atr,
    compute_bollinger_bands,
    compute_adx,
    compute_roc,
    compute_historical_volatility,
)

# Canonical list of model features
FEATURE_COLUMNS = [
    "return_1d",
    "return_5d",
    "return_10d",
    "return_20d",
    "log_return_1d",
    "dist_sma_20",
    "dist_sma_50",
    "dist_sma_200",
    "rsi_14_norm",
    "macd_norm",
    "macd_hist_norm",
    "stoch_k_norm",
    "stoch_d_norm",
    "roc_12_norm",
    "bb_bandwidth",
    "bb_pct_b",
    "atr_ratio",
    "adx_norm",
    "hist_vol_20",
    "rvol_20",
    "candle_body_ratio",
    "candle_range_ratio",
    "gap_pct",
    "rel_strength_nifty_5d",
]


def extract_features(
    df: pd.DataFrame,
    benchmark_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Constructs the feature matrix X for inference or training.
    Every row i is computed strictly using candles <= i.
    """
    if df is None or len(df) < 25:
        return pd.DataFrame(columns=FEATURE_COLUMNS)

    close = df["close"]
    open_p = df["open"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]

    features = pd.DataFrame(index=df.index)

    # 1. Return Features
    features["return_1d"] = close.pct_change(1)
    features["return_5d"] = close.pct_change(5)
    features["return_10d"] = close.pct_change(10)
    features["return_20d"] = close.pct_change(20)
    features["log_return_1d"] = np.log(close / close.shift(1).replace(0, np.nan))

    # 2. Moving Average Distances
    sma_20 = compute_sma(close, 20)
    sma_50 = compute_sma(close, 50)
    sma_200 = compute_sma(close, 200)

    features["dist_sma_20"] = (close - sma_20) / sma_20.replace(0, np.nan)
    features["dist_sma_50"] = (close - sma_50) / sma_50.replace(0, np.nan)
    # If not enough history for 200 SMA, fallback to sma_50 distance
    features["dist_sma_200"] = ((close - sma_200) / sma_200.replace(0, np.nan)).fillna(features["dist_sma_50"])

    # 3. Normalized Oscillators & Momentum
    rsi = compute_rsi(close, 14)
    features["rsi_14_norm"] = rsi / 100.0

    macd_line, signal_line, macd_hist = compute_macd(close)
    features["macd_norm"] = macd_line / close.replace(0, np.nan)
    features["macd_hist_norm"] = macd_hist / close.replace(0, np.nan)

    stoch_k, stoch_d = compute_stochastic(high, low, close)
    features["stoch_k_norm"] = stoch_k / 100.0
    features["stoch_d_norm"] = stoch_d / 100.0

    roc = compute_roc(close, 12)
    features["roc_12_norm"] = (roc / 100.0).clip(lower=-1.0, upper=1.0)

    # 4. Volatility Features
    upper_bb, mid_bb, lower_bb, bb_width, pct_b = compute_bollinger_bands(close)
    features["bb_bandwidth"] = bb_width.clip(lower=0, upper=1.0)
    features["bb_pct_b"] = pct_b.clip(lower=-0.5, upper=1.5)

    atr = compute_atr(high, low, close, 14)
    features["atr_ratio"] = (atr / close.replace(0, np.nan)).clip(lower=0, upper=0.5)

    adx, _, _ = compute_adx(high, low, close, 14)
    features["adx_norm"] = (adx / 100.0).clip(lower=0, upper=1.0)

    hist_vol = compute_historical_volatility(close, 20)
    features["hist_vol_20"] = hist_vol.clip(lower=0, upper=2.0)

    # 5. Volume Features
    vol_sma_20 = compute_sma(volume, 20)
    features["rvol_20"] = (volume / vol_sma_20.replace(0, np.nan)).clip(lower=0.1, upper=10.0)

    # 6. Price Action Candle Geometry
    candle_range = (high - low).replace(0, np.nan)
    features["candle_body_ratio"] = ((close - open_p) / candle_range).clip(lower=-1.0, upper=1.0)
    features["candle_range_ratio"] = (candle_range / close.replace(0, np.nan)).clip(lower=0, upper=0.3)

    prev_close = close.shift(1)
    features["gap_pct"] = ((open_p - prev_close) / prev_close.replace(0, np.nan)).clip(lower=-0.2, upper=0.2)

    # 7. Benchmark Relative Strength (NIFTY 50)
    if benchmark_df is not None and not benchmark_df.empty and len(benchmark_df) >= 10:
        try:
            # Align by calendar date (never by row position): the stock and the index can have
            # different lengths/holidays. Uses only benchmark data up to each stock date.
            bench_ret_5d = benchmark_df.assign(_d=pd.to_datetime(benchmark_df["timestamp"]).dt.normalize()) \
                .drop_duplicates("_d").set_index("_d")["close"].astype(float).pct_change(5)
            stock_dates = pd.to_datetime(df["timestamp"]).dt.normalize()
            aligned_bench = pd.Series(
                bench_ret_5d.reindex(stock_dates.values, method="ffill").values, index=features.index
            ).fillna(0.0)
            features["rel_strength_nifty_5d"] = features["return_5d"] - aligned_bench
        except Exception:
            features["rel_strength_nifty_5d"] = features["return_5d"]
    else:
        # Default: stock return serves as proxy
        features["rel_strength_nifty_5d"] = features["return_5d"]

    # Fill initial lookback NaNs with sensible defaults
    defaults = {
        "return_1d": 0.0,
        "return_5d": 0.0,
        "return_10d": 0.0,
        "return_20d": 0.0,
        "log_return_1d": 0.0,
        "dist_sma_20": 0.0,
        "dist_sma_50": 0.0,
        "dist_sma_200": 0.0,
        "rsi_14_norm": 0.5,
        "macd_norm": 0.0,
        "macd_hist_norm": 0.0,
        "stoch_k_norm": 0.5,
        "stoch_d_norm": 0.5,
        "roc_12_norm": 0.0,
        "bb_bandwidth": 0.05,
        "bb_pct_b": 0.5,
        "atr_ratio": 0.02,
        "adx_norm": 0.25,
        "hist_vol_20": 0.20,
        "rvol_20": 1.0,
        "candle_body_ratio": 0.0,
        "candle_range_ratio": 0.02,
        "gap_pct": 0.0,
        "rel_strength_nifty_5d": 0.0,
    }
    for col in FEATURE_COLUMNS:
        if col in features.columns:
            features[col] = features[col].fillna(defaults.get(col, 0.0))
        else:
            features[col] = defaults.get(col, 0.0)

    return features[FEATURE_COLUMNS]


def create_target_labels(
    df: pd.DataFrame,
    horizon: str = "5d",
) -> Tuple[pd.Series, pd.Series]:
    """
    Constructs forward returns and directional labels for supervised training.
    Forward Return = (Close[t + H] - Close[t]) / Close[t]
    Labels:
        1: UP (return > +threshold)
        0: SIDEWAYS (-threshold <= return <= +threshold)
       -1: DOWN (return < -threshold)
    Returns: (forward_returns, direction_labels)
    """
    days = HORIZON_DAYS.get(horizon, 5)
    threshold = HORIZON_THRESHOLDS.get(horizon, 0.02)

    close = df["close"]
    future_close = close.shift(-days)
    forward_return = (future_close - close) / close

    labels = pd.Series(index=df.index, dtype=float)
    labels[forward_return > threshold] = 1.0
    labels[(forward_return >= -threshold) & (forward_return <= threshold)] = 0.0
    labels[forward_return < -threshold] = -1.0

    # Note: the last `days` rows have NaN labels because future candles do not exist yet.
    return forward_return, labels
