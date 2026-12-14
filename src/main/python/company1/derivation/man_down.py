"""Man down observations, frame-time confirmation and event conversion.

The production runtime is company1.derivation.frame_rules, using
frame_detectors.man_down (#1265). Detector decisions and configuration are
unchanged. Its JSON confirmation state is saved by the shared runtime.

ManDownRuntime retains the former replay implementation for cutover checks;
the standalone command is retired so deployment has a single writer.
"""

import copy
import json
import logging
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from company1.store.event_id import event_id

log = logging.getLogger(__name__)


def man_down_event(detection):
    """Map a confirmed detection to the common event, without service-owned media."""
    event_time = datetime.fromisoformat(detection["event_time"])
    event_time = event_time.astimezone(UTC).isoformat(timespec="microseconds")
    event_time = event_time.replace("+00:00", "Z")
    return {
        "event_id": event_id(
            camera_id=detection["camera_id"],
            object_track_id=detection["object_track_id"],
            event_type="man_down",
            detector="rule",
            event_time=event_time,
            schema_version=detection["schema_version"],
            config_version=detection["config_version"],
        ),
        "camera_id": detection["camera_id"],
        "object_track_id": detection["object_track_id"],
        "event_type": "man_down",
        "event_time": event_time,
        "class_type": "Human",
        "bounding_box": detection["bounding_box"].copy(),
        "zone_id": None,
        "related_track_id": None,
        "attributes": {"ratio": round(detection["ratio"], 2)},
        "detector": "rule",
        "anomaly": None,
        "schema_version": detection["schema_version"],
        "config_version": detection["config_version"],
    }


def publish(out, events):
    """Keep published events unchanged, dropping retries by their shared event id."""
    # The watcher's file reader uses POSIX locks; pure detection does not need it.
    from company1.derivation.watch import publish as publish_rules

    events_dir = Path(out) / "micro_event"
    events_dir.mkdir(parents=True, exist_ok=True)
    publish_rules(events_dir, events)


def observation(detection, image, frame_time, qualified=False):
    """Return track id, frame time and height/width ratio, or None if excluded.

    ``detection`` uses the frame record's class_type and normalised box;
    ``image`` supplies its positive width/height in pixels. Correcting by the
    image aspect ratio expresses both box dimensions in the same unit.
    A track that is not ``qualified`` needs class_type Human; a qualified one
    (already seen as Human, #659) only needs a valid box.
    Inputs are not mutated. No track state or latest-valid timestamp is owned
    here; the caller decides whether detection is enabled and handles gaps.
    """
    if not qualified and detection.get("class_type") != "Human":
        return None

    box = detection.get("box", {})
    sides = [box.get(side) for side in ("left", "top", "right", "bottom")]
    if any(
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        for value in sides
    ):
        return None

    left, top, right, bottom = sides
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        return None

    return {
        "object_track_id": detection["object_track_id"],
        "frame_time": frame_time,
        "ratio": height / width * image["height"] / image["width"],
    }


@dataclass
class _Track:
    latest_valid: datetime
    upright_since: datetime | None = None
    armed: bool = False
    lying_since: datetime | None = None
    detection: dict | None = None


@dataclass
class _Camera:
    version: str | None = None
    latest_frame: datetime | None = None
    position: tuple[str, int] | None = None
    tracks: dict = field(default_factory=dict)


class ManDownDetector:
    """Evaluate normalised frames with explicit, already checked configuration.

    Owns only in-memory confirmation state. The caller supplies every setting,
    including max_gap_seconds, and publishes the returned internal detections.
    """

    def __init__(self):
        self._cameras = {}

    def tracks(self, camera_id):
        """Return a snapshot of track ids holding state for this camera."""
        camera = self._cameras.get(camera_id)
        return set(camera.tracks) if camera is not None else set()

    def clear(self, camera_id):
        """Forget everything about this camera, as after a gap in its frames."""
        self._cameras.pop(camera_id, None)

    def export_state(self):
        """Confirmation state as JSON values for the shared runtime checkpoint."""
        return {
            "cameras": [
                {
                    "camera_id": camera_id,
                    "version": camera.version,
                    "latest_frame": (
                        camera.latest_frame.isoformat() if camera.latest_frame else None
                    ),
                    "position": list(camera.position) if camera.position else None,
                    "tracks": [
                        {
                            "object_track_id": track_id,
                            "latest_valid": track.latest_valid.isoformat(),
                            "upright_since": (
                                track.upright_since.isoformat()
                                if track.upright_since
                                else None
                            ),
                            "armed": track.armed,
                            "lying_since": (
                                track.lying_since.isoformat()
                                if track.lying_since
                                else None
                            ),
                            "detection": copy.deepcopy(track.detection),
                        }
                        for track_id, track in camera.tracks.items()
                    ],
                }
                for camera_id, camera in self._cameras.items()
            ]
        }

    def restore_state(self, state):
        """Restore an independent copy of a JSON confirmation checkpoint."""

        def moment(value):
            return datetime.fromisoformat(value) if value is not None else None

        cameras = {}
        for saved in state["cameras"]:
            cameras[saved["camera_id"]] = _Camera(
                version=saved["version"],
                latest_frame=moment(saved["latest_frame"]),
                position=_cursor(saved["position"]),
                tracks={
                    track["object_track_id"]: _Track(
                        latest_valid=moment(track["latest_valid"]),
                        upright_since=moment(track["upright_since"]),
                        armed=track["armed"],
                        lying_since=moment(track["lying_since"]),
                        detection=copy.deepcopy(track["detection"]),
                    )
                    for track in saved["tracks"]
                },
            )
        self._cameras = cameras

    def process(self, record, configuration):
        """Return detections confirmed by this frame, in detection input order."""
        camera_id = record["camera_id"]
        camera = self._cameras.setdefault(camera_id, _Camera())
        if camera.version != configuration["version"]:
            camera.tracks.clear()
            camera.version = configuration["version"]

        # The shared reader delivers files and lines in order. record_id is
        # derived from raw_ref, so one high-water position covers every replay.
        filename, line = record["raw_ref"].rsplit(":", 1)
        position = filename, int(line)
        if camera.position is not None and position <= camera.position:
            return []
        camera.position = position

        now = datetime.fromisoformat(record["frame_time"])
        if camera.latest_frame is not None and now < camera.latest_frame:
            camera.tracks.clear()
        camera.latest_frame = now

        max_gap = configuration["max_gap_seconds"]
        for track_id, track in list(camera.tracks.items()):
            if (now - track.latest_valid).total_seconds() > max_gap:
                del camera.tracks[track_id]

        if not configuration["enabled"]:
            camera.tracks.clear()
            return []

        found = []
        for detection in record["detections"]:
            # A track holds state only after a valid Human observation, so it
            # stays a person until any reset removes that state (#659).
            posture = observation(
                detection,
                record["image"],
                record["frame_time"],
                qualified=detection.get("object_track_id") in camera.tracks,
            )
            if posture is None:
                continue
            track_id = posture["object_track_id"]
            track = camera.tracks.setdefault(track_id, _Track(now))
            track.latest_valid = now
            ratio = posture["ratio"]

            if ratio >= configuration["upright_ratio_threshold"]:
                track.lying_since = None
                track.detection = None
                if track.upright_since is None:
                    track.upright_since = now
                duration = (now - track.upright_since).total_seconds()
                if duration >= configuration["upright_confirmation_duration"]:
                    track.armed = True
            else:
                track.upright_since = None
                if track.armed and ratio <= configuration["lying_ratio_threshold"]:
                    if track.lying_since is None:
                        track.lying_since = now
                        track.detection = {
                            "camera_id": camera_id,
                            "object_track_id": track_id,
                            "event_time": record["frame_time"],
                            "bounding_box": detection["box"].copy(),
                            "ratio": ratio,
                            "config_version": camera.version,
                            "schema_version": record["schema_version"],
                        }
                    duration = (now - track.lying_since).total_seconds()
                    if duration >= configuration["lying_confirmation_duration"]:
                        found.append(track.detection)
                        track.armed = False
                        track.lying_since = None
                        track.detection = None
                else:
                    track.lying_since = None
                    track.detection = None

        for track_id in record["ended_track_ids"]:
            camera.tracks.pop(track_id, None)
        return found


def _cursor(value):
    return tuple(value) if value is not None else None


class ManDownRuntime:
    """Follow every camera's frame buffer and publish its Man down events
    (see the module docstring). A restart is a new instance with the same out."""

    def __init__(self, frames_dir, out, cameras, store):
        self.frames_dir = Path(frames_dir)
        self.out = Path(out)
        self.cameras = cameras
        self.store = store
        self.detector = ManDownDetector()
        self.state_path = self.out / "man_down_state.json"
        try:
            saved = json.loads(self.state_path.read_text())["cameras"]
        except FileNotFoundError:
            saved = []
        self.saved = {
            entry["camera_id"]: {
                "cursor": _cursor(entry["cursor"]),
                "since": _cursor(entry["since"]),
                "version": entry["version"],
            }
            for entry in saved
        }
        self.positions = {}  # camera_id: this instance's cursor, since, version

    def step(self):
        """Read every camera's new frames once and publish their events."""
        for camera in self.cameras:
            try:
                self._step_camera(camera)
            except Exception:
                # the next check rebuilds this camera from since, as on restart
                log.exception("camera %s: Man down evaluation failed", camera.camera_id)
                self.positions.pop(camera.camera_id, None)
                self.detector.clear(camera.camera_id)

    def _step_camera(self, camera):
        from company1.ingestion.frame_buffer import read_frames
        from company1.rules.config import man_down_configuration

        camera_id = camera.camera_id
        configuration = man_down_configuration(self.store, camera_id)
        version = configuration["version"]
        position = self.positions.get(camera_id)
        if position is None:  # first check: rebuild from since
            saved = self.saved.get(
                camera_id, {"cursor": None, "since": None, "version": None}
            )
            if saved["version"] == version:
                position = {**saved, "cursor": saved["since"]}
            else:
                position = {**saved, "since": saved["cursor"], "version": version}
        elif position["version"] != version:  # the detector resets on it
            position = {**position, "since": position["cursor"], "version": version}
        else:
            position = dict(position)  # kept only once published and saved

        events = []
        for kind, item, cursor in read_frames(
            self.frames_dir, camera, position["cursor"]
        ):
            if kind == "frame":
                found = self.detector.process(item, configuration)
                events.extend(man_down_event(detection) for detection in found)
            elif kind == "rejection":
                log.warning("camera %s: rejected frame %s", camera_id, item)
            else:
                log.warning(
                    "camera %s: frame file %s lost, state cleared", camera_id, item
                )
                self.detector.clear(camera_id)
                position["since"] = cursor
            position["cursor"] = cursor

        publish(self.out, events)
        # ponytail: a crash before saving reads these frames again on
        # restart; publish drops the events already in the snapshot.
        self.positions[camera_id] = position
        self.saved[camera_id] = position
        self.out.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "cameras": [
                        {"camera_id": camera_id, **entry}
                        for camera_id, entry in self.saved.items()
                    ]
                }
            )
        )
        tmp.replace(self.state_path)


if __name__ == "__main__":
    raise SystemExit(
        "Man down now runs in python -m company1.derivation.frame_rules (#1265). "
        "Stop the old process before starting the shared runtime."
    )
