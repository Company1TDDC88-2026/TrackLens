"""#1011, case 11 (FR-345, #1000): the bag handover adapter's reset and state
round trip (test issue #1101). 48-CT3-13 and 48-CT3-14.

Test contract agreed in #1101: create() from
company1.derivation.frame_detectors.bag_handover returns the #832 detector.
reset(camera_id, cause) removes that camera's active persons, bags and
meetings entirely and leaves every other camera as it was. A camera's
emitted-event history entry is created only when that camera first reports
an event, so a camera without events leaves nothing behind after its reset.
restore_state() of an exported state reproduces it and the results that
follow.

The frames are normalised here and given the camera's carries_bag (true or
null) explicitly, so they do not depend on #1007. The configuration is the
FR-344 defaults with a test version, not #1008's loader. Exports are compared
with each other, never field by field, so the tests hold whatever state
#1009, #1010 and #1013 add. The fixtures contain no handover, so retained
event history is verified by #1013 (case 11). The xfail is not strict: every
test first imports the adapter module, which only #1011 adds.
"""

import copy
import importlib
import json
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct3/bag-handover-1011"
SCENARIOS = json.loads((SAMPLES / "scenarios.json").read_text())
DEFAULTS = json.loads(
    (DATA / "expected_results/ct3/bag-handover-defaults.json").read_text()
)
CONFIGURATION = DEFAULTS["values"] | {"version": SCENARIOS["configuration_version"]}

pytestmark = pytest.mark.issue(1011)


def create():
    # imported here, so this file collects before #1011 adds the module
    module = importlib.import_module("company1.derivation.frame_detectors.bag_handover")
    return module.create()


def frame_records():
    rows = [
        json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
    ]
    assert len(rows) == SCENARIOS["frame_count"]
    frames = []
    for number, row in enumerate(rows, start=1):
        camera = load_camera_config(SAMPLES / f"camera_{row['camera_id']}.json")
        kind, frame = normalise_frame(
            json.dumps(row["message"]), camera, f"{camera.camera_id}/x:{number}"
        )
        assert kind == "frame", frame
        reported = row["message"]["params"]["data"]["detections"]
        for detection, source in zip(frame["detections"], reported, strict=True):
            detection["carries_bag"] = source["class"].get("carries_bag")
        frames.append(frame)
    return frames


FRAMES = frame_records()


def fed(frames):
    detector = create()
    for frame in frames:
        detector.process(copy.deepcopy(frame), dict(CONFIGURATION))
    return detector


def exported(detector):
    return json.loads(json.dumps(detector.export_state()))


@pytest.mark.parametrize("cause", SCENARIOS["resets"])
def test_48_ct3_13_reset_clears_only_that_camera(cause):
    both = fed(FRAMES)
    only_camera_2 = fed([frame for frame in FRAMES if frame["camera_id"] == 2])

    both.reset(1, cause)

    assert exported(both) == exported(only_camera_2)


def test_48_ct3_14_state_round_trips_through_json():
    split = SCENARIOS["split"]
    original = fed(FRAMES[:split])
    state = exported(original)

    restored = create()
    restored.restore_state(copy.deepcopy(state))

    assert exported(restored) == state
    for frame in FRAMES[split:]:
        assert restored.process(
            copy.deepcopy(frame), dict(CONFIGURATION)
        ) == original.process(copy.deepcopy(frame), dict(CONFIGURATION))
    assert exported(restored) == exported(original)
