"""#1009 (FR-335, FR-336, FR-338, FR-339): the bag handover rule's persons,
their bags, track end, and the gain and loss checks (test issue #1103). 48-CT3-15 to 48-CT3-24.

Test contract agreed in #1103: Persons() from company1.rules.bag_handover
holds one camera's persons. observe(frame, configuration) takes a normalised
frame record and the flat FR-344 configuration. is_person, has_bag and ended
take a track id; gained and lost take a track id and the meeting frame's
frame_time. Every answer holds for the frames observed so far.

The frames are normalised here and given the camera's carries_bag (true or
null) explicitly, so they do not depend on #1007. The configuration is the
FR-344 defaults with a test version, not #1008's loader. The meeting time
comes from scenarios.json, so no meeting detection (#1010) is used. Every test creates Persons from company1.rules.bag_handover, alongside
#1008's configuration loader.

The supplemental tests (48-CT3-43 to 48-CT3-47 and 48-CT3-52) exercise the boundary
timelines and the joint status call. They pass both track IDs to
Persons.bag_changes, using the current frame time as now.
"""

import copy
import importlib
import json
from datetime import datetime
from pathlib import Path

import pytest
from tests.python.ct3_bag_handover_support import (
    bag_changes_by_person,
    load_series,
    sparse_handover_frames,
)
from tests.python.ct3_bag_handover_support import (
    frame_records as boundary_frames,
)

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct3/bag-handover-1009"
SCENARIOS = json.loads((SAMPLES / "scenarios.json").read_text())["scenarios"]
EXPECTED = json.loads(
    (DATA / "expected_results/ct3/bag-handover-1009/expected.json").read_text()
)
CONFIGURATION = {
    **json.loads(
        (DATA / "expected_results/ct3/bag-handover-defaults.json").read_text()
    )["values"],
    "version": "ct3-1009-test",
}

pytestmark = [
    pytest.mark.issue(1009),
]


def persons():
    # imported here, so this file collects before #1008 adds the module
    module = importlib.import_module("company1.rules.bag_handover")
    return module.Persons()


def frame_records(scenario):
    camera = load_camera_config(SAMPLES / "camera_1.json")
    frames = []
    lines = (SAMPLES / "frames.jsonl").read_text().splitlines()
    for number, line in enumerate(lines, start=1):
        row = json.loads(line)
        if row["scenario"] != scenario:
            continue
        kind, frame = normalise_frame(
            json.dumps(row["message"]), camera, f"1/frames.jsonl:{number}"
        )
        assert kind == "frame", frame
        reported = row["message"]["params"]["data"]["detections"]
        for detection, source in zip(frame["detections"], reported, strict=True):
            detection["carries_bag"] = (source.get("class") or {}).get("carries_bag")
        frames.append(frame)
    assert len(frames) == SCENARIOS[scenario]["frame_count"]
    return frames


def seconds(frame, start):
    return (
        datetime.fromisoformat(frame["frame_time"]) - datetime.fromisoformat(start)
    ).total_seconds()


def assert_checks(test_id, scenario):
    manifest = SCENARIOS[scenario]
    frames = frame_records(scenario)
    meeting = None
    if manifest["meeting"] is not None:
        meeting = next(
            frame["frame_time"]
            for frame in frames
            if abs(seconds(frame, manifest["start"]) - manifest["meeting"]) < 1e-6
        )
    checks = sorted(EXPECTED[test_id][scenario], key=lambda check: check["at"])
    rule = persons()
    remaining = iter(frames)
    observed = None
    answers = []
    for check in checks:
        while observed is None or seconds(observed, manifest["start"]) < check["at"]:
            observed = next(remaining)
            rule.observe(copy.deepcopy(observed), dict(CONFIGURATION))
        assert abs(seconds(observed, manifest["start"]) - check["at"]) < 1e-6
        track_id = manifest["tracks"][check["track"]]
        query = getattr(rule, check["check"])
        if check["check"] in ("gained", "lost"):
            answer = query(track_id, meeting)
        else:
            answer = query(track_id)
        answers.append((check["at"], check["check"], check["track"], answer))
    assert answers == [
        (check["at"], check["check"], check["track"], check["expected"])
        for check in checks
    ]


def test_48_ct3_15_latch_at_first_qualifying_human_detection():
    assert_checks("48-CT3-15", "latch")


def test_48_ct3_16_possession_needs_five_reports_within_two_seconds():
    assert_checks("48-CT3-16", "possession")


@pytest.mark.parametrize("scenario", ["gap", "track-ended"])
def test_48_ct3_17_track_ends_on_track_ended_or_gap(scenario):
    assert_checks("48-CT3-17", scenario)


def test_48_ct3_18_receiver_gains_and_giver_loses():
    assert_checks("48-CT3-18", "handover")


def test_48_ct3_19_giver_leaving_after_minimum_time_seen_loses():
    assert_checks("48-CT3-19", "giver-leaves")


def test_48_ct3_20_loss_needs_the_no_bag_time():
    assert_checks("48-CT3-20", "handover")


@pytest.mark.parametrize("scenario", ["both-carry", "neither-carries"])
def test_48_ct3_21_no_gain_or_loss_without_a_change(scenario):
    assert_checks("48-CT3-21", scenario)


def test_48_ct3_22_receiver_with_bag_on_entry_does_not_gain():
    assert_checks("48-CT3-22", "receiver-entry")


def test_48_ct3_23_gain_counts_only_within_handover_window():
    assert_checks("48-CT3-23", "window")


def test_48_ct3_24_occlusion_then_fresh_report_is_no_loss():
    assert_checks("48-CT3-24", "occlusion")


BOUNDARIES = load_series("bag-handover-1009", "boundaries.json")
BOUNDARY_EXPECTED = json.loads(
    (DATA / "expected_results/ct3/bag-handover-1009/boundaries.json").read_text()
)


class BagStateNotImplemented(AssertionError):
    """A required #1009 entry point is still missing."""


def boundary_persons():
    try:
        return persons()
    except ModuleNotFoundError as error:
        if error.name != "company1.rules.bag_handover":
            raise
        raise BagStateNotImplemented("#1009 requires bag_handover.Persons") from error
    except AttributeError as error:
        if error.name != "Persons":
            raise
        raise BagStateNotImplemented("#1009 requires bag_handover.Persons") from error


def replay_boundaries(rule, frames, checks, configuration):
    remaining = iter(frames.items())
    observed_at = None
    for check in checks:
        while observed_at is None or observed_at < check[0]:
            observed_at, frame = next(remaining)
            rule.observe(copy.deepcopy(frame), configuration)
        assert observed_at == check[0]
        yield frame, check


def assert_person_boundaries(case):
    frames = boundary_frames(BOUNDARIES, BOUNDARIES["scenarios"][case])
    rule = boundary_persons()
    track_id = BOUNDARIES["tracks"]["giver"]
    checks = BOUNDARY_EXPECTED[case]
    for _, (at, method, expected) in replay_boundaries(
        rule, frames, checks, dict(CONFIGURATION)
    ):
        assert getattr(rule, method)(track_id) is expected, (case, at, method)


def assert_pair_boundaries(case, *, reverse=False):
    scenario = BOUNDARIES["scenarios"][case]
    frames = boundary_frames(BOUNDARIES, scenario)
    checks = BOUNDARY_EXPECTED[case]

    rule = boundary_persons()
    bag_changes = getattr(rule, "bag_changes", None)
    if not callable(bag_changes):
        raise BagStateNotImplemented("#1009 requires Persons.bag_changes")

    giver = BOUNDARIES["tracks"]["giver"]
    receiver = BOUNDARIES["tracks"]["receiver"]
    people = (receiver, giver) if reverse else (giver, receiver)
    meeting_time = frames[scenario["meeting"]]["frame_time"]
    configuration = dict(CONFIGURATION)
    for frame, (at, giver_status, receiver_status, first_report) in replay_boundaries(
        rule, frames, checks, configuration
    ):
        answers = bag_changes_by_person(
            bag_changes, *people, meeting_time, frame["frame_time"], configuration
        )
        assert (answers[giver]["status"], answers[receiver]["status"]) == (
            giver_status,
            receiver_status,
        ), (case, at)
        if first_report is not None:
            first_frame = frames[first_report]
            detection = next(
                item
                for item in first_frame["detections"]
                if item["object_track_id"] == receiver and item["carries_bag"] is True
            )
            assert answers[receiver]["time"] == first_frame["frame_time"], (case, at)
            assert answers[receiver]["box"] == detection["box"], (case, at)


def test_48_ct3_52_classless_observation_keeps_the_qualified_track_open():
    assert_person_boundaries("latch")


@pytest.mark.parametrize("case", ["possession", "possession-outside"])
def test_48_ct3_43_five_bag_reports_must_fit_the_two_second_window(case):
    assert_person_boundaries(case)


@pytest.mark.parametrize(
    "case",
    [
        "receiver-two-seconds",
        "receiver-one-second",
        "receiver-under-one-second",
        "receiver-already-carrying",
    ],
)
def test_48_ct3_44_gain_uses_the_observed_pre_meeting_history(case):
    assert_pair_boundaries(case)


@pytest.mark.parametrize(
    "case", ["handover", "giver-leaves", "giver-leaves-early", "giver-gap", "occlusion"]
)
def test_48_ct3_45_loss_respects_track_end_and_missing_bag_time(case):
    if case == "giver-gap":
        assert_person_boundaries(case)
    else:
        assert_pair_boundaries(case)


@pytest.mark.parametrize("case", ["handover", "neither-carries"])
def test_48_ct3_46_bag_changes_reports_both_statuses_as_time_advances(case):
    assert_pair_boundaries(case, reverse=True)


@pytest.mark.parametrize("case", ["window-inside", "window-outside"])
def test_48_ct3_47_fifth_report_must_confirm_gain_within_handover_window(case):
    assert_pair_boundaries(case)


@pytest.mark.issue(1227)
def test_48_ct3_66_delayed_transfer_confirms_loss_after_last_bag_report():
    from tests.python.ct3_bag_handover_support import (
        delayed_handover_configuration,
        delayed_handover_frames,
    )

    series, frames = delayed_handover_frames()
    settings = delayed_handover_configuration()
    rule = persons()
    giver, receiver = (series["tracks"][role] for role in ("giver", "receiver"))
    meeting = frames[4]["frame_time"]
    answers = {}
    for at, frame in frames.items():
        rule.observe(copy.deepcopy(frame), dict(settings))
        if at in (4.5, 4.7, 4.8, 6.5, 6.6):
            answers[at] = rule.bag_changes(
                giver, receiver, meeting, frame["frame_time"], settings
            )
    assert answers[4.7][1]["status"] != "gained", "two reports are insufficient"
    assert answers[4.8][1]["status"] == "gained"
    assert answers[6.5][0]["status"] != "lost", "loss interval is still under 2 s"
    assert answers[6.6][0]["status"] == "lost"
    assert answers[6.6][1]["time"] == frames[4.6]["frame_time"]


@pytest.mark.issue(1227)
@pytest.mark.parametrize(
    "case",
    [
        "person-at-threshold",
        "person-below-threshold",
        "three-bags-inside",
        "third-bag-outside",
        "gap-at-limit",
        "gap-over-limit",
        "explicit-end",
    ],
)
def test_48_ct3_73_calibrated_person_bag_and_track_end_boundaries(case):
    from tests.python.ct3_bag_handover_support import delayed_handover_configuration

    series = load_series("bag-handover-1227", "scenarios.json")
    scenario = series["boundaries"][case]
    frames = boundary_frames(series, scenario)
    rule = persons()
    for frame in frames.values():
        rule.observe(copy.deepcopy(frame), delayed_handover_configuration())
    assert (
        getattr(rule, scenario["method"])(series["tracks"]["giver"])
        is scenario["expected"]
    )


# #1291 (test issue #1324): few bag reports, with the rule's own defaults
# (config/defaults/bag_handover.json).
def current_configuration(monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    module = importlib.import_module("company1.rules.bag_handover")
    return module.configuration()


def bag_times(case, configuration):
    """The frame times at which the scenario's giver has a bag."""
    series, frames = sparse_handover_frames(case)
    rule = persons()
    times = []
    for at, frame in frames.items():
        rule.observe(copy.deepcopy(frame), dict(configuration))
        if rule.has_bag(series["tracks"]["giver"]):
            times.append(at)
    return times


def receiver_gain(case, configuration):
    """(frame time, time of the first report) of the receiver's gain, or None."""
    series, frames = sparse_handover_frames(case)
    giver, receiver = (series["tracks"][role] for role in ("giver", "receiver"))
    meeting = frames[series["meeting"]]["frame_time"]
    rule = persons()
    for at, frame in frames.items():
        rule.observe(copy.deepcopy(frame), dict(configuration))
        if at < series["meeting"]:
            continue
        change = rule.bag_changes(
            giver, receiver, meeting, frame["frame_time"], configuration
        )[1]
        if change["status"] == "gained":
            (first,) = [
                t for t, f in frames.items() if f["frame_time"] == change["time"]
            ]
            return at, first
    return None


@pytest.mark.issue(1291)
def test_50_ct5_2_two_reports_three_seconds_apart_are_a_bag(monkeypatch):
    times = bag_times("possession-three-seconds", current_configuration(monkeypatch))
    # from the second report, at 4 s; the first, at 1 s, is not enough
    assert times and times[0] == 4


@pytest.mark.issue(1291)
def test_50_ct5_3_four_seconds_is_included_and_more_is_not(monkeypatch):
    configuration = current_configuration(monkeypatch)
    # exactly at the second report, 4 s after the first
    assert bag_times("possession-four-seconds", configuration) == [5]
    assert bag_times("possession-over-four-seconds", configuration) == []


@pytest.mark.issue(1291)
def test_50_ct5_4_receiver_gains_from_two_sparse_reports(monkeypatch):
    configuration = current_configuration(monkeypatch)
    assert receiver_gain("gain-four-seconds", configuration) == (9, 5)
    assert receiver_gain("gain-over-four-seconds", configuration) is None
    assert receiver_gain("gain-one-report", configuration) is None
