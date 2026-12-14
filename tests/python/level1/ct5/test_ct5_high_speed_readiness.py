"""#930, FR-189: High speed baseline readiness per camera, class and hour.

Test contract (test issue #966), derived from #930, FR-189 (#731), #917's
high_speed.json (n_min) and #928's baseline (classes.{Vehicle,Human}.
sample_counts[24]); the developer of #930 may revise it:

company1.statistics.high_speed provides high_speed_readiness(baseline,
configuration): {Vehicle, Human: {statistical_enabled, sample_counts,
active}} where sample_counts is the baseline class's list and active[h] is
sample_counts[h] >= configuration["n_min"]; a group below n_min, including
an empty one, is Insufficient baseline. Only n_min is read for readiness;
rule_enabled, speed_limit, percentile and statistical_enabled never change
it (statistical_enabled is reported as given). Nothing is written and the
input is not changed. Suppressing events (#902) is not tested.

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import importlib
import importlib.util
import json
from pathlib import Path

import pytest
from tests.python.ct5_support import READINESS, readiness_baseline

ROOT = Path(__file__).resolve().parents[4]
DATA = READINESS
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_readiness.json").read_text()
)
MODULE = "company1.statistics.high_speed"
CLASSES = ("Vehicle", "Human")


class MissingHighSpeedReadiness(AssertionError):
    """The #930 readiness function is not implemented."""


def readiness(baseline, configuration):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingHighSpeedReadiness(f"#930 requires {MODULE}.high_speed_readiness")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "high_speed_readiness"):
        raise MissingHighSpeedReadiness(f"#930 requires {MODULE}.high_speed_readiness")
    return module.high_speed_readiness(baseline, configuration)


def with_changes(changes):
    result = copy.deepcopy(DATA["configuration"])
    for key, value in changes.items():
        result[key] = result[key] | value if isinstance(value, dict) else value
    return result


def checked(camera, configuration):
    """readiness for the camera's baseline, checking the input stays as given."""
    built = readiness_baseline(camera)
    given = copy.deepcopy((built, configuration))
    result = readiness(built, configuration)
    assert (built, configuration) == given
    return result


def active_hours(result, class_type):
    return [hour for hour, active in enumerate(result[class_type]["active"]) if active]


@pytest.mark.issue(930)
def test_47_ct5_99_n_min_minus_one_is_insufficient_and_n_min_is_active():
    camera = str(DATA["camera_id"])
    result = checked(camera, DATA["configuration"])
    assert set(result) == set(CLASSES)
    expected = EXPECTED["active_hours"][camera][str(DATA["configuration"]["n_min"])]
    for class_type in CLASSES:
        values = result[class_type]
        assert set(values) == set(EXPECTED["class_fields"]), class_type
        built = readiness_baseline(camera)["classes"][class_type]
        assert values["sample_counts"] == built["sample_counts"], class_type
        assert len(values["active"]) == 24, class_type
        assert active_hours(result, class_type) == expected[class_type], class_type


@pytest.mark.issue(930)
@pytest.mark.parametrize("n_min", DATA["n_min_values"])
def test_47_ct5_100_readiness_follows_the_given_n_min(n_min):
    camera = str(DATA["camera_id"])
    result = checked(camera, with_changes({"n_min": n_min}))
    expected = EXPECTED["active_hours"][camera][str(n_min)]
    for class_type in CLASSES:
        assert active_hours(result, class_type) == expected[class_type], class_type
        built = readiness_baseline(camera)["classes"][class_type]
        assert result[class_type]["sample_counts"] == built["sample_counts"]


@pytest.mark.issue(930)
@pytest.mark.parametrize("index", range(len(DATA["rule_changes"])))
def test_47_ct5_101_readiness_ignores_rule_settings_and_enable_switches(index):
    camera = str(DATA["camera_id"])
    configuration = with_changes(DATA["rule_changes"][index])
    result = checked(camera, configuration)
    plain = checked(camera, DATA["configuration"])
    for class_type in CLASSES:
        assert result[class_type]["active"] == plain[class_type]["active"]
        enabled = configuration[class_type]["statistical_enabled"]
        assert result[class_type]["statistical_enabled"] is enabled
