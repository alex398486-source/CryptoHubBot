"""
Technical indicator calculations using pandas + ta library.
"""
import pandas as pd
import numpy as np

try:
    import ta
    TA_AVAILABLE = True
except ImportError:
    TA_AVAILABLE = False


def calc_ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def calc_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calc_volume_sma(series: pd.Series, period: int = 20) -> pd.Series:
    return series.rolling(window=period).mean()


def add_indicators(df: pd.DataFrame, ema_fast: int = 50, ema_slow: int = 200,
                   rsi_period: int = 14, vol_sma_period: int = 20) -> pd.DataFrame:
    """
    Add EMA50, EMA200, RSI14, VolumeSMA20 to dataframe.
    Returns enriched DataFrame.
    """
    df = df.copy()
    df["ema_fast"] = calc_ema(df["close"], ema_fast)
    df["ema_slow"] = calc_ema(df["close"], ema_slow)
    df["rsi"] = calc_rsi(df["close"], rsi_period)
    df["vol_sma"] = calc_volume_sma(df["volume"], vol_sma_period)
    return df


def latest(df: pd.DataFrame) -> pd.Series:
    """Return the last completed candle."""
    return df.iloc[-1]


def price_distance_pct(price: float, level: float) -> float:
    """Return % distance of price from level. Positive = price above level."""
    if level == 0:
        return 0.0
    return (price - level) / level * 100


def is_above(price: float, level: float, pct: float = 0.0) -> bool:
    """True if price is above level by at least pct%."""
    return price_distance_pct(price, level) >= pct


def is_near(price: float, level: float, tolerance_pct: float = 3.0) -> bool:
    """True if price is within tolerance_pct% of level."""
    return abs(price_distance_pct(price, level)) <= tolerance_pct
