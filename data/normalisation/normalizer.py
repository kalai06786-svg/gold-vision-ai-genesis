"""Candle normalization and closed/developing separation."""

import numpy as np
import pandas as pd
from data.providers.base import (
    BaseProviderAdapter, ProviderDataError,
    REQUIRED_OHLCV_COLUMNS, STANDARD_COLUMNS,
)

ALIASES = {
    "time": "timestamp", "datetime": "timestamp", "date": "timestamp",
    "open": "Open", "o": "Open", "high": "High", "h": "High",
    "low": "Low", "l": "Low", "close": "Close", "c": "Close",
    "volume": "Volume", "vol": "Volume", "tick_volume": "Volume",
}


class CandleNormalizer:
    """Normalizes raw OHLCV feeds into standard UTC schema."""

    def normalize(self, df, provider, timeframe="M5",
                  instrument="XAUUSD", source_tz="UTC", deduplicate=True):
        tf = BaseProviderAdapter.validate_timeframe(timeframe)
        if not isinstance(df, pd.DataFrame):
            raise ProviderDataError("Input must be a DataFrame")
        if df.empty:
            return pd.DataFrame(columns=list(STANDARD_COLUMNS)), {
                "rows_in": 0, "rows_out": 0, "dups_removed": 0}
        w = df.copy()
        ren = {}
        for c in w.columns:
            lo = str(c).strip().lower()
            if c not in REQUIRED_OHLCV_COLUMNS and lo in ALIASES:
                tgt = ALIASES[lo]
                if tgt not in w.columns and tgt not in ren.values():
                    ren[c] = tgt
        w = w.rename(columns=ren)
        miss = [c for c in REQUIRED_OHLCV_COLUMNS if c not in w.columns]
        if miss:
            raise ProviderDataError(f"Missing columns: {miss}")
        ts = pd.to_datetime(w["timestamp"], errors="coerce")
        if ts.isna().any():
            raise ProviderDataError("Unparseable timestamp detected")
        ts = (ts.dt.tz_localize(source_tz).dt.tz_convert("UTC")
              if ts.dt.tz is None else ts.dt.tz_convert("UTC"))
        w["timestamp"] = ts
        for col in ("Open", "High", "Low", "Close", "Volume"):
            w[col] = pd.to_numeric(w[col], errors="coerce")
            if not np.isfinite(w[col].to_numpy(dtype=float)).all():
                raise ProviderDataError(f"Invalid value in '{col}'")
        if (w[["Open", "High", "Low", "Close"]] <= 0).any().any():
            raise ProviderDataError("Non-positive OHLC price")
        if (w["Volume"] < 0).any():
            raise ProviderDataError("Negative volume")
        hi_ok = w["High"] >= w[["Open", "Close"]].max(axis=1)
        lo_ok = w["Low"] <= w[["Open", "Close"]].min(axis=1)
        if not (hi_ok.all() and lo_ok.all()):
            raise ProviderDataError("OHLC high/low bounds violated")
        n_in = len(w)
        w = w.sort_values("timestamp", kind="mergesort")
        dups = int(w["timestamp"].duplicated().sum())
        if dups > 0 and not deduplicate:
            raise ProviderDataError(f"Duplicate timestamps: {dups}")
        if dups > 0:
            w = w.drop_duplicates(subset=["timestamp"], keep="last")
        w = w.reset_index(drop=True)
        w["provider"] = str(provider).strip().upper()
        w["instrument"] = str(instrument).strip().upper()
        w["timeframe"] = tf
        w["complete"] = (w["complete"].astype(bool)
                         if "complete" in w.columns else True)
        meta = {"rows_in": n_in, "rows_out": len(w),
                "dups_removed": dups, "timezone": "UTC"}
        return w[list(STANDARD_COLUMNS)], meta

    @staticmethod
    def split_closed_and_developing(df):
        if not isinstance(df, pd.DataFrame) or "complete" not in df.columns:
            raise ProviderDataError("DataFrame with 'complete' required")
        return (df[df["complete"] == True].reset_index(drop=True),
                df[df["complete"] == False].reset_index(drop=True))
