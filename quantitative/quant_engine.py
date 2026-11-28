"""Causal quantitative feature engineering and market-regime classifier."""

import numpy as np
import pandas as pd


class QuantitativeEngine:
    """Computes statistical features, volatility state, and market regime."""

    def __init__(self, window: int = 20):
        if isinstance(window, bool) or window < 10:
            raise ValueError("window must be an integer >= 10")
        self.window = int(window)

    def build_features(self, df: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(df, pd.DataFrame) or df.empty:
            raise ValueError("Input must be a non-empty DataFrame")
        if "Close" not in df.columns:
            raise ValueError("Missing required column: Close")
        cl = pd.to_numeric(df["Close"], errors="coerce").astype(float)
        if not np.isfinite(cl.to_numpy()).all() or (cl <= 0.0).any():
            raise ValueError("Close must contain positive finite numbers")

        w = self.window
        out = pd.DataFrame(index=df.index)
        out["log_ret_1"] = np.log(cl / cl.shift(1))
        out["log_ret_5"] = np.log(cl / cl.shift(5))
        out["log_ret_12"] = np.log(cl / cl.shift(12))

        vol_5 = out["log_ret_1"].rolling(5, min_periods=5).std(ddof=0)
        vol_w = out["log_ret_1"].rolling(w, min_periods=w).std(ddof=0)
        out["vol_5"] = vol_5
        out["vol_20"] = vol_w
        with np.errstate(divide="ignore", invalid="ignore"):
            vr = np.where(vol_w > 0.0, vol_5 / vol_w,
                          np.where(vol_w.notna(), 1.0, np.nan))
        out["vol_ratio"] = vr

        m_w = cl.rolling(w, min_periods=w).mean()
        s_w = cl.rolling(w, min_periods=w).std(ddof=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            zs = np.where(s_w > 0.0, (cl - m_w) / s_w,
                          np.where(s_w.notna(), 0.0, np.nan))
        out["zscore_20"] = zs

        net = (cl - cl.shift(w)).abs()
        path = cl.diff().abs().rolling(w, min_periods=w).sum()
        with np.errstate(divide="ignore", invalid="ignore"):
            er = np.where(path > 0.0, net / path,
                          np.where(path.notna(), 0.0, np.nan))
        out["efficiency_20"] = np.clip(er, 0.0, 1.0)
        return out

    def analyze(self, df: pd.DataFrame):
        feats = self.build_features(df)
        last = feats.iloc[-1]
        if len(df) < self.window + 2 or pd.isna(last["vol_20"]):
            return {"status": "QUANT_COMPLETE",
                    "market_regime": "INSUFFICIENT_DATA",
                    "volatility_regime": "UNKNOWN", "features": {}}
        vr, eff, r12 = (float(last["vol_ratio"]),
                        float(last["efficiency_20"]),
                        float(last["log_ret_12"]))
        v_reg = ("HIGH_VOL" if vr >= 1.5 else
                 "LOW_VOL" if vr <= 0.6 else "NORMAL_VOL")
        if eff >= 0.45 and r12 > 0:
            m_reg = "TRENDING_BULL"
        elif eff >= 0.45 and r12 < 0:
            m_reg = "TRENDING_BEAR"
        elif v_reg == "HIGH_VOL" and eff < 0.30:
            m_reg = "HIGH_VOLATILITY_CHOP"
        else:
            m_reg = "MEAN_REVERTING_RANGE"
        summary = {k: round(float(last[k]), 6) for k in feats.columns
                   if pd.notna(last[k])}
        return {"status": "QUANT_COMPLETE", "market_regime": m_reg,
                "volatility_regime": v_reg, "features": summary}
