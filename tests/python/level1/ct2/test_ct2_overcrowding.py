"""#838 to #846, FR-252 to FR-260: the Overcrowding detector's logic and its
event (test issues #892 to #899 and #960).

Approved internal test contract, in company1.statistics.overcrowding (pure,
no I/O):

    OvercrowdingDetector(settings)
        settings: interval_seconds, percentile, min_samples and timezone, the
        values of config/defaults/overcrowding.json (#848)
      .process(record) -> list of observations
        record is a frame record of data model 02, section 12.2. The list
        holds the observations this record completes, at most one per
        observed interval. A missing interval has no observation (FR-254).
      .reset(camera_id)
        a camera reset: clears the camera's open interval, Human memory and
        detection state (high intervals in a row, active event), keeps its
        baseline (ADR 0021, decision 7)
      .configure(settings)
        new settings. A new interval_seconds or timezone starts the camera
        baselines from empty with a new baseline_id; a new percentile or
        min_samples keeps them (FR-255)
      .baseline(camera_id) -> {"baseline_id": str,
                               "hours": {hour 0-23: {count: samples}}}
    threshold(histogram, percentile) -> int
        the nearest-rank threshold of a histogram {count: samples} (FR-257)
    overcrowding_event(decision, config_version, schema_version) -> event
        the micro_event of an observation's event (below) for
        overcrowding.statistical.jsonl (FR-260, #846), with its event_id
        from company1.store.event_id

An observation is a dict with camera_id, interval (floor of the frame_time's
Unix seconds / interval_seconds), record_id and frame_time of its frame,
count, track_ids (sorted), boxes ({track_id: box}), hour (local hour of
frame_time), ready (the hour had at least min_samples samples before it),
threshold (None when not ready), high, and event: None, or the event this
observation decides (FR-258), a dict with camera_id, event_time, count,
threshold, track_ids, boxes and baseline_id of the first high observation.
Its count is learned once it is returned (FR-255).

The tests join what every process() call returns and end each camera with a
closer frame one interval after its last frame, so they do not depend on
whether an observation is returned when its frame arrives or when its
interval closes. The sequences are in
tests/data/samples_data/ct2/overcrowding/ and the expected results in
tests/data/expected_results/ct2/overcrowding.json. A test compares only the
observation keys it lists, so it needs no field of an issue it does not
check. A missing callable raises MissingOvercrowding. The xfail markers do
not limit the failure to it: #838 to #845 share OvercrowdingDetector, so once
#838 adds it the later issues' tests fail on their own checks and stay xfail
until implemented.

A test has an issue and an xfail marker for every issue whose code its
checks need, except one that its other issues are blocked by (#838 before
#839 and #840, then #839, #841, #842, #843, #844 and #845 in turn). That
issue gets no issue marker either: python-issue-test runs --issue <n>
--runxfail, which would run the test for it before the test can pass. A
developer removes only their own issue's xfail markers, and a test passes
once all of them are gone. A test that could pass without its issue's code
also checks something that needs it (as #947 did). No test is marked for
#840 or #842: #838 (no observation), #841 (no sample), #844 (a missing
interval breaks the run) and #845 (it does not end the event) already give
#840's behaviour, and #843 to #845 give #842's.
"""

import copy
import hashlib
import importlib
import importlib.util
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_camera

from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/samples_data/ct2/overcrowding"
SAMPLES = json.loads((DATA / "sequences.json").read_text())
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/overcrowding.json").read_text()
)
MODULE = "company1.statistics.overcrowding"
ORIGIN = datetime.fromisoformat(SAMPLES["origin"])
CAMERAS = SAMPLES["cameras"]
CAMERA_NAMES = {camera: name for name, camera in CAMERAS.items()}
TRACKS = SAMPLES["tracks"]
TRACK_NAMES = {track: name for name, track in TRACKS.items()}


class MissingOvercrowding(AssertionError):
    """An approved Overcrowding production callable has not been implemented."""


def contract(name, issue):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingOvercrowding(f"#{issue} requires {MODULE}.{name}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name):
        raise MissingOvercrowding(f"#{issue} requires {MODULE}.{name}")
    return getattr(module, name)


def detector(issue, **changes):
    return contract("OvercrowdingDetector", issue)({**SAMPLES["settings"], **changes})


def text(moment):
    """A time written as the camera writes it."""
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def moment(step):
    """A step's time: at, or t (a fill's from) seconds after the origin."""
    if "at" in step:
        return datetime.fromisoformat(step["at"])
    return ORIGIN + timedelta(seconds=step["from"] if "from" in step else step["t"])


def generated(camera_id, index):
    return f"00000000-0000-4000-8000-{camera_id:04x}{index:08x}"


def detection(track, class_type, box):
    return {
        "object_track_id": track,
        "class_type": class_type,
        "class_score": None if class_type is None else 0.875,
        "box": copy.deepcopy(box),
    }


def detections(step, camera_id):
    boxes = SAMPLES["boxes"]
    if "count" in step:
        return [
            detection(generated(camera_id, i), "Human", boxes["generated"])
            for i in range(step["count"])
        ]
    if "people" in step:
        return [detection(TRACKS[n], "Human", boxes[n]) for n in step["people"]]
    return [detection(TRACKS[n], c, boxes[n]) for n, c in step["detections"]]


def record(camera_id, at, found, ended, line):
    raw_ref = (
        f"{camera_id}/{text(ORIGIN).replace('-', '').replace(':', '')}.jsonl:{line}"
    )
    return {
        "record_type": "frame",
        "schema_version": 1,
        "record_id": hashlib.sha256(
            f"frame|1|{camera_id}|{raw_ref}".encode()
        ).hexdigest()[:16],
        "camera_id": camera_id,
        "frame_time": text(at),
        "published_at": text(at + timedelta(seconds=0.7)),
        "raw_ref": raw_ref,
        "image": dict(SAMPLES["image"]),
        "detections": found,
        "ended_track_ids": list(ended),
    }


def steps(sequence):
    """The sequence's steps as ("frame", record), ("reset", camera_id) and
    ("configure", changes), with fills expanded into one frame per interval."""
    lines = Counter()
    for step in SAMPLES["sequences"][sequence]:
        if "reset" in step:
            yield "reset", CAMERAS[step["reset"]]
            continue
        if "configure" in step:
            yield "configure", step["configure"]
            continue
        camera_id = CAMERAS[step.get("camera", "a")]
        if "fill" in step:
            fill = step["fill"]
            values = fill.get("values") or [fill["value"]] * fill["times"]
            start = moment(fill)
            frames = [
                ({"count": value}, start + timedelta(seconds=10 * i))
                for i, value in enumerate(values)
            ]
        else:
            frames = [(step, moment(step))]
        for frame, at in frames:
            lines[camera_id] += 1
            found = detections(frame, camera_id)
            ended = [TRACKS[n] for n in frame.get("ended", [])]
            yield "frame", record(camera_id, at, found, ended, lines[camera_id])


def closers(records):
    """An empty frame one interval after each camera's last record, so that
    the camera's last interval closes."""
    last = {}
    for item in records:
        last[item["camera_id"]] = item
    for camera_id, item in sorted(last.items()):
        at = datetime.fromisoformat(item["frame_time"]) + timedelta(seconds=10)
        line = int(item["raw_ref"].rsplit(":", 1)[1]) + 1
        yield record(camera_id, at, [], [], line)


def close(subject, records):
    """What subject returns for the closers, and their record_ids."""
    found, ids = [], set()
    for closer in closers(records):
        ids.add(closer["record_id"])
        found += subject.process(closer)
    return found, ids


def feed(subject, records):
    """Every observation subject returns for the records and their closers,
    and the observations of the records alone."""
    found = []
    for item in records:
        found += subject.process(item)
    closed, ids = close(subject, records)
    found += closed
    return found, [o for o in found if o["record_id"] not in ids]


def run(sequence, issue, subject=None):
    """Feed a sequence. Returns the detector, every observation it returned
    (closers included), the observations of the sequence's own frames, and
    the records by record_id."""
    subject = subject or detector(issue)
    found, records = [], []
    for kind, item in steps(sequence):
        if kind == "frame":
            records.append(item)
            found += subject.process(item)
        elif kind == "reset":
            subject.reset(item)
        else:
            subject.configure({**SAMPLES["settings"], **item})
    closed, ids = close(subject, records)
    found += closed
    own = [o for o in found if o["record_id"] not in ids]
    return subject, found, own, {item["record_id"]: item for item in records}


def offset(frame_time):
    seconds = (datetime.fromisoformat(frame_time) - ORIGIN).total_seconds()
    return int(seconds) if seconds == int(seconds) else round(seconds, 6)


SUMMARY = {
    "count": lambda o: o["count"],
    "hour": lambda o: o["hour"],
    "ready": lambda o: o["ready"],
    "threshold": lambda o: o["threshold"],
    "high": lambda o: o["high"],
    "event": lambda o: None if o["event"] is None else offset(o["event"]["event_time"]),
    "track_ids": lambda o: [TRACK_NAMES.get(t, t) for t in o["track_ids"]],
}


def summary(observation, keys):
    """camera, t and the given keys of an observation. Only these are read, so
    a test needs no field of an issue it does not check."""
    camera_id = observation["camera_id"]
    row = {
        "camera": CAMERA_NAMES.get(camera_id, camera_id),
        "t": offset(observation["frame_time"]),
    }
    row.update((key, SUMMARY[key](observation)) for key in keys if key in SUMMARY)
    return row


def ordered(observations, keys, start=None):
    """(summary, observation) pairs by camera and time, from t start on."""
    pairs = sorted(
        ((summary(o, keys), o) for o in observations),
        key=lambda pair: (str(pair[0]["camera"]), pair[0]["t"]),
    )
    return [pair for pair in pairs if start is None or pair[0]["t"] >= start]


def rows(observations, keys, start=None):
    return [row for row, _ in ordered(observations, keys, start)]


def check(sequence, issue):
    """Compare a sequence's observations with the expected file, on the keys
    the expected file lists. Returns run()'s result."""
    result = run(sequence, issue)
    _, _, own, by_id = result
    expected = EXPECTED["observations"][sequence]
    keys = {key for wanted in expected["observations"] for key in wanted}
    pairs = ordered(own, keys, expected.get("from"))
    assert [row for row, _ in pairs] and len(pairs) == len(expected["observations"]), [
        row for row, _ in pairs
    ]
    for (row, observation), wanted in zip(pairs, expected["observations"]):
        wanted = dict(wanted)
        if "line" in wanted:
            line = wanted.pop("line")
            assert by_id[observation["record_id"]]["raw_ref"].endswith(f":{line}")
        assert {key: row[key] for key in wanted} == wanted
    return result


def hours(subject, camera_id):
    """The camera's baseline as {hour: {count: samples}}, without empty entries."""
    baseline = subject.baseline(camera_id)["hours"]
    return {
        int(hour): {int(c): n for c, n in counts.items() if n}
        for hour, counts in baseline.items()
        if any(counts.values())
    }


def learned_once(subject, observations):
    """Each returned observation's count is one sample of its camera and hour."""
    wanted = {}
    for o in observations:
        per_hour = wanted.setdefault(o["camera_id"], {}).setdefault(
            o["hour"], Counter()
        )
        per_hour[o["count"]] += 1
    for camera_id, per_hour in wanted.items():
        assert hours(subject, camera_id) == {h: dict(c) for h, c in per_hour.items()}


def events(observations):
    return sorted(
        [offset(o["frame_time"]), offset(o["event"]["event_time"])]
        for o in observations
        if o["event"] is not None
    )


# #838, FR-252: one observation per camera and 10-second interval


@pytest.mark.issue(838)
def test_47_ct2_1_first_frame_of_an_interval_is_the_observation():
    _, _, own, by_id = check("two_frames_one_interval", 838)
    (observation,) = own
    assert observation["interval"] == int(ORIGIN.timestamp()) // 10
    assert observation["frame_time"] == by_id[observation["record_id"]]["frame_time"]


@pytest.mark.issue(838)
def test_47_ct2_2_frame_on_the_boundary_belongs_to_the_next_interval():
    _, _, own, _ = check("frame_on_boundary", 838)
    first, second = sorted(own, key=lambda o: o["interval"])
    assert second["interval"] == first["interval"] + 1


@pytest.mark.issue(838)
def test_47_ct2_3_empty_frame_is_the_observation():
    check("empty_frame_observation", 838)


@pytest.mark.issue(838)
def test_47_ct2_4_two_cameras_have_independent_intervals():
    check("two_cameras", 838)


@pytest.mark.issue(841)
def test_47_ct2_5_the_evaluated_count_is_the_learned_sample():
    subject, found, own, _ = check("two_frames_one_interval", 838)
    learned_once(subject, found)
    assert 2 not in hours(subject, CAMERAS["a"]).get(10, {})


# #839, FR-253: count the people in the observation


@pytest.mark.issue(839)
@pytest.mark.parametrize("sequence", sorted(EXPECTED["count_cases"]))
def test_47_ct2_6_count_distinct_human_tracks(sequence):
    _, _, own, _ = run(sequence, 839)
    wanted = EXPECTED["count_cases"][sequence]
    found = [r["count"] for r in rows(own, ["count"]) if r["t"] == wanted["t"]]
    assert found == [wanted["count"]]


@pytest.mark.issue(839)
def test_47_ct2_7_human_memory_learns_from_frames_between_observations():
    check("human_seen_between_observations", 839)


@pytest.mark.issue(839)
def test_47_ct2_8_an_ended_track_is_forgotten():
    check("ended_track_forgotten", 839)


@pytest.mark.issue(839)
def test_47_ct2_9_human_memory_is_per_camera_and_cleared_by_a_reset():
    _, _, own, _ = run("memory_per_camera_and_reset", 839)
    counts = {(r["camera"], r["t"]): r["count"] for r in rows(own, ["count"])}
    for wanted in EXPECTED["memory_per_camera_and_reset"]:
        assert counts[(wanted["camera"], wanted["t"])] == wanted["count"]


@pytest.mark.issue(839)
def test_47_ct2_10_observation_returns_counted_ids_and_boxes():
    _, _, own, _ = run("ids_and_boxes", 839)
    wanted = EXPECTED["ids_and_boxes"]
    (observation,) = [o for o in own if offset(o["frame_time"]) == wanted["t"]]
    assert observation["track_ids"] == sorted(TRACKS[n] for n in wanted["track_ids"])
    assert observation["boxes"] == {
        TRACKS[n]: SAMPLES["boxes"][n] for n in wanted["track_ids"]
    }


# #840, FR-254: an interval without a valid frame is missing


@pytest.mark.issue(841)
def test_47_ct2_11_a_missing_interval_adds_no_sample():
    subject, found, _, _ = check("missing_interval", 840)
    learned_once(subject, found)


@pytest.mark.issue(841)
def test_47_ct2_12_an_interval_with_only_rejected_lines_is_missing():
    from company1.ingestion.normaliser import normalise_frame

    camera = frame_camera()
    results = [
        normalise_frame(line, camera, f"9/raw_lines.jsonl:{number}")
        for number, line in enumerate(
            (DATA / "raw_lines.jsonl").read_text().splitlines(), 1
        )
    ]
    assert [kind for kind, _ in results] == ["frame", "rejection", "rejection", "frame"]
    subject = detector(840)
    found, own = feed(subject, [item for kind, item in results if kind == "frame"])
    assert [(offset(o["frame_time"]), o["count"]) for o in own] == [(0, 1), (20, 2)]
    learned_once(subject, found)


@pytest.mark.issue(839)
def test_47_ct2_13_a_valid_frame_next_to_a_six_second_gap_is_used():
    check("frame_next_to_gap", 840)


# #841, FR-255: learn the baseline per camera and local hour


@pytest.mark.issue(841)
def test_47_ct2_14_a_zero_count_is_learned_as_counts_per_value():
    subject, found, _, _ = check("zero_counts", 841)
    learned_once(subject, found)
    baseline = subject.baseline(CAMERAS["a"])
    assert set(baseline) == {"baseline_id", "hours"}
    assert isinstance(baseline["baseline_id"], str) and baseline["baseline_id"]
    assert hours(subject, CAMERAS["a"])[10][0] >= 2


def local_hours(sequence, issue):
    subject, found, own, _ = run(sequence, issue)
    assert [o["hour"] for o in sorted(own, key=lambda o: o["frame_time"])] == (
        EXPECTED["hours"][sequence]
    )
    learned_once(subject, found)


@pytest.mark.issue(841)
def test_47_ct2_15_local_hour_across_midnight():
    local_hours("across_midnight", 841)


@pytest.mark.issue(841)
@pytest.mark.parametrize("sequence", ["dst_autumn", "dst_spring"])
def test_47_ct2_16_local_hour_across_daylight_saving_changes(sequence):
    local_hours(sequence, 841)


@pytest.mark.issue(841)
@pytest.mark.parametrize(
    "changes", [{"interval_seconds": 20}, {"timezone": "UTC"}], ids=str
)
def test_47_ct2_17_new_interval_or_timezone_starts_a_new_baseline(changes):
    subject, _, _, _ = run("learn_some", 841)
    before = subject.baseline(CAMERAS["a"])["baseline_id"]
    assert hours(subject, CAMERAS["a"])

    subject.configure({**SAMPLES["settings"], **changes})

    assert subject.baseline(CAMERAS["a"])["baseline_id"] != before
    assert hours(subject, CAMERAS["a"]) == {}


@pytest.mark.issue(841)
@pytest.mark.parametrize("changes", [{"percentile": 90}, {"min_samples": 40}], ids=str)
def test_47_ct2_18_new_percentile_or_min_samples_keeps_the_baseline(changes):
    subject, _, _, _ = run("learn_some", 841)
    before = subject.baseline(CAMERAS["a"])["baseline_id"]
    samples = hours(subject, CAMERAS["a"])
    assert samples

    subject.configure({**SAMPLES["settings"], **changes})

    assert subject.baseline(CAMERAS["a"])["baseline_id"] == before
    assert hours(subject, CAMERAS["a"]) == samples
    # A configure() that keeps everything would also pass: a new timezone
    # must still start a new baseline.
    subject.configure({**SAMPLES["settings"], **changes, "timezone": "UTC"})
    assert subject.baseline(CAMERAS["a"])["baseline_id"] != before


@pytest.mark.issue(841)
def test_47_ct2_103_the_baseline_copy_has_samples_and_ready_per_hour():
    wanted = EXPECTED["baseline_copy"]
    camera_id = CAMERAS[wanted["camera"]]
    subject, _, _, _ = run("baseline_copy", 841)
    counts = [wanted["sample_counts"].get(str(hour), 0) for hour in range(24)]

    assert subject.baseline_copy(camera_id) == {
        "baseline_id": subject.baseline(camera_id)["baseline_id"],
        "camera_id": camera_id,
        "timezone": SAMPLES["settings"]["timezone"],
        "updated_at": text(ORIGIN + timedelta(seconds=wanted["updated_t"])),
        "sample_counts": counts,
        "ready": [hour in wanted["ready_hours"] for hour in range(24)],
    }


# #842, FR-256: no event below 30 samples


@pytest.mark.issue(843)
def test_47_ct2_19_below_30_samples_gives_no_event_but_is_learned():
    subject, found, _, _ = check("below_min_samples", 842)
    learned_once(subject, found)


@pytest.mark.issue(843)
def test_47_ct2_20_thirty_samples_are_evaluated():
    check("at_min_samples", 842)


@pytest.mark.issue(844)
def test_47_ct2_21_a_not_ready_hour_breaks_high_intervals_in_a_row():
    event_times("high_high", 844)
    _, found, _, _ = check("not_ready_between_highs", 842)
    assert events(found) == []


@pytest.mark.issue(842)
@pytest.mark.parametrize("sequence", ["below_min_samples", "not_ready_between_highs"])
def test_47_ct2_107_ready_counts_the_samples_before_the_observation(sequence):
    """ready alone, without #843's threshold for a ready observation: a
    not-ready one has threshold None and is not high, and is still learned."""
    subject, found, own, _ = run(sequence, 842)
    expected = EXPECTED["observations"][sequence]
    by_t = {offset(o["frame_time"]): o for o in own}
    for wanted in expected["observations"]:
        keys = ["ready"] if wanted["ready"] else ["ready", "threshold", "high"]
        assert {key: by_t[wanted["t"]][key] for key in keys} == {
            key: wanted[key] for key in keys
        }
    learned_once(subject, found)


# #843, FR-257: high when the count exceeds the nearest-rank 95th percentile


@pytest.mark.issue(843)
@pytest.mark.parametrize(
    "case", EXPECTED["thresholds"], ids=[c["name"] for c in EXPECTED["thresholds"]]
)
def test_47_ct2_22_threshold_is_the_nearest_rank_percentile(case):
    threshold = contract("threshold", 843)
    low, high = case["values"]
    histogram = {value: case["times"] for value in range(low, high + 1)}

    assert threshold(histogram, case["percentile"]) == case["threshold"]


@pytest.mark.issue(843)
def test_47_ct2_23_count_equal_to_threshold_is_not_high():
    check("threshold_equal_and_above", 843)


@pytest.mark.issue(843)
def test_47_ct2_24_threshold_is_taken_before_the_observation_is_added():
    check("threshold_before_adding", 843)


# #844, FR-258: an event after two high intervals in a row


def event_times(sequence, issue):
    _, found, _, _ = run(sequence, issue)
    assert events(found) == EXPECTED["events"][sequence]


def no_event(sequence, issue):
    """No event for sequence, while high_high gives its event, so that a
    detector without events does not pass."""
    event_times("high_high", issue)
    event_times(sequence, issue)


@pytest.mark.issue(844)
def test_47_ct2_25_two_high_intervals_give_one_event_of_the_first():
    subject, found, own, by_id = run("high_high", 844)
    assert events(found) == EXPECTED["events"]["high_high"]
    wanted = EXPECTED["first_event"]
    (first,) = [o for o in own if offset(o["frame_time"]) == wanted["t"]]
    (event,) = [o["event"] for o in own if o["event"] is not None]
    assert event == {
        "camera_id": CAMERAS["a"],
        "event_time": by_id[first["record_id"]]["frame_time"],
        "count": wanted["count"],
        "threshold": wanted["threshold"],
        "track_ids": first["track_ids"],
        "boxes": first["boxes"],
        "baseline_id": subject.baseline(CAMERAS["a"])["baseline_id"],
    }


@pytest.mark.issue(844)
def test_47_ct2_26_high_low_high_gives_no_event():
    no_event("high_low_high", 844)


@pytest.mark.issue(844)
def test_47_ct2_27_high_missing_high_gives_no_event():
    no_event("high_missing_high", 844)


@pytest.mark.issue(844)
def test_47_ct2_28_three_high_intervals_give_one_event():
    event_times("high_x3", 844)


# #845, FR-259: suppress while an event is active


def while_active(sequence, issue):
    """Events for sequence, while high_high_missing_high_high gives one event,
    so that a detector that only counts high intervals in a row (#844) and
    has no active event does not pass."""
    event_times("high_high_missing_high_high", issue)
    event_times(sequence, issue)


@pytest.mark.issue(845)
def test_47_ct2_29_five_high_intervals_give_one_event():
    while_active("high_x5", 845)


@pytest.mark.issue(845)
def test_47_ct2_30_a_low_interval_ends_the_event():
    while_active("high_high_low_high_high", 845)


@pytest.mark.issue(845)
def test_47_ct2_31_a_missing_interval_does_not_end_the_event():
    event_times("high_high_missing_high_high", 845)


@pytest.mark.issue(845)
def test_47_ct2_32_a_not_ready_observation_does_not_end_the_event():
    _, found, own, _ = run("not_ready_keeps_event", 845)
    by_t = {r["t"]: r for r in rows(own, ["ready", "high"], 3600)}
    assert by_t[3600]["ready"] is False
    assert by_t[3610]["high"] is True and by_t[3620]["high"] is True
    assert events(found) == EXPECTED["events"]["not_ready_keeps_event"]


@pytest.mark.issue(845)
def test_47_ct2_33_a_camera_reset_ends_the_event_and_keeps_the_baseline():
    event_times("high_high_missing_high_high", 845)
    subject, found, _, _ = run("reset_ends_event", 845)
    assert events(found) == EXPECTED["events"]["reset_ends_event"]
    baseline_ids = {o["event"]["baseline_id"] for o in found if o["event"]}
    assert baseline_ids == {subject.baseline(CAMERAS["a"])["baseline_id"]}
    assert sum(hours(subject, CAMERAS["a"])[10].values()) >= 104


# #846, FR-260: the Overcrowding event

EVENT_KEYS = {
    "event_id",
    "camera_id",
    "object_track_id",
    "event_type",
    "detector",
    "event_time",
    "class_type",
    "bounding_box",
    "zone_id",
    "related_track_id",
    "attributes",
    "anomaly",
    "config_version",
    "schema_version",
}


def decided():
    """The event of sequences.json as an observation of #844 gives it."""
    given = SAMPLES["event"]["decision"]
    return {
        "camera_id": CAMERAS[given["camera"]],
        "event_time": text(ORIGIN + timedelta(seconds=given["t"])),
        "count": given["count"],
        "threshold": given["threshold"],
        "track_ids": sorted(TRACKS[n] for n in given["people"]),
        "boxes": {
            TRACKS[n]: copy.deepcopy(SAMPLES["boxes"][n]) for n in given["people"]
        },
        "baseline_id": given["baseline_id"],
    }


def check_event(event, camera_id, event_time, baseline_id, schema_version, version):
    """Every field of an Overcrowding event except event_id. attributes and
    anomaly are checked on the keys FR-260 names, so others may be added."""
    wanted = EXPECTED["event"]
    assert set(event) == EVENT_KEYS
    fields = {
        "camera_id": camera_id,
        "event_time": event_time,
        "object_track_id": TRACKS[wanted["object_track_id"]],
        "schema_version": schema_version,
        "config_version": version,
        **{
            key: wanted[key]
            for key in (
                "event_type",
                "detector",
                "class_type",
                "zone_id",
                "related_track_id",
                "bounding_box",
            )
        },
    }
    assert {key: event[key] for key in fields} == fields
    assert event["attributes"]["track_ids"] == [TRACKS[n] for n in wanted["track_ids"]]
    anomaly = {**wanted["anomaly"], "baseline_id": baseline_id}
    assert {key: event["anomaly"].get(key) for key in anomaly} == anomaly


def expected_id(camera_id, event_time, baseline_id, schema_version, version):
    return event_id(
        camera_id=camera_id,
        object_track_id=TRACKS[EXPECTED["event"]["object_track_id"]],
        event_type="overcrowding",
        detector="statistical",
        zone_id=None,
        event_time=event_time,
        schema_version=schema_version,
        config_version=version,
        baseline_id=baseline_id,
    )


@pytest.mark.issue(846)
def test_47_ct2_83_an_event_has_every_field_of_fr_260():
    decision = decided()
    schema_version = SAMPLES["event"]["schema_version"]
    version = SAMPLES["event"]["config_versions"][0]

    event = contract("overcrowding_event", 846)(decision, version, schema_version)

    check_event(
        event,
        decision["camera_id"],
        decision["event_time"],
        decision["baseline_id"],
        schema_version,
        version,
    )


@pytest.mark.issue(846)
def test_47_ct2_84_event_id_comes_from_the_shared_helper_with_config_version():
    build = contract("overcrowding_event", 846)
    decision = decided()
    schema_version = SAMPLES["event"]["schema_version"]
    versions = SAMPLES["event"]["config_versions"]

    found = [build(copy.deepcopy(decision), v, schema_version) for v in versions]

    for event, version in zip(found, versions):
        assert event["config_version"] == version
        assert event["event_id"] == expected_id(
            decision["camera_id"],
            decision["event_time"],
            decision["baseline_id"],
            schema_version,
            version,
        )
    assert found[0]["event_id"] != found[1]["event_id"]
