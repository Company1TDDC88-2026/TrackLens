"""Normaliser: every object_track message gives one track_completed record or one
rejection (docs/design/02-data-model-statistics.md, sections 3 to 5, ADR 0009).

It reads the raw store, not the connection, so the host comes from the path:

    <raw>/<host>/com.axis.scene.object_track.v1/<YYYY-MM-DDTHH>.jsonl
    <raw>/<host>/_unparseable/<YYYY-MM-DDTHH>.jsonl

`raw_ref` is `<file>:<line>`, the file's path inside the raw store. The output
depends only on the line, the host, raw_ref and the camera config, so a replay
gives identical records and ids. Any change to that output bumps SCHEMA_VERSION.

normalise_frame does the same for one frame-buffer line (ADR 0018, data model
02, section 12), with the same checks, and gives a frame record or a
rejection. Its own output is versioned by FRAME_SCHEMA_VERSION.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from company1.config import camera_id_for_host

SCHEMA_VERSION = 1
FRAME_SCHEMA_VERSION = 1
TOPIC = "com.axis.scene.object_track.v1"
UNPARSEABLE = "_unparseable"
BOX_SIDES = ("left", "top", "right", "bottom")
DURATION_TOLERANCE_S = 0.15
NUMBER = (int, float)


class Rejected(Exception):
    def __init__(self, reason, detail):
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


def sha256(text):
    return hashlib.sha256(text.encode()).hexdigest()


def mapping(value, name):
    if not isinstance(value, dict):
        raise Rejected(f"wrong_type:{name}", f"{name} is not an object")
    return value


def field(obj, key, name, kind):
    value = obj.get(key)
    if value is None:
        raise Rejected(f"missing_field:{name}", f"{name} is missing")
    if not isinstance(value, kind) or isinstance(value, bool):
        raise Rejected(f"wrong_type:{name}", f"{name} has the wrong type: {value!r}")
    return value


def optional_list(obj, key):
    value = obj.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        raise Rejected(f"wrong_type:{key}", f"{key} is not a list")
    return value


def timestamp(obj, key, name):
    """The camera's text and the parsed time, which must have a time zone."""
    text = field(obj, key, name, str)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        parsed = None
    if parsed is None or parsed.tzinfo is None:
        raise Rejected(f"wrong_type:{name}", f"{name} is not a UTC timestamp: {text!r}")
    return text, parsed


def utc_micro(parsed):
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def class_of(entry, name="classes"):
    entry = mapping(entry, name)
    return {
        "type": field(entry, "type", f"{name}.type", str),
        "score": field(entry, "score", f"{name}.score", NUMBER),
        "attributes": {k: v for k, v in entry.items() if k not in ("type", "score")},
    }


def box_of(entry, name):
    box = field(entry, "bounding_box", f"{name}.bounding_box", dict)
    return {s: field(box, s, f"{name}.bounding_box.{s}", NUMBER) for s in BOX_SIDES}


def check_box(box, where):
    """Rule 4 of data model 5.2."""
    if not (
        0 <= box["left"] <= box["right"] <= 1 and 0 <= box["top"] <= box["bottom"] <= 1
    ):
        raise Rejected("box_out_of_range", f"box at {where} is {box}")


def check_score(item):
    """Rule 5 of data model 5.2."""
    if not 0 <= item["score"] <= 1:
        raise Rejected(
            "score_out_of_range", f"{item['type']} has score {item['score']}"
        )


def point_of(entry):
    entry = mapping(entry, "path")
    text, parsed = timestamp(entry, "timestamp", "path.timestamp")
    return parsed, {"t": text, "box": box_of(entry, "path")}


def check_rules(start, end, duration, points, classes):
    """Rules 2 to 6 of data model 5.2. Rule 1 is checked while reading fields."""
    if start[1] > end[1]:
        raise Rejected(
            "time_order", f"start_time {start[0]} is after end_time {end[0]}"
        )
    times = [parsed for parsed, _ in points]
    if times != sorted(times) or times[0] != start[1] or times[-1] != end[1]:
        raise Rejected(
            "path_order", "path is not in time order from start_time to end_time"
        )
    for _, point in points:
        check_box(point["box"], point["t"])
    for item in classes:
        check_score(item)
    elapsed = (end[1] - start[1]).total_seconds()
    if not abs(duration - elapsed) <= DURATION_TOLERANCE_S:
        raise Rejected(
            "duration_mismatch", f"duration {duration} s, but {elapsed} s passed"
        )


def track_completed(message, camera_id, raw_ref):
    params = field(mapping(message, "message"), "params", "params", dict)
    _, published = timestamp(params, "timestamp", "timestamp")
    data = field(params, "data", "data", dict)
    track_id = field(data, "id", "id", str)
    start = timestamp(data, "start_time", "start_time")
    end = timestamp(data, "end_time", "end_time")
    duration = field(data, "duration", "duration", NUMBER)
    classes = [class_of(entry) for entry in optional_list(data, "classes")]
    points = [point_of(entry) for entry in field(data, "path", "path", list)]
    if not points:
        raise Rejected("missing_field:path", "path is empty")
    parts = [mapping(part, "parts") for part in optional_list(data, "parts")]
    frame_track_ids = [
        field(part, "object_track_id", "parts.object_track_id", str) for part in parts
    ]
    check_rules(start, end, duration, points, classes)

    best = max(classes, key=lambda item: item["score"], default=None)  # first on a tie
    record_id = sha256(f"track_completed|{SCHEMA_VERSION}|{camera_id}|{track_id}")
    record = {
        "record_type": "track_completed",
        "schema_version": SCHEMA_VERSION,
        "record_id": record_id[:16],
        "camera_id": camera_id,
        "published_at": utc_micro(published),
        "source_topic": TOPIC,
    }
    if raw_ref is not None:
        record["raw_ref"] = raw_ref
    record["payload"] = {
        "track_id": track_id,
        "start_time": start[0],
        "end_time": end[0],
        "duration_s": duration,
        "class_type": best and best["type"],
        "class_score": best and float(best["score"]),
        "classes": classes,
        "path": [point for _, point in points],
        "frame_track_ids": frame_track_ids,
    }
    return record


def published_at_of(message):
    try:
        return utc_micro(timestamp(message["params"], "timestamp", "timestamp")[1])
    except (Rejected, TypeError, KeyError, AttributeError):
        return None


def rejection(line, host, camera_id, published_at, raw_ref, reason, detail):
    return {
        "rejection_id": sha256(
            f"rejection|{SCHEMA_VERSION}|{host}|{raw_ref}|{sha256(line)}"
        )[:16],
        "schema_version": SCHEMA_VERSION,
        "host": host,
        "camera_id": camera_id,
        "published_at": published_at,
        "raw_ref": raw_ref,
        "reason": reason,
        "detail": detail,
    }


def normalise(line, host, cameras, raw_ref=None):
    """("record", record) or ("rejection", rejection) for one raw-store line."""
    line = line.rstrip("\n")
    camera_id = camera_id_for_host(cameras, host)
    try:
        message = json.loads(line)
    except ValueError as error:
        return "rejection", rejection(
            line, host, camera_id, None, raw_ref, "unparseable_json", str(error)
        )
    try:
        if camera_id is None:
            raise Rejected("unknown_camera", f"no camera config for host {host}")
        return "record", track_completed(message, camera_id, raw_ref)
    except Rejected as rejected:
        return "rejection", rejection(
            line,
            host,
            camera_id,
            published_at_of(message),
            raw_ref,
            rejected.reason,
            rejected.detail,
        )


def detection_of(item):
    item = mapping(item, "detections")
    track_id = field(item, "object_track_id", "detections.object_track_id", str)
    box = box_of(item, "detections")
    check_box(box, track_id)
    best = {"type": None, "score": None, "attributes": {}}  # no class yet
    if item.get("class") is not None:
        best = class_of(item["class"], "detections.class")
        check_score(best)
    carries_bag = best["attributes"].get("carries_bag")
    if carries_bag is not None and not isinstance(carries_bag, bool):
        name = "detections.class.carries_bag"
        raise Rejected(
            f"wrong_type:{name}", f"{name} has the wrong type: {carries_bag!r}"
        )
    return {
        "object_track_id": track_id,
        "class_type": best["type"],
        "class_score": best["score"],
        "carries_bag": carries_bag,
        "box": box,
    }


def ended_track_ids_of(data):
    ended = []
    for event in optional_list(data, "track_events"):
        event = mapping(event, "track_events")
        if field(event, "type", "track_events.type", str) == "TrackEnded":
            ended.append(
                field(event, "object_track_id", "track_events.object_track_id", str)
            )
    return ended


def frame(message, camera, raw_ref):
    params = field(mapping(message, "message"), "params", "params", dict)
    _, published = timestamp(params, "timestamp", "timestamp")
    data = field(params, "data", "data", dict)
    frame_time, _ = timestamp(data, "timestamp", "data.timestamp")
    detections = [detection_of(item) for item in optional_list(data, "detections")]
    record_id = sha256(f"frame|{FRAME_SCHEMA_VERSION}|{camera.camera_id}|{raw_ref}")
    return {
        "record_type": "frame",
        "schema_version": FRAME_SCHEMA_VERSION,
        "record_id": record_id[:16],
        "camera_id": camera.camera_id,
        "frame_time": frame_time,
        "published_at": utc_micro(published),
        "raw_ref": raw_ref,
        "image": dict(camera.image),
        "detections": detections,
        "ended_track_ids": ended_track_ids_of(data),
    }


def normalise_frame(line, camera, raw_ref):
    """("frame", record) or ("rejection", rejection) for one frame-buffer line
    (data model 02, section 12). raw_ref is `<file>:<line>` inside FRAMES_DIR.
    A frame_time before the previous line's is not rejected (section 12.3)."""
    if camera.image is None:
        raise ValueError(f"camera {camera.camera_id} has no image in its config")
    line = line.rstrip("\n")
    try:
        message = json.loads(line)
    except ValueError as error:
        return "rejection", rejection(
            line,
            camera.host,
            camera.camera_id,
            None,
            raw_ref,
            "unparseable_json",
            str(error),
        )
    try:
        return "frame", frame(message, camera, raw_ref)
    except Rejected as rejected:
        return "rejection", rejection(
            line,
            camera.host,
            camera.camera_id,
            published_at_of(message),
            raw_ref,
            rejected.reason,
            rejected.detail,
        )


def raw_files(raw_dir):
    """(host, path) for every raw-store file, in replay order: hosts sorted,
    the topic before _unparseable, files by name."""
    for host_dir in sorted(p for p in Path(raw_dir).iterdir() if p.is_dir()):
        for folder in (TOPIC, UNPARSEABLE):
            for path in sorted((host_dir / folder).glob("*.jsonl")):
                yield host_dir.name, path


def raw_lines(raw_dir):
    """(host, raw_ref, line) for every raw-store line, in replay order."""
    for host, path in raw_files(raw_dir):
        name = path.relative_to(raw_dir).as_posix()
        # newline="\n": only \n ends a line, never a \r or U+2028 inside JSON
        with open(path, encoding="utf-8", newline="\n") as f:
            for number, line in enumerate(f, start=1):
                yield host, f"{name}:{number}", line


def normalise_raw_store(raw_dir, cameras):
    records, rejections = [], []
    for host, raw_ref, line in raw_lines(raw_dir):
        kind, item = normalise(line, host, cameras, raw_ref)
        (records if kind == "record" else rejections).append(item)
    return records, rejections
