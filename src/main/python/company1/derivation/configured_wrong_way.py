"""Identify configured A-to-B passages in normalized completed person tracks."""

from datetime import UTC, datetime

from company1.derivation.grid import map_track_positions
from company1.statistics.direction import track_heading
from company1.store.event_id import event_id


def detect_configured_wrong_way(record, configuration):
    """Return one event per passage; a new source visit rearms detection."""
    payload = record["payload"]
    if payload["class_type"] != "Human":
        return []
    sources = {(cell["row"], cell["column"]) for cell in configuration["source_cells"]}
    destinations = {
        (cell["row"], cell["column"]) for cell in configuration["destination_cells"]
    }
    mapped = map_track_positions(record, configuration["grid_resolution"])
    direction = track_heading(record)
    attributes = {}
    if direction is not None:
        attributes["heading_degrees"] = round(direction, 1) % 360
    events = []
    source_time = None
    was_destination = False
    for cell, position in zip(mapped, payload["path"]):
        key = cell["row"], cell["column"]
        time = datetime.fromisoformat(cell["t"])
        if key in sources and source_time is None:
            source_time = time
        in_destination = key in destinations
        if (
            in_destination
            and not was_destination
            and source_time is not None
            and time > source_time
        ):
            event_time = time.astimezone(UTC).isoformat(timespec="microseconds")
            event_time = event_time.replace("+00:00", "Z")
            events.append(
                {
                    "event_id": event_id(
                        camera_id=record["camera_id"],
                        object_track_id=payload["track_id"],
                        event_type="wrong_direction",
                        detector="rule",
                        event_time=event_time,
                        schema_version=record["schema_version"],
                        config_version=configuration["version"],
                    ),
                    "camera_id": record["camera_id"],
                    "object_track_id": payload["track_id"],
                    "event_type": "wrong_direction",
                    "detector": "rule",
                    "anomaly": None,
                    "schema_version": record["schema_version"],
                    "event_time": event_time,
                    "bounding_box": position["box"].copy(),
                    "class_type": payload["class_type"],
                    "zone_id": None,
                    "attributes": attributes.copy(),
                    "config_version": configuration["version"],
                }
            )
            source_time = None
        was_destination = in_destination
    return events
