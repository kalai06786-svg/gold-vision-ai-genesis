"""Candle freshness checker and unified data safety gate."""

import pandas as pd


class FreshnessEngine:
    """Checks whether the latest closed candle is fresh in UTC."""

    def check(self, df, max_age_minutes=10, reference_time=None):
        if isinstance(max_age_minutes, bool) or max_age_minutes <= 0:
            raise ValueError("max_age_minutes must be > 0")
        if not isinstance(df, pd.DataFrame) or df.empty:
            return {"passed": False, "status": "FAIL",
                    "age_minutes": None, "reason": "NO_CANDLE_DATA"}
        if "timestamp" not in df.columns:
            return {"passed": False, "status": "FAIL",
                    "age_minutes": None, "reason": "TIMESTAMP_MISSING"}
        ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dropna()
        if ts.empty:
            return {"passed": False, "status": "FAIL",
                    "age_minutes": None, "reason": "NO_VALID_TIMESTAMPS"}
        latest = ts.max()
        ref = (pd.Timestamp.now(tz="UTC") if reference_time is None
               else pd.to_datetime(reference_time, utc=True))
        age_min = float((ref - latest).total_seconds() / 60.0)
        if age_min < -1.0:
            return {"passed": False, "status": "FAIL",
                    "latest_timestamp": latest.isoformat(),
                    "age_minutes": round(age_min, 3),
                    "reason": "FUTURE_TIMESTAMP_DETECTED"}
        ok = age_min <= float(max_age_minutes)
        return {"passed": ok, "status": "PASS" if ok else "FAIL",
                "latest_timestamp": latest.isoformat(),
                "age_minutes": round(age_min, 3),
                "reason": "FRESH" if ok else "STALE_DATA"}


class DataSafetyController:
    """Combines quality, freshness, and provider divergence into a gate."""

    def evaluate(self, quality_report, freshness_report, divergence_df=None):
        reasons = []
        if not isinstance(quality_report, dict) or not quality_report.get("passed"):
            reasons.append("QUALITY_CHECK_FAILED")
        if not isinstance(freshness_report, dict) or not freshness_report.get("passed"):
            reasons.append("FRESHNESS_CHECK_FAILED")
        if divergence_df is not None:
            if not isinstance(divergence_df, pd.DataFrame):
                reasons.append("INVALID_DIVERGENCE_INPUT")
            elif "abnormal" in divergence_df.columns and divergence_df["abnormal"].any():
                reasons.append("ABNORMAL_PROVIDER_DIVERGENCE")
        safe = len(reasons) == 0
        return {
            "allow_analysis": safe,
            "status": "SAFE" if safe else "BLOCKED",
            "reasons": reasons,
        }
