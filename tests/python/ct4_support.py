"""Shared helpers for the CT4 Man down tests of #549, #552 and #553 (test issues
#601, #603 and #604). Imported as tests.python.ct4_support, like ct1_support.

The frame sequences are in tests/data/samples_data/ct4/man_down.json and their
expected detections in tests/data/expected_results/ct4/man_down.json. Each
sequence becomes frame records in the shape of data model 02, section 12.2.

The callables come from the internal test contracts approved with the test
issues, in company1.derivation.man_down:

    ManDownDetector()                      #549
        .process(record, configuration) -> list of detections
        .tracks(camera_id) -> the object_track_ids holding state
    man_down_event(detection) -> event     #552
    publish(out, events)                   #552
    ManDownRuntime(frames_dir, out, cameras, store).step()   #553

A missing callable raises MissingManDown, so a test can be xfail on exactly that
and any other error still fails it.
"""

import copy
import importlib
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = json.loads((ROOT / "tests/data/samples_data/ct4/man_down.json").read_text())
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/man_down.json").read_text()
)
MODULE = "company1.derivation.man_down"
ORIGIN = datetime.fromisoformat(SAMPLES["origin"])
TRACK_NAMES = {track: name for name, track in SAMPLES["tracks"].items()}
VERSION_NAMES = {}
for _name, _configuration in SAMPLES["configurations"].items():
    VERSION_NAMES.setdefault(_configuration["version"], _name)


class MissingManDown(AssertionError):
    """An approved Man down production callable has not been implemented."""


def contract(name, issue):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingManDown(f"#{issue} requires {MODULE}.{name}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name):
        raise MissingManDown(f"#{issue} requires {MODULE}.{name}")
    return getattr(module, name)


def timestamp(t):
    """Seconds after the fixture origin, written as the camera writes time."""
    moment = ORIGIN + timedelta(seconds=t)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def configuration(name):
    return copy.deepcopy(SAMPLES["configurations"][name])


def detection(name, spec):
    return {
        "object_track_id": SAMPLES["tracks"][name],
        "class_type": spec.get("class_type", "Human"),
        "class_score": 0.9,
        "box": copy.deepcopy(SAMPLES["boxes"][spec["box"]]),
    }


def records(sequence):
    """The frame records of a sequence, in the order they are received."""
    frames = SAMPLES["sequences"][sequence]["frames"]
    built = []
    for index, frame in enumerate(frames):
        if "repeat_of" in frame:
            built.append(copy.deepcopy(built[frame["repeat_of"]]))
            continue
        camera = frame["camera"]
        raw_ref = frame.get(
            "raw_ref", f"{camera}/20261110T090000.000000Z.jsonl:{index + 1}"
        )
        built.append(
            {
                "record_type": "frame",
                "schema_version": 1,
                "record_id": f"{sequence}-{index:04d}",
                "camera_id": camera,
                "frame_time": timestamp(frame["t"]),
                "published_at": timestamp(frame["t"] + 0.75),
                "raw_ref": raw_ref,
                "image": copy.deepcopy(SAMPLES["images"][frame.get("image", "square")]),
                "detections": [
                    detection(name, spec) for name, spec in frame["d"].items()
                ],
                "ended_track_ids": [
                    SAMPLES["tracks"][name] for name in frame.get("ended", [])
                ],
            }
        )
    return built


def offset(event_time):
    return (datetime.fromisoformat(event_time) - ORIGIN).total_seconds()


def run(sequence, detector=None):
    """Feed a sequence to a detector. Returns its detections, each with the
    t of the frame that returned it, and the tracks checks of the expected
    file as (expected, actual) pairs."""
    if detector is None:
        detector = contract("ManDownDetector", 549)()
    spec = SAMPLES["sequences"][sequence]
    configured = {}
    checks = {
        (check["after"], check["camera"]): check
        for check in EXPECTED[sequence].get("tracks", [])
    }
    found, tracks = [], []
    for frame, record in zip(spec["frames"], records(sequence)):
        camera = record["camera_id"]
        if "set" in frame:
            configured[camera] = frame["set"]
        name = configured.setdefault(camera, spec["configs"].get(str(camera), "a"))
        for result in detector.process(record, configuration(name)):
            found.append((frame["t"], result))
        check = checks.pop((frame["t"], camera), None)
        if check is not None:
            expected = {SAMPLES["tracks"][n] for n in check["tracks"]}
            tracks.append((expected, set(detector.tracks(camera))))
    assert not checks, f"tracks checks never reached: {list(checks)}"
    return found, tracks


def summary(found):
    """Detections in the form of the expected file."""
    return [
        {
            "at": float(at),
            "camera": result["camera_id"],
            "track": TRACK_NAMES[result["object_track_id"]],
            "event_time": offset(result["event_time"]),
            "config": VERSION_NAMES[result["config_version"]],
        }
        for at, result in found
    ]


def expected(sequence):
    """The expected detections, with config names mapped to their version so
    configurations sharing a version compare equal."""
    events = copy.deepcopy(EXPECTED[sequence]["events"])
    for event in events:
        version = SAMPLES["configurations"][event["config"]]["version"]
        event["config"] = VERSION_NAMES[version]
        event["at"] = float(event["at"])
        event["event_time"] = float(event["event_time"])
    return events
