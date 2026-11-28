"""Objective, testable ICT analysis engine (no subjective certainty)."""

import numpy as np
import pandas as pd


class ICTEngine:
    """Evaluates dealing range, premium/discount, displacement & sessions."""

    def __init__(self, range_lookback=20, disp_mult=1.8):
        if isinstance(range_lookback, bool) or range_lookback < 5:
            raise ValueError("range_lookback must be >= 5")
        if isinstance(disp_mult, bool) or disp_mult <= 1.0:
            raise ValueError("disp_mult must be > 1.0")
        self.range_lookback = int(range_lookback)
        self.disp_mult = float(disp_mult)

    @staticmethod
    def classify_session(ts_utc):
        h = int(pd.to_datetime(ts_utc, utc=True).hour)
        if 0 <= h < 5:
            return "ASIAN", False
        if 7 <= h < 10:
            return "LONDON_KZ", True
        if 12 <= h < 15:
            return "NEW_YORK_KZ", True
        if 15 <= h < 17:
            return "LONDON_CLOSE", True
        return "OFF_SESSION", False

    def analyze(self, df: pd.DataFrame, smc_bundle=None):
        if not isinstance(df, pd.DataFrame) or df.empty:
            raise ValueError("Input must be a non-empty DataFrame")
        for c in ("Open", "High", "Low", "Close"):
            if c not in df.columns:
                raise ValueError(f"Missing column: {c}")
            if not np.isfinite(pd.to_numeric(df[c], errors="coerce")).all():
                raise ValueError(f"Invalid value in '{c}'")

        w = df.tail(self.range_lookback).reset_index(drop=True)
        hi, lo = float(w["High"].max()), float(w["Low"].min())
        eq = (hi + lo) / 2.0
        last = w.iloc[-1]
        close = float(last["Close"])
        pos = 0.5 if hi <= lo else (close - lo) / (hi - lo)
        zone = ("DISCOUNT" if pos < 0.48 else
                "PREMIUM" if pos > 0.52 else "EQUILIBRIUM")

        bodies = (w["Close"] - w["Open"]).abs().astype(float)
        avg_b = float(bodies.iloc[:-1].mean()) if len(bodies) > 1 else 0.0
        cur_b = float(bodies.iloc[-1])
        disp = "NONE"
        if avg_b > 0 and cur_b >= avg_b * self.disp_mult:
            disp = ("BULLISH_DISPLACEMENT" if close > float(last["Open"])
                    else "BEARISH_DISPLACEMENT")

        sess, in_kz = ("UNKNOWN", False)
        if "timestamp" in w.columns:
            sess, in_kz = self.classify_session(last["timestamp"])

        judas = "NONE"
        if in_kz and len(w) >= 6:
            p_hi = float(w["High"].iloc[:-1].max())
            p_lo = float(w["Low"].iloc[:-1].min())
            if float(last["Low"]) < p_lo and close > p_lo:
                judas = "BULLISH_JUDAS_HEURISTIC"
            elif float(last["High"]) > p_hi and close < p_hi:
                judas = "BEARISH_JUDAS_HEURISTIC"

        return {
            "status": "ICT_COMPLETE",
            "dealing_range": {"low": round(lo, 4), "high": round(hi, 4),
                              "equilibrium": round(eq, 4)},
            "position_pct": round(pos, 4), "zone": zone,
            "displacement": disp, "session": sess, "in_kill_zone": in_kz,
            "judas_swing": judas, "judas_objectivity": "HEURISTIC_RULE",
            "has_smc_context": isinstance(smc_bundle, dict),
        }
