"""Read-only FOREX.com market data adapter (CSV file-bridge)."""

from pathlib import Path
from typing import Any, Dict, Union
import pandas as pd

from data.providers.base import (
    BaseProviderAdapter,
    ProviderConnectionError,
    ProviderDataError,
)


class ForexComConnector(BaseProviderAdapter):
    """Read-only FOREX.com XAUUSD candle loader via verified CSV exports.

    Note: FOREX.com's official REST API requires dedicated session
    credentials (username, password, AppKey). Until those credentials
    are configured and tested, CSV export is the safe read-only path.
    """

    def __init__(self, instrument: str = "XAUUSD"):
        super().__init__(provider_name="FOREX_COM", instrument=instrument)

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
                f"FOREX.com CSV file not found: {path}"
            )

        try:
            raw = pd.read_csv(path)
        except Exception as exc:
            raise ProviderDataError(
                f"Failed to read FOREX.com CSV: {exc}"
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
            "api_limitation": "Official REST API needs AppKey + session",
            "live_tested": False,
        }
