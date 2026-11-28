
import pandas as pd

class LiquidityDetectionEngine:

    def __init__(self, swing_length=3, tolerance=0.0003, max_age=100):
        self.swing_length = swing_length
        self.tolerance = tolerance
        self.max_age = max_age

    def analyze(self, df):

        required = ["High", "Low", "Close"]

        if any(c not in df.columns for c in required):
            return {"status": "MISSING_OHLC"}

        length = self.swing_length

        if len(df) < 2 * length + 2:
            return {"status": "INSUFFICIENT_DATA"}

        data = df.copy().reset_index(drop=True)

        flags = [
            "SWING_HIGH", "SWING_LOW",
            "EQUAL_HIGH", "EQUAL_LOW",
            "BUY_SIDE_SWEEP", "SELL_SIDE_SWEEP"
        ]

        for col in flags:
            data[col] = False

        high_pools = []
        low_pools = []

        for i in range(len(data)):

            current_high = float(data.loc[i, "High"])
            current_low = float(data.loc[i, "Low"])
            current_close = float(data.loc[i, "Close"])

            high_pools = [
                p for p in high_pools
                if i - p["created"] <= self.max_age and not p["swept"]
            ]

            low_pools = [
                p for p in low_pools
                if i - p["created"] <= self.max_age and not p["swept"]
            ]

            # Sweep previously established liquidity
            for pool in high_pools:
                if current_high > pool["level"] and current_close < pool["level"]:
                    data.loc[i, "BUY_SIDE_SWEEP"] = True
                    pool["swept"] = True

            for pool in low_pools:
                if current_low < pool["level"] and current_close > pool["level"]:
                    data.loc[i, "SELL_SIDE_SWEEP"] = True
                    pool["swept"] = True

            # Confirm a swing only after right-side candles close
            pivot_index = i - length

            if pivot_index < length:
                continue

            window_high = data["High"].iloc[
                pivot_index-length:pivot_index+length+1
            ]

            window_low = data["Low"].iloc[
                pivot_index-length:pivot_index+length+1
            ]

            pivot_high = float(data.loc[pivot_index, "High"])
            pivot_low = float(data.loc[pivot_index, "Low"])

            is_swing_high = (
                pivot_high == window_high.max()
                and (window_high == pivot_high).sum() == 1
            )

            is_swing_low = (
                pivot_low == window_low.min()
                and (window_low == pivot_low).sum() == 1
            )

            if is_swing_high:
                data.loc[i, "SWING_HIGH"] = True

                matching = [
                    p for p in high_pools
                    if not p["swept"]
                    and abs(p["level"] - pivot_high) / p["level"]
                    <= self.tolerance
                ]

                if matching:
                    data.loc[i, "EQUAL_HIGH"] = True
                    pool = matching[0]
                    pool["touches"] += 1
                    pool["level"] = (
                        pool["level"] * (pool["touches"] - 1)
                        + pivot_high
                    ) / pool["touches"]
                else:
                    high_pools.append({
                        "level": pivot_high,
                        "touches": 1,
                        "created": i,
                        "swept": False
                    })

            if is_swing_low:
                data.loc[i, "SWING_LOW"] = True

                matching = [
                    p for p in low_pools
                    if not p["swept"]
                    and abs(p["level"] - pivot_low) / p["level"]
                    <= self.tolerance
                ]

                if matching:
                    data.loc[i, "EQUAL_LOW"] = True
                    pool = matching[0]
                    pool["touches"] += 1
                    pool["level"] = (
                        pool["level"] * (pool["touches"] - 1)
                        + pivot_low
                    ) / pool["touches"]
                else:
                    low_pools.append({
                        "level": pivot_low,
                        "touches": 1,
                        "created": i,
                        "swept": False
                    })

        return {
            "status": "ANALYSIS_COMPLETE",
            "data": data,
            "swing_highs": int(data["SWING_HIGH"].sum()),
            "swing_lows": int(data["SWING_LOW"].sum()),
            "equal_highs": int(data["EQUAL_HIGH"].sum()),
            "equal_lows": int(data["EQUAL_LOW"].sum()),
            "buy_side_sweeps": int(data["BUY_SIDE_SWEEP"].sum()),
            "sell_side_sweeps": int(data["SELL_SIDE_SWEEP"].sum())
        }
