"""Guard for the generated Long dwell test data of #297 (US-004).

The data must give the brief's numbers before any dwell code exists, so this
test recomputes them with the brief's formula, rank = (#{d_i < d} + 1/2
#{d_i = d}) / n, and compares them with the expected results. It uses no
company1 code and already passes, so it has no xfail marker.

Tests for #297 CT3-FR053-01 statistical Long dwell (test issue #376).

Written before development: 42-244 to 42-249 are xfail until company1.detector
has build_dwell_baseline(records, camera_id, dataset_id, settings) and
dwell_events(records, baseline, settings), which mirror build_baseline and
statistical_events: settings come from load_statistics_settings, and
dwell_events returns the producer events of data model 02, section 2.9. Each
probe is scored against the baseline of its camera's records (dwell README).
Not fixed, so not compared as values: the hash fields, which must follow
dwell_config_version and company1.store.event_id; the skip reason names; the
log text beyond "insufficient" (FR-058) and "skip" (FR-060); hours_pooled on a
fallback event. The reason text of brief test 1 is the brief's; for the other
events it must state the duration, the typical stay in seconds and the hours
compared (FR-062).
"""

import dataclasses
import hashlib
import json
import logging
import re
import runpy
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[4]
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct3/long-dwell.json").read_text()
)
SETTINGS = json.loads((ROOT / EXPECTED["settings"]).read_text())
LOCAL = ZoneInfo(SETTINGS["timezone"])


def moment(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def skip_reason(payload):
    if payload["class_type"] != "Human":
        return "not_human"
    if len(payload["path"]) < 2:
        return "fewer_than_two_points"
    return None


def duration_and_hour(record):
    payload = record["payload"]
    start, end = moment(payload["start_time"]), moment(payload["end_time"])
    return (end - start).total_seconds(), start.astimezone(LOCAL).hour


def baseline(camera_id):
    folder = ROOT / EXPECTED["records"] / str(camera_id) / "track_completed/v1"
    per_hour, skipped = {}, {"not_human": 0, "fewer_than_two_points": 0}
    for path in sorted(folder.glob("*.jsonl")):
        for record in read(path):
            payload = record["payload"]
            # record_id as the normaliser derives it (ADR 0009)
            key = f"track_completed|1|{camera_id}|{payload['track_id']}"
            assert record["record_id"] == hashlib.sha256(key.encode()).hexdigest()[:16]
            assert path.stem == record["published_at"][:13]
            duration, hour = duration_and_hour(record)
            assert payload["duration_s"] == duration
            reason = skip_reason(payload)
            if reason:
                skipped[reason] += 1
            else:
                per_hour.setdefault(hour, []).append(duration)
    return per_hour, skipped


@pytest.mark.issue(297)
def test_42_6_dwell_fixture_gives_brief_ranks():
    baselines = {}
    for camera_id, expected in EXPECTED["baselines"].items():
        per_hour, skipped = baseline(int(camera_id))
        counts = {str(hour): len(values) for hour, values in sorted(per_hour.items())}
        assert counts == expected["per_hour"]
        assert sum(counts.values()) == expected["sample_count"]
        assert skipped == expected["skipped"]
        baselines[int(camera_id)] = per_hour

    probes = {}
    for path in sorted((ROOT / EXPECTED["probes"]).glob("*.jsonl")):
        for record in read(path):
            probes[record["payload"]["track_id"]] = (path.name, record)
    assert len(probes) == len(EXPECTED["probes_expected"])

    width = SETTINGS["dwell_neighbour_hours"]
    for expected in EXPECTED["probes_expected"]:
        name, record = probes[expected["track_id"]]
        assert (name, record["camera_id"]) == (expected["file"], expected["camera_id"])
        if "skipped" in expected:
            assert skip_reason(record["payload"]) == expected["skipped"]
            continue
        duration, hour = duration_and_hour(record)
        assert (duration, hour) == (expected["duration_s"], expected["local_hour"])
        per_hour = baselines[record["camera_id"]]
        pooled = [(hour + offset) % 24 for offset in range(-width, width + 1)]
        assert pooled == expected["hours_pooled"]
        values = [value for h in pooled for value in per_hour.get(h, [])]
        assert len(values) == expected["pooled_sample_count"]
        fallback = len(values) < SETTINGS["n_min"]
        assert fallback == expected["fallback_applied"]
        if fallback:
            values = [value for day in per_hour.values() for value in day]
        assert len(values) == expected["baseline_sample_count"]
        if len(values) < SETTINGS["n_min"]:
            assert expected["insufficient"] and not expected["event"]
            continue
        count = sum(v < duration for v in values) + 0.5 * sum(
            v == duration for v in values
        )
        assert count == expected["rank_count"]
        assert count / len(values) == pytest.approx(expected["percentile_rank"])
        assert median(values) == expected["typical_duration_s"]
        assert (count / len(values) > SETTINGS["dwell_percentile"]) == expected["event"]
        assert (duration >= 600) == expected["truncated"]

    event = EXPECTED["event_brief_test_1"]
    _, record = probes[event["object_track_id"]]
    assert event["event_time"] == record["payload"]["end_time"]
    assert event["bounding_box"] == record["payload"]["path"][-1]["box"]
    assert event["anomaly"]["threshold"] == SETTINGS["dwell_percentile"]


CHANGES = ROOT / "tests/data/samples_data/ct3/config/statistics-changes.json"
DATASET = "ct3-dwell"
HASH_FIELDS = ("event_id", "config_version")


def settings(change=None):
    """The fixture settings, or them with one change of statistics-changes.json."""
    from company1.statistics.settings import load_statistics_settings

    loaded = load_statistics_settings(ROOT / EXPECTED["settings"])
    if change is None:
        return loaded
    return dataclasses.replace(
        loaded, **json.loads(CHANGES.read_text())["changes"][change]
    )


def camera_records(camera_id):
    folder = ROOT / EXPECTED["records"] / str(camera_id) / "track_completed/v1"
    return [record for path in sorted(folder.glob("*.jsonl")) for record in read(path)]


def probe_records():
    return {
        record["payload"]["track_id"]: record
        for path in sorted((ROOT / EXPECTED["probes"]).glob("*.jsonl"))
        for record in read(path)
    }


def expected_probes(brief_test):
    return [p for p in EXPECTED["probes_expected"] if p["brief_test"] == brief_test]


def dwell_baseline(camera_id, values):
    from company1.statistics.dwell import build_dwell_baseline

    return build_dwell_baseline(camera_records(camera_id), camera_id, DATASET, values)


def scored(camera_id, records, values=None):
    """The events for these records against the camera's dwell baseline."""
    from company1.statistics.dwell import dwell_events

    values = values or settings()
    return dwell_events(records, dwell_baseline(camera_id, values), values)


def without_hashes(event):
    event = {key: value for key, value in event.items() if key not in HASH_FIELDS}
    event["anomaly"] = {
        key: value for key, value in event["anomaly"].items() if key != "baseline_id"
    }
    return event


def check_hashes(event, values):
    """config_version and event_id follow ADR 0014 and data model 01, 9.3."""
    from company1.statistics.settings import dwell_config_version
    from company1.store.event_id import event_id

    anomaly = event["anomaly"]
    assert re.fullmatch(r"[0-9a-f]{16}", anomaly["baseline_id"])
    assert event["config_version"] == dwell_config_version(values)
    assert event["event_id"] == event_id(
        camera_id=event["camera_id"],
        object_track_id=event["object_track_id"],
        event_type=event["event_type"],
        detector=event["detector"],
        zone_id=event["zone_id"],
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
        baseline_id=anomaly["baseline_id"],
    )


def seconds(value):
    """A number of seconds as the brief writes it: 45 s, 17 s or 17.0 s, 47.5 s."""
    text = f"{float(value):g}"
    zeros = "" if "." in text else r"(\.0+)?"
    return re.compile(rf"(?<![\d.]){re.escape(text)}{zeros} s\b")


def number(value):
    return re.compile(rf"(?<![\w.]){value}(?![\w.])")


def camera(camera_id):
    return re.compile(rf"camera(?:_id)?\W{{0,3}}{camera_id}\b")


@pytest.mark.issue(297)
def test_42_244_brief_track_gives_the_brief_event():
    brief = EXPECTED["event_brief_test_1"]
    values = settings()

    events = scored(1, [probe_records()[brief["object_track_id"]]], values)

    assert len(events) == 1
    # every field of the brief's example, the reason text included
    assert without_hashes(events[0]) == brief
    check_hashes(events[0], values)


@pytest.mark.issue(1091)
def test_long_dwell_preserves_frame_track_order_and_event_id():
    from company1.statistics.dwell import score_dwell

    links = ROOT / "tests/data/simulations_data/ct3/frame-track-links"
    (linked_record,) = read(links / "long-dwell-t1-linked.jsonl")
    frame_track_ids = sorted(linked_record["payload"]["frame_track_ids"], reverse=True)
    assert len(frame_track_ids) == len(set(frame_track_ids)) == 2
    linked_record["payload"]["frame_track_ids"] = frame_track_ids.copy()
    plain_payload = linked_record["payload"].copy()
    del plain_payload["frame_track_ids"]
    plain_record = {**linked_record, "payload": plain_payload}
    values = settings()
    baseline = dwell_baseline(linked_record["camera_id"], values)

    plain = score_dwell(plain_record, baseline, values)
    linked = score_dwell(linked_record, baseline, values)

    assert plain is not None and linked is not None
    assert plain["attributes"]["frame_track_ids"] == []
    assert linked["attributes"]["frame_track_ids"] == frame_track_ids
    assert linked["event_id"] == plain["event_id"]
    check_hashes(linked, values)


@pytest.mark.issue(297)
@pytest.mark.parametrize("brief_test", [1, 2, 3, 4, 6, 8], ids=lambda n: f"t{n}")
def test_42_245_each_probe_is_scored_as_expected(brief_test):
    (want,) = expected_probes(brief_test)

    events = scored(want["camera_id"], [probe_records()[want["track_id"]]])

    if not want["event"]:
        assert events == []
        return
    assert len(events) == 1
    event, anomaly = events[0], events[0]["anomaly"]
    assert event["object_track_id"] == want["track_id"]
    assert (event["event_type"], event["detector"]) == ("long_dwell", "statistical")
    assert anomaly["value"] == want["duration_s"]
    assert anomaly["percentile_rank"] == pytest.approx(want["percentile_rank"])
    assert anomaly["score"] == pytest.approx(want["percentile_rank"])
    assert anomaly["threshold"] == SETTINGS["dwell_percentile"]
    assert anomaly["baseline_sample_count"] == want["baseline_sample_count"]
    assert anomaly["fallback_applied"] is want["fallback_applied"]
    assert anomaly["typical_duration_s"] == pytest.approx(want["typical_duration_s"])
    assert anomaly["truncated"] is want["truncated"]
    if not want["fallback_applied"]:
        assert anomaly["hours_pooled"] == want["hours_pooled"]


@pytest.mark.issue(297)
def test_42_246_local_start_hour_follows_daylight_saving_time():
    wants = expected_probes(7)
    records = probe_records()
    # both tracks rank 0.625, so a percentile of 0.6 flags them and shows the hours
    values = settings("dwell_percentile_low")

    events = scored(3, [records[want["track_id"]] for want in wants], values)

    assert [
        (event["object_track_id"], event["anomaly"]["hours_pooled"]) for event in events
    ] == [(want["track_id"], want["hours_pooled"]) for want in wants]
    for event, want in zip(events, wants):
        assert event["anomaly"]["percentile_rank"] == pytest.approx(
            want["percentile_rank"]
        )


@pytest.mark.issue(297)
def test_42_247_insufficient_all_day_baseline_gives_no_event_and_a_warning(caplog):
    (want,) = expected_probes(5)

    events = scored(2, [probe_records()[want["track_id"]]])

    assert events == []
    assert any(
        "insufficient" in record.getMessage() and camera(2).search(record.getMessage())
        for record in caplog.records
        if record.levelname == "WARNING"
    ), caplog.text


@pytest.mark.issue(297)
def test_42_248_skipped_tracks_are_not_scored_and_counted_per_reason(caplog):
    from company1.statistics.dwell import dwell_events

    values = settings()
    baseline = dwell_baseline(1, values)
    probes = probe_records()
    # the baseline's Head track as well, so the two reasons have different counts
    head = next(r for r in camera_records(1) if r["payload"]["class_type"] != "Human")
    records = [probes[want["track_id"]] for want in expected_probes(9)] + [head]
    caplog.clear()
    caplog.set_level(logging.DEBUG)

    # scored, all three would rank above every stay of hours 13-15
    events = dwell_events(records, baseline, values)

    assert events == []
    skips = " ".join(
        camera(1).sub("", record.getMessage())
        for record in caplog.records
        if "skip" in record.getMessage().lower()
    )
    # two not Human, one with fewer than two path points
    assert number(2).search(skips), caplog.text
    assert number(1).search(skips), caplog.text


@pytest.mark.issue(297)
@pytest.mark.parametrize("brief_test", [4, 6, 8], ids=lambda n: f"t{n}")
def test_42_249_every_event_reason_states_duration_hours_and_typical_stay(
    brief_test,
):
    (want,) = expected_probes(brief_test)

    events = scored(want["camera_id"], [probe_records()[want["track_id"]]])

    assert len(events) == 1
    reason = events[0]["anomaly"]["reason"]
    assert seconds(want["duration_s"]).search(reason), reason
    assert seconds(want["typical_duration_s"]).search(reason), reason
    if not want["fallback_applied"]:
        first, last = want["hours_pooled"][0], want["hours_pooled"][-1]
        assert f"{first:02d}:00" in reason, reason
        assert f"{(last + 1) % 24:02d}:00" in reason, reason


# #418 CT3-FR053-02 Reproducible Long dwell demo baseline (test issue #419).
# Written before development: 45-33 to 45-36 are xfail until #418 delivers
# tests/data/simulations_data/ct3/long-dwell-demo/ (generate.py with
# generate(output), records/, live/ and settings/1.json) to the spec in
# expected_results/ct3/long-dwell-demo.json. Like 42-6, the checks recompute
# the spec's numbers from the records alone, without company1 code. Durations
# are compared in microseconds, so 1.05 s is exact. A probe is found by its
# local start time; track ids are the generator's choice.

DEMO = json.loads(
    (ROOT / "tests/data/expected_results/ct3/long-dwell-demo.json").read_text()
)
DEMO_DIR = ROOT / DEMO["fixture"]
DEMO_TRACKS = Path("records") / str(DEMO["camera_id"]) / "track_completed/v1"
DEMO_ZONE = ZoneInfo(DEMO["timezone"])


def microseconds(seconds):
    return round(seconds * 1_000_000)


def stay_us(record):
    payload = record["payload"]
    stay = moment(payload["end_time"]) - moment(payload["start_time"])
    return stay // timedelta(microseconds=1)


def local_start(record):
    return moment(record["payload"]["start_time"]).astimezone(DEMO_ZONE)


def demo_hours():
    """The storage hours of the training range [from, to)."""
    first, last = (
        datetime.strptime(DEMO["training"][key], "%Y-%m-%dT%H")
        for key in ("from", "to")
    )
    return [
        (first + timedelta(hours=n)).strftime("%Y-%m-%dT%H")
        for n in range((last - first) // timedelta(hours=1))
    ]


def demo_training():
    folder = DEMO_DIR / DEMO_TRACKS
    return [
        record for hour in demo_hours() for record in read(folder / f"{hour}.jsonl")
    ]


def demo_probes():
    """Each probe of the spec with its record, found by local start time."""
    found = []
    for probe in DEMO["probes"]:
        start = datetime.fromisoformat(probe["local_start"])
        (record,) = [
            r for r in read(DEMO_DIR / probe["file"]) if local_start(r) == start
        ]
        found.append((probe, record))
    return found


def check_demo_record(record, hour):
    """A valid normalized record of an eligible Human track, published in hour."""
    payload = record["payload"]
    key = f"track_completed|1|{record['camera_id']}|{payload['track_id']}"
    start, end = moment(payload["start_time"]), moment(payload["end_time"])
    times = [moment(point["t"]) for point in payload["path"]]
    assert record["camera_id"] == DEMO["camera_id"]
    assert (record["record_type"], record["schema_version"]) == ("track_completed", 1)
    # record_id as the normaliser derives it (ADR 0009)
    assert record["record_id"] == hashlib.sha256(key.encode()).hexdigest()[:16]
    assert record["published_at"][:13] == hour
    assert skip_reason(payload) is None
    assert payload["duration_s"] == (end - start).total_seconds()
    assert end <= moment(record["published_at"])
    assert times == sorted(times)
    assert start <= times[0] and times[-1] <= end
    for point in payload["path"]:
        box = point["box"]
        assert 0 <= box["left"] < box["right"] <= 1
        assert 0 <= box["top"] < box["bottom"] <= 1


def generated_files(folder):
    return sorted(
        path.relative_to(folder)
        for part in DEMO["generated"]
        for path in [folder / part, *(folder / part).rglob("*")]
        if path.is_file()
    )


@pytest.mark.issue(418)
def test_45_33_long_dwell_demo_data_is_reproducible(tmp_path):
    generate = runpy.run_path(str(DEMO_DIR / "generate.py"))["generate"]
    first, second = tmp_path / "first", tmp_path / "second"
    generate(first)
    generate(second)
    # the training hours, the evaluation files, the live stays and the settings
    wanted = sorted(
        {DEMO_TRACKS / f"{hour}.jsonl" for hour in demo_hours()}
        | {Path(probe["file"]) for probe in DEMO["probes"]}
        | {Path(DEMO["settings_file"]).relative_to(DEMO["fixture"])}
    )

    generated = generated_files(first)

    assert generated == wanted
    assert generated_files(second) == generated_files(DEMO_DIR) == wanted
    for relative in generated:
        assert (first / relative).read_bytes() == (second / relative).read_bytes()
        assert (first / relative).read_bytes() == (DEMO_DIR / relative).read_bytes()


@pytest.mark.issue(418)
def test_45_34_long_dwell_demo_training_has_100_stays_per_local_hour():
    folder = DEMO_DIR / DEMO_TRACKS
    hours = demo_hours()
    evaluation = [Path(name).stem for name in DEMO["evaluation_files"]]
    training = DEMO["training"]
    # only the training hours and the evaluation files, which come later and
    # so seal every training hour (ADR 0009)
    assert sorted(path.stem for path in folder.glob("*.jsonl")) == hours + evaluation
    assert max(hours) < min(evaluation)
    assert DEMO["latest_file"] == f"{max(evaluation)}.jsonl"

    per_hour = {}
    for hour in hours:
        for record in read(folder / f"{hour}.jsonl"):
            check_demo_record(record, hour)
            start = local_start(record)
            assert start.date().isoformat() == training["local_date"]
            per_hour.setdefault(start.hour, []).append(stay_us(record))
    grid = [
        microseconds(training["duration_s"]["first"])
        + n * microseconds(training["duration_s"]["step"])
        for n in range(training["duration_s"]["count"])
    ]
    assert sorted(per_hour) == list(range(24))
    for hour, durations in per_hour.items():
        assert len(durations) == training["per_local_hour"], hour
        assert sorted(durations) == grid, hour

    records = demo_training()
    record_ids = {record["record_id"] for record in records}
    track_ids = {record["payload"]["track_id"] for record in records}
    assert len(records) == len(record_ids) == len(track_ids) == training["n"]
    # the evaluation files and live files hold the probes and nothing else
    probes = [record for _, record in demo_probes()]
    for name in DEMO["evaluation_files"]:
        assert len(read(folder / name)) == sum(
            probe["file"] == str(DEMO_TRACKS / name) for probe in DEMO["probes"]
        )
    for probe in DEMO["probes"]:
        if probe["file"].startswith("live/"):
            assert len(read(DEMO_DIR / probe["file"])) == 1
    probe_ids = {record["record_id"] for record in probes}
    assert len(probe_ids) == len({r["payload"]["track_id"] for r in probes})
    assert len(probe_ids) == len(DEMO["probes"])
    assert probe_ids.isdisjoint(record_ids)
    assert track_ids.isdisjoint(record["payload"]["track_id"] for record in probes)


@pytest.mark.issue(418)
def test_45_35_long_dwell_demo_probes_give_the_expected_ranks():
    settings = DEMO["settings"]
    per_hour = {}
    for record in demo_training():
        per_hour.setdefault(local_start(record).hour, []).append(stay_us(record))
    latest = Path(DEMO["latest_file"]).stem
    width = settings["dwell_neighbour_hours"]

    for probe, record in demo_probes():
        # a live stay is appended to the latest file, so it is published there
        hour = (
            Path(probe["file"]).stem if probe["file"].startswith("records/") else latest
        )
        check_demo_record(record, hour)
        duration, start = stay_us(record), local_start(record)
        assert (start.hour, duration) == (
            probe["local_hour"],
            microseconds(probe["duration_s"]),
        ), probe["name"]
        pooled = [(start.hour + offset) % 24 for offset in range(-width, width + 1)]
        assert pooled == probe["hours_pooled"]
        values = [value for h in pooled for value in per_hour.get(h, [])]
        assert len(values) == DEMO["pooled_sample_count"]
        assert (len(values) < settings["n_min"]) is DEMO["fallback_applied"]
        assert median(values) == microseconds(DEMO["typical_duration_s"])
        count = sum(v < duration for v in values) + 0.5 * sum(
            v == duration for v in values
        )
        assert count == probe["rank_count"], probe["name"]
        rank = count / len(values)
        assert rank == pytest.approx(probe["percentile_rank"])
        assert set(probe["event"]) == {
            str(settings["dwell_percentile"]),
            str(DEMO["live_threshold"]),
        }
        for threshold, flagged in probe["event"].items():
            assert (rank > float(threshold)) is flagged, (probe["name"], threshold)


@pytest.mark.issue(418)
def test_45_36_long_dwell_demo_settings_are_the_defaults_with_direction_off():
    from company1.statistics.settings import load_statistics_settings

    defaults = json.loads((ROOT / "config/defaults/statistics.json").read_text())
    path = ROOT / DEMO["settings_file"]

    saved = json.loads(path.read_text())

    assert saved == DEMO["settings"]
    # the checked-in defaults, with only the direction detector switched off
    assert saved == {
        name: value["default"] for name, value in defaults["settings"].items()
    } | {"direction_enabled": False}
    loaded = load_statistics_settings(path)
    assert (loaded.dwell_enabled, loaded.direction_enabled) == (True, False)
    assert loaded.learning_enabled is False
    assert (loaded.dwell_percentile, loaded.dwell_neighbour_hours) == (0.98, 1)
    assert (loaded.n_min, loaded.timezone) == (50, "Europe/Stockholm")


# #421 CT3-FR053-03 Camera 2 direction and Long dwell demo baselines (test
# issue #423). Written before development: 45-44 and 45-45 are xfail until both
# demo generators take generate(output, camera_id=1), their command line
# (generate.py --output DIR) writes cameras 1 and 2, and both fixtures hold
# camera 2's files at the paths of expected_results/ct3/camera-2-demos.json.
# Camera 2 repeats camera 1's scenario: only camera_id and record_id differ,
# and track ids may repeat between the cameras.

TWO_CAMERAS = json.loads(
    (ROOT / "tests/data/expected_results/ct3/camera-2-demos.json").read_text()
)


def two_camera_spec(demo):
    return json.loads((ROOT / TWO_CAMERAS["demos"][demo]["spec"]).read_text())


def training_names(demo):
    """The names of the demo's training files."""
    if demo == "direction":
        return [two_camera_spec(demo)["training_file"]]
    return [f"{hour}.jsonl" for hour in demo_hours()]


def camera_files(demo, camera):
    """The files a demo's generator writes for one camera, relative to the
    fixture, in the same order for every camera."""
    spec, paths = two_camera_spec(demo), TWO_CAMERAS["paths"][str(camera)]
    names = training_names(demo) + (
        [spec["evaluation_file"]] if demo == "direction" else spec["evaluation_files"]
    )
    files = [Path(paths["records"]) / name for name in names]
    if demo == "dwell":
        files += [
            Path(paths["live"]) / Path(probe["file"]).name
            for probe in spec["probes"]
            if probe["file"].startswith("live/")
        ]
    return [*files, Path(paths["settings"])]


def data_files(folder):
    return sorted(
        path.relative_to(folder)
        for path in folder.rglob("*")
        if path.is_file() and path.suffix in (".json", ".jsonl")
    )


def without_ids(record):
    payload = {k: v for k, v in record["payload"].items() if k != "track_id"}
    others = {k: v for k, v in record.items() if k not in ("camera_id", "record_id")}
    return others | {"payload": payload}


@pytest.mark.issue(421)
@pytest.mark.parametrize("demo", ["direction", "dwell"])
def test_45_44_demo_generator_writes_each_camera_and_keeps_the_other(demo, tmp_path):
    fixture = ROOT / TWO_CAMERAS["demos"][demo]["fixture"]
    generate = runpy.run_path(str(fixture / "generate.py"))["generate"]
    one, two = (camera_files(demo, camera) for camera in TWO_CAMERAS["cameras"])
    single = {1: tmp_path / "one", 2: tmp_path / "two"}
    generate(single[1])  # the default stays camera 1
    generate(single[2], camera_id=2)
    # either order, and again, in the same folder
    orders = {tmp_path / "1-2-1": [1, 2, 1], tmp_path / "2-1-2": [2, 1, 2]}
    for folder, order in orders.items():
        for camera in order:
            generate(folder, camera_id=camera)
    command = tmp_path / "command"
    subprocess.run(
        [sys.executable, str(fixture / "generate.py"), "--output", str(command)],
        check=True,
    )

    assert data_files(single[1]) == sorted(one)
    assert data_files(single[2]) == sorted(two)
    for folder in [*orders, command, fixture]:
        assert data_files(folder) == sorted(one + two), folder
    for camera, files in ((1, one), (2, two)):
        for relative in files:
            wanted = (fixture / relative).read_bytes()
            for folder in [single[camera], *orders, command]:
                assert (folder / relative).read_bytes() == wanted, (folder, relative)


@pytest.mark.issue(421)
@pytest.mark.parametrize("demo", ["direction", "dwell"])
def test_45_45_camera_2_demo_repeats_camera_1_with_its_own_record_ids(demo):
    fixture = ROOT / TWO_CAMERAS["demos"][demo]["fixture"]
    spec = two_camera_spec(demo)
    one, two = (camera_files(demo, camera) for camera in TWO_CAMERAS["cameras"])
    training, other = [], []

    for first, second in zip(one, two):
        if second.suffix == ".json":
            # the settings: the same bytes as camera 1's
            assert (fixture / second).read_bytes() == (fixture / first).read_bytes()
            continue
        records = read(fixture / second)
        originals = read(fixture / first)
        assert len(records) == len(originals), second
        for record, original in zip(records, originals):
            # record_id as the normaliser derives it for camera 2 (ADR 0009)
            key = f"track_completed|1|2|{record['payload']['track_id']}"
            assert record["camera_id"] == 2
            assert record["record_id"] == hashlib.sha256(key.encode()).hexdigest()[:16]
            assert without_ids(record) == without_ids(original)
        is_training = second.parent == Path(
            TWO_CAMERAS["paths"]["2"]["records"]
        ) and second.name in training_names(demo)
        (training if is_training else other).extend(records)

    training_ids = [record["record_id"] for record in training]
    other_ids = {record["record_id"] for record in other}
    n = spec["n"] if demo == "direction" else spec["training"]["n"]
    assert len(set(training_ids)) == len(training_ids) == n
    assert len(other_ids) == len(other) > 0
    assert other_ids.isdisjoint(training_ids)
    camera_1_ids = {
        record["record_id"]
        for relative in one
        if relative.suffix == ".jsonl"
        for record in read(fixture / relative)
    }
    assert camera_1_ids.isdisjoint(other_ids | set(training_ids))
