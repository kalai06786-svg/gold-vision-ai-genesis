import math
import numpy as np

class ConfluenceEngine:
    """
    First isolated SMC/ICT confluence candidate.

    This is a rule-based research module, not a validated
    predictive or profitable trading system.
    """

    def __init__(
        self,
        structure_max_age=12,
        liquidity_max_age=6,
        fvg_max_age=24,
        order_block_max_age=24,
        minimum_score=5,
        minimum_margin=3,
        minimum_confirmations=2
    ):
        age_settings = {
            "structure_max_age": structure_max_age,
            "liquidity_max_age": liquidity_max_age,
            "fvg_max_age": fvg_max_age,
            "order_block_max_age": order_block_max_age
        }

        for name, value in age_settings.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < 0
            ):
                raise ValueError(
                    f"{name} must be a non-negative integer"
                )

        score_settings = {
            "minimum_score": minimum_score,
            "minimum_margin": minimum_margin
        }

        for name, value in score_settings.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                or value < 0
            ):
                raise ValueError(
                    f"{name} must be a finite non-negative number"
                )

        if (
            isinstance(minimum_confirmations, bool)
            or not isinstance(minimum_confirmations, int)
            or not 0 <= minimum_confirmations <= 3
        ):
            raise ValueError(
                "minimum_confirmations must be an integer from 0 to 3"
            )

        self.structure_max_age = structure_max_age
        self.liquidity_max_age = liquidity_max_age
        self.fvg_max_age = fvg_max_age
        self.order_block_max_age = order_block_max_age
        self.minimum_score = minimum_score
        self.minimum_margin = minimum_margin
        self.minimum_confirmations = minimum_confirmations

    @staticmethod
    def _direction(value):
        if value in ("BULLISH", "BEARISH"):
            return value
        if isinstance(value, str):
            if value.startswith("BULLISH"):
                return "BULLISH"
            if value.startswith("BEARISH"):
                return "BEARISH"
        return None

    @staticmethod
    def _intersects(high, low, top, bottom):
        return low <= top and high >= bottom

    def _structure_evidence(self, results, latest_index):
        from smc_ict.structure_classifier_pipeline import (
            combined_structure_classifier
        )
    
        raw_events = results["Structure"]["break_events"]
        classified = combined_structure_classifier(raw_events)
    
        if classified.get("status") != "CLASSIFICATION_COMPLETE":
            return {
                "direction": None,
                "weight": 0,
                "status": "INVALID_COMBINED_STRUCTURE",
                "details": []
            }
    
        fresh_groups = [
            group for group in classified["groups"]
            if (
                0 <= group["index"] <= latest_index
                and latest_index - group["index"] <= self.structure_max_age
            )
        ]
    
        if not fresh_groups:
            return {
                "direction": None,
                "weight": 0,
                "status": "NO_FRESH_STRUCTURE",
                "details": []
            }
    
        latest_group = max(
            fresh_groups,
            key=lambda group: group["index"]
        )
    
        if latest_group.get("classification") == "AMBIGUOUS":
            return {
                "direction": None,
                "weight": 0,
                "status": "LATEST_STRUCTURE_AMBIGUOUS",
                "details": {
                    "latest_group": latest_group
                }
            }

        direction = latest_group.get("direction_after_group")
    
        if direction not in ("BULLISH", "BEARISH"):
            return {
                "direction": None,
                "weight": 0,
                "status": "NO_CONFIRMED_STRUCTURE_DIRECTION",
                "details": {
                    "latest_group": latest_group
                }
            }
    
        market_data = results["Market Structure"]["data"]
        market_events = []
    
        for index, row in market_data.iterrows():
            if index > latest_index:
                continue
    
            event = row["STRUCTURE_EVENT"]
            market_direction = self._direction(event)
    
            if market_direction:
                market_events.append({
                    "index": int(index),
                    "direction": market_direction,
                    "event": event
                })
    
        same_candle_market = [
            event for event in market_events
            if event["index"] == latest_group["index"]
        ]
    
        if any(
            event["direction"] != direction
            for event in same_candle_market
        ):
            return {
                "direction": None,
                "weight": 0,
                "status": "STRUCTURE_CROSSCHECK_CONFLICT",
                "details": {
                    "combined_group": latest_group,
                    "market_structure": same_candle_market
                }
            }
    
        return {
            "direction": direction,
            "weight": 3,
            "status": "FRESH_COMBINED_STRUCTURE",
            "details": {
                "combined_group": latest_group,
                "market_structure_crosscheck": same_candle_market
            }
        }

    def _liquidity_evidence(self, results, latest_index):
        frame = results["Liquidity"]["data"]
        start = max(0, latest_index - self.liquidity_max_age)
    
        sweeps = []
    
        for index in range(start, latest_index + 1):
            row = frame.iloc[index]
    
            buy_value = row["BUY_SIDE_SWEEP"]
            sell_value = row["SELL_SIDE_SWEEP"]

            if not isinstance(buy_value, (bool, np.bool_)):
                raise ValueError(
                    f"Invalid BUY_SIDE_SWEEP at row {index}"
                )

            if not isinstance(sell_value, (bool, np.bool_)):
                raise ValueError(
                    f"Invalid SELL_SIDE_SWEEP at row {index}"
                )

            buy = bool(buy_value)
            sell = bool(sell_value)
    
            if buy or sell:
                sweeps.append({
                    "index": index,
                    "buy_side_sweep": buy,
                    "sell_side_sweep": sell
                })
    
        if not sweeps:
            return {
                "direction": None,
                "weight": 0,
                "status": "NO_FRESH_SWEEP",
                "details": []
            }
    
        newest_index = max(item["index"] for item in sweeps)
    
        newest = [
            item for item in sweeps
            if item["index"] == newest_index
        ]
    
        latest_buy = any(
            item["buy_side_sweep"] for item in newest
        )
        latest_sell = any(
            item["sell_side_sweep"] for item in newest
        )
    
        details = {
            "latest_sweep_index": newest_index,
            "latest_sweeps": newest,
            "sweep_history": sweeps
        }
    
        if latest_buy and latest_sell:
            return {
                "direction": None,
                "weight": 0,
                "status": "LIQUIDITY_CONFLICT",
                "details": details
            }
    
        if latest_sell:
            return {
                "direction": "BULLISH",
                "weight": 2,
                "status": "LATEST_SELL_SIDE_SWEEP",
                "details": details
            }
    
        return {
            "direction": "BEARISH",
            "weight": 2,
            "status": "LATEST_BUY_SIDE_SWEEP",
            "details": details
        }

    def _zone_evidence(
        self, records, latest_index, high, low,
        max_age, valid_statuses, category
    ):
        eligible = []

        for record in records:
            created = record["created"]
            age = latest_index - created

            if age < 1 or age > max_age:
                continue

            if record["status"] not in valid_statuses:
                continue

            if not self._intersects(
                high, low, record["top"], record["bottom"]
            ):
                continue

            direction = self._direction(record["type"])

            if direction:
                eligible.append({
                    "id": record["id"],
                    "direction": direction,
                    "age": age,
                    "status": record["status"],
                    "top": record["top"],
                    "bottom": record["bottom"]
                })

        directions = {item["direction"] for item in eligible}

        if len(directions) > 1:
            return {
                "direction": None,
                "weight": 0,
                "status": category + "_CONFLICT",
                "details": eligible
            }

        if len(directions) == 1:
            direction = directions.pop()
            return {
                "direction": direction,
                "weight": 1,
                "status": category + "_INTERACTION",
                "details": eligible
            }

        return {
            "direction": None,
            "weight": 0,
            "status": "NO_ELIGIBLE_" + category,
            "details": []
        }

    def analyze(self, results):
        required = [
            "Structure", "Market Structure",
            "Liquidity", "FVG", "Order Block"
        ]

        if not isinstance(results, dict):
            return {"status": "INVALID_INPUT"}

        if any(name not in results for name in required):
            return {"status": "MISSING_ENGINE_RESULT"}

        for name in required:
            if not isinstance(results[name], dict):
                return {"status": "INVALID_ENGINE_DATA"}

            if results[name].get("status") != "ANALYSIS_COMPLETE":
                return {"status": "INVALID_ENGINE_DATA"}

        try:
            structure_frame = results["Structure"]["data"]
            market_frame = results["Market Structure"]["data"]
            liquidity_frame = results["Liquidity"]["data"]
            ob_frame = results["Order Block"]["data"]

            frames = [
                structure_frame, market_frame,
                liquidity_frame, ob_frame
            ]

            if any(len(frame) == 0 for frame in frames):
                return {"status": "EMPTY_DATA"}

            reference_timestamps = list(structure_frame["timestamp"])

            if any(
                list(frame["timestamp"]) != reference_timestamps
                for frame in frames[1:]
            ):
                return {"status": "TIMESTAMP_MISMATCH"}

            latest_index = len(structure_frame) - 1

            latest = structure_frame.iloc[-1]
            high = float(latest["High"])
            low = float(latest["Low"])
            open_price = float(latest["Open"])
            close_price = float(latest["Close"])

            if not (
                all(map(
                    lambda x: x == x and abs(x) != float("inf"),
                    [high, low, open_price, close_price]
                ))
                and high >= low
                and high >= max(open_price, close_price)
                and low <= min(open_price, close_price)
            ):
                return {"status": "INVALID_LATEST_CANDLE"}

            structure_evidence = self._structure_evidence(
                results, latest_index
            )

            liquidity_evidence = self._liquidity_evidence(
                results, latest_index
            )

            fvg_evidence = self._zone_evidence(
                results["FVG"]["gaps"],
                latest_index, high, low,
                self.fvg_max_age,
                ("UNTOUCHED", "PARTIAL"),
                "FVG"
            )

            ob_evidence = self._zone_evidence(
                results["Order Block"]["order_blocks"],
                latest_index, high, low,
                self.order_block_max_age,
                ("ACTIVE", "MITIGATED"),
                "ORDER_BLOCK"
            )

            candle_direction = (
                "BULLISH" if close_price > open_price
                else "BEARISH" if close_price < open_price
                else None
            )

            candle_evidence = {
                "direction": candle_direction,
                "weight": 1 if candle_direction else 0,
                "status": (
                    "BULLISH_CANDLE" if candle_direction == "BULLISH"
                    else "BEARISH_CANDLE" if candle_direction == "BEARISH"
                    else "DOJI"
                ),
                "details": []
            }

            evidence = {
                "structure": structure_evidence,
                "liquidity": liquidity_evidence,
                "fvg": fvg_evidence,
                "order_block": ob_evidence,
                "candle": candle_evidence
            }

            scores = {"BULLISH": 0, "BEARISH": 0}
            confirmations = {"BULLISH": 0, "BEARISH": 0}

            for category, item in evidence.items():
                direction = item["direction"]

                if direction in scores:
                    scores[direction] += item["weight"]

                    if category in (
                        "liquidity", "fvg", "order_block"
                    ):
                        confirmations[direction] += 1

            anchor = structure_evidence["direction"]
            signal = "WAIT"
            reason = "INSUFFICIENT_CONFLUENCE"

            if anchor is None:
                reason = "NO_UNAMBIGUOUS_FRESH_STRUCTURE"

            elif confirmations[anchor] < self.minimum_confirmations:
                reason = "INSUFFICIENT_INDEPENDENT_CONFIRMATIONS"

            elif scores[anchor] < self.minimum_score:
                reason = "MINIMUM_SCORE_NOT_REACHED"

            elif (
                scores[anchor] - scores[
                    "BEARISH" if anchor == "BULLISH" else "BULLISH"
                ] < self.minimum_margin
            ):
                reason = "DIRECTIONAL_CONFLICT"

            else:
                signal = "BUY" if anchor == "BULLISH" else "SELL"
                reason = "CONFLUENCE_RULES_SATISFIED"

            return {
                "status": "ANALYSIS_COMPLETE",
                "signal": signal,
                "reason": reason,
                "latest_index": latest_index,
                "timestamp": latest["timestamp"],
                "structure_direction": anchor,
                "scores": scores,
                "independent_confirmations": confirmations,
                "evidence": evidence
            }

        except (KeyError, TypeError, ValueError, IndexError) as error:
            return {
                "status": "INVALID_ENGINE_DATA",
                "error": str(error)
            }
