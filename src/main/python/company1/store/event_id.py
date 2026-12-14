"""The canonical micro_event id, shared by every detector (data model 01,
section 9.3). The event store tracks events by this id, so a detector that
computes it any other way breaks reloads and clip reuse.

    from company1.store.event_id import event_id
    event_id(camera_id=1, object_track_id=..., event_type="wrong_direction",
             detector="rule", event_time="2026-09-24T17:32:26.234426Z",
             schema_version=1, config_version="...", related_track_id=None)

related_track_id may be left out or None, preserving every existing id.
Otherwise it must be larger than object_track_id as lowercase strings, and
|<related_track_id> is appended to the hashed string. Empty or wrongly ordered
track ids raise ValueError. A related_track_id without an object_track_id
(a camera-level event) also raises ValueError.

object_track_id, zone_id and baseline_id may be left out or None: a missing
object_track_id is a camera-level event (FR-204, FR-212, ADR 0022 decision 5)
and hashes as an empty string, like a missing zone_id or baseline_id. Only
None and an omitted field mean no track; an empty string for object_track_id
still raises, since it would otherwise collide with the None/omitted hash.
Anything else missing or empty, or an event_time not written exactly as
YYYY-MM-DDThh:mm:ss.ffffffZ, raises instead of giving a different id.
"""

import hashlib
import re

EVENT_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z")


def event_id(
    *,
    camera_id,
    object_track_id=None,
    event_type,
    detector,
    zone_id=None,
    event_time,
    schema_version,
    config_version,
    baseline_id=None,
    related_track_id=None,
):
    required = {
        "camera_id": camera_id,
        "event_type": event_type,
        "detector": detector,
        "event_time": event_time,
        "schema_version": schema_version,
        "config_version": config_version,
    }
    for name, value in required.items():
        if value is None or value == "":
            raise ValueError(f"event_id needs {name}")
    if object_track_id == "":
        raise ValueError("event_id needs object_track_id")
    if not isinstance(event_time, str) or not EVENT_TIME.fullmatch(event_time):
        raise ValueError(
            f"event_time must be YYYY-MM-DDThh:mm:ss.ffffffZ: {event_time!r}"
        )
    parts = (
        "micro_event",
        camera_id,
        "" if object_track_id is None else object_track_id,
        event_type,
        detector,
        "" if zone_id is None else zone_id,
        event_time,
        schema_version,
        config_version,
        "" if baseline_id is None else baseline_id,
    )
    if related_track_id is not None:
        if object_track_id is None:
            raise ValueError("related_track_id needs object_track_id")
        if str(related_track_id).lower() <= str(object_track_id).lower():
            raise ValueError("related_track_id must be larger than object_track_id")
        parts += (related_track_id,)
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:16]
