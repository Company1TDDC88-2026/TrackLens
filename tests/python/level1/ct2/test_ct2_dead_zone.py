"""#1076 (FR-289, #979): the Dead Zone Detector's date-hour aggregates (test
issue #1084). 47-CT2-123 to 47-CT2-131. #1078 (FR-291, #981): its event on
the first Human sighting (test issue #1086). 47-CT2-139 to 47-CT2-146.

Approved internal test contract, in company1.statistics.dead_zone (pure, no
I/O, ADR 0021 decision 4):

    DeadZoneDetector(settings)
        settings: timezone, min_coverage, min_observed_dates and
        max_presence_share, the values of config/defaults/dead_zone.json
        (#1075). Intervals are fixed 10 s on frame_time, counted from the Unix
        epoch in UTC, as in company1.statistics.overcrowding.
      .process(record) -> list
        record is a frame record of data model 02, section 12.2. The list
        holds the events of FR-291 (#1078) this frame triggers: a frame that
        triggers an event returns it at once. An event is a dict with
        event_time, the triggering frame's frame_time, written as frame_time
        is. Its other fields are FR-294's (CT2-FR294-01) and not checked.
      .date_hours(camera_id) -> list of aggregates, sorted by date and hour:
        {"date": "YYYY-MM-DD", "hour": 0-23, "human": bool,
         "coverage": int, "observed": bool | None}
        date and hour are local to frame_time in timezone. human is the
        Human-presence flag: a track in the frame qualifies as Human under
        FR-253 (Human now, or earlier in the same track). coverage is the
        number of the date-hour's intervals that closed healthy with an
        occupancy sample (FR-252 to FR-254). observed is None while the
        date-hour is open, until the first frame of a later local date-hour.

A completed date-hour is observed if human, or else if coverage is at least
min_coverage times its expected intervals: 360, or 720 for the repeated hour
of a daylight-saving change. A test compares only the keys it lists.

The streams have no gap (FR-292 is #1079): a frame every 2 s, and a camera's
first frame starts its stream on an interval boundary. The sequences are in
tests/data/samples_data/ct2/dead_zone/ and the expected results in
tests/data/expected_results/ct2/dead-zone.json. A missing callable raises
MissingDeadZone. That date-hours complete by frame_time, never by the
computer's clock, and that the aggregates hold no frames or sample times
(SC-011, FR-140), is verified by inspection (#1076).

The #1078 tests feed a sequence and compare the event_times, and the
frame_times of the frames that returned them, with the expected results'
events. A baseline is ready (FR-290, #1077) at 7 observed dates before the
frame's local date. The examples' shares also show that today's flag does not
count: with it, 0/7 and 1/20 would be 1/8 and 2/21, no event. The interval
after the sighting in unavailable_interval is unavailable once FR-292 (#1079)
is in. A test is marked for #1078 only: its code needs #1076 and #1077, which
#1078 is blocked by, so a marker for them would make --issue 1076 --runxfail
run it before it can pass.

A case that expects no event first checks its twin (#1156), a sequence that
differs only in what decides the event and gives one. Without the twin, a
detector that never fires would pass the case before #1078 is in.

#1080 (FR-293, #983): suppression until an empty healthy interval closes
(test issue #1088). 47-CT2-156 to 47-CT2-161. The tests compare
events as the #1078 tests do. An interval's occupancy sample is its first
valid frame (FR-252); it is empty when no track in it qualifies as Human
under FR-253, so a frame with detections [] or a Vehicle only is empty. A
visit rearms only when a healthy interval (FR-292, #1079) with an empty
sample closes, on the first frame at or after its end, before that frame is
evaluated. A Human track seen before that close belongs to the visit and,
as a seen track, gives no event after it. Each sequence ends with a rearm
and a new Human, so its second event needs rearming. A test is marked for
#1080 only, which is blocked by #1078 and #1079.
"""

import hashlib
import importlib
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_camera

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/samples_data/ct2/dead_zone"
SAMPLES = json.loads((DATA / "sequences.json").read_text())
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone.json").read_text()
)
MODULE = "company1.statistics.dead_zone"
CAMERAS = SAMPLES["cameras"]
TRACKS = SAMPLES["tracks"]


class MissingDeadZone(AssertionError):
    """An approved Dead Zone production callable has not been implemented."""


def detector():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingDeadZone(f"#1076 requires {MODULE}.DeadZoneDetector")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "DeadZoneDetector"):
        raise MissingDeadZone(f"#1076 requires {MODULE}.DeadZoneDetector")
    return module.DeadZoneDetector(SAMPLES["settings"])


def text(moment):
    """A time written as the camera writes it."""
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def at(value):
    return datetime.fromisoformat(value)


def detection(track, class_type):
    return {
        "object_track_id": TRACKS[track],
        "class_type": class_type,
        "class_score": None if class_type is None else 0.875,
        "box": dict(SAMPLES["boxes"][track]),
    }


def record(camera_id, moment, found, ended, line):
    raw_ref = f"{camera_id}/dead_zone.jsonl:{line}"
    return {
        "record_type": "frame",
        "schema_version": 1,
        "record_id": hashlib.sha256(
            f"frame|1|{camera_id}|{raw_ref}".encode()
        ).hexdigest()[:16],
        "camera_id": camera_id,
        "frame_time": text(moment),
        "published_at": text(moment + timedelta(seconds=0.7)),
        "raw_ref": raw_ref,
        "image": dict(SAMPLES["image"]),
        "detections": found,
        "ended_track_ids": [TRACKS[track] for track in ended],
    }


def frames(sequence):
    """The sequence's frame records in frame_time order. A frame step replaces
    the stream's empty frame at the same time."""
    planned = {}  # (camera_id, moment) -> (detections, ended)

    def stream(camera_id, spec, day=0):
        moment = at(spec["from"]) + timedelta(days=day)
        until = at(spec["until"]) + timedelta(days=day)
        while moment < until:
            planned.setdefault((camera_id, moment), ([], []))
            moment += timedelta(seconds=spec["every"])

    for step in SAMPLES["sequences"][sequence]:
        camera_id = CAMERAS[step.get("camera", "a")]
        found = [detection(*pair) for pair in step.get("detections", [])]
        ended = step.get("ended", [])
        if "stream" in step:
            stream(camera_id, step["stream"])
        elif "daily" in step:
            for day in range(step["daily"]["days"]):
                stream(camera_id, step["daily"], day)
        elif "hourly" in step:
            start = at(step["hourly"]["from"])
            for hour in range(step["hourly"]["hours"]):
                planned[(camera_id, start + timedelta(hours=hour))] = (found, ended)
        else:
            planned[(camera_id, at(step["at"]))] = (found, ended)
    ordered = sorted(planned.items(), key=lambda item: (item[0][1], item[0][0]))
    return [
        record(camera_id, moment, found, ended, line)
        for line, ((camera_id, moment), (found, ended)) in enumerate(ordered, 1)
    ]


def feed(subject, records):
    for item in records:
        subject.process(item)
    return subject


def date_hours(subject, camera_id, wanted):
    """The camera's aggregates, with only the keys of the wanted rows."""
    keys = {key for row in wanted for key in row}
    return [{key: row[key] for key in keys} for row in subject.date_hours(camera_id)]


def check(sequence):
    subject = feed(detector(), frames(sequence))
    for camera, wanted in EXPECTED["date_hours"][sequence].items():
        assert date_hours(subject, CAMERAS[camera], wanted) == wanted, camera


@pytest.mark.issue(1076)
def test_47_ct2_123_a_human_track_sets_the_flag_of_its_local_date_hour():
    check("flag_local_date")


@pytest.mark.issue(1076)
def test_47_ct2_124_an_earlier_human_track_sets_the_flag():
    check("earlier_human")


@pytest.mark.issue(1076)
def test_47_ct2_125_a_flagged_hour_with_low_coverage_is_observed():
    check("flagged_low_coverage")


@pytest.mark.parametrize("sequence", ["coverage_324", "coverage_323"])
@pytest.mark.issue(1076)
def test_47_ct2_126_an_unflagged_hour_needs_the_minimum_coverage(sequence):
    check(sequence)


@pytest.mark.issue(1076)
def test_47_ct2_127_a_date_hour_completes_on_a_later_hour_frame():
    wanted = EXPECTED["completion"]
    *hour, closer = frames(wanted["sequence"])
    subject = feed(detector(), hour)
    camera_id = CAMERAS["a"]
    assert date_hours(subject, camera_id, wanted["before"]) == wanted["before"]
    subject.process(closer)
    assert date_hours(subject, camera_id, wanted["after"]) == wanted["after"]


@pytest.mark.issue(1076)
def test_47_ct2_128_a_rejected_frame_sets_no_flag():
    from company1.ingestion.normaliser import normalise_frame

    wanted = EXPECTED["rejected"]
    camera = frame_camera()
    results = [
        normalise_frame(line, camera, f"9/dead_zone_raw_lines.jsonl:{number}")
        for number, line in enumerate(
            (DATA / "raw_lines.jsonl").read_text().splitlines(), 1
        )
    ]
    assert [kind for kind, _ in results] == wanted["kinds"]
    subject = feed(detector(), [item for kind, item in results if kind == "frame"])
    found = date_hours(subject, camera.camera_id, wanted["date_hours"])
    assert found == wanted["date_hours"]


@pytest.mark.issue(1076)
def test_47_ct2_129_the_skipped_dst_hour_has_no_date_hour():
    check("dst_skipped_hour")


@pytest.mark.parametrize(
    "sequence",
    [
        "dst_repeated_both",
        "dst_repeated_second_fold",
        "dst_repeated_648",
        "dst_repeated_647",
    ],
)
@pytest.mark.issue(1076)
def test_47_ct2_130_both_folds_of_the_repeated_hour_are_one_date_hour(sequence):
    check(sequence)


@pytest.mark.issue(1076)
def test_47_ct2_131_all_date_hours_are_kept():
    wanted = EXPECTED["kept"]
    subject = feed(detector(), frames(wanted["sequence"]))
    found = subject.date_hours(CAMERAS["a"])
    assert len(found) == wanted["count"]
    assert len({(row["date"], row["hour"]) for row in found}) == wanted["count"]
    first, last = found[0], found[-1]
    assert {"date": first["date"], "hour": first["hour"]} == wanted["first"]
    assert {"date": last["date"], "hour": last["hour"]} == wanted["last"]
    assert all(row["human"] and row["observed"] for row in found[:-1])
    assert last["observed"] is None


def events(sequence):
    """The sequence's events: (event_time, frame_time of the frame whose
    process() returned it), as datetimes."""
    subject = detector()
    found = []
    for item in frames(sequence):
        found += [
            (at(e["event_time"]), at(item["frame_time"])) for e in subject.process(item)
        ]
    return found


def check_events(sequence, twin=None):
    """The sequence's events; a no-event sequence's twin is checked first."""
    if twin:
        check_events(twin)
    wanted = [at(moment) for moment in EXPECTED["events"][sequence]]
    assert events(sequence) == [(moment, moment) for moment in wanted]


@pytest.mark.issue(1078)
@pytest.mark.parametrize(
    ("sequence", "twin"),
    [
        ("share_7_0", None),
        ("share_7_1", "share_7_0"),
        ("share_20_1", None),
        ("share_21_2", "share_21_1"),
    ],
)
def test_47_ct2_139_the_presence_share_decides_the_event(sequence, twin):
    check_events(sequence, twin)


@pytest.mark.issue(1078)
def test_47_ct2_140_unobserved_prior_dates_do_not_count():
    check_events("unobserved_prior", "observed_prior")


@pytest.mark.issue(1078)
def test_47_ct2_141_the_first_human_frame_generates_one_event():
    check_events("first_sighting")


@pytest.mark.issue(1078)
def test_47_ct2_142_the_event_waits_for_the_frame_that_identifies_a_human():
    check_events("identifies_human")


@pytest.mark.issue(1078)
def test_47_ct2_143_several_human_tracks_in_one_frame_give_one_event():
    check_events("several_tracks")


@pytest.mark.issue(1078)
def test_47_ct2_144_todays_coverage_does_not_count():
    check_events("today_coverage", "today_coverage_7_prior")


@pytest.mark.issue(1078)
def test_47_ct2_145_the_event_stands_when_its_interval_is_unavailable():
    check_events("unavailable_interval")


@pytest.mark.issue(1078)
def test_47_ct2_146_a_track_from_an_earlier_hour_does_not_trigger():
    check_events("earlier_hour")


@pytest.mark.issue(1080)
def test_47_ct2_156_a_continuing_track_gives_no_further_event():
    check_events("continuing_track")


@pytest.mark.issue(1080)
@pytest.mark.parametrize("sequence", ["rearm_empty", "rearm_vehicle"])
def test_47_ct2_157_an_empty_healthy_interval_rearms(sequence):
    check_events(sequence)


@pytest.mark.issue(1080)
def test_47_ct2_158_a_track_human_earlier_keeps_the_sample_occupied():
    check_events("earlier_human_sample")


@pytest.mark.issue(1080)
@pytest.mark.parametrize("sequence", ["no_sample_no_rearm", "unavailable_no_rearm"])
def test_47_ct2_159_an_interval_without_a_sample_or_unavailable_does_not_rearm(
    sequence,
):
    check_events(sequence)


@pytest.mark.issue(1080)
def test_47_ct2_160_the_interval_closes_before_its_end_frame_is_evaluated():
    check_events("closes_before_evaluate")


@pytest.mark.issue(1080)
@pytest.mark.parametrize("sequence", ["second_person", "joins_before_close"])
def test_47_ct2_161_a_sighting_before_the_close_belongs_to_the_visit(sequence):
    check_events(sequence)
