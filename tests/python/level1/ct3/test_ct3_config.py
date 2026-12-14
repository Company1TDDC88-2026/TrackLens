"""Tests for #93 CT3: FR-019 Read detector parameters from a configuration file.

Written before development: each test is marked xfail until company1.config
has load_detector_config. When a test passes, strict xfail fails the job; then
delete its marker. Imports of company1.config stay inside the tests, so a
missing module fails the test instead of the whole test run.

Where the real file lives, and what happens when a value is missing, are open
questions in #93 and are not tested here.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct3/config"


@pytest.mark.issue(93)
def test_41_11_detector_parameters_are_read_from_config_file():
    from company1.statistics.settings import load_statistics_settings

    # the parameters are read from the camera's settings file since #525;
    # statistics/1.json holds the values of detector.json
    config = load_statistics_settings(CONFIG / "statistics/1.json")

    assert config.k == 8
    assert config.alpha == pytest.approx(0.05)
    assert config.d_min == pytest.approx(0.1)
    assert config.n_min == 50


@pytest.mark.issue(93)
def test_41_12_other_config_file_gives_other_parameters():
    from company1.statistics.settings import load_statistics_settings

    # every value differs from statistics/1.json, so none can be hard-coded;
    # statistics/2.json holds the values of detector-other.json
    config = load_statistics_settings(CONFIG / "statistics/2.json")

    assert config.k == 12
    assert config.alpha == pytest.approx(0.01)
    assert config.d_min == pytest.approx(0.25)
    assert config.n_min == 200


# #198 CT3: Normalise detector config values when loading (ADR 0013 follow-up).
# Written before development: 42-1 to 42-4 verify load_detector_config applies
# config_version's normalisation. 42-5 guards the original fingerprints.
# Range checks are out of scope. Since #525 the settings are read with
# statistics_settings, which applies the same normalisation; detector_settings
# reads each fixture's k, alpha, d_min and n_min through it.

RECORDS = ROOT / "tests/data/samples_data/ct3/records/detection.json"
DATASET = ROOT / "tests/data/samples_data/ct3/datasets/baseline-scored.jsonl"
FINGERPRINTS = ROOT / "tests/data/expected_results/ct3/config-fingerprint.json"
INVALID = sorted((CONFIG / "invalid").glob("*.json"))


@pytest.mark.issue(198)
def test_42_1_integral_float_counts_load_as_integers():
    from tests.python.ct3_support import detector_settings

    config = detector_settings(CONFIG / "detection-nmin7-float-counts.json")

    assert type(config.k) is int and config.k == 8
    assert type(config.n_min) is int and config.n_min == 7


@pytest.mark.issue(198)
def test_42_2_integral_float_counts_config_runs_detector():
    import json

    from tests.python.ct3_support import detector_settings

    from company1.statistics.direction import build_baseline, statistical_events

    tracks = [json.loads(line) for line in DATASET.read_text().splitlines()]
    rare = json.loads(RECORDS.read_text())["rare-145"]

    # the same values as detection-nmin7.json, with k and n_min written as floats
    runs = []
    for name in ("detection-nmin7.json", "detection-nmin7-float-counts.json"):
        config = detector_settings(CONFIG / name)
        baseline = build_baseline(tracks, 1, "baseline-scored", config)
        runs.append((baseline, statistical_events([rare], baseline, config)))
    (expected, expected_events), (baseline, events) = runs

    assert (baseline.id, baseline.k, baseline.counts) == (
        expected.id,
        expected.k,
        expected.counts,
    )
    assert len(events) == 1
    assert events == expected_events


@pytest.mark.issue(198)
def test_42_3_integer_thresholds_load_as_floats():
    from tests.python.ct3_support import detector_settings

    config = detector_settings(CONFIG / "integer-thresholds.json")

    assert type(config.alpha) is float and config.alpha == 1.0
    assert type(config.d_min) is float and config.d_min == 0.0


@pytest.mark.issue(198)
@pytest.mark.parametrize("path", INVALID, ids=[path.stem for path in INVALID])
def test_42_4_invalid_value_is_rejected_at_load_naming_parameter(path):
    import re

    from tests.python.ct3_support import detector_settings

    # the file name starts with the parameter that holds the invalid value
    parameter = path.stem.rsplit("-", 1)[0]

    with pytest.raises(ValueError, match=rf"\b{re.escape(parameter)}\b"):
        detector_settings(path)


@pytest.mark.issue(198)
def test_42_5_fingerprints_of_checked_in_configs_are_unchanged():
    import json

    from tests.python.ct3_support import detector_settings

    from company1.statistics.settings import config_version

    expected = json.loads(FINGERPRINTS.read_text())["fixtures"]

    assert len(expected) == 8
    for name, fingerprint in expected.items():
        assert config_version(detector_settings(CONFIG / name)) == fingerprint, name


# #291 CT3-FR096-01 Camera statistics settings store (test issue #301).
# Written before development: 42-7 to 42-13 are xfail until company1.config
# loads the per-camera statistics settings file and computes a version per
# detector (ADR 0014) and the file version. The file version is the first 16
# hex of SHA-256 over the saved file's bytes (decided in #301). Proposed ranges
# and the defaults of k and timezone are open in #291 and are not tested.

STATISTICS = CONFIG / "statistics"
CASES = CONFIG / "statistics-cases.json"
VERSIONS = ROOT / "tests/data/expected_results/ct3/statistics-versions.json"
DEFAULTS = ROOT / "config/defaults/statistics.json"
STATISTICS_KEYS = {
    "timezone",
    "k",
    "alpha",
    "d_min",
    "n_min",
    "direction_enabled",
    "dwell_enabled",
    "dwell_percentile",
    "dwell_neighbour_hours",
    "learning_enabled",
    "learning_window_days",
    "learning_update_minutes",
}


def statistics_case(name):
    import json

    return json.loads(CASES.read_text())[name]


def write_settings(path, values):
    import json

    path.write_text(json.dumps(values, indent=2) + "\n")
    return path


@pytest.mark.issue(291)
@pytest.mark.parametrize("name", ["1.json", "2.json"])
def test_42_7_statistics_settings_file_loads_all_flat_keys(name):
    import json

    from company1.statistics.settings import load_statistics_settings

    saved = json.loads((STATISTICS / name).read_text())

    settings = load_statistics_settings(STATISTICS / name)

    for key in STATISTICS_KEYS:
        assert getattr(settings, key) == saved[key], key


@pytest.mark.issue(291)
@pytest.mark.parametrize("name", ["1.json", "2.json"])
def test_42_8_direction_version_keeps_adr_0013_recipe(name):
    import json

    from company1.statistics.settings import config_version, load_statistics_settings

    expected = json.loads(VERSIONS.read_text())["files"][name]["direction_version"]

    # 1.json and 2.json hold the direction values of detector.json and
    # detector-other.json, so their ADR 0013 fingerprints must not change
    assert config_version(load_statistics_settings(STATISTICS / name)) == expected


@pytest.mark.issue(291)
def test_42_9_dwell_version_matches_pinned_vectors(tmp_path):
    import json

    from company1.statistics.settings import (
        dwell_config_version,
        load_statistics_settings,
    )

    vectors = json.loads(VERSIONS.read_text())["dwell"]

    assert len(vectors) == 5
    for vector in vectors:
        values = json.loads((CONFIG / vector["settings"]).read_text())
        path = write_settings(tmp_path / "1.json", values | vector["change"])
        settings = load_statistics_settings(path)
        assert dwell_config_version(settings) == vector["version"], vector["name"]


@pytest.mark.issue(291)
@pytest.mark.parametrize(
    "case",
    statistics_case("dwell_invalid"),
    ids=[case["name"] for case in statistics_case("dwell_invalid")],
)
def test_42_10_dwell_version_rejects_invalid_value_naming_parameter(case, tmp_path):
    import json
    import re

    from company1.statistics.settings import (
        dwell_config_version,
        load_statistics_settings,
    )

    values = json.loads((STATISTICS / "1.json").read_text()) | case["change"]
    path = write_settings(tmp_path / "1.json", values)
    (parameter,) = case["change"]

    # rejected when loading or when hashing, but never hashed
    with pytest.raises(ValueError, match=rf"\b{re.escape(parameter)}\b"):
        dwell_config_version(load_statistics_settings(path))


@pytest.mark.issue(291)
@pytest.mark.parametrize(
    "case",
    statistics_case("version_changes"),
    ids=[case["name"] for case in statistics_case("version_changes")],
)
def test_42_11_each_detector_version_changes_only_with_its_own_keys(case, tmp_path):
    import json

    from company1.statistics.settings import (
        config_version,
        dwell_config_version,
        load_statistics_settings,
    )

    values = json.loads((STATISTICS / "1.json").read_text())
    base = load_statistics_settings(STATISTICS / "1.json")
    changed = load_statistics_settings(
        write_settings(tmp_path / "1.json", values | case["change"])
    )

    direction_changed = config_version(changed) != config_version(base)
    dwell_changed = dwell_config_version(changed) != dwell_config_version(base)

    assert direction_changed == case["direction_changes"]
    assert dwell_changed == case["dwell_changes"]


@pytest.mark.issue(291)
def test_42_12_file_version_is_hash_of_saved_bytes(tmp_path):
    import hashlib
    import json

    from company1.statistics.settings import file_version

    files = json.loads(VERSIONS.read_text())["files"]

    for name, versions in files.items():
        # written with \n line endings, whatever the checkout does
        text = (STATISTICS / name).read_text().replace("\r\n", "\n")
        path = tmp_path / name
        path.write_bytes(text.encode("utf-8"))
        assert file_version(path) == versions["file_version"], name
        assert file_version(path) == hashlib.sha256(path.read_bytes()).hexdigest()[:16]

    # a learning-only edit changes neither detector version, but the file version
    values = json.loads((STATISTICS / "1.json").read_text())
    before = file_version(tmp_path / "1.json")
    write_settings(tmp_path / "1.json", values | {"learning_window_days": 8})
    assert file_version(tmp_path / "1.json") != before


@pytest.mark.issue(291)
def test_42_13_defaults_file_holds_level_table_and_decided_ranges():
    import json

    defaults = json.loads(DEFAULTS.read_text())
    levels = defaults["levels"]
    settings = defaults["settings"]

    # the brief's level table; numbers only, a level word is never stored
    assert levels["extremely_rare"] == {"alpha": 0.001, "dwell_percentile": 0.999}
    assert levels["very_rare"] == {"alpha": 0.005, "dwell_percentile": 0.995}
    assert levels["rare"] == {"alpha": 0.02, "dwell_percentile": 0.98}
    # one entry per ADR 0014 key, each with a default
    assert set(settings) == STATISTICS_KEYS
    assert all("default" in entry for entry in settings.values())
    # rare is the default level of each detector
    assert settings["alpha"]["default"] == levels["rare"]["alpha"]
    assert settings["dwell_percentile"]["default"] == levels["rare"]["dwell_percentile"]
    # the decided limits; the other ranges are proposals (#291)
    assert settings["alpha"]["allowed"] == {"min": 0.001, "max_exclusive": 1}
    assert settings["alpha"]["recommended"] == {"max": 0.2}
    assert settings["dwell_percentile"]["allowed"] == {"min_exclusive": 0, "max": 0.999}
    assert settings["dwell_percentile"]["recommended"] == {"min": 0.8}
