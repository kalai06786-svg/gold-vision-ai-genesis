"""Causal volatility, trend-strength, VWAP, and volume indicators."""

import numpy as np
import pandas as pd


def add_volatility_volume(df: pd.DataFrame) -> pd.DataFrame:
    """Add ATR, ADX/+DI/-DI, Bollinger Bands, VWAP, and Volume metrics."""
    if not isinstance(df, pd.DataFrame):
        raise ValueError("Input must be a pandas.DataFrame")
    for col in ("High", "Low", "Close", "Volume"):
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")

    out = df.copy()
    hi = out["High"].astype(float)
    lo = out["Low"].astype(float)
    cl = out["Close"].astype(float)
    vol = out["Volume"].astype(float)

    # ATR_14 (Wilder smoothing)
    prev_cl = cl.shift(1)
    tr = pd.concat(
        [hi - lo, (hi - prev_cl).abs(), (lo - prev_cl).abs()], axis=1
    ).max(axis=1)
    atr = tr.ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
    out["ATR_14"] = atr

    # ADX_14, +DI, -DI (Wilder smoothing, flat-market safe)
    up_m = hi.diff()
    dn_m = -lo.diff()
    p_dm = pd.Series(
        np.where((up_m > dn_m) & (up_m > 0.0), up_m, 0.0), index=out.index
    )
    m_dm = pd.Series(
        np.where((dn_m > up_m) & (dn_m > 0.0), dn_m, 0.0), index=out.index
    )
    p_sm = p_dm.ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
    m_sm = m_dm.ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean()
    with np.errstate(divide="ignore", invalid="ignore"):
        p_di = np.where(atr > 0.0, 100.0 * p_sm / atr, 0.0)
        m_di = np.where(atr > 0.0, 100.0 * m_sm / atr, 0.0)
        di_sum = p_di + m_di
        dx = np.where(di_sum > 0.0, 100.0 * np.abs(p_di - m_di) / di_sum, 0.0)
    p_di = np.where(atr.isna(), np.nan, np.clip(p_di, 0.0, 100.0))
    m_di = np.where(atr.isna(), np.nan, np.clip(m_di, 0.0, 100.0))
    dx_s = pd.Series(np.where(atr.isna(), np.nan, dx), index=out.index)
    out["PLUS_DI_14"] = p_di
    out["MINUS_DI_14"] = m_di
    out["ADX_14"] = np.clip(
        dx_s.ewm(alpha=1.0 / 14.0, min_periods=14, adjust=False).mean(),
        0.0, 100.0,
    )

    # Bollinger Bands (20, 2)
    bb_mid = cl.rolling(window=20, min_periods=20).mean()
    bb_std = cl.rolling(window=20, min_periods=20).std(ddof=0)
    out["BB_MIDDLE"] = bb_mid
    out["BB_UPPER"] = bb_mid + 2.0 * bb_std
    out["BB_LOWER"] = bb_mid - 2.0 * bb_std

    # Daily UTC-resetting VWAP (cumulative fallback if no timestamp)
    tp = (hi + lo + cl) / 3.0
    tpv = tp * vol
    if "timestamp" in out.columns:
        day = pd.to_datetime(out["timestamp"], utc=True).dt.floor("D")
        c_tpv = tpv.groupby(day).cumsum()
        c_vol = vol.groupby(day).cumsum()
    else:
        c_tpv, c_vol = tpv.cumsum(), vol.cumsum()
    with np.errstate(divide="ignore", invalid="ignore"):
        out["VWAP"] = np.where(c_vol > 0.0, c_tpv / c_vol, np.nan)

    # Volume Analysis (20-bar SMA & relative ratio)
    v_sma = vol.rolling(window=20, min_periods=20).mean()
    out["VOL_SMA_20"] = v_sma
    with np.errstate(divide="ignore", invalid="ignore"):
        out["VOL_RATIO_20"] = np.where(v_sma > 0.0, vol / v_sma, np.nan)
    return out
