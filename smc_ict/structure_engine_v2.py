
import pandas as pd
import numpy as np


class StructureEngineV2:

    def __init__(self, swing_length=3):
        if (
            isinstance(swing_length, bool)
            or not isinstance(swing_length, int)
            or swing_length < 1
        ):
            raise ValueError("swing_length must be a positive integer")

        self.swing_length = swing_length

    def analyze(self, df):

        required = ["Open", "High", "Low", "Close"]

        if any(c not in df.columns for c in required):
            return {"status": "MISSING_OHLC"}

        if len(df) < 2 * self.swing_length + 3:
            return {"status": "INSUFFICIENT_DATA"}

        data = df.copy().reset_index(drop=True)

        for col in required:
            data[col] = pd.to_numeric(data[col], errors="coerce")

        values = data[required].to_numpy(dtype=float)

        if not np.isfinite(values).all():
            return {"status": "INVALID_OHLC"}

        if (data[required] <= 0).any().any():
            return {"status": "INVALID_OHLC"}

        if not (data["High"] >= data["Low"]).all():
            return {"status": "INVALID_OHLC"}

        if (
            (data["High"] < data[["Open", "Close"]].max(axis=1)).any()
            or
            (data["Low"] > data[["Open", "Close"]].min(axis=1)).any()
        ):
            return {"status": "INVALID_OHLC"}

        length = self.swing_length

        data["SWING_HIGH_CONFIRMED"] = False
        data["SWING_LOW_CONFIRMED"] = False
        data["BULLISH_BREAK"] = False
        data["BEARISH_BREAK"] = False

        high_levels = []
        low_levels = []
        break_events = []

        next_level_id = 1
        next_event_id = 1

        for i in range(len(data)):

            current_close = float(data.loc[i, "Close"])

            previous_close = (
                float(data.loc[i - 1, "Close"])
                if i > 0 else None
            )

            # Confirm pivots only after right-side candles close.
            pivot_index = i - length

            if pivot_index >= length:

                high_window = data["High"].iloc[
                    pivot_index - length:pivot_index + length + 1
                ]

                low_window = data["Low"].iloc[
                    pivot_index - length:pivot_index + length + 1
                ]

                pivot_high = float(data.loc[pivot_index, "High"])
                pivot_low = float(data.loc[pivot_index, "Low"])

                if (
                    pivot_high == high_window.max()
                    and (high_window == pivot_high).sum() == 1
                ):
                    high_levels.append({
                        "id": next_level_id,
                        "type": "SWING_HIGH",
                        "level": pivot_high,
                        "pivot_index": pivot_index,
                        "confirmed_index": i,
                        "status": "ACTIVE",
                        "broken_index": None
                    })

                    next_level_id += 1
                    data.loc[i, "SWING_HIGH_CONFIRMED"] = True

                if (
                    pivot_low == low_window.min()
                    and (low_window == pivot_low).sum() == 1
                ):
                    low_levels.append({
                        "id": next_level_id,
                        "type": "SWING_LOW",
                        "level": pivot_low,
                        "pivot_index": pivot_index,
                        "confirmed_index": i,
                        "status": "ACTIVE",
                        "broken_index": None
                    })

                    next_level_id += 1
                    data.loc[i, "SWING_LOW_CONFIRMED"] = True

            if previous_close is None:
                continue

            # Find every active level crossed by this candle close.
            bullish_breaks = [
                p for p in high_levels
                if p["status"] == "ACTIVE"
                and p["confirmed_index"] < i
                and previous_close <= p["level"]
                and current_close > p["level"]
            ]

            bearish_breaks = [
                p for p in low_levels
                if p["status"] == "ACTIVE"
                and p["confirmed_index"] < i
                and previous_close >= p["level"]
                and current_close < p["level"]
            ]

            # One grouped bullish event; consume every crossed level.
            if bullish_breaks:

                selected = max(
                    bullish_breaks,
                    key=lambda p: p["level"]
                )

                for level in bullish_breaks:
                    level["status"] = "BROKEN"
                    level["broken_index"] = i

                data.loc[i, "BULLISH_BREAK"] = True

                break_events.append({
                    "event_id": next_event_id,
                    "index": i,
                    "type": "BULLISH",
                    "selected_level": selected["level"],
                    "crossed_level_ids": [
                        p["id"] for p in bullish_breaks
                    ],
                    "crossed_levels": [
                        p["level"] for p in bullish_breaks
                    ],
                    "crossed_count": len(bullish_breaks)
                })

                next_event_id += 1

            # One grouped bearish event; consume every crossed level.
            if bearish_breaks:

                selected = min(
                    bearish_breaks,
                    key=lambda p: p["level"]
                )

                for level in bearish_breaks:
                    level["status"] = "BROKEN"
                    level["broken_index"] = i

                data.loc[i, "BEARISH_BREAK"] = True

                break_events.append({
                    "event_id": next_event_id,
                    "index": i,
                    "type": "BEARISH",
                    "selected_level": selected["level"],
                    "crossed_level_ids": [
                        p["id"] for p in bearish_breaks
                    ],
                    "crossed_levels": [
                        p["level"] for p in bearish_breaks
                    ],
                    "crossed_count": len(bearish_breaks)
                })

                next_event_id += 1

        all_levels = high_levels + low_levels

        return {
            "status": "ANALYSIS_COMPLETE",
            "data": data,
            "swing_levels": all_levels,
            "break_events": break_events,
            "total_swing_levels": len(all_levels),
            "active_levels": sum(
                p["status"] == "ACTIVE" for p in all_levels
            ),
            "broken_levels": sum(
                p["status"] == "BROKEN" for p in all_levels
            ),
            "bullish_events": sum(
                e["type"] == "BULLISH" for e in break_events
            ),
            "bearish_events": sum(
                e["type"] == "BEARISH" for e in break_events
            )
        }
