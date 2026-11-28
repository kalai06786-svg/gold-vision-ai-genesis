
import pandas as pd
import numpy as np

class MarketStructureEngine:

    def __init__(self, swing_length=3):
        self.swing_length = swing_length

    def analyze(self, df):

        required = ["Open", "High", "Low", "Close"]

        if any(col not in df.columns for col in required):
            return {"status": "MISSING_OHLC"}

        data = df.copy().reset_index(drop=True)
        n = len(data)
        length = self.swing_length

        if n < (2 * length + 2):
            return {"status": "INSUFFICIENT_DATA"}

        data["SWING_HIGH"] = False
        data["SWING_LOW"] = False
        data["STRUCTURE_EVENT"] = "NONE"

        # Confirmed pivots only.
        # A pivot is recognized after 'length' right-side candles close.
        for i in range(length, n - length):
            high_window = data["High"].iloc[i-length:i+length+1]
            low_window = data["Low"].iloc[i-length:i+length+1]

            if data["High"].iloc[i] == high_window.max():
                if (high_window == data["High"].iloc[i]).sum() == 1:
                    data.loc[i + length, "SWING_HIGH"] = True

            if data["Low"].iloc[i] == low_window.min():
                if (low_window == data["Low"].iloc[i]).sum() == 1:
                    data.loc[i + length, "SWING_LOW"] = True

        last_high = None
        last_low = None
        trend = "UNKNOWN"

        for i in range(n):

            if data.loc[i, "SWING_HIGH"]:
                last_high = data.loc[i - length, "High"]

            if data.loc[i, "SWING_LOW"]:
                last_low = data.loc[i - length, "Low"]

            close = data.loc[i, "Close"]

            if last_high is not None and close > last_high:
                if trend == "BEARISH":
                    data.loc[i, "STRUCTURE_EVENT"] = "BULLISH_CHOCH"
                else:
                    data.loc[i, "STRUCTURE_EVENT"] = "BULLISH_BOS"

                trend = "BULLISH"
                last_high = None

            elif last_low is not None and close < last_low:
                if trend == "BULLISH":
                    data.loc[i, "STRUCTURE_EVENT"] = "BEARISH_CHOCH"
                else:
                    data.loc[i, "STRUCTURE_EVENT"] = "BEARISH_BOS"

                trend = "BEARISH"
                last_low = None

        return {
            "status": "ANALYSIS_COMPLETE",
            "data": data,
            "latest_event": data["STRUCTURE_EVENT"].iloc[-1],
            "trend": trend,
            "swing_highs": int(data["SWING_HIGH"].sum()),
            "swing_lows": int(data["SWING_LOW"].sum())
        }
