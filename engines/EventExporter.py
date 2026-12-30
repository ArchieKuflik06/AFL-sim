"""Serialize generated event tuples to the JSON feed format."""

import json
from enum import Enum
from pathlib import Path


class EventExporter:
    @staticmethod
    def _serialize_value(value):
        if isinstance(value, Enum):
            return value.value
        if hasattr(value, "name"):
            return value.name
        if isinstance(value, dict):
            return {
                key: EventExporter._serialize_value(item)
                for key, item in value.items()
            }
        if isinstance(value, (list, tuple, set)):
            return [EventExporter._serialize_value(item) for item in value]
        return value

    def write_events_json(self, event_data, scaled_event_data, output_path=None):
        if len(event_data) != len(scaled_event_data):
            raise ValueError("event_data and scaled_event_data must have equal lengths")

        output = Path(output_path or "events.json")
        serialized_events = []
        for event, scaled_event in zip(event_data, scaled_event_data):
            event_type, player, _, quarter, team, data = event[:6]
            _, _, scaled_time, _, _, _, original_time = scaled_event
            serialized_events.append({
                "event_type": event_type,
                "player": getattr(player, "name", player),
                "time": scaled_time,
                "scaled_time": scaled_time,
                "quarter": quarter,
                "team": getattr(team, "name", team),
                "data": self._serialize_value(data or {}),
                "original_time": original_time,
            })

        output.write_text(json.dumps(serialized_events, indent=2), encoding="utf-8")
        return output