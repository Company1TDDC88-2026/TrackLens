"""Fictional data for CT5's High speed tests: frame scenarios for the live
rule (#918, test issue #963; tests/data/samples_data/ct5/high_speed_live.json)
and completed tracks and baselines for statistical scoring (#929, test issue
#965; tests/data/samples_data/ct5/high_speed_scoring.json), baselines for
readiness (#930, test issue #966; high_speed_readiness.json) and configuration
versions (#902, test issue #975; high_speed_versions.json), shared by their
level 1 and level 2 tests. Frame streams for Camera obstruction's
observation windows (#1164, test issue #1172; obstruction_windows.json).
Greyscale scenes and a video buffer for the Blocked camera view check (#1285,
test issue #1299; blocked_view.json)."""

import copy
import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIVE = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_live.json").read_text()
)
LIVE_EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_live.json").read_text()
)
SCORING = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_scoring.json").read_text()
)
SCORING_EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_scoring.json").read_text()
)
READINESS = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_readiness.json").read_text()
)
VERSIONS = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_versions.json").read_text()
)
VERSIONS_EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_versions.json").read_text()
)
OBSTRUCTION = json.loads(
    (ROOT / "tests/data/samples_data/ct5/obstruction_windows.json").read_text()
)
OBSTRUCTION_EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/obstruction_windows.json").read_text()
)
BLOCKED_VIEW = json.loads(
    (ROOT / "tests/data/samples_data/ct5/blocked_view.json").read_text()
)
BLOCKED_VIEW_EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/blocked_view.json").read_text()
)
ORIGIN = datetime.fromisoformat(LIVE["origin"])
TRACK_KEYS = {value: key for key, value in LIVE["tracks"].items()}
OBSTRUCTION_ORIGIN = datetime.fromisoformat(OBSTRUCTION["origin"])


def stamp(seconds):
    return (ORIGIN + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def offset(text):
    return (datetime.fromisoformat(text) - ORIGIN).total_seconds()


def box(x):
    half, y = LIVE["half_size"], LIVE["y"]
    return {
        "left": x - half,
        "right": x + half,
        "top": y - half,
        "bottom": y + half,
    }


def track_observations(spec):
    """[(t, x, class)] of one track spec, in delivery order."""
    step = LIVE["step"]
    position = {"x": LIVE["x_start"], "direction": 1}
    t, class_type = spec["start"], spec["class"]

    def move(distance):
        target = position["x"] + position["direction"] * distance
        if not LIVE["x_min"] <= target <= LIVE["x_max"]:
            position["direction"] = -position["direction"]
        position["x"] += position["direction"] * distance
        assert LIVE["x_min"] <= position["x"] <= LIVE["x_max"], spec

    result = [(t, position["x"], class_type)]
    for run in spec["runs"]:
        if run[0] == "back":
            t = run[1]
            continue
        if run[0] == "gap":
            _, until, speed = run
            move(LIVE["speeds"][speed] * LIVE["box_height"] * (until - t))
            t = until
            result.append((t, position["x"], class_type))
            continue
        until, speed = run[0], run[1]
        if len(run) > 2:
            class_type = run[2]
        while t + step <= until:
            t += step
            move(LIVE["speeds"][speed] * LIVE["box_height"] * step)
            result.append((t, position["x"], class_type))
    return result


def timeline(name, kind=None):
    """The scenario as ("frame", t, camera_id, detections), ("rejected", t,
    camera_id) and ("reset", t, camera_id, cause) items in delivery order;
    kind fills an interrupt written as KIND."""
    scenario = LIVE["scenarios"][name]
    tracks = scenario["tracks"]
    stepped_back = any(run[0] == "back" for spec in tracks for run in spec["runs"])
    items = []
    if stepped_back:
        assert len(tracks) == 1, name
        spec = tracks[0]
        for t, x, class_type in track_observations(spec):
            items.append(("frame", t, spec["camera"], [(spec["track"], x, class_type)]))
    else:
        frames = {}
        for spec in tracks:
            for t, x, class_type in track_observations(spec):
                detection = (spec["track"], x, class_type)
                frames.setdefault((t, spec["camera"]), []).append(detection)
        for (t, camera_id), detections in sorted(frames.items()):
            items.append(("frame", t, camera_id, detections))
    for interrupt in scenario.get("interrupts", []):
        cause = kind if interrupt["kind"] == "KIND" else interrupt["kind"]
        if cause == "rejected":
            item = ("rejected", interrupt["t"], interrupt["camera"])
        else:
            item = ("reset", interrupt["t"], interrupt["camera"], cause)
        index = next(
            (i for i, other in enumerate(items) if other[1] > interrupt["t"]),
            len(items),
        )
        items.insert(index, item)
    return items


def raw_frame(item):
    """The camera message of a frame or rejected item, one JSON line."""
    if item[0] == "rejected":
        detection = {
            "object_track_id": LIVE["tracks"]["a"],
            "bounding_box": box(LIVE["x_start"]) | {"left": LIVE["rejected_left"]},
            "class": {"type": "Car", "score": 0.9},
        }
        detections = [detection]
    else:
        detections = []
        for track, x, class_type in item[3]:
            detection = {
                "object_track_id": LIVE["tracks"][track],
                "bounding_box": box(x),
            }
            if class_type is not None:
                detection["class"] = {"type": class_type, "score": 0.9}
            detections.append(detection)
    moment = stamp(item[1])
    data = {"timestamp": moment, "detections": detections}
    return json.dumps({"params": {"timestamp": moment, "data": data}})


def projected(events):
    """Events as [camera_id, track key, class_type, seconds after origin]."""
    return [
        [
            event["camera_id"],
            TRACK_KEYS[event["object_track_id"]],
            event["class_type"],
            offset(event["event_time"]),
        ]
        for event in events
    ]


def configuration(name):
    return json.loads(json.dumps(LIVE["configurations"][name]))


def utc_text(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def track_completed(key, segments, class_type, start, camera_id):
    """A fictional track_completed record (data model 02, section 3): one
    observation per second along x, each segment moving its speed in 128ths
    of a box height (#1246)."""
    begin = datetime.fromisoformat(start)
    half, unit = SCORING["half_size"], SCORING["unit"]
    x, y = SCORING["x_start"], SCORING["y"]
    path = []
    for second in range(len(segments) + 1):
        if second:
            x += segments[second - 1] * SCORING["box_height"] / unit
        moment = utc_text(begin + timedelta(seconds=second))
        sides = {"left": x - half, "right": x + half}
        sides |= {"top": y - half, "bottom": y + half}
        path.append({"t": moment, "box": sides})
    digest = hashlib.sha256(key.encode()).hexdigest()
    track_id = f"5a0d1e2f-0000-4000-8000-{digest[:12]}"
    classes = []
    if class_type is not None:
        classes = [{"type": class_type, "score": 0.9, "attributes": {}}]
    record_key = f"track_completed|1|{camera_id}|{track_id}"
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": hashlib.sha256(record_key.encode()).hexdigest()[:16],
        "camera_id": camera_id,
        "published_at": path[-1]["t"],
        "source_topic": "com.axis.scene.object_track.v1",
        "payload": {
            "track_id": track_id,
            "start_time": path[0]["t"],
            "end_time": path[-1]["t"],
            "duration_s": float(len(segments)),
            "class_type": class_type,
            "class_score": None if class_type is None else 0.9,
            "classes": classes,
            "path": path,
            "frame_track_ids": [],
        },
    }


def scoring_record(name):
    spec = SCORING["tracks"][name]
    camera_id = SCORING["camera_id"]
    if spec.get("camera") == "other":
        camera_id = SCORING["other_camera_id"]
    return track_completed(
        name, spec["segments"], spec["class"], spec["start"], camera_id
    )


def scoring_configuration(*changes):
    """The camera's high_speed.json with the named changes applied."""
    result = copy.deepcopy(SCORING["configuration"])
    for name in changes:
        for key, value in SCORING["configuration_changes"][name].items():
            if isinstance(value, dict):
                result[key] = result[key] | value
            else:
                result[key] = value
    return result


def scoring_baseline(name, metric_version, speed_unit):
    """A #928 baseline from the fixture's hours, with 24 entries per list."""
    spec = SCORING["baselines"][name]
    unit = SCORING["unit"]
    configuration = SCORING["configuration"]
    classes = {}
    for class_type in ("Vehicle", "Human"):
        hours = spec["hours"].get(class_type, {})
        speeds = [
            [s / unit for s in hours.get(str(h), {}).get("speeds", [])]
            for h in range(24)
        ]
        thresholds = [
            hours[str(h)]["threshold"] / unit if str(h) in hours else None
            for h in range(24)
        ]
        classes[class_type] = {
            "t_speed": configuration[class_type]["t_speed"],
            "percentile": configuration[class_type]["percentile"],
            "sample_counts": [len(values) for values in speeds],
            "speeds": speeds,
            "thresholds": thresholds,
        }
    return {
        "id": spec["id"],
        "camera_id": SCORING["camera_id"],
        "data_period": dict(SCORING["period"]),
        "speed_unit": speed_unit,
        "metric_version": metric_version,
        "timezone": spec["timezone"],
        "classes": classes,
    }


def training_records(name):
    """Completed tracks of the training day whose samples are the baseline's
    speeds: one track per speed, in the speed's hour."""
    spec = SCORING["baselines"][name]
    records = []
    for class_type, hours in spec["hours"].items():
        camera_class = "Car" if class_type == "Vehicle" else "Human"
        length = SCORING["configuration"][class_type]["t_speed"]
        for hour, entry in hours.items():
            for index, speed in enumerate(entry["speeds"]):
                day = SCORING["training_day"]
                start = f"{day}T{int(hour):02d}:{index:02d}:00+00:00"
                key = f"train-{name}-{class_type}-{hour}-{index}"
                records.append(
                    track_completed(
                        key, [speed] * length, camera_class, start, SCORING["camera_id"]
                    )
                )
    return records


def readiness_baseline(camera):
    """Camera's #928 baseline from high_speed_readiness.json's counts per
    class and hour, every sample with the same speed."""
    spec = READINESS["baselines"][str(camera)]
    configuration = READINESS["configuration"]
    speed = READINESS["speed"]
    classes = {}
    for class_type in ("Vehicle", "Human"):
        counts = spec["counts"].get(class_type, {})
        sample_counts = [counts.get(str(hour), 0) for hour in range(24)]
        classes[class_type] = {
            "t_speed": configuration[class_type]["t_speed"],
            "percentile": configuration[class_type]["percentile"],
            "sample_counts": sample_counts,
            "speeds": [[speed] * count for count in sample_counts],
            "thresholds": [speed if count else None for count in sample_counts],
        }
    return {
        "id": spec["id"],
        "camera_id": int(camera),
        "data_period": dict(spec["period"]),
        "speed_unit": "image units per second",
        "metric_version": "1",
        "timezone": spec["timezone"],
        "classes": classes,
    }


def version_configuration(name, camera_id):
    """A saved high_speed.json of high_speed_versions.json for the camera."""
    return copy.deepcopy(VERSIONS["configurations"][name]) | {"camera_id": camera_id}


def version_timeline(name):
    """The version scenario as ("frame", t, camera_id, detections) and
    ("version", t, camera_id, configuration name) items in delivery order."""
    scenario = VERSIONS["scenarios"][name]
    frames = {}
    for spec in scenario["tracks"]:
        for t, x, class_type in track_observations(spec):
            detection = (spec["track"], x, class_type)
            frames.setdefault((t, spec["camera"]), []).append(detection)
    items = [
        ("frame", t, camera_id, detections)
        for (t, camera_id), detections in sorted(frames.items())
    ]
    for change in scenario["versions"]:
        index = next(
            (i for i, item in enumerate(items) if item[1] > change["t"]), len(items)
        )
        item = ("version", change["t"], change["camera"], change["configuration"])
        items.insert(index, item)
    return items


def version_scoring_configuration(*changes):
    """high_speed_scoring.json's configuration with the named
    high_speed_versions.json changes and a version naming them."""
    result = scoring_configuration()
    for name in changes:
        for key, value in VERSIONS["statistical_changes"][name].items():
            result[key] = result[key] | value if isinstance(value, dict) else value
    result["version"] = "-".join([result["version"], *changes])
    return result


def obstruction_time(seconds):
    """The time seconds after obstruction_windows.json's origin, written as
    the camera writes frame_time."""
    moment = OBSTRUCTION_ORIGIN + timedelta(seconds=seconds)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def obstruction_record(camera_id, seconds, detections, line):
    """A normalised frame record (data model 02, section 12.2) of the camera
    at seconds after origin, with detections as [track, class] pairs."""
    raw_ref = f"{camera_id}/camera_obstruction.jsonl:{line}"
    found = [
        {
            "object_track_id": OBSTRUCTION["tracks"][track],
            "class_type": class_type,
            "class_score": None if class_type is None else 0.875,
            "box": dict(OBSTRUCTION["box"]),
        }
        for track, class_type in detections
    ]
    return {
        "record_type": "frame",
        "schema_version": 1,
        "record_id": hashlib.sha256(
            f"frame|1|{camera_id}|{raw_ref}".encode()
        ).hexdigest()[:16],
        "camera_id": camera_id,
        "frame_time": obstruction_time(seconds),
        "published_at": obstruction_time(seconds + 0.7),
        "raw_ref": raw_ref,
        "image": dict(OBSTRUCTION["image"]),
        "detections": found,
        "ended_track_ids": [],
    }


def obstruction_frames(steps):
    """The steps' frames as {seconds: detections}: a stream's empty frames,
    and the frames its at steps add or replace."""
    frames = {}
    for step in steps:
        if "stream" in step:
            start, until, every = step["stream"]
            k = 0
            while start + k * every < until:
                frames.setdefault(start + k * every, [])
                k += 1
        elif "at" in step:
            frames[step["at"]] = step["detections"]
    return frames


def obstruction_timeline(name):
    """The case's ("frame", seconds, camera_id, record), ("rejected",
    seconds, camera_id) and ("gap", seconds, camera_id) items in delivery
    order: by time, a rejection or gap before a frame at the same time, and
    camera 1 before camera 2."""
    items = []
    for camera, steps in OBSTRUCTION["cases"][name]["cameras"].items():
        camera_id = int(camera)
        frames = obstruction_frames(steps)
        for line, seconds in enumerate(sorted(frames), 1):
            record = obstruction_record(camera_id, seconds, frames[seconds], line)
            items.append(
                ((seconds, 1, camera_id), ("frame", seconds, camera_id, record))
            )
        for step in steps:
            for kind in ("rejected", "gap"):
                if kind in step:
                    key = (step[kind], 0, camera_id)
                    items.append((key, (kind, step[kind], camera_id)))
    return [item for _, item in sorted(items, key=lambda pair: pair[0])]


def obstruction_window_seconds(name):
    return OBSTRUCTION["cases"][name].get(
        "window_seconds", OBSTRUCTION["window_seconds"]
    )


def obstruction_expected(name):
    """The case's expected windows with start and end written as frame_time
    is, and closed_by in seconds after origin."""
    return [
        window
        | {
            "start": obstruction_time(window["start"]),
            "end": obstruction_time(window["end"]),
        }
        for window in OBSTRUCTION_EXPECTED["cases"][name]
    ]


def blocked_view_regions(name):
    """{region: pattern} of a blocked_view.json scene, over its base scene."""
    scene = BLOCKED_VIEW["scenes"][name]
    if "base" in scene:
        regions = blocked_view_regions(scene["base"])
    else:
        names = [
            f"r{row + 1}c{column + 1}"
            for row in range(BLOCKED_VIEW["rows"])
            for column in range(BLOCKED_VIEW["columns"])
        ]
        regions = dict.fromkeys(names, scene["default"])
    return regions | scene.get("regions", {})


def blocked_view_pixels(name):
    """The scene as 64 x 36 greyscale bytes, row by row."""
    width, height = BLOCKED_VIEW["width"], BLOCKED_VIEW["height"]
    tile_width = width // BLOCKED_VIEW["columns"]
    tile_height = height // BLOCKED_VIEW["rows"]
    levels = BLOCKED_VIEW["levels"]
    pixels = bytearray([BLOCKED_VIEW["background"]]) * (width * height)
    for region, pattern in blocked_view_regions(name).items():
        row, column = int(region[1]) - 1, int(region[3]) - 1
        for (x, y), kind in zip(
            BLOCKED_VIEW["slots"], BLOCKED_VIEW["patterns"][pattern], strict=True
        ):
            if kind is None:
                continue
            at = (row * tile_height + y) * width + column * tile_width + x
            if kind == "dimer":
                pixels[at] = levels["edge"]
                pixels[at + 1] = levels["half"]
            else:
                pixels[at] = levels[kind]
    return bytes(pixels)


class BlockedViewBuffer:
    """A fictional video buffer folder (company1.video.segments): one .csv
    index of name,start,end and .ts files whose bytes only name them. decode
    is a stub decoder: it records the segments it is asked for and answers
    the scene's pixels, or None for an unreadable segment."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.index = self.folder / "run.csv"
        self.scenes = {}
        self.written = {}
        self.decoded = []

    def add(self, scene, end, *, readable=True, present=True):
        """Index a segment that ends at end (epoch seconds) and shows scene;
        present=False indexes a segment whose file is gone."""
        name = f"run-{len(self.scenes) + 1:06d}.ts"
        start = end - BLOCKED_VIEW["buffer"]["segment_seconds"]
        if present:
            self.write(self.folder / name, f"fictional segment {name}".encode())
        lines = self.index.read_bytes() if self.index.exists() else b""
        self.write(self.index, lines + f"{name},{start},{end}\n".encode())
        self.scenes[name] = scene if readable else None
        return name

    def write(self, path, content):
        path.write_bytes(content)
        self.written[path] = (content, path.stat().st_mtime_ns)

    def prune(self):
        """Delete every segment file, as the buffer's retention does."""
        for path in list(self.written):
            if path.suffix == ".ts":
                path.unlink()
                del self.written[path]

    def decode(self, path):
        name = Path(path).name
        self.decoded.append(name)
        scene = self.scenes.get(name)
        return None if scene is None else blocked_view_pixels(scene)
