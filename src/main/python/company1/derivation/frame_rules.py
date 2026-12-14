"""Live frame rules and team-owned adapters (#640, #832, ADRs 0018 and 0021).

Run next to capture with --config, --frames, --out, --interval and --once
(or CAMERA_CONFIG, FRAMES_DIR, DERIVED_DIR, WATCH_INTERVAL_S). Each rule has
an independent camera cursor and rebuilds from its last reset on restart.
Snapshots retain all published lines and suppress a camera/track forever,
even after continuity or configuration resets. Frames expire after 600 s;
completed-track replay cannot rebuild these events.

Public modules in frame_detectors register additional adapters. Their state,
camera cursors and pending events commit together. step() publishes committed
pending events before reading new frames and acknowledges them separately (#834).
An adapter may provide migrate(frames_dir, out, cameras, store) to rebuild a
legacy checkpoint only when its shared checkpoint does not yet exist (#1265).
"""

import argparse
import copy
import importlib
import json
import logging
import os
import pkgutil
import time
from datetime import UTC, datetime
from pathlib import Path

from company1.derivation.geometry import centre
from company1.store.event_id import event_id

log = logging.getLogger(__name__)
RULES = ("forbidden_zone", "long_dwell")


def detect_forbidden_zone(record, detection, configuration, track):
    """The first person observation in a selected cell qualifies."""
    x, y = centre(detection["box"])
    rows = configuration["grid_resolution"]["rows"]
    columns = configuration["grid_resolution"]["columns"]
    cell = {
        "row": min(int(y * rows), rows - 1),
        "column": min(int(x * columns), columns - 1),
    }
    return {} if cell in configuration["forbidden_cells"] else None


def detect_long_dwell(record, detection, configuration, track):
    """Elapsed frame time must strictly exceed the saved limit."""
    duration = (
        datetime.fromisoformat(record["frame_time"]) - track["since"]
    ).total_seconds()
    limit = configuration["max_seconds"]
    return {"duration_s": duration, "limit_s": limit} if duration > limit else None


def frame_event(record, detection, configuration, rule, attributes):
    event_time = datetime.fromisoformat(record["frame_time"]).astimezone(UTC)
    event_time = event_time.isoformat(timespec="microseconds").replace("+00:00", "Z")
    event = {
        "camera_id": record["camera_id"],
        "object_track_id": detection["object_track_id"],
        "event_type": rule,
        "detector": "rule",
        "event_time": event_time,
        "schema_version": record["schema_version"],
        "config_version": configuration["version"],
    }
    return {
        "event_id": event_id(**event),
        **event,
        "class_type": "Human",
        "bounding_box": detection["box"].copy(),
        "anomaly": None,
        "zone_id": None,
        "attributes": attributes,
    }


class FrameRuleDetector:
    """Independent per-rule camera state; published identities survive resets."""

    def __init__(self, rule, emitted=()):
        self.rule = rule
        self.emitted = set(emitted)
        self.cameras = {}

    def clear(self, camera_id):
        self.cameras.pop(camera_id, None)

    def process(self, record, configuration, max_gap_seconds=2):
        camera_id = record["camera_id"]
        now = datetime.fromisoformat(record["frame_time"])
        version = configuration["version"] if configuration else None
        camera = self.cameras.setdefault(camera_id, {})
        reset = camera.get("version") != version or (
            camera.get("latest") is not None and now < camera["latest"]
        )
        if reset:
            camera.clear()
        camera.update(version=version, latest=now)
        tracks = camera.setdefault("tracks", {})
        if configuration is None:
            tracks.clear()
            return [], reset
        found = []
        detect = (
            detect_forbidden_zone
            if self.rule == "forbidden_zone"
            else detect_long_dwell
        )
        for detection in record["detections"]:
            track_id = detection["object_track_id"]
            track = tracks.get(track_id)
            if detection.get("class_type") == "Human" and track is None:
                track = tracks[track_id] = {"since": now, "latest": now}
            if track is None:
                continue
            if (
                self.rule == "long_dwell"
                and (now - track["latest"]).total_seconds() > max_gap_seconds
            ):
                track["since"] = now
            track["latest"] = now
            identity = camera_id, track_id
            if identity in self.emitted:
                continue
            attributes = detect(record, detection, configuration, track)
            if attributes is not None:
                found.append(
                    frame_event(record, detection, configuration, self.rule, attributes)
                )
                self.emitted.add(identity)
        for track_id in record["ended_track_ids"]:
            tracks.pop(track_id, None)
        return found, reset


def _cursor(value):
    return tuple(value) if value is not None else None


def _sync_path(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class FrameRulesRuntime:
    """Follow legacy rules and discovered adapters with independent cursors."""

    def __init__(self, frames_dir, out, cameras, store):
        from company1.derivation.watch import published_lines

        self.frames_dir, self.out = Path(frames_dir), Path(out)
        self.store = store
        self.cameras = []
        for camera in cameras:
            if camera.image is None:
                log.error(
                    "camera %s: skipped, no image in its config", camera.camera_id
                )
            else:
                self.cameras.append(camera)
        self.detectors, self.saved, self.positions = {}, {}, {}
        for rule in RULES:
            lines, _ = published_lines(self.out / "micro_event" / f"{rule}.rule.jsonl")
            emitted = [
                (e["camera_id"], e["object_track_id"])
                for e in map(json.loads, lines)
                if e.get("camera_id") is not None
                and e.get("object_track_id") is not None
            ]
            self.detectors[rule] = FrameRuleDetector(rule, emitted)
            try:
                saved = json.loads(self._state_path(rule).read_text())["cameras"]
            except FileNotFoundError:
                saved = []
            self.saved[rule] = {
                entry["camera_id"]: {
                    "cursor": _cursor(entry["cursor"]),
                    "since": _cursor(entry["since"]),
                    "version": entry["version"],
                }
                for entry in saved
            }
            self.positions[rule] = {}
        self.adapters, self.adapter_positions = {}, {}
        self.adapter_files, self.adapter_file_by_type = {}, {}
        self.adapter_checkpoints = {}
        self.adapter_needs_sync, self.disabled_adapters = set(), set()
        self._load_adapters()

    def _adapter_path(self, name):
        return self.out / "frame_detectors" / f"{name}.json"

    def _load_adapters(self):
        from company1.derivation import frame_detectors

        names = set(RULES)
        files = {f"{rule}.rule.jsonl" for rule in RULES}
        for module in sorted(
            pkgutil.iter_modules(frame_detectors.__path__), key=lambda item: item.name
        ):
            if module.name.startswith("_"):
                continue
            try:
                adapter = importlib.import_module(
                    f"{frame_detectors.__name__}.{module.name}"
                )
                name, owned = adapter.NAME, adapter.EVENT_FILES
                if (
                    not isinstance(name, str)
                    or not name
                    or name in (".", "..")
                    or Path(name).name != name
                ):
                    raise ValueError(f"invalid detector name {name!r}")
                if name in names:
                    raise ValueError(f"detector name {name!r} is already taken")
                if not isinstance(owned, tuple):
                    raise ValueError("EVENT_FILES must be a tuple")
                claimed = set()
                for filename in owned:
                    if (
                        not isinstance(filename, str)
                        or Path(filename).name != filename
                        or not filename.endswith(".jsonl")
                    ):
                        raise ValueError(f"invalid event filename {filename!r}")
                    if filename in files or filename in claimed:
                        raise ValueError(f"event file {filename!r} is already taken")
                    claimed.add(filename)
                overrides = dict(getattr(adapter, "EVENT_FILE_BY_TYPE", {}))
                detector = adapter.create()
                try:
                    saved = json.loads(self._adapter_path(name).read_text())
                except FileNotFoundError:
                    migrate = getattr(adapter, "migrate", None)
                    saved = (
                        migrate(self.frames_dir, self.out, self.cameras, self.store)
                        if migrate is not None
                        else None
                    )
                    if saved is None:
                        saved = {
                            "state": json.loads(json.dumps(detector.export_state())),
                            "cameras": [],
                            "pending": [],
                        }
                    else:
                        detector.restore_state(copy.deepcopy(saved["state"]))
                else:
                    detector.restore_state(copy.deepcopy(saved["state"]))
                    self.adapter_needs_sync.add(name)
                saved.setdefault("pending", [])
                self._accept_checkpoint(name, saved)
                self.adapters[name] = detector
                self.adapter_files[name] = claimed
                self.adapter_file_by_type[name] = overrides
                names.add(name)
                files.update(claimed)
                for camera in self.cameras:
                    log.info(
                        "frame adapter %s: camera %s start", name, camera.camera_id
                    )
            except Exception:
                log.exception("frame adapter %s disabled", module.name)

    def _state_path(self, rule):
        return self.out / f"{rule}_state.json"

    def _accept_checkpoint(self, name, saved):
        positions = {
            entry["camera_id"]: {**entry, "cursor": _cursor(entry["cursor"])}
            for entry in saved["cameras"]
        }
        self.adapter_checkpoints[name] = saved
        self.adapter_positions[name] = positions

    def _save_adapter(self, name, saved):
        from company1.derivation.watch import replace_snapshot

        data = json.dumps(saved).encode()
        path = self._adapter_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        _sync_path(self.out)
        replace_snapshot(path, data)
        self._accept_checkpoint(name, json.loads(data))

    def _restore_adapter(self, name):
        try:
            try:
                saved = json.loads(self._adapter_path(name).read_text())
            except FileNotFoundError:
                saved = self.adapter_checkpoints[name]
            else:
                saved.setdefault("pending", [])
                self.adapter_needs_sync.add(name)
            self.adapters[name].restore_state(copy.deepcopy(saved["state"]))
            self._accept_checkpoint(name, saved)
        except Exception:
            log.exception("frame adapter %s disabled after restore failure", name)
            self.disabled_adapters.add(name)

    def _flush_pending(self, name):
        if name in self.adapter_needs_sync:
            path = self._adapter_path(name)
            _sync_path(path)
            _sync_path(path.parent)
            self.adapter_needs_sync.remove(name)
        saved = self.adapter_checkpoints[name]
        if saved["pending"]:
            self._publish_adapter(name, saved["pending"])
            self._save_adapter(name, {**saved, "pending": []})

    def _reset_adapter(self, name, camera_id, cause):
        log.info("frame adapter %s: camera %s reset %s", name, camera_id, cause)
        self.adapters[name].reset(camera_id, cause)

    def step(self):
        events = {name: [] for name in self.adapters}
        for camera in self.cameras:
            for rule in RULES:
                try:
                    self._step_camera(camera, rule)
                except Exception:
                    log.exception(
                        "camera %s: %s evaluation failed", camera.camera_id, rule
                    )
                    self.positions[rule].pop(camera.camera_id, None)
                    self.detectors[rule].clear(camera.camera_id)
            for name in self.adapters:
                if name in self.disabled_adapters:
                    continue
                try:
                    self._flush_pending(name)
                    found = self._step_adapter(camera, name)
                    events[name].extend(found)
                    self._flush_pending(name)
                except Exception:
                    log.exception(
                        "camera %s: %s evaluation failed", camera.camera_id, name
                    )
                    self._restore_adapter(name)
        return events

    def _publish_adapter(self, name, events):
        from company1.derivation.watch import publish

        by_file = {}
        for event in events:
            kind = event["detector"]
            filename = self.adapter_file_by_type[name].get(
                event["event_type"], f"{event['event_type']}.{kind}.jsonl"
            )
            if (
                not isinstance(filename, str)
                or filename not in self.adapter_files[name]
                or kind not in ("rule", "statistical")
                or not filename.endswith(f".{kind}.jsonl")
            ):
                log.error("frame adapter %s: refused event file %s", name, filename)
                continue
            by_file.setdefault(filename, []).append(event)
        events_dir = self.out / "micro_event"
        events_dir.mkdir(parents=True, exist_ok=True)
        failed = False
        for filename, selected in by_file.items():
            try:
                publish(events_dir, selected, filename=filename)
                # A retry can find an ID written before a failed directory sync.
                _sync_path(events_dir / filename)
            except Exception:
                log.exception(
                    "frame adapter %s: publication failed for %s", name, filename
                )
                failed = True
        _sync_path(events_dir)
        if failed:
            raise OSError(f"frame adapter {name}: pending publication failed")

    def _step_adapter(self, camera, name):
        from company1.ingestion.frame_buffer import read_frames

        detector = self.adapters[name]
        camera_id = camera.camera_id
        configuration = detector.configuration(camera_id, self.store)
        version = configuration["version"] if configuration is not None else None
        positions = self.adapter_positions[name]
        position = dict(
            positions.get(
                camera_id, {"cursor": None, "version": version, "latest": None}
            )
        )
        if position["version"] != version:
            self._reset_adapter(name, camera_id, "config_version")
            position.update(version=version, latest=None)
        events = []
        reader_options = (
            {"upload_gaps": True} if getattr(detector, "upload_gaps", False) else {}
        )
        for kind, item, cursor in read_frames(
            self.frames_dir, camera, position["cursor"], **reader_options
        ):
            if kind == "gap":
                self._reset_adapter(name, camera_id, "missing_buffer")
                position["latest"] = None
            elif configuration is not None:
                if kind == "rejection":
                    detector.rejected(camera_id, item)
                else:
                    now = datetime.fromisoformat(item["frame_time"])
                    latest = position["latest"]
                    if latest is not None and now < datetime.fromisoformat(latest):
                        self._reset_adapter(name, camera_id, "backwards_time")
                    events.extend(detector.process(item, configuration))
                    position["latest"] = item["frame_time"]
            position["cursor"] = cursor
        cameras = {**positions, camera_id: position}
        saved = {
            "state": detector.export_state(),
            "cameras": [{"camera_id": key, **entry} for key, entry in cameras.items()],
            "pending": events,
        }
        self._save_adapter(name, saved)
        return events

    def _step_camera(self, camera, rule):
        from company1.derivation.watch import publish
        from company1.ingestion.frame_buffer import read_frames
        from company1.rules.config import load_defaults

        camera_id = camera.camera_id
        configuration = self.store.get(camera_id, rule)
        version = configuration["version"] if configuration else None
        gap = (
            load_defaults("long_dwell")["max_gap_seconds"]["default"]
            if rule == "long_dwell"
            else None
        )
        position = self.positions[rule].get(camera_id)
        if position is None:
            # Retry only identities actually published, including a crash
            # between publishing and saving the cursor.
            from company1.derivation.watch import published_lines

            lines, _ = published_lines(self.out / "micro_event" / f"{rule}.rule.jsonl")
            self.detectors[rule].emitted = {
                (event["camera_id"], event["object_track_id"])
                for event in map(json.loads, lines)
                if event.get("camera_id") is not None
                and event.get("object_track_id") is not None
            }
            saved = self.saved[rule].get(
                camera_id, {"cursor": None, "since": None, "version": None}
            )
            if saved["version"] == version:
                position = {**saved, "cursor": saved["since"]}
            else:
                position = {**saved, "since": saved["cursor"], "version": version}
        elif position["version"] != version:
            self.detectors[rule].clear(camera_id)
            position = {**position, "since": position["cursor"], "version": version}
        else:
            position = dict(position)
        events = []
        for kind, item, cursor in read_frames(
            self.frames_dir, camera, position["cursor"]
        ):
            if kind == "frame":
                found, reset = self.detectors[rule].process(item, configuration, gap)
                if reset:
                    position["since"] = position["cursor"]
                events.extend(found)
            elif kind == "rejection":
                log.warning("camera %s: rejected frame %s", camera_id, item)
            else:
                log.warning(
                    "camera %s: frame file %s lost, state cleared", camera_id, item
                )
                self.detectors[rule].clear(camera_id)
                position["since"] = cursor
            position["cursor"] = cursor
        events_dir = self.out / "micro_event"
        events_dir.mkdir(parents=True, exist_ok=True)
        publish(events_dir, events)
        self.saved[rule][camera_id] = position
        path = self._state_path(rule)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "cameras": [
                        {"camera_id": key, **entry}
                        for key, entry in self.saved[rule].items()
                    ]
                }
            )
        )
        tmp.replace(path)
        self.positions[rule][camera_id] = position


def main():
    from company1.config import load_cameras, load_settings
    from company1.rules.config import ConfigurationStore

    settings = load_settings(os.environ)
    parser = argparse.ArgumentParser(
        description="Live frame rules and detector adapters"
    )
    parser.add_argument("--config", default=settings.camera_config)
    parser.add_argument("--frames", default=settings.frames_dir)
    parser.add_argument(
        "--out", default=os.environ.get("DERIVED_DIR", "data/real/derived")
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=float(os.environ.get("WATCH_INTERVAL_S", "0.1")),
    )
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    runtime = FrameRulesRuntime(
        args.frames, args.out, load_cameras(args.config), ConfigurationStore()
    )
    while True:
        runtime.step()
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        main()
    except KeyboardInterrupt:
        pass
