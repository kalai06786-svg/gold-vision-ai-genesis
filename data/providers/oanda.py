"""Read-only OANDA v3 REST market data adapter for Gold Vision."""

import os
from typing import Any, Dict, Optional
import pandas as pd
import requests

from data.providers.base import (
    BaseProviderAdapter,
    ProviderAuthError,
    ProviderConnectionError,
    ProviderDataError,
)

OANDA_URLS = {
    "practice": "https://api-fxpractice.oanda.com",
    "live": "https://api-fxtrade.oanda.com",
}


class OANDAConnector(BaseProviderAdapter):
    """Read-only OANDA v3 candles connector (no order execution)."""

    def __init__(
        self,
        environment: str = "practice",
        instrument: str = "XAUUSD",
        api_symbol: str = "XAU_USD",
        token_env_var: str = "OANDA_API_TOKEN",
        timeout: int = 30,
    ):
        super().__init__(provider_name="OANDA", instrument=instrument)
        env = str(environment).strip().lower()
        if env not in OANDA_URLS:
            raise ValueError("environment must be 'practice' or 'live'")
        if not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("timeout must be a positive number")

        self.environment = env
        self.base_url = OANDA_URLS[env]
        self.api_symbol = api_symbol.strip().upper()
        self._token_env_var = token_env_var
        self.timeout = timeout

    def _get_token(self) -> str:
        token = os.environ.get(self._token_env_var, "").strip()
        if not token:
            raise ProviderAuthError(
                f"OANDA token missing in env var '{self._token_env_var}'"
            )
        return token

    def fetch_candles(
        self,
        timeframe: str = "M5",
        count: int = 500,
        include_incomplete: bool = False,
        session: Optional[Any] = None,
    ) -> pd.DataFrame:
        tf = self.validate_timeframe(timeframe)
        if not isinstance(count, int) or isinstance(count, bool):
            raise ValueError("count must be an integer between 1 and 5000")
        if not 1 <= count <= 5000:
            raise ValueError("count must be between 1 and 5000")

        token = self._get_token()
        url = f"{self.base_url}/v3/instruments/{self.api_symbol}/candles"
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
        params = {"granularity": tf, "count": count, "price": "M"}
        http = session if session is not None else requests

        try:
            resp = http.get(
                url, headers=headers, params=params, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise ProviderConnectionError(
                f"OANDA network error ({type(exc).__name__})"
            ) from exc

        if resp.status_code in (401, 403):
            raise ProviderAuthError(
                f"OANDA auth failed (HTTP {resp.status_code})"
            )
        if resp.status_code >= 400:
            raise ProviderConnectionError(
                f"OANDA HTTP error {resp.status_code}"
            )

        try:
            payload = resp.json()
        except ValueError as exc:
            raise ProviderDataError("OANDA returned invalid JSON") from exc

        if not isinstance(payload, dict) or "candles" not in payload:
            raise ProviderDataError("OANDA payload missing 'candles' list")
        if not isinstance(payload["candles"], list):
            raise ProviderDataError("OANDA 'candles' field is not a list")

        records = []
        for item in payload["candles"]:
            if not isinstance(item, dict):
                raise ProviderDataError("Malformed OANDA candle entry")
            is_complete = bool(item.get("complete", False))
            if not include_incomplete and not is_complete:
                continue
            mid = item.get("mid")
            if not isinstance(mid, dict):
                raise ProviderDataError("OANDA candle missing 'mid' OHLC")
            try:
                records.append({
                    "timestamp": item["time"],
                    "Open": float(mid["o"]),
                    "High": float(mid["h"]),
                    "Low": float(mid["l"]),
                    "Close": float(mid["c"]),
                    "Volume": int(item["volume"]),
                    "complete": is_complete,
                })
            except (KeyError, TypeError, ValueError) as exc:
                raise ProviderDataError(
                    f"Malformed OANDA candle fields: {exc}"
                ) from exc

        raw_df = pd.DataFrame(
            records,
            columns=[
                "timestamp", "Open", "High", "Low",
                "Close", "Volume", "complete",
            ],
        )
        return self.format_ohlcv_df(raw_df, timeframe=tf)

    def get_status(self) -> Dict[str, Any]:
        has_token = bool(os.environ.get(self._token_env_var, "").strip())
        return {
            "provider": self.provider,
            "instrument": self.instrument,
            "api_symbol": self.api_symbol,
            "environment": self.environment,
            "connection": "REST_API_READ_ONLY",
            "token_configured": has_token,
            "live_tested": False,
        }
