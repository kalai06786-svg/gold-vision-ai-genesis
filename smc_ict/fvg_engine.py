
import pandas as pd

class FairValueGapEngine:

    def __init__(self, min_gap=0.5, max_age=100):
        self.min_gap = min_gap
        self.max_age = max_age

    def analyze(self, df):

        required = ["High", "Low", "Close"]

        if any(c not in df.columns for c in required):
            return {"status": "MISSING_OHLC"}

        if len(df) < 3:
            return {"status": "INSUFFICIENT_DATA"}

        data = df.copy().reset_index(drop=True)

        gaps = []
        events = []

        for i in range(len(data)):

            current_high = float(data.loc[i, "High"])
            current_low = float(data.loc[i, "Low"])

            for gap in gaps:

                if gap["status"] in ["FULL", "EXPIRED"]:
                    continue

                if i - gap["created"] > self.max_age:
                    gap["status"] = "EXPIRED"
                    events.append({
                        "candle": i,
                        "gap_id": gap["id"],
                        "status": "EXPIRED"
                    })
                    continue

                if gap["type"] == "BULLISH":
                    penetration = gap["top"] - current_low
                else:
                    penetration = current_high - gap["bottom"]

                penetration = max(
                    0.0,
                    min(gap["size"], penetration)
                )

                current_percent = penetration / gap["size"] * 100

                # Preserve deepest penetration
                gap["mitigation_percent"] = max(
                    gap["mitigation_percent"],
                    current_percent
                )

                percentage = gap["mitigation_percent"]

                if percentage >= 100:
                    new_status = "FULL"
                elif percentage > 0:
                    new_status = "PARTIAL"
                else:
                    new_status = "UNTOUCHED"

                if new_status != gap["status"]:
                    gap["status"] = new_status

                    events.append({
                        "candle": i,
                        "gap_id": gap["id"],
                        "type": gap["type"],
                        "status": new_status,
                        "mitigation_percent": round(percentage, 2)
                    })

            if i < 2:
                continue

            first_high = float(data.loc[i-2, "High"])
            first_low = float(data.loc[i-2, "Low"])

            bullish_size = current_low - first_high
            bearish_size = first_low - current_high

            if bullish_size > self.min_gap:

                gaps.append({
                    "id": len(gaps) + 1,
                    "type": "BULLISH",
                    "top": current_low,
                    "bottom": first_high,
                    "size": bullish_size,
                    "created": i,
                    "status": "UNTOUCHED",
                    "mitigation_percent": 0.0
                })

            elif bearish_size > self.min_gap:

                gaps.append({
                    "id": len(gaps) + 1,
                    "type": "BEARISH",
                    "top": first_low,
                    "bottom": current_high,
                    "size": bearish_size,
                    "created": i,
                    "status": "UNTOUCHED",
                    "mitigation_percent": 0.0
                })

        return {
            "status": "ANALYSIS_COMPLETE",
            "gaps": gaps,
            "events": events,
            "total_gaps": len(gaps),
            "bullish_gaps": sum(g["type"] == "BULLISH" for g in gaps),
            "bearish_gaps": sum(g["type"] == "BEARISH" for g in gaps),
            "untouched": sum(g["status"] == "UNTOUCHED" for g in gaps),
            "partial": sum(g["status"] == "PARTIAL" for g in gaps),
            "full": sum(g["status"] == "FULL" for g in gaps),
            "expired": sum(g["status"] == "EXPIRED" for g in gaps)
        }
