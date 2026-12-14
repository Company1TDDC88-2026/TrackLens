"""#548, FR-162/168: pure observations from normalized person detections.

Approved internal test contract (test issue #572):
company1.derivation.man_down.observation(detection, image, frame_time)
returns None for excluded boxes/classes, or a dict containing object_track_id,
frame_time and ratio. Input detection uses the frame contract's class_type and
box; image supplies width/height. No state machine, capture or HTTP API is
introduced by this contract. A rejected box supplies no timestamped evidence;
the later state machine owns latest-valid timestamps and continuity resets.

Missing production code raises an explicit TDD assertion on invocation. This
is an unimplemented boundary, not proof that behavior assertions have run.
Other import/setup errors remain errors rather than expected failures.
"""

import copy
import importlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads((ROOT / "tests/data/samples_data/ct4/observations.json").read_text())
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/observations.json").read_text()
)
MODULE = "company1.derivation.man_down"


class MissingObservation(AssertionError):
    """The approved #548 production callable has not been implemented."""


def observation(detection, image, frame_time):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingObservation(f"#548 requires {MODULE}.observation")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "observation"):
        raise MissingObservation(f"#548 requires {MODULE}.observation")
    return module.observation(detection, image, frame_time)


def detection(case):
    result = copy.deepcopy(DATA["person"])
    result["box"] = copy.deepcopy(case["box"])
    return result


def invalid_detection(case):
    result = copy.deepcopy(DATA["person"])
    if "box" in case:
        result["box"] = copy.deepcopy(case["box"])
    elif case["value"] == "missing":
        del result["box"][case["coordinate"]]
    else:
        result["box"][case["coordinate"]] = float(case["value"])
    return result


@pytest.mark.issue(548)
@pytest.mark.parametrize("case", DATA["basic"], ids=lambda case: case["id"])
def test_46_100_valid_box_ratio(case):
    result = observation(detection(case), case["image"], DATA["frame_time"])
    assert result["ratio"] == pytest.approx(EXPECTED[case["id"]])
    assert result["object_track_id"] == DATA["person"]["object_track_id"]
    assert result["frame_time"] == DATA["frame_time"]


@pytest.mark.issue(548)
@pytest.mark.parametrize("case", DATA["transformed"], ids=lambda case: case["id"])
def test_46_101_ratio_translation_and_scaling(case):
    result = observation(detection(case), case["image"], DATA["frame_time"])
    assert result["ratio"] == pytest.approx(EXPECTED[case["id"]])


@pytest.mark.issue(548)
@pytest.mark.parametrize("case", DATA["aspect"], ids=lambda case: case["id"])
def test_46_102_ratio_uses_image_aspect(case):
    result = observation(detection(case), case["image"], DATA["frame_time"])
    assert result["ratio"] == pytest.approx(EXPECTED[case["id"]])


@pytest.mark.issue(548)
@pytest.mark.parametrize("case", DATA["invalid"], ids=lambda case: case["id"])
def test_46_103_invalid_geometry_is_excluded(case):
    assert (
        observation(invalid_detection(case), DATA["image"], DATA["frame_time"]) is None
    )


@pytest.mark.issue(548)
@pytest.mark.parametrize("class_type", DATA["non_person"])
def test_46_104_non_person_is_excluded(class_type):
    person = copy.deepcopy(DATA["person"])
    person["class_type"] = class_type
    assert observation(person, DATA["image"], DATA["frame_time"]) is None


@pytest.mark.issue(548)
@pytest.mark.parametrize("case", DATA["invalid"], ids=lambda case: case["id"])
def test_46_105_invalid_box_does_not_refresh_observation(case):
    person = copy.deepcopy(DATA["person"])
    latest = observation(person, DATA["image"], DATA["frame_time"])
    latest_before = copy.deepcopy(latest)
    invalid = invalid_detection(case)
    invalid_before = copy.deepcopy(invalid)
    assert observation(invalid, DATA["image"], DATA["later_time"]) is None
    assert latest == latest_before
    # repr also compares NaN-containing fixtures without NaN != NaN ambiguity.
    assert repr(invalid) == repr(invalid_before)
    assert latest["frame_time"] == DATA["frame_time"]
