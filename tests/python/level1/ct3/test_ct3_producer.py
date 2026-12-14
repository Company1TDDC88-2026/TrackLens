"""Tests for #176 CT3-IF006-02 Align the statistical producer contract.

Written before development and activated on the #176 issue branch. Imports of
company1 stay inside the tests, so a missing function fails the test instead
of the whole test run.

statistical_events(records, baseline, config) turns the tracks that
detect_wrong_way flags into events as the detector writes them
(docs/design/01-data-model.md, section 9): the API event without clip fields,
in input order. config_version(config) is the first 16 hex characters of the
SHA-256 of the canonical JSON of k, alpha, d_min and n_min, the recipe also
used by #177 (W-T 41-234). Counts normalize to integers and thresholds to
finite floats, with signed zero normalized to 0.0 (ADR 0013). The baseline is
the #98 one: N = 7, K = 8 and
counts [3, 0, 2, 0, 1, 0, 1, 0], with bins starting at i * 360 / K.

The anomaly block keeps the decision values exactly: score is n_k / N without
smoothing and value is the unrounded heading. Only heading_degrees is rounded.
Event ids are compared with CT1's shared helper (#158), as well as their format
and what changes them. bin_center_deg, the dominant_* fields, the
wording of reason, file names and atomic replacement (#178) are not tested.
These conventions are listed in test issue #180.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CT3 = ROOT / "tests/data/samples_data/ct3"
EXPECTED = ROOT / "tests/data/expected_results/ct3/producer-event.json"
CLIP_FIELDS = {"clip", "clip_status", "clip_path", "clip_start_time"}


def record(name, file="detection.json"):
    return json.loads((CT3 / "records" / file).read_text())[name]


def config(name="detection-nmin7.json"):
    from tests.python.ct3_support import detector_settings

    return detector_settings(CT3 / "config" / name)


def baseline(name="baseline-scored"):
    from company1.statistics.direction import build_baseline

    lines = (CT3 / "datasets" / f"{name}.jsonl").read_text().splitlines()
    tracks = [json.loads(line) for line in lines]
    return build_baseline(tracks, 1, name, config())


def events(*tracks, config_name="detection-nmin7.json", base=None):
    from company1.statistics.direction import statistical_events

    return statistical_events(list(tracks), base or baseline(), config(config_name))


def single_event(track, **kwargs):
    found = events(track, **kwargs)
    assert len(found) == 1
    return found[0]


@pytest.mark.issue(176)
def test_41_236_config_version_is_fingerprint_of_detector_parameters():
    from tests.python.ct3_support import detector_settings

    from company1.statistics.settings import config_version

    values = json.loads((CT3 / "config" / "detection-nmin7.json").read_text())
    canonical = json.dumps(
        {name: values[name] for name in ("k", "alpha", "d_min", "n_min")},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    assert (
        config_version(config())
        == hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    )

    examples = json.loads(
        (ROOT / "tests/data/expected_results/ct3/config-fingerprint.json").read_text()
    )
    for example in examples["valid"]:
        assert (
            config_version(detector_settings(example["config"]))
            == example["fingerprint"]
        ), example["name"]
    for example in examples["invalid"]:
        with pytest.raises(ValueError):
            config_version(detector_settings(example["config"]))


@pytest.mark.issue(176)
def test_41_237_config_version_changes_with_detector_parameters():
    from company1.statistics.settings import config_version

    # the two configs differ only in alpha, 0.05 and 0.2
    assert config_version(config()) == config_version(config())
    assert config_version(config()) != config_version(config("detection-alpha20.json"))


@pytest.mark.issue(176)
def test_41_238_statistical_event_maps_track_end_fields():
    from company1.statistics.settings import config_version

    expected = json.loads(EXPECTED.read_text())
    base = baseline()
    event = single_event(record("rare-145"), base=base)

    for name, value in expected.items():
        if name != "anomaly":
            assert event[name] == value, name
    assert event["config_version"] == config_version(config())
    assert event["anomaly"]["baseline_id"] == base.id
    assert re.fullmatch(r"[0-9a-f]{16}", event["event_id"])
    assert not CLIP_FIELDS & event.keys()


@pytest.mark.issue(176)
def test_41_239_event_time_keeps_six_decimals_and_z():
    # rare-145 ends at a whole second, rare-360 at .25 s
    rare = single_event(record("rare-145"))
    wrapped = single_event(record("rare-360", "producer.json"))

    assert rare["event_time"] == "2026-09-25T15:00:02.000000Z"
    assert wrapped["event_time"] == "2026-09-25T15:05:02.250000Z"


@pytest.mark.issue(176)
def test_41_240_heading_is_rounded_then_wrapped():
    from company1.statistics.direction import track_heading

    # 359.96 degrees, bin 7 with count 0: rounds to 360.0, written as 0.0
    track = record("rare-360", "producer.json")
    event = single_event(track)

    assert event["attributes"]["heading_degrees"] == 0.0
    assert event["anomaly"]["value"] == track_heading(track)


@pytest.mark.issue(176)
def test_41_241_anomaly_keeps_exact_unsmoothed_decision_values():
    from company1.statistics.direction import track_heading

    expected = json.loads(EXPECTED.read_text())["anomaly"]
    # empty bin: n_k / N = 0 / 7, where smoothing would give 1 / 15 > alpha
    rare = single_event(record("rare-145"))["anomaly"]
    # bin 4 holds one of 7 tracks, below alpha 0.2
    track = record("uncommon-190")
    uncommon = single_event(track, config_name="detection-alpha20.json")["anomaly"]

    for name, value in expected.items():
        assert rare[name] == value, name
    assert rare["reason"]
    assert uncommon["score"] == 1 / 7
    assert uncommon["threshold"] == 0.2
    assert uncommon["bin_count_in_baseline"] == 1
    assert uncommon["value"] == track_heading(track)


@pytest.mark.issue(176)
def test_41_242_event_id_is_stable_and_changes_with_baseline_or_config():
    from company1.statistics.settings import config_version
    from company1.store.event_id import event_id

    track = record("rare-145")
    # baseline-mixed has the same counts but a different baseline id
    first = single_event(track)["event_id"]
    again = single_event(track)["event_id"]
    other_baseline = single_event(track, base=baseline("baseline-mixed"))["event_id"]
    other_config = single_event(track, config_name="detection-alpha20.json")["event_id"]

    assert first == event_id(
        camera_id=track["camera_id"],
        object_track_id=track["payload"]["track_id"],
        event_type="wrong_direction",
        detector="statistical",
        event_time="2026-09-25T15:00:02.000000Z",
        schema_version=track["schema_version"],
        config_version=config_version(config()),
        baseline_id=baseline().id,
    )
    assert again == first
    assert other_baseline != first
    assert other_config != first


@pytest.mark.issue(176)
def test_41_243_events_follow_input_order_not_event_time():
    # uncommon-190 ends two minutes after rare-145 but comes first;
    # common-10 between them is not flagged
    found = events(
        record("uncommon-190"),
        record("common-10"),
        record("rare-145"),
        config_name="detection-alpha20.json",
    )

    assert [event["object_track_id"] for event in found] == [
        record("uncommon-190")["payload"]["track_id"],
        record("rare-145")["payload"]["track_id"],
    ]
