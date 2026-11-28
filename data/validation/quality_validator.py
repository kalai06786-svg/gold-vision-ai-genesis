"""Candle data-quality and gap inspection engine."""

import numpy as np
import pandas as pd
from data.providers.base import REQUIRED_OHLCV_COLUMNS

TF_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}


class CandleQualityValidator:
    """Validates OHLCV integrity, ordering, and intraday candle gaps."""

    def __init__(self, min_candles: int = 1, max_intraday_gaps: int = 0):
        if isinstance(min_candles, bool) or min_candles < 1:
            raise ValueError("min_candles must be >= 1")
        if isinstance(max_intraday_gaps, bool) or max_intraday_gaps < 0:
            raise ValueError("max_intraday_gaps must be >= 0")
        self.min_candles = int(min_candles)
        self.max_intraday_gaps = int(max_intraday_gaps)

    def inspect(self, df, timeframe="M5", session_break_minutes=60):
        tf = str(timeframe).strip().upper()
        if tf not in TF_MINUTES:
            raise ValueError(f"Unsupported timeframe: {timeframe}")
        step = TF_MINUTES[tf]
        issues = []
        if not isinstance(df, pd.DataFrame) or df.empty:
            return {"passed": False, "status": "FAIL", "timeframe": tf,
                    "candle_count": 0, "missing_intraday_gaps": 0,
                    "session_breaks": 0, "issues": ["EMPTY_DATAFRAME"]}
        miss = [c for c in REQUIRED_OHLCV_COLUMNS if c not in df.columns]
        if miss:
            return {"passed": False, "status": "FAIL", "timeframe": tf,
                    "candle_count": len(df), "missing_intraday_gaps": 0,
                    "session_breaks": 0, "issues": [f"MISSING:{miss}"]}
        if len(df) < self.min_candles:
            issues.append(f"TOO_FEW_CANDLES:{len(df)}<{self.min_candles}")
        ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        if ts.isna().any():
            issues.append("INVALID_TIMESTAMPS")
        else:
            if not ts.is_monotonic_increasing:
                issues.append("UNSORTED_TIMESTAMPS")
            if ts.duplicated().any():
                issues.append("DUPLICATE_TIMESTAMPS")
        for col in ("Open", "High", "Low", "Close", "Volume"):
            vals = pd.to_numeric(df[col], errors="coerce").to_numpy(float)
            if not np.isfinite(vals).all():
                issues.append(f"NON_FINITE_{col.upper()}")
        if not any(i.startswith("NON_FINITE_") for i in issues):
            o, h, l, c, v = (df[k].astype(float) for k in (
                "Open", "High", "Low", "Close", "Volume"))
            if ((o <= 0) | (h <= 0) | (l <= 0) | (c <= 0)).any():
                issues.append("NON_POSITIVE_PRICE")
            if (v < 0).any():
                issues.append("NEGATIVE_VOLUME")
            if (h < np.maximum(o, c)).any() or (l > np.minimum(o, c)).any():
                issues.append("INVALID_OHLC_BOUNDS")
        gaps, breaks = 0, 0
        if not ts.isna().any() and len(ts) > 1 and ts.is_monotonic_increasing:
            diffs = ts.diff().dt.total_seconds().iloc[1:] / 60.0
            for d in diffs:
                if d > step:
                    if d >= max(session_break_minutes, step * 4):
                        breaks += 1
                    else:
                        gaps += int(round(d / step)) - 1
            if gaps > self.max_intraday_gaps:
                issues.append(f"INTRADAY_GAPS:{gaps}")
        ok = len(issues) == 0
        return {"passed": ok, "status": "PASS" if ok else "FAIL",
                "timeframe": tf, "candle_count": len(df),
                "missing_intraday_gaps": gaps,
                "session_breaks": breaks, "issues": issues}
