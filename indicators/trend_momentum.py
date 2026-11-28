"""Causal (no look-ahead) trend and momentum indicators."""

import numpy as np
import pandas as pd


def add_trend_momentum(df: pd.DataFrame) -> pd.DataFrame:
    """Add EMA, SMA, RSI, MACD, Stochastic, and ROC to an OHLCV frame."""
    if not isinstance(df, pd.DataFrame):
        raise ValueError("Input must be a pandas.DataFrame")
    for col in ("High", "Low", "Close"):
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")

    out = df.copy()
    close = out["Close"].astype(float)
    high = out["High"].astype(float)
    low = out["Low"].astype(float)

    # Moving Averages (Trend direction & dynamic S/R)
    out["EMA_20"] = close.ewm(span=20, min_periods=20, adjust=False).mean()
    out["EMA_50"] = close.ewm(span=50, min_periods=50, adjust=False).mean()
    out["EMA_200"] = close.ewm(span=200, min_periods=200, adjust=False).mean()
    out["SMA_20"] = close.rolling(window=20, min_periods=20).mean()

    # RSI_14 (Wilder smoothing, flat-market safe, clamped 0..100)
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_g = gain.ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
    avg_l = loss.ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
    both_zero = (avg_g == 0.0) & (avg_l == 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        rs = np.where(avg_l > 0.0, avg_g / avg_l, np.inf)
        rsi = np.where(both_zero, 50.0, 100.0 - (100.0 / (1.0 + rs)))
    rsi = np.where(avg_g.isna() | avg_l.isna(), np.nan, rsi)
    out["RSI_14"] = np.clip(rsi, 0.0, 100.0)

    # MACD (12, 26, 9)
    ema12 = close.ewm(span=12, min_periods=12, adjust=False).mean()
    ema26 = close.ewm(span=26, min_periods=26, adjust=False).mean()
    out["MACD"] = ema12 - ema26
    out["MACD_SIGNAL"] = out["MACD"].ewm(
        span=9, min_periods=9, adjust=False
    ).mean()
    out["MACD_HIST"] = out["MACD"] - out["MACD_SIGNAL"]

    # Stochastic Oscillator (%K 14, %D 3)
    lo14 = low.rolling(window=14, min_periods=14).min()
    hi14 = high.rolling(window=14, min_periods=14).max()
    rng = hi14 - lo14
    with np.errstate(divide="ignore", invalid="ignore"):
        k_val = np.where(rng > 0.0, ((close - lo14) / rng) * 100.0, 50.0)
    k_val = np.where(lo14.isna() | hi14.isna(), np.nan, k_val)
    out["STOCH_K_14"] = np.clip(k_val, 0.0, 100.0)
    out["STOCH_D_3"] = out["STOCH_K_14"].rolling(3, min_periods=3).mean()

    # Rate of Change (12-period %)
    prev12 = close.shift(12)
    with np.errstate(divide="ignore", invalid="ignore"):
        roc = np.where(prev12 > 0.0, ((close - prev12) / prev12) * 100.0, np.nan)
    out["ROC_12"] = roc
    return out
