"""Tests for #97 CT3: FR-017 Withhold detection when the baseline is too small,
#98 CT3: FR-004 Identify statistical wrong-way events, and #99 CT3: FR-018
Output explanation data with each statistical event.

Written before development and activated when company1.detector gained
detect_wrong_way. Imports of company1 stay inside the tests, so a missing
module fails the test instead of the whole test run.

detect_wrong_way takes a track_completed record
(docs/design/02-data-model-statistics.md, section 3), the camera's baseline
from build_baseline (#96) and the detector config from detector_settings
(#93), and returns the statistical wrong-way events for the track. The baseline
holds 7 tracks and has no track in the bin of the 145 degree test track, so the
track would be an event if the baseline were large enough (#98). Where and how
the insufficient baseline is logged is open in #97, so the tests only require a
warning that names the camera. A camera with no baseline at all is not tested.

For #98 the baseline is large enough (N = 7, N_min = 7) and its bin counts are
[3, 0, 2, 0, 1, 0, 1, 0]. p_k is n_k / N without smoothing and the comparison
is p_k < alpha (#98, kept by #176). The test tracks fall in bins with p_k = 0,
1 / 7 or 3 / 7. Smoothing, (n_k + 1) / (N + K), would give the empty bin
1 / 15, above alpha 0.05, so the rare-direction tests need the unsmoothed
p_k. The event type is not tested here.

For #99 each event carries track_id, heading, direction_bin, bin_probability,
alpha and baseline_id, and the baseline has an id. Bin i starts at
i * 360 / K, so the 145 and 190 degree tracks fall in bins 3 and 4. p_k is
only compared here; its exact value is tested with the event fields in
test_ct3_producer.py (#176).
"""

import json
import logging
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CT3 = ROOT / "tests/data/samples_data/ct3"


def record(name):
    return json.loads((CT3 / "records/detection.json").read_text())[name]


def config(name):
    from tests.python.ct3_support import detector_settings

    return detector_settings(CT3 / "config" / name)


def baseline(name="baseline-scored"):
    from company1.statistics.direction import build_baseline

    lines = (CT3 / "datasets" / f"{name}.jsonl").read_text().splitlines()
    tracks = [json.loads(line) for line in lines]
    return build_baseline(tracks, 1, name, config("detection-nmin7.json"))


def single_event(name, config_name="detection-nmin7.json", base=None):
    from company1.statistics.direction import detect_wrong_way

    events = detect_wrong_way(record(name), base or baseline(), config(config_name))
    assert len(events) == 1
    return events[0]


def insufficient_warnings(caplog):
    return [
        r
        for r in caplog.records
        if r.levelno >= logging.WARNING and "insufficient" in r.getMessage().lower()
    ]


@pytest.mark.issue(97)
def test_41_73_baseline_below_n_min_gives_no_event():
    from company1.statistics.direction import detect_wrong_way

    # 7 tracks in the baseline, N_min = 8
    events = detect_wrong_way(
        record("rare-145"), baseline(), config("detection-nmin8.json")
    )

    assert events == []


@pytest.mark.issue(97)
def test_41_74_baseline_below_n_min_logs_insufficient_baseline(caplog):
    from company1.statistics.direction import detect_wrong_way

    caplog.set_level(logging.WARNING)
    detect_wrong_way(record("rare-145"), baseline(), config("detection-nmin8.json"))

    warnings = insufficient_warnings(caplog)
    assert warnings
    assert any("1" in r.getMessage() for r in warnings)


@pytest.mark.issue(97)
def test_41_75_baseline_at_n_min_is_not_insufficient(caplog):
    from company1.statistics.direction import detect_wrong_way

    # 7 tracks in the baseline, N_min = 7: "fewer than N_min" does not apply
    caplog.set_level(logging.WARNING)
    detect_wrong_way(record("rare-145"), baseline(), config("detection-nmin7.json"))

    assert insufficient_warnings(caplog) == []


@pytest.mark.issue(98)
def test_41_76_rare_direction_gives_wrong_way_event():
    from company1.statistics.direction import detect_wrong_way

    # 145 degrees, bin count 0: p_k = 0 < alpha 0.05
    events = detect_wrong_way(
        record("rare-145"), baseline(), config("detection-nmin7.json")
    )

    assert len(events) == 1


@pytest.mark.issue(98)
def test_41_77_common_direction_gives_no_event():
    from company1.statistics.direction import detect_wrong_way

    # 10 degrees, bin count 3: p_k = 3 / 7, not below alpha 0.05
    events = detect_wrong_way(
        record("common-10"), baseline(), config("detection-nmin7.json")
    )

    assert events == []


@pytest.mark.issue(98)
def test_41_78_alpha_comes_from_config():
    from company1.statistics.direction import detect_wrong_way

    # 190 degrees, bin count 1: p_k = 1 / 7, between alpha 0.05 and alpha 0.2
    track = record("uncommon-190")

    assert detect_wrong_way(track, baseline(), config("detection-nmin7.json")) == []
    assert (
        len(detect_wrong_way(track, baseline(), config("detection-alpha20.json"))) == 1
    )


@pytest.mark.issue(98)
def test_41_79_non_person_track_gives_no_event():
    from company1.statistics.direction import detect_wrong_way

    # the rare-145 path, classified as Head
    events = detect_wrong_way(
        record("rare-145-head"), baseline(), config("detection-nmin7.json")
    )

    assert events == []


@pytest.mark.issue(98)
def test_41_80_short_track_in_rare_direction_gives_no_event():
    from company1.statistics.direction import detect_wrong_way

    # 145 degrees, but moves 0.05, below d_min 0.1
    events = detect_wrong_way(
        record("short-145"), baseline(), config("detection-nmin7.json")
    )

    assert events == []


@pytest.mark.issue(99)
def test_41_81_event_carries_track_id():
    event = single_event("rare-145")

    assert event.track_id == record("rare-145")["payload"]["track_id"]


@pytest.mark.issue(99)
def test_41_82_event_carries_heading_and_direction_bin():
    from company1.statistics.direction import track_heading

    # K = 8, so each bin is 45 degrees wide: 145 is in bin 3 and 190 in bin 4
    rare = single_event("rare-145", "detection-alpha20.json")
    uncommon = single_event("uncommon-190", "detection-alpha20.json")

    assert rare.heading == pytest.approx(track_heading(record("rare-145")))
    assert rare.heading == pytest.approx(145, abs=0.1)
    assert rare.direction_bin == 3
    assert uncommon.heading == pytest.approx(190, abs=0.1)
    assert uncommon.direction_bin == 4


@pytest.mark.issue(99)
def test_41_83_event_carries_bin_probability():
    # bin 3 has count 0 and bin 4 count 1, so p_3 < p_4 < alpha 0.2
    rare = single_event("rare-145", "detection-alpha20.json")
    uncommon = single_event("uncommon-190", "detection-alpha20.json")

    assert 0 <= rare.bin_probability < uncommon.bin_probability < 0.2


@pytest.mark.issue(99)
def test_41_84_event_carries_alpha_from_config():
    assert single_event("rare-145").alpha == pytest.approx(0.05)
    assert single_event("rare-145", "detection-alpha20.json").alpha == (
        pytest.approx(0.2)
    )


@pytest.mark.issue(99)
def test_41_85_event_carries_id_of_baseline_compared_with():
    # both datasets give the same counts, but they are different baselines
    scored = baseline()
    mixed = baseline("baseline-mixed")

    assert scored.id != mixed.id
    assert single_event("rare-145", base=scored).baseline_id == scored.id
    assert single_event("rare-145", base=mixed).baseline_id == mixed.id


@pytest.mark.issue(99)
def test_41_169_baseline_id_survives_rebuild_and_reload(tmp_path):
    from company1.statistics.direction import load_baseline, save_baseline

    original = baseline()
    rebuilt = baseline()

    assert original.id == rebuilt.id
    assert len(original.id) == 16
    assert int(original.id, 16) >= 0
    assert original.schema_version == record("rare-145")["schema_version"]

    path = tmp_path / "baseline.json"
    save_baseline(original, path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["id"] == original.id
    assert saved["schema_version"] == original.schema_version

    loaded = load_baseline(path)
    assert loaded == original
    assert single_event("rare-145", base=loaded).baseline_id == original.id
