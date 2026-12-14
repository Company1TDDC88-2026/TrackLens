"""#902, FR-210: which High speed configuration changes invalidate a baseline.

Test contract (test issue #975), derived from #902, FR-210 (#752), #916's
track_sample and METRIC_VERSION, #917's high_speed.json, #928's baseline
(tests/python/level2/ct5/test_ct5_high_speed_baseline.py: speeds sorted per
class and local hour, nearest-rank thresholds, an id that follows sample
meaning), #930's high_speed_readiness and CT3's build_parameters (a baseline
depends only on the settings that change its samples); the developer of #902
may revise it:

company1.statistics.high_speed provides
- high_speed_compatibility(baseline, configuration): {"Vehicle", "Human":
  bool}. A class's stored samples are compatible with the camera's saved
  high_speed.json when the baseline's metric_version is #916's
  METRIC_VERSION, its timezone is the configuration's, the class's t_speed
  is the configuration's, and the camera classes grouped as that class
  (#916's mapped_class: Human, or the vehicle_classes of
  vehicle_exit_entry.json as Vehicle, compared as a set) are the ones the
  baseline was built with. A change of t_speed invalidates only its class; a
  change of timezone or speed definition both; a change of the vehicle
  grouping only Vehicle. percentile, n_min, rule_enabled, speed_limit and
  statistical_enabled are never read.
- reuse_high_speed_baseline(baseline, configuration): the baseline for the
  configuration's percentiles without reading records: each class's
  percentile is the configuration's and its thresholds are recalculated from
  the stored sorted speeds (#928's nearest rank); samples, counts and the
  other fields stay, and the id is #928's for the result, so it equals #928's
  build of the same records with that configuration. n_min is not stored, so
  an n_min change returns the baseline unchanged and only #930's readiness
  changes.
Neither function writes anything or changes its input. How the baseline
records its class grouping is the developer's choice (see the test plan's
open question); the run's use of these functions is in
tests/python/level2/ct5/test_ct5_high_speed_version_run.py.

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import importlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest
from tests.python.ct5_support import (
    SCORING,
    VERSIONS,
    VERSIONS_EXPECTED,
    training_records,
    version_scoring_configuration,
)

ROOT = Path(__file__).resolve().parents[4]
MODULE = "company1.statistics.high_speed"
CALCULATION = "company1.derivation.high_speed"
CAMERA = SCORING["camera_id"]
IMAGE = SCORING["image"]
COMPATIBLE = VERSIONS_EXPECTED["compatible"]


class MissingHighSpeedCompatibility(AssertionError):
    """The #902 functions, or the #916/#928/#930 code they compose, are pending."""


def provided(module_name, name):
    if importlib.util.find_spec(module_name) is None:
        raise MissingHighSpeedCompatibility(f"#902 requires {module_name}.{name}")
    module = importlib.import_module(module_name)
    if not hasattr(module, name):
        raise MissingHighSpeedCompatibility(f"#902 requires {module_name}.{name}")
    return getattr(module, name)


def api(name):
    return provided(MODULE, name)


def build(configuration):
    """#928's baseline of the utc training records for configuration."""
    built = api("build_high_speed_baseline")
    return built(
        training_records("utc"), CAMERA, configuration, IMAGE, dict(SCORING["period"])
    )


def checked(name, baseline, configuration):
    """The #902 function's result, checking the input stays as given."""
    given = copy.deepcopy((baseline, configuration))
    result = api(name)(baseline, configuration)
    assert (baseline, configuration) == given
    return result


@pytest.fixture
def grouping(tmp_path, monkeypatch):
    """Switch DEFAULTS_DIR to a copy of config/defaults whose
    vehicle_exit_entry.json groups the named camera classes as Vehicle."""

    def use(name):
        folder = tmp_path / "defaults"
        shutil.copytree(ROOT / "config/defaults", folder)
        path = folder / "vehicle_exit_entry.json"
        defaults = json.loads(path.read_text(encoding="utf-8"))
        defaults["vehicle_classes"]["default"] = VERSIONS["grouping"][name]
        path.write_text(json.dumps(defaults), encoding="utf-8")
        monkeypatch.setenv("DEFAULTS_DIR", str(folder))

    return use


@pytest.mark.issue(902)
@pytest.mark.parametrize("change", ["unchanged", *VERSIONS["kept"]])
def test_47_ct5_142_rule_limit_and_switch_changes_keep_the_baseline(change):
    api("high_speed_compatibility")
    baseline = build(version_scoring_configuration())
    changes = () if change == "unchanged" else (change,)
    configuration = version_scoring_configuration(*changes)
    compatible = checked("high_speed_compatibility", baseline, configuration)
    assert compatible == COMPATIBLE[change]
    assert checked("reuse_high_speed_baseline", baseline, configuration) == baseline


@pytest.mark.issue(902)
@pytest.mark.parametrize("change", VERSIONS["t_speed"])
def test_47_ct5_143_t_speed_change_invalidates_only_that_class(change):
    api("high_speed_compatibility")
    baseline = build(version_scoring_configuration())
    configuration = version_scoring_configuration(change)
    found = checked("high_speed_compatibility", baseline, configuration)
    assert found == COMPATIBLE[change]


@pytest.mark.issue(902)
@pytest.mark.parametrize("change", ["stockholm", "metric_version"])
def test_47_ct5_144_timezone_or_speed_definition_change_invalidates_both_classes(
    change,
):
    api("high_speed_compatibility")
    baseline = build(version_scoring_configuration())
    configuration = version_scoring_configuration()
    if change == "metric_version":
        assert baseline["metric_version"] == provided(CALCULATION, "METRIC_VERSION")
        baseline = baseline | {"metric_version": VERSIONS["other_metric_version"]}
    else:
        configuration = version_scoring_configuration(change)
    found = checked("high_speed_compatibility", baseline, configuration)
    assert found == COMPATIBLE[change]


@pytest.mark.issue(902)
@pytest.mark.parametrize("name", list(VERSIONS["grouping"]))
def test_47_ct5_145_vehicle_class_grouping_change_invalidates_vehicle_only(
    name, grouping
):
    api("high_speed_compatibility")
    configuration = version_scoring_configuration()
    baseline = build(configuration)
    grouping(name)
    found = checked("high_speed_compatibility", baseline, configuration)
    assert found == COMPATIBLE[name]


@pytest.mark.issue(902)
@pytest.mark.parametrize("change", VERSIONS["percentile"])
def test_47_ct5_146_percentile_change_reuses_samples_and_recalculates_thresholds(
    change,
):
    api("reuse_high_speed_baseline")
    baseline = build(version_scoring_configuration())
    configuration = version_scoring_configuration(change)
    found = checked("high_speed_compatibility", baseline, configuration)
    assert found == COMPATIBLE[change]
    reused = checked("reuse_high_speed_baseline", baseline, configuration)
    assert reused == build(configuration)
    assert reused["id"] != baseline["id"]
    for class_type, values in reused["classes"].items():
        stored = baseline["classes"][class_type]
        assert values["speeds"] == stored["speeds"], class_type
        assert values["sample_counts"] == stored["sample_counts"], class_type
        assert values["percentile"] == configuration[class_type]["percentile"]


@pytest.mark.issue(902)
@pytest.mark.parametrize("change", VERSIONS["n_min"])
def test_47_ct5_147_n_min_change_reuses_samples_and_recalculates_readiness(change):
    api("reuse_high_speed_baseline")
    baseline = build(version_scoring_configuration())
    configuration = version_scoring_configuration(change)
    found = checked("high_speed_compatibility", baseline, configuration)
    assert found == COMPATIBLE[change]
    reused = checked("reuse_high_speed_baseline", baseline, configuration)
    assert reused == baseline
    readiness = api("high_speed_readiness")(reused, configuration)
    for class_type, values in reused["classes"].items():
        active = [count >= configuration["n_min"] for count in values["sample_counts"]]
        assert readiness[class_type]["active"] == active, class_type


@pytest.mark.issue(1246)
def test_49_ct5_5_baseline_in_image_units_starts_again():
    old = json.loads(
        (ROOT / "tests/data/samples_data/ct5/high_speed_box_heights.json").read_text()
    )["old_metric_version"]
    configuration = version_scoring_configuration()
    baseline = build(configuration) | {"metric_version": old}
    found = checked("high_speed_compatibility", baseline, configuration)
    assert found == {"Vehicle": False, "Human": False}
