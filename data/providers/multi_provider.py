"""Multi-provider candle combiner and price-divergence detector."""

from typing import Dict
import pandas as pd
from data.providers.base import ProviderDataError, STANDARD_COLUMNS

KNOWN_PROVIDERS = ("OANDA", "VANTAGE", "FOREX_COM")


class MultiProviderEngine:
    """Combines standardized feeds and detects abnormal spreads."""

    def __init__(self, max_divergence_pct: float = 0.10):
        if isinstance(max_divergence_pct, bool) or max_divergence_pct <= 0:
            raise ValueError("max_divergence_pct must be > 0")
        self.providers = list(KNOWN_PROVIDERS)
        self.max_divergence_pct = float(max_divergence_pct)

    def combine_feeds(self, feeds: Dict[str, pd.DataFrame]):
        if not isinstance(feeds, dict) or not feeds:
            raise ProviderDataError("feeds must be a non-empty dict")
        frames = []
        for raw_name, df in feeds.items():
            name = str(raw_name).strip().upper()
            if name not in KNOWN_PROVIDERS:
                raise ProviderDataError(f"Unsupported: {raw_name}")
            if df is None:
                continue
            if not isinstance(df, pd.DataFrame):
                raise ProviderDataError(f"{name}: not a DataFrame")
            if df.empty:
                continue
            miss = [c for c in STANDARD_COLUMNS if c not in df.columns]
            if miss:
                raise ProviderDataError(f"{name}: missing {miss}")
            part = df[list(STANDARD_COLUMNS)].copy()
            part["timestamp"] = pd.to_datetime(part["timestamp"], utc=True)
            part["provider"] = name
            frames.append(part)
        if not frames:
            raise ProviderDataError("No non-empty feeds supplied")
        out = pd.concat(frames, ignore_index=True)
        return out.sort_values(
            ["timestamp", "timeframe", "provider"], kind="mergesort"
        ).reset_index(drop=True)

    def compare_providers(self, combined: pd.DataFrame, max_div=None):
        if not isinstance(combined, pd.DataFrame):
            raise ProviderDataError("combined must be a DataFrame")
        miss = [c for c in STANDARD_COLUMNS if c not in combined.columns]
        if miss:
            raise ProviderDataError(f"Missing columns: {miss}")
        lim = self.max_divergence_pct if max_div is None else float(max_div)
        if lim <= 0:
            raise ValueError("max_div must be > 0")
        closed = combined[combined["complete"] == True]
        rows = []
        for (ts, tf), g in closed.groupby(["timestamp", "timeframe"]):
            if g["provider"].nunique() < 2:
                continue
            c = g["Close"].astype(float)
            lo, hi, avg = float(c.min()), float(c.max()), float(c.mean())
            div = ((hi - lo) / avg) * 100.0 if avg > 0 else 0.0
            rows.append({
                "timestamp": ts, "timeframe": tf,
                "provider_count": int(g["provider"].nunique()),
                "providers": sorted(g["provider"].unique().tolist()),
                "min_close": lo, "max_close": hi,
                "spread_abs": round(hi - lo, 6),
                "divergence_pct": round(div, 6),
                "abnormal": bool(div > lim),
            })
        cols = ["timestamp", "timeframe", "provider_count", "providers",
                "min_close", "max_close", "spread_abs",
                "divergence_pct", "abnormal"]
        return pd.DataFrame(rows, columns=cols)
