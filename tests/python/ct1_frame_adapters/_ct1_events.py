"""Shared part of the synthetic event-returning adapters for #833's tests.

Each adapter builds its own events, with the canonical event_id, from the
frames it gets. Besides what Recorder logs, every process call logs the
returned events as {"call": "events", "events": [...]}, so a test can compare
the published lines with what the adapter built. This module's name starts
with "_", so the runtime does not register it.
"""

from datetime import UTC, datetime

from company1.derivation.frame_detectors._ct1_recorder import Recorder, record
from company1.store.event_id import event_id


def event_time(frame):
    time = datetime.fromisoformat(frame["frame_time"]).astimezone(UTC)
    return time.isoformat(timespec="microseconds").replace("+00:00", "Z")


def humans(frame):
    return [d for d in frame["detections"] if d["class_type"] == "Human"]


def build(
    frame,
    detection,
    event_type,
    detector,
    configuration,
    time=None,
    box=None,
    **fields,
):
    """An event about the detection's track, its box and the frame's time."""
    identity = {
        "camera_id": frame["camera_id"],
        "object_track_id": detection["object_track_id"],
        "event_type": event_type,
        "detector": detector,
        "event_time": time or event_time(frame),
        "schema_version": frame["schema_version"],
        "config_version": configuration["version"],
    }
    event = {
        "event_id": event_id(**identity),
        **identity,
        "class_type": detection["class_type"],
        "bounding_box": dict(box or detection["box"]),
        "anomaly": None,
        "zone_id": None,
        "attributes": {},
    }
    event.update(fields)
    return event


class Emitter(Recorder):
    """A Recorder whose process returns events(frame, configuration)."""

    def process(self, frame, configuration):
        super().process(frame, configuration)
        events = self.events(frame, configuration)
        record(self.label, "events", camera_id=frame["camera_id"], events=events)
        return events

    def events(self, frame, configuration):
        raise NotImplementedError
