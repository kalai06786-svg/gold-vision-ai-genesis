"""Unified Technical Indicator Engine and Validator."""

import numpy as np
import pandas as pd
from indicators.trend_momentum import add_trend_momentum
from indicators.volatility_volume import add_volatility_volume

CORE_INDICATORS = (
    "EMA_20", "EMA_50", "EMA_200", "SMA_20", "RSI_14", "MACD",
    "MACD_SIGNAL", "MACD_HIST", "STOCH_K_14", "STOCH_D_3", "ROC_12",
    "ATR_14", "ADX_14", "PLUS_DI_14", "MINUS_DI_14", "BB_UPPER",
    "BB_MIDDLE", "BB_LOWER", "VWAP", "VOL_SMA_20", "VOL_RATIO_20",
)


class IndicatorValidator:
    """Validates indicator bounds, finiteness, and warmup."""

    def validate(self, df: pd.DataFrame):
        issues = []
        if not isinstance(df, pd.DataFrame) or df.empty:
            return {"passed": False, "status": "FAIL",
                    "warmup_complete_50": False, "issues": ["EMPTY"]}
        miss = [c for c in CORE_INDICATORS if c not in df.columns]
        if miss:
            issues.append(f"MISSING:{miss}")
        num = df.select_dtypes(include=[np.number]).to_numpy(float)
        if np.isinf(num).any():
            issues.append("INFINITE_VALUES")
        if "RSI_14" in df.columns:
            r = df["RSI_14"].dropna()
            if ((r < 0.0) | (r > 100.0)).any():
                issues.append("RSI_OUT_OF_RANGE")
        if "ADX_14" in df.columns:
            a = df["ADX_14"].dropna()
            if ((a < 0.0) | (a > 100.0)).any():
                issues.append("ADX_OUT_OF_RANGE")
        if "ATR_14" in df.columns and (df["ATR_14"].dropna() < 0.0).any():
            issues.append("NEGATIVE_ATR")
        if all(c in df.columns for c in ("BB_UPPER", "BB_MIDDLE", "BB_LOWER")):
            b = df[["BB_UPPER", "BB_MIDDLE", "BB_LOWER"]].dropna()
            if ((b["BB_UPPER"] < b["BB_MIDDLE"]) |
                    (b["BB_MIDDLE"] < b["BB_LOWER"])).any():
                issues.append("BB_ORDER_VIOLATED")
        warm = len(df) >= 50 and pd.notna(df["EMA_50"].iloc[-1])
        ok = len(issues) == 0
        return {"passed": ok, "status": "PASS" if ok else "FAIL",
                "warmup_complete_50": bool(warm), "issues": issues}


class TechnicalIndicatorEngine:
    """Computes supporting technical evidence (never forces signals)."""

    def __init__(self):
        self.validator = IndicatorValidator()

    def calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(df, pd.DataFrame) or df.empty:
            raise ValueError("Input must be a non-empty DataFrame")
        for c in ("Open", "High", "Low", "Close", "Volume"):
            if c not in df.columns:
                raise ValueError(f"Missing column: {c}")
            if not np.isfinite(pd.to_numeric(df[c], errors="coerce")).all():
                raise ValueError(f"Invalid value in '{c}'")
        return add_volatility_volume(add_trend_momentum(df))

    def analyze(self, df: pd.DataFrame):
        ind = self.calculate(df)
        val = self.validator.validate(ind)
        last = ind.iloc[-1]
        bias = "NEUTRAL"
        if pd.notna(last["EMA_20"]) and pd.notna(last["EMA_50"]):
            if last["EMA_20"] > last["EMA_50"] and last["RSI_14"] > 50:
                bias = "BULLISH_SUPPORT"
            elif last["EMA_20"] < last["EMA_50"] and last["RSI_14"] < 50:
                bias = "BEARISH_SUPPORT"
        keys = ("EMA_20", "EMA_50", "RSI_14", "MACD_HIST",
                "ATR_14", "ADX_14", "VWAP", "VOL_RATIO_20")
        latest = {k: (None if pd.isna(last[k]) else round(float(last[k]), 4))
                  for k in keys}
        return {"role": "SUPPORTING_EVIDENCE_ONLY", "bias": bias,
                "validation": val, "latest": latest}
