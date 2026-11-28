"""Shared contract and safety helpers for all Gold Vision market data providers."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Tuple
import numpy as np
import pandas as pd

SUPPORTED_TIMEFRAMES: Tuple[str, ...] = ("H1", "M15", "M5", "M1")
REQUIRED_OHLCV_COLUMNS: Tuple[str, ...] = ("timestamp", "Open", "High", "Low", "Close", "Volume")
STANDARD_COLUMNS: Tuple[str, ...] = (
    "timestamp", "Open", "High", "Low", "Close", "Volume",
    "provider", "instrument", "timeframe", "complete",
)


class ProviderError(Exception):
    """Base exception for market data provider failures."""


class ProviderAuthError(ProviderError):
    """Raised when credentials are missing, invalid, or unauthorized."""


class ProviderConnectionError(ProviderError):
    """Raised when a provider API or file source cannot be reached."""


class ProviderDataError(ProviderError):
    """Raised when incoming market data is malformed or fails integrity checks."""


class BaseProviderAdapter(ABC):
    """Abstract base class for read-only market data provider adapters."""

    def __init__(self, provider_name: str, instrument: str = "XAUUSD"):
        if not isinstance(provider_name, str) or not provider_name.strip():
            raise ValueError("provider_name must be a non-empty string")
        if not isinstance(instrument, str) or not instrument.strip():
            raise ValueError("instrument must be a non-empty string")
        self.provider = provider_name.strip().upper()
        self.instrument = instrument.strip().upper()

    @staticmethod
    def validate_timeframe(timeframe: str) -> str:
        if not isinstance(timeframe, str):
            raise ValueError(f"Timeframe must be a string, got {type(timeframe).__name__}")
        tf = timeframe.strip().upper()
        if tf not in SUPPORTED_TIMEFRAMES:
            raise ValueError(f"Unsupported timeframe '{timeframe}'. Supported: {SUPPORTED_TIMEFRAMES}")
        return tf

    def format_ohlcv_df(
        self,
        df: pd.DataFrame,
        timeframe: str,
        default_complete: bool = True,
        allow_duplicate_timestamps: bool = False,
    ) -> pd.DataFrame:
        tf = self.validate_timeframe(timeframe)
        if not isinstance(df, pd.DataFrame):
            raise ProviderDataError(f"{self.provider}: expected DataFrame, got {type(df).__name__}")

        missing = [c for c in REQUIRED_OHLCV_COLUMNS if c not in df.columns]
        if missing:
            raise ProviderDataError(f"{self.provider}: missing columns {missing}")

        if df.empty:
            return pd.DataFrame(columns=list(STANDARD_COLUMNS))

        out = df[list(REQUIRED_OHLCV_COLUMNS)].copy()
        out["complete"] = df["complete"].astype(bool) if "complete" in df.columns else bool(default_complete)

        try:
            out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="raise")
        except Exception as exc:
            raise ProviderDataError(f"{self.provider}: invalid timestamps: {exc}") from exc

        if out["timestamp"].isna().any():
            raise ProviderDataError(f"{self.provider}: NaT timestamp detected")

        for col in ("Open", "High", "Low", "Close", "Volume"):
            out[col] = pd.to_numeric(out[col], errors="coerce")
            if not np.isfinite(out[col].to_numpy(dtype=float)).all():
                raise ProviderDataError(f"{self.provider}: NaN or infinite value in '{col}'")

        if (out[["Open", "High", "Low", "Close"]] <= 0).any().any():
            raise ProviderDataError(f"{self.provider}: non-positive OHLC price detected")
        if (out["Volume"] < 0).any():
            raise ProviderDataError(f"{self.provider}: negative volume detected")

        max_oc = out[["Open", "Close"]].max(axis=1)
        min_oc = out[["Open", "Close"]].min(axis=1)
        if (out["High"] < max_oc).any() or (out["Low"] > min_oc).any() or (out["High"] < out["Low"]).any():
            raise ProviderDataError(f"{self.provider}: inconsistent OHLC high/low bounds")

        out = out.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
        if out["timestamp"].duplicated().any():
            if not allow_duplicate_timestamps:
                raise ProviderDataError(f"{self.provider}: duplicate timestamps detected")
            out = out.drop_duplicates(subset=["timestamp"], keep="last").reset_index(drop=True)

        out["provider"] = self.provider
        out["instrument"] = self.instrument
        out["timeframe"] = tf
        return out[list(STANDARD_COLUMNS)]

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """Return safe, credential-free status metadata."""

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(provider={self.provider!r}, instrument={self.instrument!r})"
