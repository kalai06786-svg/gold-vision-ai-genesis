
class StructureClassifier:
    def classify(self, break_events):
        required = {
            "event_id", "index", "type",
            "selected_level", "crossed_level_ids"
        }

        if not isinstance(break_events, (list, tuple)):
            return {"status": "INVALID_EVENTS", "events": []}

        seen_ids = set()

        for event in break_events:
            if not isinstance(event, dict):
                return {"status": "INVALID_EVENTS", "events": []}

            if not required.issubset(event):
                return {"status": "INVALID_EVENTS", "events": []}

            event_id = event["event_id"]
            index = event["index"]

            if (
                not isinstance(event_id, int)
                or isinstance(event_id, bool)
                or event_id < 1
                or event_id in seen_ids
            ):
                return {"status": "INVALID_EVENTS", "events": []}

            if (
                not isinstance(index, int)
                or isinstance(index, bool)
                or index < 0
            ):
                return {"status": "INVALID_EVENTS", "events": []}

            if event["type"] not in ("BULLISH", "BEARISH"):
                return {"status": "INVALID_EVENTS", "events": []}

            seen_ids.add(event_id)

        events = sorted(
            break_events,
            key=lambda event: (event["index"], event["event_id"])
        )

        classified = []
        direction = "NEUTRAL"
        previous_type = None

        for event in events:
            item = dict(event)

            if direction == "NEUTRAL":
                item["classification"] = "UNCLASSIFIED"
                if event["type"] == previous_type:
                    direction = event["type"]

            elif event["type"] == direction:
                item["classification"] = "BOS"

            else:
                item["classification"] = "CHoCH"
                direction = event["type"]

            item["direction_after_event"] = direction
            classified.append(item)
            previous_type = event["type"]

        return {
            "status": "CLASSIFICATION_COMPLETE",
            "events": classified,
            "final_direction": direction,
            "bos_count": sum(e["classification"] == "BOS" for e in classified),
            "choch_count": sum(e["classification"] == "CHoCH" for e in classified),
            "unclassified_count": sum(
                e["classification"] == "UNCLASSIFIED" for e in classified
            )
        }
