"""#1010 (FR-337, FR-340, FR-342) at the Handovers.observe boundary."""

import importlib
import json
from copy import deepcopy
from unittest.mock import Mock

import pytest
from tests.python.ct3_bag_handover_support import (
    CONFIGURATION,
    DATA,
    frame_records,
    load_series,
)

MODULE = "company1.rules.bag_handover"
PERSON_SERIES = load_series("bag-handover-1009", "boundaries.json")
DETECTION_SERIES = load_series("bag-handover-1010", "meetings.json")
EXPECTED = json.loads(
    (DATA / "expected_results/ct3/bag-handover-1010/detection.json").read_text()
)

RESULT_FIELDS = (
    "receiver_track_id",
    "giver_track_id",
    "meeting_time",
    "event_time",
    "bounding_box",
)


class HandoverNotImplemented(AssertionError):
    """The #1010 detector is still missing."""


pytestmark = pytest.mark.issue(1010)


def handover_module():
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise HandoverNotImplemented("#1010 requires bag_handover.Handovers") from error
    if not callable(getattr(module, "Handovers", None)):
        raise HandoverNotImplemented("#1010 requires bag_handover.Handovers")
    return module


def pending_persons(monkeypatch, module, track_ids):
    calls = []

    def bag_changes(person_a, person_b, meeting_time, now, configuration):
        calls.append(({person_a, person_b}, meeting_time, now, dict(configuration)))
        return {"status": "pending"}, {"status": "pending"}

    persons = Mock(spec_set=["observe", "is_person", "ended", "has_bag", "bag_changes"])
    persons.is_person.side_effect = lambda track_id: track_id in track_ids.values()
    persons.ended.return_value = False
    persons.has_bag.side_effect = lambda track_id: track_id == track_ids["giver"]
    persons.bag_changes.side_effect = bag_changes
    monkeypatch.setattr(module, "Persons", lambda: persons, raising=False)
    return calls


@pytest.mark.parametrize("case", EXPECTED["geometry"])
def test_48_ct3_48_meeting_includes_the_expanded_box_edge(monkeypatch, case):
    series = DETECTION_SERIES
    scenario = series["scenarios"][case]
    frames = frame_records(series, scenario)
    configuration = dict(CONFIGURATION)
    module = handover_module()
    calls = pending_persons(monkeypatch, module, series["tracks"])
    detector = module.Handovers()

    for at, frame in frames.items():
        if at > scenario["meeting"]:
            break
        detector.observe(deepcopy(frame), configuration)

    meeting = EXPECTED["geometry"][case]
    if meeting is None:
        assert calls == []
    else:
        assert calls
        assert calls[0][1] == frames[meeting]["frame_time"]


def test_48_ct3_49_pending_checks_receive_both_people_and_keep_first_meeting(
    monkeypatch,
):
    expected = EXPECTED["polling"]
    series = DETECTION_SERIES
    frames = frame_records(series, series["scenarios"][expected["case"]])
    configuration = dict(CONFIGURATION)
    module = handover_module()
    calls = pending_persons(monkeypatch, module, series["tracks"])
    detector = module.Handovers()

    for frame in frames.values():
        detector.observe(deepcopy(frame), configuration)

    pair = {series["tracks"]["giver"], series["tracks"]["receiver"]}
    meeting_time = frames[expected["meeting"]]["frame_time"]
    assert calls == [
        (pair, meeting_time, frames[at]["frame_time"], CONFIGURATION)
        for at in expected["now"]
    ]


def assert_handovers(case):
    series = PERSON_SERIES if case in PERSON_SERIES["scenarios"] else DETECTION_SERIES
    frames = frame_records(series, series["scenarios"][case])
    expected = EXPECTED["results"][case]
    projected = {}
    first_result = None
    if expected is not None:
        receiver_id = series["tracks"]["receiver"]
        report = frames[expected["first_report"]]
        receiver = next(
            item
            for item in report["detections"]
            if item["object_track_id"] == receiver_id and item["carries_bag"] is True
        )
        projected = {
            "receiver_track_id": receiver_id,
            "giver_track_id": series["tracks"][expected["giver"]],
            "meeting_time": frames[expected["meeting"]]["frame_time"],
            "event_time": report["frame_time"],
            "bounding_box": receiver["box"],
        }
        first_result = expected["first_result"]

    module = handover_module()
    if not callable(getattr(getattr(module, "Persons", None), "bag_changes", None)):
        pytest.skip("This replay requires the real #1009 Persons.bag_changes")

    detector = module.Handovers()
    configuration = dict(CONFIGURATION)
    found = []
    for at, frame in frames.items():
        for handover in detector.observe(deepcopy(frame), configuration):
            result = deepcopy({field: handover[field] for field in RESULT_FIELDS})
            if not any(result == earlier for _, earlier in found):
                found.append((at, result))

    assert found == ([(first_result, projected)] if expected is not None else []), case


@pytest.mark.parametrize(
    "case",
    [
        "handover",
        "giver-leaves",
        "window-inside",
        "both-carry",
        "neither-carries",
        "never-meet",
        "occlusion",
        "window-outside",
    ],
)
def test_48_ct3_50_handover_requires_a_meeting_and_complementary_changes(case):
    assert_handovers(case)


@pytest.mark.parametrize("case", ["nearest", "tie"])
def test_48_ct3_51_first_meeting_distance_selects_giver_and_first_report(case):
    assert_handovers(case)


@pytest.mark.issue(1227)
def test_48_ct3_67_meeting_survives_brief_post_meeting_bag_retention():
    from tests.python.ct3_bag_handover_support import (
        delayed_handover_configuration,
        delayed_handover_frames,
    )

    series, frames = delayed_handover_frames()
    detector = handover_module().Handovers()
    found = [
        (at, result)
        for at, frame in frames.items()
        for result in detector.observe(
            deepcopy(frame), delayed_handover_configuration()
        )
    ]
    assert len(found) == 1, found
    at, result = found[0]
    assert 6.5 < at <= series["scenarios"]["delayed-transfer"]["confirmed"]
    assert result == {
        "giver_track_id": series["tracks"]["giver"],
        "receiver_track_id": series["tracks"]["receiver"],
        "meeting_time": frames[4]["frame_time"],
        "event_time": frames[4.6]["frame_time"],
        "bounding_box": frames[4.6]["detections"][1]["box"],
    }


@pytest.mark.issue(1227)
@pytest.mark.parametrize(
    "case", ["no-transfer", "both-carry", "never-meet", "occlusion", "window-outside"]
)
def test_48_ct3_69_delayed_transfer_preserves_negative_controls(case):
    from tests.python.ct3_bag_handover_support import (
        delayed_handover_configuration,
        delayed_handover_frames,
    )

    _, frames = delayed_handover_frames(case)
    detector = handover_module().Handovers()
    found = [
        result
        for frame in frames.values()
        for result in detector.observe(
            deepcopy(frame), delayed_handover_configuration()
        )
    ]
    assert found == [], (case, found)
    _, control = delayed_handover_frames("immediate-transfer")
    positive = handover_module().Handovers()
    assert (
        len(
            [
                result
                for frame in control.values()
                for result in positive.observe(
                    deepcopy(frame), delayed_handover_configuration()
                )
            ]
        )
        == 1
    ), "the same detector must recognize an immediate transfer"
