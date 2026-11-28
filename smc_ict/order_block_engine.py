
import pandas as pd


class OrderBlockEngine:

    def __init__(self, swing_length=3, lookback=10):
        self.swing_length = swing_length
        self.lookback = lookback

    def analyze(self, df):

        required = ["Open", "High", "Low", "Close"]

        if any(c not in df.columns for c in required):
            return {"status": "MISSING_OHLC"}

        length = self.swing_length

        if len(df) < 2 * length + 3:
            return {"status": "INSUFFICIENT_DATA"}

        data = df.copy().reset_index(drop=True)

        flags = [
            "BULLISH_BOS", "BEARISH_BOS",
            "BULLISH_OB", "BEARISH_OB",
            "OB_MITIGATED", "OB_INVALIDATED"
        ]

        for col in flags:
            data[col] = False

        high_levels = []
        low_levels = []
        order_blocks = []

        # Prevent duplicate blocks from the same source candle
        created_block_keys = set()

        def create_block(block_type, created, source):

            key = (block_type, source)

            if key in created_block_keys:
                return False

            top = float(data.loc[source, "High"])
            bottom = float(data.loc[source, "Low"])

            if top <= bottom:
                return False

            created_block_keys.add(key)

            order_blocks.append({
                "id": len(order_blocks) + 1,
                "type": block_type,
                "created": created,
                "source_candle": source,
                "top": top,
                "bottom": bottom,
                "status": "ACTIVE"
            })

            return True

        for i in range(len(data)):

            current_open = float(data.loc[i, "Open"])
            current_high = float(data.loc[i, "High"])
            current_low = float(data.loc[i, "Low"])
            current_close = float(data.loc[i, "Close"])

            previous_close = (
                float(data.loc[i-1, "Close"]) if i > 0 else None
            )

            # Update existing order blocks independently
            for ob in order_blocks:

                if ob["status"] == "INVALIDATED":
                    continue

                if ob["type"] == "BULLISH":

                    if current_close < ob["bottom"]:
                        ob["status"] = "INVALIDATED"
                        data.loc[i, "OB_INVALIDATED"] = True

                    elif (
                        ob["status"] == "ACTIVE"
                        and current_low <= ob["top"]
                    ):
                        ob["status"] = "MITIGATED"
                        data.loc[i, "OB_MITIGATED"] = True

                else:

                    if current_close > ob["top"]:
                        ob["status"] = "INVALIDATED"
                        data.loc[i, "OB_INVALIDATED"] = True

                    elif (
                        ob["status"] == "ACTIVE"
                        and current_high >= ob["bottom"]
                    ):
                        ob["status"] = "MITIGATED"
                        data.loc[i, "OB_MITIGATED"] = True

            # Confirm swing points only after right-side candles close
            pivot_index = i - length

            if pivot_index >= length:

                high_window = data["High"].iloc[
                    pivot_index-length:pivot_index+length+1
                ]

                low_window = data["Low"].iloc[
                    pivot_index-length:pivot_index+length+1
                ]

                pivot_high = float(data.loc[pivot_index, "High"])
                pivot_low = float(data.loc[pivot_index, "Low"])

                if (
                    pivot_high == high_window.max()
                    and (high_window == pivot_high).sum() == 1
                ):
                    high_levels.append({
                        "level": pivot_high,
                        "used": False,
                        "confirmed": i
                    })

                if (
                    pivot_low == low_window.min()
                    and (low_window == pivot_low).sum() == 1
                ):
                    low_levels.append({
                        "level": pivot_low,
                        "used": False,
                        "confirmed": i
                    })

            # Detect close-cross BOS events
            bullish_breaks = [
                p for p in high_levels
                if not p["used"]
                and p["confirmed"] < i
                and previous_close is not None
                and previous_close <= p["level"]
                and current_close > p["level"]
            ]

            bearish_breaks = [
                p for p in low_levels
                if not p["used"]
                and p["confirmed"] < i
                and previous_close is not None
                and previous_close >= p["level"]
                and current_close < p["level"]
            ]

            # Bullish BOS
            if bullish_breaks:

                level = max(
                    bullish_breaks,
                    key=lambda p: p["level"]
                )
                level["used"] = True

                data.loc[i, "BULLISH_BOS"] = True

                start = max(0, i - self.lookback)
                ob_index = None

                for j in range(i - 1, start - 1, -1):
                    if data.loc[j, "Close"] < data.loc[j, "Open"]:
                        ob_index = j
                        break

                if ob_index is not None:
                    if create_block("BULLISH", i, ob_index):
                        data.loc[i, "BULLISH_OB"] = True

            # Bearish BOS
            if bearish_breaks:

                level = min(
                    bearish_breaks,
                    key=lambda p: p["level"]
                )
                level["used"] = True

                data.loc[i, "BEARISH_BOS"] = True

                start = max(0, i - self.lookback)
                ob_index = None

                for j in range(i - 1, start - 1, -1):
                    if data.loc[j, "Close"] > data.loc[j, "Open"]:
                        ob_index = j
                        break

                if ob_index is not None:
                    if create_block("BEARISH", i, ob_index):
                        data.loc[i, "BEARISH_OB"] = True

        return {
            "status": "ANALYSIS_COMPLETE",
            "data": data,
            "order_blocks": order_blocks,
            "total_order_blocks": len(order_blocks),
            "bullish_blocks": sum(
                ob["type"] == "BULLISH" for ob in order_blocks
            ),
            "bearish_blocks": sum(
                ob["type"] == "BEARISH" for ob in order_blocks
            ),
            "active_blocks": sum(
                ob["status"] == "ACTIVE" for ob in order_blocks
            ),
            "mitigated_blocks": sum(
                ob["status"] == "MITIGATED" for ob in order_blocks
            ),
            "invalidated_blocks": sum(
                ob["status"] == "INVALIDATED" for ob in order_blocks
            )
        }
