"""No-look-ahead Multi-Timeframe (H1 / M15 / M5) alignment engine."""

import pandas as pd
from smc.orchestrator import SMCOrchestrator

TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}


class MultiTimeframeEngine:
    """Aligns closed H1, M15, and M5 candles without future leakage."""

    def __init__(self):
        self.smc = SMCOrchestrator()

    @staticmethod
    def filter_confirmed(df: pd.DataFrame, tf: str, as_of_close_utc):
        if not isinstance(df, pd.DataFrame) or df.empty:
            return pd.DataFrame()
        if "timestamp" not in df.columns:
            raise ValueError(f"{tf}: missing 'timestamp' column")
        w = df.copy()
        if "complete" in w.columns:
            w = w[w["complete"] == True]
        ts = pd.to_datetime(w["timestamp"], utc=True)
        close_ts = ts + pd.Timedelta(minutes=TF_MIN[tf])
        ref = pd.to_datetime(as_of_close_utc, utc=True)
        return w.loc[close_ts <= ref].reset_index(drop=True)

    @staticmethod
    def _bias(smc_res):
        if not smc_res:
            return "NEUTRAL"
        pipe = smc_res.get("structure_pipeline", {})
        return str(pipe.get("final_direction", "NEUTRAL")).upper()

    def analyze(self, m5_df, m15_df=None, h1_df=None):
        if not isinstance(m5_df, pd.DataFrame) or m5_df.empty:
            raise ValueError("m5_df must be a non-empty DataFrame")
        if "timestamp" not in m5_df.columns:
            raise ValueError("m5_df missing 'timestamp' column")
        has_dev = ("complete" in m5_df.columns and
                   bool((m5_df["complete"] == False).any()))
        m5_closed = (m5_df[m5_df["complete"] == True].reset_index(drop=True)
                     if "complete" in m5_df.columns else m5_df.copy())
        if m5_closed.empty:
            raise ValueError("No confirmed closed M5 candles available")
        as_of = (pd.to_datetime(m5_closed["timestamp"], utc=True).max()
                 + pd.Timedelta(minutes=5))
        m15_c = self.filter_confirmed(m15_df, "M15", as_of) if m15_df is not None else pd.DataFrame()
        h1_c = self.filter_confirmed(h1_df, "H1", as_of) if h1_df is not None else pd.DataFrame()

        r_m5 = self.smc.analyze(m5_closed)
        r_m15 = self.smc.analyze(m15_c) if not m15_c.empty else None
        r_h1 = self.smc.analyze(h1_c) if not h1_c.empty else None
        biases = {"H1": self._bias(r_h1), "M15": self._bias(r_m15),
                  "M5": self._bias(r_m5)}
        vals = {biases["M15"], biases["M5"]}
        if vals == {"BULLISH"}:
            align = "ALIGNED_BULLISH"
        elif vals == {"BEARISH"}:
            align = "ALIGNED_BEARISH"
        elif "BULLISH" in vals and "BEARISH" in vals:
            align = "CONFLICTING"
        else:
            align = "NEUTRAL"
        return {"status": "MTF_COMPLETE", "as_of_utc": as_of.isoformat(),
                "signal_state": "DEVELOPING" if has_dev else "CONFIRMED",
                "biases": biases, "mtf_alignment": align,
                "counts": {"H1": len(h1_c), "M15": len(m15_c), "M5": len(m5_closed)},
                "m5_smc": r_m5, "m15_smc": r_m15, "h1_smc": r_h1}
