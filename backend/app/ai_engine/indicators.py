"""
Technical Indicators Engine for TradeMind AI Phase 5.
Vectorized computations for Trend, Momentum, Volatility, Volume, and Price Structure.
Strictly zero lookahead bias.
"""
from typing import Dict, Any, Optional, Tuple, List
import numpy as np
import pandas as pd


def compute_sma(series: pd.Series, period: int) -> pd.Series:
    """Simple Moving Average (SMA)."""
    return series.rolling(window=period, min_periods=period).mean()


def compute_ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential Moving Average (EMA)."""
    return series.ewm(span=period, adjust=False, min_periods=period).mean()


def compute_macd(
    close: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    Moving Average Convergence Divergence (MACD).
    Returns (macd_line, signal_line, macd_histogram).
    Formula:
        MACD = EMA(fast) - EMA(slow)
        Signal = EMA(MACD, signal_period)
        Hist = MACD - Signal
    """
    ema_fast = compute_ema(close, fast_period)
    ema_slow = compute_ema(close, slow_period)
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal_period, adjust=False, min_periods=signal_period).mean()
    macd_hist = macd_line - signal_line
    return macd_line, signal_line, macd_hist


def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Wilder's Relative Strength Index (RSI).
    Formula:
        Change = close - prev_close
        U = max(Change, 0)
        D = max(-Change, 0)
        RS = Wilder_EMA(U, period) / Wilder_EMA(D, period)
        RSI = 100 - (100 / (1 + RS))
    """
    delta = close.diff()
    up = delta.clip(lower=0)
    down = -1 * delta.clip(upper=0)

    # Wilder's smoothing is equivalent to ewm with alpha=1/period
    alpha = 1.0 / period
    ma_up = up.ewm(alpha=alpha, adjust=False, min_periods=period).mean()
    ma_down = down.ewm(alpha=alpha, adjust=False, min_periods=period).mean()

    # Avoid zero division
    rs = ma_up / ma_down.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    # Where ma_down was 0 and ma_up > 0, RSI is 100
    rsi = rsi.where(~((ma_down == 0) & (ma_up > 0)), 100.0)
    # Where both are 0, RSI is 50
    rsi = rsi.where(~((ma_down == 0) & (ma_up == 0)), 50.0)
    return rsi


def compute_stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    k_period: int = 14,
    d_period: int = 3,
) -> Tuple[pd.Series, pd.Series]:
    """
    Stochastic Oscillator (%K, %D).
    Formula:
        %K = ((Close - Lowest Low) / (Highest High - Lowest Low)) * 100
        %D = SMA(%K, d_period)
    """
    lowest_low = low.rolling(window=k_period, min_periods=k_period).min()
    highest_high = high.rolling(window=k_period, min_periods=k_period).max()
    denom = highest_high - lowest_low
    denom = denom.replace(0, np.nan)
    stoch_k = ((close - lowest_low) / denom) * 100.0
    stoch_d = stoch_k.rolling(window=d_period, min_periods=d_period).mean()
    return stoch_k, stoch_d


def compute_roc(close: pd.Series, period: int = 12) -> pd.Series:
    """
    Rate of Change (ROC).
    Formula: ((Close - Close_n) / Close_n) * 100
    """
    past_close = close.shift(period)
    return ((close - past_close) / past_close.replace(0, np.nan)) * 100.0


def compute_williams_r(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """
    Williams %R.
    Formula: ((Highest High - Close) / (Highest High - Lowest Low)) * -100
    """
    highest_high = high.rolling(window=period, min_periods=period).max()
    lowest_low = low.rolling(window=period, min_periods=period).min()
    denom = highest_high - lowest_low
    denom = denom.replace(0, np.nan)
    return ((highest_high - close) / denom) * -100.0


def compute_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """
    Average True Range (ATR) using Wilder's smoothing.
    TR = max(High - Low, |High - Close_prev|, |Low - Close_prev|)
    """
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    alpha = 1.0 / period
    atr = true_range.ewm(alpha=alpha, adjust=False, min_periods=period).mean()
    return atr


def compute_bollinger_bands(
    close: pd.Series,
    period: int = 20,
    num_std: float = 2.0,
) -> Tuple[pd.Series, pd.Series, pd.Series, pd.Series, pd.Series]:
    """
    Bollinger Bands (Upper, Middle, Lower, Bandwidth, %B).
    Formula:
        Middle = SMA(close, period)
        Upper = Middle + num_std * StdDev
        Lower = Middle - num_std * StdDev
        Bandwidth = (Upper - Lower) / Middle
        %B = (Close - Lower) / (Upper - Lower)
    """
    middle = compute_sma(close, period)
    std = close.rolling(window=period, min_periods=period).std()
    upper = middle + (num_std * std)
    lower = middle - (num_std * std)
    bandwidth = (upper - lower) / middle.replace(0, np.nan)
    span = upper - lower
    pct_b = (close - lower) / span.replace(0, np.nan)
    return upper, middle, lower, bandwidth, pct_b


def compute_supertrend(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 10,
    multiplier: float = 3.0,
) -> Tuple[pd.Series, pd.Series]:
    """
    Supertrend Indicator.
    Returns (supertrend_values, direction_series where 1=Bullish, -1=Bearish).
    Calculation is strictly iterative to preserve state without lookahead bias.
    """
    n = len(close)
    st_val = pd.Series(index=close.index, dtype=float)
    st_dir = pd.Series(index=close.index, dtype=int)

    if n < period:
        return st_val, st_dir

    atr = compute_atr(high, low, close, period=period)
    hl2 = (high + low) / 2.0
    basic_upper = hl2 + (multiplier * atr)
    basic_lower = hl2 - (multiplier * atr)

    final_upper = pd.Series(0.0, index=close.index)
    final_lower = pd.Series(0.0, index=close.index)

    curr_dir = 1
    for i in range(period, n):
        # Upper band adjustment
        if basic_upper.iloc[i] < final_upper.iloc[i - 1] or close.iloc[i - 1] > final_upper.iloc[i - 1]:
            final_upper.iloc[i] = basic_upper.iloc[i]
        else:
            final_upper.iloc[i] = final_upper.iloc[i - 1]

        # Lower band adjustment
        if basic_lower.iloc[i] > final_lower.iloc[i - 1] or close.iloc[i - 1] < final_lower.iloc[i - 1]:
            final_lower.iloc[i] = basic_lower.iloc[i]
        else:
            final_lower.iloc[i] = final_lower.iloc[i - 1]

        # Trend direction decision
        if curr_dir == 1 and close.iloc[i] < final_lower.iloc[i]:
            curr_dir = -1
        elif curr_dir == -1 and close.iloc[i] > final_upper.iloc[i]:
            curr_dir = 1

        st_dir.iloc[i] = curr_dir
        st_val.iloc[i] = final_lower.iloc[i] if curr_dir == 1 else final_upper.iloc[i]

    return st_val, st_dir


def compute_adx(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    Average Directional Index (ADX) with +DI and -DI.
    Formula:
        +DM = High - High_prev (if > Low_prev - Low and > 0) else 0
        -DM = Low_prev - Low (if > High - High_prev and > 0) else 0
        TR = max(High-Low, |High-Close_prev|, |Low-Close_prev|)
        +DI = 100 * Wilder(+DM) / Wilder(TR)
        -DI = 100 * Wilder(-DM) / Wilder(TR)
        DX = 100 * |+DI - -DI| / (+DI + -DI)
        ADX = Wilder(DX)
    """
    n = len(close)
    if n < period * 2:
        empty = pd.Series(np.nan, index=close.index)
        return empty, empty, empty

    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = pd.Series(0.0, index=close.index)
    minus_dm = pd.Series(0.0, index=close.index)

    plus_cond = (up_move > down_move) & (up_move > 0)
    minus_cond = (down_move > up_move) & (down_move > 0)
    plus_dm[plus_cond] = up_move[plus_cond]
    minus_dm[minus_cond] = down_move[minus_cond]

    atr = compute_atr(high, low, close, period=period)

    alpha = 1.0 / period
    smoothed_plus_dm = plus_dm.ewm(alpha=alpha, adjust=False, min_periods=period).mean()
    smoothed_minus_dm = minus_dm.ewm(alpha=alpha, adjust=False, min_periods=period).mean()

    plus_di = (smoothed_plus_dm / atr.replace(0, np.nan)) * 100.0
    minus_di = (smoothed_minus_dm / atr.replace(0, np.nan)) * 100.0

    di_sum = plus_di + minus_di
    di_diff = (plus_di - minus_di).abs()
    dx = (di_diff / di_sum.replace(0, np.nan)) * 100.0
    adx = dx.ewm(alpha=alpha, adjust=False, min_periods=period).mean()

    return adx, plus_di, minus_di


def compute_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """
    On-Balance Volume (OBV).
    Formula:
        If Close > Prev Close: OBV = Prev OBV + Volume
        If Close < Prev Close: OBV = Prev OBV - Volume
        If Close == Prev Close: OBV = Prev OBV
    """
    change = close.diff()
    direction = pd.Series(0, index=close.index)
    direction[change > 0] = 1
    direction[change < 0] = -1
    return (direction * volume).cumsum()


def compute_vwap(df: pd.DataFrame) -> pd.Series:
    """
    Volume Weighted Average Price (VWAP).
    Typical Price = (High + Low + Close) / 3
    VWAP = cumsum(Typical Price * Volume) / cumsum(Volume)
    """
    typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
    cum_pv = (typical_price * df["volume"]).cumsum()
    cum_v = df["volume"].cumsum()
    return cum_pv / cum_v.replace(0, np.nan)


def compute_historical_volatility(close: pd.Series, period: int = 20) -> pd.Series:
    """
    Annualized Historical Volatility based on log returns (252 Indian trading days).
    """
    log_returns = np.log(close / close.shift(1).replace(0, np.nan))
    rolling_std = log_returns.rolling(window=period, min_periods=period).std()
    return rolling_std * np.sqrt(252)


def detect_price_structure(
    df: pd.DataFrame,
    swing_window: int = 5,
) -> Dict[str, Any]:
    """
    Analyzes price structure:
    - Swing highs & swing lows
    - Support and Resistance levels (nearest 3 of each)
    - Moving average crossovers
    - Gap detection
    """
    n = len(df)
    if n < swing_window * 2 + 1:
        return {
            "swing_highs": [],
            "swing_lows": [],
            "nearest_support": None,
            "nearest_resistance": None,
            "support_levels": [],
            "resistance_levels": [],
            "golden_cross": False,
            "death_cross": False,
            "ema_bullish_cross": False,
            "recent_gap_percent": 0.0,
            "gap_type": "NONE",
        }

    highs = df["high"].values
    lows = df["low"].values
    closes = df["close"].values
    opens = df["open"].values
    curr_price = float(closes[-1])

    swing_highs: List[float] = []
    swing_lows: List[float] = []

    # Swing pivots strictly calculated without lookahead for the current bar
    for i in range(swing_window, n - swing_window):
        # Is swing high
        if all(highs[i] >= highs[i - k] for k in range(1, swing_window + 1)) and \
           all(highs[i] >= highs[i + k] for k in range(1, swing_window + 1)):
            swing_highs.append(round(float(highs[i]), 2))
        # Is swing low
        if all(lows[i] <= lows[i - k] for k in range(1, swing_window + 1)) and \
           all(lows[i] <= lows[i + k] for k in range(1, swing_window + 1)):
            swing_lows.append(round(float(lows[i]), 2))

    # Support levels: swing lows below current price
    supports = sorted([s for s in set(swing_lows) if s < curr_price], reverse=True)[:3]
    # Resistance levels: swing highs above current price
    resistances = sorted([r for r in set(swing_highs) if r > curr_price])[:3]

    # Moving average crossovers
    close_series = df["close"]
    sma_50 = compute_sma(close_series, 50)
    sma_200 = compute_sma(close_series, 200)
    ema_9 = compute_ema(close_series, 9)
    ema_21 = compute_ema(close_series, 21)

    golden_cross = False
    death_cross = False
    if len(close_series) >= 200 and not np.isnan(sma_50.iloc[-1]) and not np.isnan(sma_200.iloc[-1]):
        prev_diff = sma_50.iloc[-2] - sma_200.iloc[-2]
        curr_diff = sma_50.iloc[-1] - sma_200.iloc[-1]
        golden_cross = (prev_diff <= 0 and curr_diff > 0) or (sma_50.iloc[-1] > sma_200.iloc[-1])
        death_cross = (prev_diff >= 0 and curr_diff < 0) or (sma_50.iloc[-1] < sma_200.iloc[-1])

    ema_bullish_cross = False
    if len(close_series) >= 21 and not np.isnan(ema_9.iloc[-1]) and not np.isnan(ema_21.iloc[-1]):
        ema_bullish_cross = ema_9.iloc[-1] > ema_21.iloc[-1]

    # Gap detection on latest bar vs prior bar
    recent_gap_percent = 0.0
    gap_type = "NONE"
    if n >= 2:
        prev_close = float(closes[-2])
        curr_open = float(opens[-1])
        gap_diff = curr_open - prev_close
        recent_gap_percent = round((gap_diff / prev_close) * 100.0, 2)
        if recent_gap_percent >= 0.75:
            gap_type = "GAP_UP"
        elif recent_gap_percent <= -0.75:
            gap_type = "GAP_DOWN"

    return {
        "swing_highs": swing_highs[-5:],
        "swing_lows": swing_lows[-5:],
        "nearest_support": supports[0] if supports else None,
        "nearest_resistance": resistances[0] if resistances else None,
        "support_levels": supports,
        "resistance_levels": resistances,
        "golden_cross": bool(golden_cross),
        "death_cross": bool(death_cross),
        "ema_bullish_cross": bool(ema_bullish_cross),
        "recent_gap_percent": recent_gap_percent,
        "gap_type": gap_type,
    }


def compute_all_indicators(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Computes complete suite of technical indicators on a DataFrame.
    Returns both the latest snapshot values and summary interpretation.
    """
    if df is None or len(df) < 5:
        return {}

    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]

    # Trend
    sma_10 = compute_sma(close, 10)
    sma_20 = compute_sma(close, 20)
    sma_50 = compute_sma(close, 50)
    sma_100 = compute_sma(close, 100)
    sma_200 = compute_sma(close, 200)

    ema_9 = compute_ema(close, 9)
    ema_12 = compute_ema(close, 12)
    ema_20 = compute_ema(close, 20)
    ema_26 = compute_ema(close, 26)
    ema_50 = compute_ema(close, 50)

    macd_line, signal_line, macd_hist = compute_macd(close)
    adx, plus_di, minus_di = compute_adx(high, low, close)
    supertrend_val, supertrend_dir = compute_supertrend(high, low, close)

    # Momentum
    rsi = compute_rsi(close)
    stoch_k, stoch_d = compute_stochastic(high, low, close)
    roc = compute_roc(close)
    williams_r = compute_williams_r(high, low, close)

    # Volatility
    upper_bb, mid_bb, lower_bb, bb_width, pct_b = compute_bollinger_bands(close)
    atr = compute_atr(high, low, close)
    hist_vol = compute_historical_volatility(close)
    std_20 = close.rolling(20, min_periods=20).std()

    # Volume
    vol_sma_20 = compute_sma(volume, 20)
    rvol = volume / vol_sma_20.replace(0, np.nan)
    obv = compute_obv(close, volume)
    vwap = compute_vwap(df)

    # Price Structure
    structure = detect_price_structure(df)

    def _val(s: pd.Series, default: Optional[float] = None) -> Optional[float]:
        if s.empty or pd.isna(s.iloc[-1]):
            return default
        return round(float(s.iloc[-1]), 4)

    return {
        "trend": {
            "sma_10": _val(sma_10),
            "sma_20": _val(sma_20),
            "sma_50": _val(sma_50),
            "sma_100": _val(sma_100),
            "sma_200": _val(sma_200),
            "ema_9": _val(ema_9),
            "ema_12": _val(ema_12),
            "ema_20": _val(ema_20),
            "ema_26": _val(ema_26),
            "ema_50": _val(ema_50),
            "macd": _val(macd_line),
            "macd_signal": _val(signal_line),
            "macd_hist": _val(macd_hist),
            "adx": _val(adx),
            "plus_di": _val(plus_di),
            "minus_di": _val(minus_di),
            "supertrend": _val(supertrend_val),
            "supertrend_direction": int(supertrend_dir.iloc[-1]) if not pd.isna(supertrend_dir.iloc[-1]) else 0,
        },
        "momentum": {
            "rsi_14": _val(rsi),
            "stoch_k": _val(stoch_k),
            "stoch_d": _val(stoch_d),
            "roc_12": _val(roc),
            "williams_r": _val(williams_r),
        },
        "volatility": {
            "bb_upper": _val(upper_bb),
            "bb_middle": _val(mid_bb),
            "bb_lower": _val(lower_bb),
            "bb_bandwidth": _val(bb_width),
            "bb_pct_b": _val(pct_b),
            "atr_14": _val(atr),
            "historical_volatility": _val(hist_vol),
            "std_20": _val(std_20),
        },
        "volume": {
            "volume_sma_20": _val(vol_sma_20),
            "rvol": _val(rvol),
            "obv": _val(obv),
            "vwap": _val(vwap),
            "vwap_mode": "APPROXIMATE_DAILY_VWAP",
            "is_vwap_approximated": True,
            "vwap_note": "Calculated on daily OHLCV bars as multi-day cumulative typical price approximation; true intraday VWAP requires minute ticks.",
        },
        "structure": structure,
    }
