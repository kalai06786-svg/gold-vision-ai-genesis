"""Recovered Gold Vision structure-classification pipeline."""

def group_structure_events(events):
    required = {
        "event_id", "index", "type",
        "selected_level", "crossed_level_ids"
    }

    seen_ids = set()

    for event in events:
        if not required.issubset(event):
            return {"status": "INVALID_EVENTS", "groups": []}

        event_id = event["event_id"]
        index = event["index"]

        if (
            not isinstance(event_id, int)
            or isinstance(event_id, bool)
            or event_id < 1
            or event_id in seen_ids
        ):
            return {"status": "INVALID_EVENTS", "groups": []}

        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or index < 0
        ):
            return {"status": "INVALID_EVENTS", "groups": []}

        if event["type"] not in ("BULLISH", "BEARISH"):
            return {"status": "INVALID_EVENTS", "groups": []}

        seen_ids.add(event_id)

    grouped = {}

    for event in events:
        index = event["index"]
        grouped.setdefault(index, []).append(dict(event))

    output = []

    for index in sorted(grouped):
        candle_events = sorted(
            grouped[index],
            key=lambda item: item["event_id"]
        )

        directions = {item["type"] for item in candle_events}

        if len(directions) == 1:
            direction = next(iter(directions))
            status = "CONFIRMATION_GROUP"
        else:
            direction = "AMBIGUOUS"
            status = "AMBIGUOUS_GROUP"

        output.append({
            "index": index,
            "status": status,
            "direction": direction,
            "event_ids": [
                item["event_id"] for item in candle_events
            ],
            "selected_levels": [
                item["selected_level"] for item in candle_events
            ],
            "events": candle_events,
            "event_count": len(candle_events)
        })

    return {
        "status": "GROUPING_COMPLETE",
        "groups": output,
        "total_groups": len(output),
        "ambiguous_groups": sum(
            group["status"] == "AMBIGUOUS_GROUP"
            for group in output
        )
    }

def combined_structure_classifier(events):
    # Stage 1: Validate and group events.
    grouped_result = group_structure_events(events)

    if grouped_result["status"] != "GROUPING_COMPLETE":
        return {
            "status": "INVALID_EVENTS",
            "groups": []
        }

    groups = grouped_result["groups"]

    # Stage 2: Classify independent candle groups.
    direction = "NEUTRAL"
    pending_direction = None
    classified_groups = []

    for group in groups:
        item = dict(group)

        if group["status"] == "AMBIGUOUS_GROUP":
            item["classification"] = "AMBIGUOUS"
            item["direction_after_group"] = direction

            # An ambiguous group breaks an unconfirmed sequence.
            if direction == "NEUTRAL":
                pending_direction = None

            classified_groups.append(item)
            continue

        current = group["direction"]

        if direction == "NEUTRAL":
            if pending_direction == current:
                direction = current
                pending_direction = None
                item["classification"] = "DIRECTION_ESTABLISHED"
            else:
                pending_direction = current
                item["classification"] = "UNCLASSIFIED"

        elif current == direction:
            item["classification"] = "BOS"

        else:
            item["classification"] = "CHoCH"
            direction = current

        item["direction_after_group"] = direction
        classified_groups.append(item)

    return {
        "status": "CLASSIFICATION_COMPLETE",
        "groups": classified_groups,
        "final_direction": direction,
        "bos_count": sum(
            g.get("classification") == "BOS"
            for g in classified_groups
        ),
        "choch_count": sum(
            g.get("classification") == "CHoCH"
            for g in classified_groups
        ),
        "ambiguous_count": sum(
            g.get("classification") == "AMBIGUOUS"
            for g in classified_groups
        )
    }
