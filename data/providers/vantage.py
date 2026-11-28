"""Read-only Vantage market data adapter (CSV file-bridge)."""

from pathlib import Path
from typing import Any, Dict, Union
import pandas as pd

from data.providers.base import (
    BaseProviderAdapter,
    ProviderConnectionError,
    ProviderDataError,
)


class VantageConnector(BaseProviderAdapter):
    """Read-only Vantage XAUUSD candle loader via verified CSV exports.

    Note: Vantage does not provide a standalone public retail REST candle
    API for Colab. Exporting closed candles (e.g., from MT4/MT5/TradingView)
    to CSV is the legitimate read-only integration path.
    """

    def __init__(self, instrument: str = "XAUUSD"):
        super().__init__(provider_name="VANTAGE", instrument=instrument)

    def load_candles(
        self,
        csv_path: Union[str, Path],
        timeframe: str = "M5",
        allow_duplicate_timestamps: bool = False,
    ) -> pd.DataFrame:
        tf = self.validate_timeframe(timeframe)
        path = Path(csv_path)
        if not path.is_file():
            raise ProviderConnectionError(
                f"Vantage CSV file not found: {path}"
            )

        try:
            raw = pd.read_csv(path)
        except Exception as exc:
            raise ProviderDataError(
                f"Failed to read Vantage CSV: {exc}"
            ) from exc

        return self.format_ohlcv_df(
            raw,
            timeframe=tf,
            default_complete=True,
            allow_duplicate_timestamps=allow_duplicate_timestamps,
        )

    def get_status(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "instrument": self.instrument,
            "connection": "FILE_BRIDGE_READ_ONLY",
            "api_limitation": "No public retail REST candle API; uses CSV",
            "live_tested": False,
        }
