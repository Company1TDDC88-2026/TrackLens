"""The labelled scenarios of the detection suite (#1197) as runnable cases.

tests/data/expected_results/nightly/detection-scenarios.json lists each
scenario with its input, its expected events, the detector it checks and a
kind. LOADERS[kind](entry, work) turns it into cases: (name, events), the
events the detectors published for the case and the ones it expects, each
for the entry's detectors only. Each case runs in its own temporary folder.

A scenario's frames and settings come from the helpers its own tests use, so
the cases replay what those tests check, from start to end without restarts,
saves or pruning between frames. The expected events are reduced to what the
matching needs (tests/python/nightly/detection/scoring.py).
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

from tests.python.nightly.detection import runner, scoring

from company1.config import load_camera_config, load_cameras

ROOT = runner.ROOT
DATA = ROOT / "tests/data"
LIST = DATA / "expected_results/nightly/detection-scenarios.json"


def load(path):
    return json.loads((ROOT / path).read_text())


def expected_event(camera_id, track_id, event_type, detector, at=None):
    event = {
        "camera_id": camera_id,
        "object_track_id": track_id,
        "event_type": event_type,
        "detector": detector,
    }
    if event_type in scoring.GROUP_TYPES:
        event.update(start=at, end=at)
    return event


def scored(entry, found):
    """Only the events of the entry's detectors."""
    return [e for e in found if scoring.detector_of(e) in entry["detectors"]]


def defaults_with(name, values):
    """A defaults file of config/defaults with some defaults replaced."""
    content = json.loads((ROOT / "config/defaults" / name).read_text())
    for key, value in values.items():
        content[key]["default"] = value
    return {name: content}


def frame_line(record):
    """A normalised frame record (data model 02, 12.2) as the camera's
    frame.v1 message, for scenarios written as records."""
    detections = [
        {"object_track_id": d["object_track_id"], "bounding_box": d["box"]}
        | (
            {"class": {"type": d["class_type"], "score": d["class_score"]}}
            if d["class_type"] is not None
            else {}
        )
        for d in record["detections"]
    ]
    data = {"channel_id": 1, "timestamp": record["frame_time"]}
    if detections:
        data["detections"] = detections
    if record["ended_track_ids"]:
        data["track_events"] = [
            {"type": "TrackEnded", "object_track_id": track}
            for track in record["ended_track_ids"]
        ]
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "method": "data-hub_v1:topicSample",
            "params": {
                "data": data,
                "instance": {"channel_id": 1},
                "isHistorical": False,
                "subscriptionId": "nightly-detection",
                "timestamp": record["published_at"],
                "topic": "com.axis.scene.frame.v1",
            },
        }
    )


def frames_case(entry, work, cameras, frames, expected, rules=(), defaults=None):
    runner.write_frames(work / "frames", frames)
    found = runner.run_frames(work, cameras, work / "frames", rules, defaults)
    return scored(entry, found), expected


def hallway(entry, work):
    """The ten-minute hallway, generated as the performance suite does."""
    stream = work / "stream"
    subprocess.run(
        [sys.executable, str(ROOT / entry["input"]), "--out", str(stream)],
        cwd=ROOT,
        check=True,
    )
    camera = load_camera_config(stream / "camera-1.json")
    rule = load(entry["rule"])
    rule.pop("camera_id")
    messages = [json.loads(line) for line in (stream / "stream.jsonl").open()]
    found = runner.run_tracks(
        work, camera, messages, [(camera.camera_id, "wrong_direction", rule)]
    )
    expected = [
        expected_event(e["camera_id"], e["object_track_id"], e["event_type"], "rule")
        for e in json.loads((stream / "expected-events.json").read_text())
    ]
    yield "ten-minute", (scored(entry, found), expected)


def overcrowding(entry, work):
    """#849: two cameras' frame buffers; Overcrowding learns as it reads."""
    wanted = load(entry["expected"])
    cameras = load_cameras(",".join(str(ROOT / p) for p in entry["cameras"]))
    frames = {
        camera: [
            line
            for path in sorted((ROOT / entry["input"] / str(camera)).glob("*.jsonl"))
            for line in path.read_text().splitlines()
        ]
        for camera in wanted["cameras"]
    }
    expected = [
        expected_event(
            e["camera_id"],
            e["object_track_id"],
            e["event_type"],
            e["detector"],
            e["event_time"],
        )
        for e in wanted["events"]
    ]
    yield "events", frames_case(entry, work, cameras, frames, expected)


def tailgating(entry, work):
    """#1239: every scenario with the camera's saved Tailgating rule."""
    from tests.python.level2.ct2.test_ct2_tailgating_frames_runtime import (
        CAMERA,
        SCENARIOS,
        raw_lines,
    )

    wanted = load(entry["expected"])
    for name, spec in SCENARIOS["scenarios"].items():
        configuration = SCENARIOS["configuration"] | spec.get("configuration", {})
        expected = [
            expected_event(
                CAMERA.camera_id,
                SCENARIOS["tracks"][e["follower"]],
                "tailgating",
                "rule",
            )
            for e in wanted["scenarios"][name]
        ]
        yield (
            name,
            frames_case(
                entry,
                work / name,
                [CAMERA],
                {CAMERA.camera_id: raw_lines(name)},
                expected,
                [(CAMERA.camera_id, "tailgating", configuration)],
            ),
        )


def bag_handover(entry, work):
    """#1013: the raw frames of each scenario, with that folder's defaults."""
    samples = ROOT / entry["input"]
    camera = load_camera_config(samples / "camera_1.json")
    rows = [json.loads(line) for line in (samples / "frames.jsonl").open()]
    defaults = {"bag_handover.json": load(entry["defaults"])}
    for name, wanted in load(entry["expected"]).items():
        lines = [json.dumps(r["message"]) for r in rows if r["scenario"] == name]
        expected = [
            expected_event(
                wanted["camera_id"],
                wanted["object_track_id"],
                wanted["event_type"],
                wanted["detector"],
            )
        ]
        yield (
            name,
            frames_case(
                entry,
                work / name,
                [camera],
                {camera.camera_id: lines},
                expected,
                [(camera.camera_id, "bag_handover", {"enabled": True})],
                defaults,
            ),
        )


def vehicle_events(wanted, camera_id):
    """The expected events of a vehicle exit/entry scenario: a list, its
    "full" phase or its "events". #863's events leave out their one camera."""
    if isinstance(wanted, dict):
        wanted = wanted.get("full", wanted.get("events", []))
    return [
        expected_event(
            e.get("camera_id", camera_id), e["object_track_id"], e["event_type"], "rule"
        )
        for e in wanted
    ]


def vehicle_case(entry, work, name, camera_files, lines_by_camera, overrides):
    cameras = [load_camera_config(path) for path in camera_files]
    cameras = [c for c in cameras if c.camera_id in lines_by_camera]
    defaults = defaults_with("vehicle_exit_entry.json", overrides)
    expected = vehicle_events(load(entry["expected"])[name], cameras[0].camera_id)
    rules = [(c.camera_id, "vehicle_exit_entry", {"enabled": True}) for c in cameras]
    return frames_case(
        entry, work / name, cameras, lines_by_camera, expected, rules, defaults
    )


def vehicle_exit_entry(entry, work):
    """#864 to #1188: frames.jsonl rows per scenario. Scenarios whose steps
    reset, restart or change the configuration are left out."""
    samples = ROOT / entry["input"]
    manifest = json.loads((samples / "scenarios.json").read_text())
    rows = [json.loads(line) for line in (samples / "frames.jsonl").open()]
    for name, spec in manifest["scenarios"].items():
        if any(set(step) - {"phase"} for step in spec.get("steps", [])):
            continue
        if set(spec.get("phases", {"full": 0})) != {"full"}:
            continue
        cameras = (
            [samples / spec["camera"]]
            if "camera" in spec
            else sorted(samples.glob("camera*.json"))
        )
        default = load_camera_config(cameras[0]).camera_id
        lines = {}
        for row in rows:
            if row["scenario"] == name:
                camera = row.get("camera_id", default)
                lines.setdefault(camera, []).append(json.dumps(row["message"]))
        yield (
            name,
            vehicle_case(
                entry,
                work,
                name,
                cameras,
                lines,
                spec.get("configuration_overrides", {}),
            ),
        )


def vehicle_exit_entry_cases(entry, work):
    """#863: one frame file and camera per case."""
    samples = ROOT / entry["input"]
    manifest = json.loads((samples / "cases.json").read_text())
    for name, case in manifest["cases"].items():
        camera = load_camera_config(samples / case["camera"])
        lines = (samples / case["frames"]).read_text().splitlines()
        yield (
            name,
            vehicle_case(
                entry,
                work,
                name,
                [samples / case["camera"]],
                {camera.camera_id: lines},
                case.get("configuration", {}),
            ),
        )


def frame_rules(entry, work):
    """#640: the sequences that only write frames, with their saved rules."""
    from tests.python.level2.ct1.test_ct1_frame_rules import (
        SAMPLES,
        frames_of,
    )
    from tests.python.level2.ct1.test_ct1_frame_rules import (
        frame_line as rules_frame_line,
    )

    wanted = load(entry["expected"])
    cameras = load_cameras(",".join(str(ROOT / p) for p in entry["cameras"]))
    defaults = defaults_with(
        "long_dwell.json", {"max_gap_seconds": SAMPLES["max_gap_seconds"]}
    )
    for name, spec in SAMPLES["sequences"].items():
        if any({"run", "save", "prune"} & set(step) for step in spec["steps"]):
            continue
        frames = {}
        for step in spec["steps"]:
            for t in frames_of(step):
                frames.setdefault(step.get("camera", 1), []).append(
                    (t, rules_frame_line(t, step["d"]))
                )
        rules = [
            (
                int(camera),
                SAMPLES["rules"][rule]["type"],
                SAMPLES["rules"][rule]["values"],
            )
            for camera, names in spec["configs"].items()
            for rule in names
        ]
        expected = [
            expected_event(
                e["camera"], SAMPLES["tracks"][e["track"]], e["rule"], "rule"
            )
            for e in wanted[name]
        ]
        lines = {
            camera: [line for _, line in sorted(f)] for camera, f in frames.items()
        }
        yield (
            name,
            frames_case(entry, work / name, cameras, lines, expected, rules, defaults),
        )


def man_down(entry, work):
    """#553: the sequences the runtime tests replay, with their settings."""
    from tests.python.ct4_support import EXPECTED, SAMPLES, records

    runtime = load(entry["settings"])
    cameras = load_cameras(",".join(str(ROOT / p) for p in entry["cameras"]))
    defaults = defaults_with(
        "man_down.json", {"max_gap_seconds": runtime["max_gap_seconds"]}
    )
    for name in entry["cases"]:
        spec = SAMPLES["sequences"][name]
        frames = {}
        for record in records(name):
            frames.setdefault(record["camera_id"], []).append(frame_line(record))
        rules = [
            (
                camera,
                "man_down",
                copy.deepcopy(
                    runtime["settings"][spec["configs"].get(str(camera), "a")]
                ),
            )
            for camera in frames
        ]
        expected = [
            expected_event(
                e["camera"], SAMPLES["tracks"][e["track"]], "man_down", "rule"
            )
            for e in EXPECTED[name]["events"]
        ]
        yield (
            name,
            frames_case(entry, work / name, cameras, frames, expected, rules, defaults),
        )


def high_speed(entry, work):
    """#918: the live scenarios without resets or rejected frames."""
    from tests.python.ct1_support import frame_camera
    from tests.python.ct5_support import LIVE, LIVE_EXPECTED, raw_frame, timeline

    for name, spec in LIVE["scenarios"].items():
        if spec.get("interrupts"):
            continue
        frames = {}
        for item in timeline(name):
            frames.setdefault(item[2], []).append(raw_frame(item))
        cameras = [
            frame_camera(camera_id=camera, host=f"mock-camera-{camera}.invalid")
            for camera in frames
        ]
        rules = []
        for camera, configuration in spec["configurations"].items():
            values = copy.deepcopy(LIVE["configurations"][configuration])
            for key in ("version", "camera_id", "speed_unit"):
                values.pop(key, None)
            rules.append((int(camera), "high_speed", values))
        expected = [
            expected_event(camera, LIVE["tracks"][track], "high_speed", "rule")
            for camera, track, _class, _t in LIVE_EXPECTED["events"][name]
        ]
        yield name, frames_case(entry, work / name, cameras, frames, expected, rules)


LOADERS = {
    "hallway": hallway,
    "overcrowding": overcrowding,
    "tailgating": tailgating,
    "bag_handover": bag_handover,
    "vehicle_exit_entry": vehicle_exit_entry,
    "vehicle_exit_entry_cases": vehicle_exit_entry_cases,
    "frame_rules": frame_rules,
    "man_down": man_down,
    "high_speed": high_speed,
}


def entries():
    return json.loads(LIST.read_text())["scenarios"]


def run(entry, work):
    """[(case name, found, expected)] of one entry of the scenario list."""
    work = Path(work)
    return [
        (name, found, expected)
        for name, (found, expected) in LOADERS[entry["kind"]](entry, work)
    ]
