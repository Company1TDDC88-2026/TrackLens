"""#900, #1015, FR-190/191: High speed confirmation and per-method suppression.
#916, FR-185/250/251: the shared, versioned High speed calculation.
#901, FR-192: High speed event storage.

In-memory state for both High speed detection methods, kept per camera and
track. Reads no files, compares no speeds and builds no events - the rule
and statistical detectors (#918, #929) call into this with their own
observations and detections.

The calculation below is the one place speed is computed, so the rule's
threshold and the statistical baseline stay comparable; both measure it in
box heights per second (#1246). It produces speed numbers only, never a
confirmation decision: the rule side (#918) derives its own
exceeds/not-exceeds observations from segment_speed_body_heights and feeds
them to HighSpeedEpisodes.rule(); the statistical side uses track_sample
after a track completes.
"""

import math
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from company1.derivation.geometry import centre
from company1.ingestion.normaliser import utc_micro
from company1.rules.config import HIGH_SPEED_UNIT, load_defaults
from company1.store.event_id import event_id

METRIC_VERSION = "2"
SPEED_UNIT = HIGH_SPEED_UNIT
# FR-185's G_max: a fixed requirement constant, not a per-camera setting.
MAX_GAP_SECONDS = 5


def _finite(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _valid_observation(observation):
    """(True, parsed time) for a usable observation, else (False, None)."""
    if not isinstance(observation, dict):
        return False, None
    time = observation.get("t")
    if not isinstance(time, str):
        return False, None
    try:
        parsed = datetime.fromisoformat(time)
    except ValueError:
        return False, None
    box = observation.get("box")
    if not isinstance(box, dict):
        return False, None
    if not all(_finite(box.get(side)) for side in ("left", "top", "right", "bottom")):
        return False, None
    return True, parsed


def segment_speed(first, second, image):
    """The speed between two path observations, or None if either is
    invalid, time does not increase, or the gap exceeds MAX_GAP_SECONDS."""
    first_ok, first_time = _valid_observation(first)
    second_ok, second_time = _valid_observation(second)
    if not (first_ok and second_ok):
        return None
    dt = (second_time - first_time).total_seconds()
    if dt <= 0 or dt > MAX_GAP_SECONDS:
        return None
    x1, y1 = centre(first["box"])
    x2, y2 = centre(second["box"])
    dx = x2 - x1
    dy = (y2 - y1) * image["height"] / image["width"]
    return math.sqrt(dx * dx + dy * dy) / dt


def segment_speed_body_heights(first, second, image):
    """segment_speed in box heights per second, for High speed (FR-250,
    #1246) and Sudden scatter (FR-297), or None where segment_speed is None
    or a box has no height.

    The distance is divided by the mean height of the two boxes, both in
    image-width units, so the speed does not depend on how far the object
    is from the camera. segment_speed stays in image units: this divides it.
    """
    speed = segment_speed(first, second, image)
    if speed is None:
        return None
    heights = [
        (observation["box"]["bottom"] - observation["box"]["top"])
        * image["height"]
        / image["width"]
        for observation in (first, second)
    ]
    if min(heights) <= 0:
        return None
    return speed / (sum(heights) / 2)


def sustained_speed(observations, image, t_speed):
    """The highest minimum segment speed of any exactly-t_speed-second
    window inside one contiguous valid portion, earliest start on ties, as
    {"speed", "window_start"}; None if no portion is long enough. An
    invalid observation, or a segment that returns None, ends the portion;
    the later observation starts the next one."""
    window = timedelta(seconds=t_speed)
    best = None

    def consider(run):
        nonlocal best
        if len(run) < 2:
            return
        times = [time for time, _, _ in run]
        speeds = [speed for _, speed, _ in run[1:]]
        run_end = times[-1]
        for i, start in enumerate(times):
            end = start + window
            if end > run_end:
                continue
            minimum = None
            for j in range(len(times) - 1):
                seg_start, seg_end = times[j], times[j + 1]
                if seg_start < end and seg_end > start:
                    minimum = speeds[j] if minimum is None else min(minimum, speeds[j])
            if minimum is None:
                continue
            if (
                best is None
                or minimum > best[0]
                or (minimum == best[0] and start < best[1])
            ):
                best = (minimum, start, run[i][2])

    run = []  # list of (parsed_time, segment_speed_from_previous, original "t")
    for observation in observations:
        ok, time = _valid_observation(observation)
        if not ok:
            consider(run)
            run = []
            continue
        if not run:
            run = [(time, None, observation["t"])]
            previous = observation
            continue
        speed = segment_speed_body_heights(previous, observation, image)
        if speed is None:
            consider(run)
            run = [(time, None, observation["t"])]
        else:
            run.append((time, speed, observation["t"]))
        previous = observation
    consider(run)
    if best is None:
        return None
    return {"speed": best[0], "window_start": best[2]}


def mapped_class(raw):
    """Human or Vehicle for a reported class, else None. Vehicle types come
    from CT3's own vehicle_exit_entry.json config, not a hardcoded list."""
    if raw == "Human":
        return "Human"
    vehicle_classes = load_defaults("vehicle_exit_entry")["vehicle_classes"]["default"]
    if raw in vehicle_classes:
        return "Vehicle"
    return None


def frame_histories(frames):
    """Frame detections grouped by (camera_id, object_track_id, class_type),
    class_type the track's first reported class, mapped to Human or
    Vehicle. Detections before the first class are ignored; a track whose
    first class maps to neither is left out entirely."""
    locked = {}
    excluded = set()
    result = {}
    for record in frames:
        camera_id = record["camera_id"]
        frame_time = record["frame_time"]
        for detection in record["detections"]:
            key = (camera_id, detection["object_track_id"])
            if key in excluded:
                continue
            class_type = locked.get(key)
            if class_type is None:
                raw = detection.get("class_type")
                if raw is None:
                    continue
                class_type = mapped_class(raw)
                if class_type is None:
                    excluded.add(key)
                    continue
                locked[key] = class_type
            result.setdefault((*key, class_type), []).append(
                {"t": frame_time, "box": detection["box"]}
            )
    return result


def track_sample(record, image, t_speed, timezone):
    """A completed track's {"class_type", "speed", "window_start", "hour",
    "metric_version"}, or None if its class or its path's sustained speed
    doesn't qualify."""
    payload = record["payload"]
    class_type = mapped_class(payload["class_type"])
    if class_type is None:
        return None
    result = sustained_speed(payload["path"], image, t_speed)
    if result is None:
        return None
    local = datetime.fromisoformat(result["window_start"]).astimezone(
        ZoneInfo(timezone)
    )
    return {
        "class_type": class_type,
        "speed": result["speed"],
        "window_start": result["window_start"],
        "hour": local.hour,
        "metric_version": METRIC_VERSION,
    }


def _rule_key(camera_id, object_track_id):
    return f"{camera_id}:{object_track_id}"


def _statistical_key(camera_id, object_track_id, config_version):
    return f"{camera_id}:{object_track_id}:{config_version}"


class HighSpeedEpisodes:
    def __init__(self):
        self._rules = {}
        self._statistical = {}

    def rule_fired(self, camera_id, object_track_id):
        state = self._rules.get(_rule_key(camera_id, object_track_id))
        return state is not None and state["active"]

    def rule(self, observation, t_speed):
        key = _rule_key(observation["camera_id"], observation["object_track_id"])
        state = self._rules.setdefault(key, {"pending_start": None, "active": False})
        # Keep the persisted "active" field as the track's confirmation flag.
        if state["active"]:
            return False

        if observation["exceeds"] is not True:
            state["pending_start"] = None
            return False

        if state["pending_start"] is None:
            state["pending_start"] = observation["segment_start"]

        pending_start = datetime.fromisoformat(state["pending_start"])
        frame_time = datetime.fromisoformat(observation["frame_time"])
        if frame_time - pending_start >= timedelta(seconds=t_speed):
            state["active"] = True
            state["pending_start"] = None
            return True
        return False

    def statistical(self, detection):
        key = _statistical_key(
            detection["camera_id"],
            detection["object_track_id"],
            detection["config_version"],
        )
        if key in self._statistical:
            return False
        self._statistical[key] = True
        return True

    def reset(self, camera_id, object_track_ids=None):
        """Drop pending rule confirmations of the camera, or of only the
        given tracks; confirmed tracks stay suppressed."""
        keys = None
        if object_track_ids is not None:
            keys = {_rule_key(camera_id, track_id) for track_id in object_track_ids}
        prefix = f"{camera_id}:"
        for key, state in self._rules.items():
            if keys is not None and key not in keys:
                continue
            if key.startswith(prefix) and not state["active"]:
                state["pending_start"] = None

    def export_state(self):
        return {
            "rules": {key: dict(state) for key, state in self._rules.items()},
            "statistical": list(self._statistical),
        }

    def restore_state(self, state):
        self._rules = {key: dict(value) for key, value in state["rules"].items()}
        self._statistical = {key: True for key in state["statistical"]}


def high_speed_event(detection):
    """Map a rule or statistical detection to the common event record."""
    detector = detection.get("detector")
    if detector not in ("rule", "statistical"):
        raise ValueError("High speed requires a rule or statistical detector")
    class_type = detection.get("class_type")
    if class_type not in ("Vehicle", "Human"):
        raise ValueError("High speed requires a retained Vehicle or Human class")
    track_id = detection.get("object_track_id")
    if track_id is None or track_id == "":
        # High speed is about one frame or completed track, never a
        # camera-level event (ADR 0022 decision 5 is Camera obstruction's
        # only); event_id() itself now accepts a missing object_track_id
        # for callers that mean it (#1167), so this producer enforces its
        # own requirement explicitly instead of relying on that rejection.
        raise ValueError("High speed requires object_track_id")

    fields = ("confirmation_time", "speed", "threshold")
    if detector == "statistical":
        fields += ("baseline_id", "percentile")
    attributes = {"speed_unit": SPEED_UNIT}
    for field in fields:
        value = detection.get(field)
        if value is None or value == "":
            raise ValueError(f"High speed requires {field}")
        attributes[field] = value

    moment = datetime.fromisoformat(detection["event_time"])
    if moment.tzinfo is None:
        raise ValueError("High speed event_time requires a time zone")
    event_time = utc_micro(moment)
    camera_id = detection["camera_id"]
    schema_version = detection["schema_version"]
    config_version = detection["config_version"]
    return {
        "event_id": event_id(
            camera_id=camera_id,
            object_track_id=track_id,
            event_type="high_speed",
            detector=detector,
            event_time=event_time,
            schema_version=schema_version,
            config_version=config_version,
            baseline_id=attributes.get("baseline_id"),
        ),
        "camera_id": camera_id,
        "object_track_id": track_id,
        "event_type": "high_speed",
        "event_time": event_time,
        "class_type": class_type,
        "bounding_box": detection["bounding_box"].copy(),
        "zone_id": None,
        "related_track_id": None,
        "attributes": attributes,
        "detector": detector,
        "anomaly": detection.get("anomaly") if detector == "statistical" else None,
        "schema_version": schema_version,
        "config_version": config_version,
    }


def publish(out, events):
    """Add events to the snapshot for their detector using the shared writer."""
    from company1.derivation.watch import publish as publish_snapshot

    by_detector = {"rule": [], "statistical": []}
    for event in events:
        by_detector[event["detector"]].append(event)

    events_dir = Path(out) / "micro_event"
    events_dir.mkdir(parents=True, exist_ok=True)
    for detector, batch in by_detector.items():
        publish_snapshot(events_dir, batch, filename=f"high_speed.{detector}.jsonl")
