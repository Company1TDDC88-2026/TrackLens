"""Vehicle exit and entry defaults and adapter configuration (#861, #937).

Use the module and flat settings agreed in #861 on 2026-11-17. The optional
version key belongs to #865 and is deliberately not checked here.

Since #1110 (FR-363) the rule runs only on a camera whose saved file has
enabled true, and checked_rule checks only that saved enabled. The tests of
the thresholds therefore save an enabled file for camera 1 and go through
configuration(), which still checks the defaults file. The saved file is
written directly, so these tests hold before and after #1110. The enabled
key in the defaults file is not one of the ten values.
"""

import hashlib
import json
import logging
from pathlib import Path

import pytest

from company1.derivation.frame_detectors import vehicle_exit_entry
from company1.rules.config import (
    ConfigurationStore,
    RuleErrors,
    load_defaults,
)

ROOT = Path(__file__).resolve().parents[4]
RULE = "vehicle_exit_entry"
INVALID_JSON = ROOT / "tests/data/mocks_data/ct3/vehicle-exit-entry-invalid.json"
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-defaults.json"
    ).read_text()
)
ENABLED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-1110-enabled.json"
    ).read_text()
)
LATE_DEFAULTS = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-1178/defaults.json"
    ).read_text()
)
LATE_VALUES = json.loads(
    (
        ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-1178/invalid-values.json"
    ).read_text()
)
CAMERA = 1


def defaults_and_values(monkeypatch):
    """The defaults file and its ten values, without #1110's enabled entry."""
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    defaults = load_defaults(RULE)
    defaults.pop("enabled", None)
    return defaults, {name: entry["default"] for name, entry in defaults.items()}


def saved(tmp_path, monkeypatch, enabled=True, camera_id=CAMERA):
    """A store whose saved file for the camera holds only enabled (#1110)."""
    rules = tmp_path / "rules"
    monkeypatch.setenv("RULES_DIR", str(rules))
    rule = {"camera_id": camera_id, "enabled": enabled}
    version = hashlib.sha256(json.dumps(rule, sort_keys=True).encode()).hexdigest()
    path = rules / "default" / str(camera_id) / f"{RULE}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": version[:16], **rule}, indent=2) + "\n")
    return ConfigurationStore()


def without_version(configuration):
    return {
        name: value
        for name, value in configuration.items()
        if name not in ("version", "enabled")
    }


def with_default(tmp_path, monkeypatch, setting, value):
    """A copy of the whole defaults file in tmp_path with one changed default."""
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    defaults = load_defaults(RULE)
    defaults[setting]["default"] = value
    directory = tmp_path / "defaults"
    directory.mkdir(exist_ok=True)
    (directory / f"{RULE}.json").write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))


def range_cases(outcome):
    return [
        pytest.param(setting, value, id=f"{setting}={value!r}")
        for setting, bounds in EXPECTED["ranges"].items()
        for value in bounds[outcome]
    ]


@pytest.mark.issue(861)
@pytest.mark.issue(1178)
def test_47_ct3_1_defaults_file_has_all_ten_values(monkeypatch):
    _, values = defaults_and_values(monkeypatch)

    assert values == EXPECTED["values"]


@pytest.mark.issue(861)
@pytest.mark.issue(937)
def test_47_ct3_2_configuration_accepts_vehicle_defaults(monkeypatch, tmp_path):
    _, values = defaults_and_values(monkeypatch)
    store = saved(tmp_path, monkeypatch)

    configuration = vehicle_exit_entry.create().configuration(CAMERA, store)

    assert isinstance(configuration, dict)
    assert without_version(configuration) == values


@pytest.mark.issue(861)
@pytest.mark.parametrize("setting", EXPECTED["limits"])
def test_47_ct3_3_configuration_enforces_vehicle_limits(monkeypatch, tmp_path, setting):
    bounds = EXPECTED["limits"][setting]
    store = saved(tmp_path, monkeypatch)

    if "accepted" in bounds:
        with_default(tmp_path, monkeypatch, setting, bounds["accepted"])
        configuration = vehicle_exit_entry.create().configuration(CAMERA, store)
        assert configuration[setting] == bounds["accepted"]

    with_default(tmp_path, monkeypatch, setting, bounds["rejected"])
    assert vehicle_exit_entry.create().configuration(CAMERA, store) is None


@pytest.mark.issue(861)
@pytest.mark.issue(1110)
def test_47_ct3_4_saved_camera_file_holds_only_enabled(monkeypatch, tmp_path):
    _, values = defaults_and_values(monkeypatch)
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()

    with pytest.raises(RuleErrors):
        store.save(CAMERA, RULE, values)
    assert not list(tmp_path.rglob("*.json"))
    version = store.save(CAMERA, RULE, {"enabled": True})
    assert store.get(CAMERA, RULE) == {
        "version": version,
        "camera_id": CAMERA,
        "enabled": True,
    }


def errors(caplog):
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.issue(861)
@pytest.mark.issue(1178)
def test_47_ct3_10_configuration_returns_the_ten_values(monkeypatch, tmp_path):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    store = saved(tmp_path, monkeypatch)

    configuration = vehicle_exit_entry.create().configuration(CAMERA, store)

    assert isinstance(configuration, dict)
    assert without_version(configuration) == EXPECTED["values"]


@pytest.mark.issue(861)
def test_47_ct3_11_missing_defaults_file_stops_the_rule(monkeypatch, tmp_path, caplog):
    store = saved(tmp_path, monkeypatch)
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert vehicle_exit_entry.create().configuration(CAMERA, store) is None
    assert any(
        f"{RULE}.json" in message and "missing" in message for message in errors(caplog)
    )


@pytest.mark.issue(861)
@pytest.mark.issue(937)
@pytest.mark.parametrize("setting", EXPECTED["limits"])
def test_47_ct3_12_invalid_default_stops_the_rule(
    monkeypatch, tmp_path, caplog, setting
):
    store = saved(tmp_path, monkeypatch)
    rejected = EXPECTED["limits"][setting]["rejected"]
    with_default(tmp_path, monkeypatch, setting, rejected)

    assert vehicle_exit_entry.create().configuration(CAMERA, store) is None
    assert any(f"{setting} = {rejected!r}," in message for message in errors(caplog))


@pytest.mark.issue(861)
def test_47_ct3_13_unreadable_defaults_file_stops_the_rule(
    monkeypatch, tmp_path, caplog
):
    store = saved(tmp_path, monkeypatch)
    (tmp_path / f"{RULE}.json").write_text(INVALID_JSON.read_text())
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert vehicle_exit_entry.create().configuration(CAMERA, store) is None
    assert any(f"{RULE}.json" in message for message in errors(caplog))


@pytest.mark.issue(937)
@pytest.mark.parametrize(("setting", "value"), range_cases("accepted"))
def test_48_ct3_53_accepts_vehicle_default_boundaries(
    monkeypatch, tmp_path, setting, value
):
    store = saved(tmp_path, monkeypatch)
    with_default(tmp_path, monkeypatch, setting, value)

    configuration = vehicle_exit_entry.create().configuration(CAMERA, store)

    assert configuration is not None
    assert configuration[setting] == value


@pytest.mark.issue(937)
@pytest.mark.parametrize(("setting", "value"), range_cases("rejected"))
def test_48_ct3_54_invalid_vehicle_default_disables_rule_and_logs_value(
    monkeypatch, tmp_path, caplog, setting, value
):
    store = saved(tmp_path, monkeypatch)
    with_default(tmp_path, monkeypatch, setting, value)

    configuration = vehicle_exit_entry.create().configuration(CAMERA, store)

    if configuration is not None:
        pytest.fail(f"Configuration accepted invalid default {setting}={value!r}")
    assert any(f"{setting} = {value!r}," in message for message in errors(caplog))


@pytest.mark.issue(861)
@pytest.mark.issue(1110)
def test_48_ct1_7_defaults_file_has_enabled_off_by_default(monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))

    assert load_defaults(RULE)["enabled"] == ENABLED


@pytest.mark.issue(861)
@pytest.mark.issue(1110)
@pytest.mark.issue(1178)
def test_48_ct1_8_configuration_follows_the_saved_enabled(monkeypatch, tmp_path):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "empty"))
    detector = vehicle_exit_entry.create()

    assert detector.configuration(CAMERA, ConfigurationStore()) is None
    off = saved(tmp_path, monkeypatch, enabled=False)
    assert detector.configuration(CAMERA, off) is None
    on = saved(tmp_path, monkeypatch, enabled=True)
    configuration = detector.configuration(CAMERA, on)
    assert without_version(configuration) == EXPECTED["values"]
    # the version is the defaults file's, not the saved file's (event ids)
    content = json.dumps(load_defaults(RULE), sort_keys=True).encode()
    assert configuration["version"] == hashlib.sha256(content).hexdigest()[:16]
    other = saved(tmp_path / "other", monkeypatch, enabled=True, camera_id=2)
    assert detector.configuration(2, other)["version"] == configuration["version"]


def late_filter_cases():
    """Each #1178 key with each rejected value, then with each accepted value."""
    return [
        pytest.param(setting, value, outcome, id=f"{setting}={value}")
        for outcome in ("rejected", "accepted")
        for setting in LATE_VALUES["fields"]
        for value in LATE_VALUES[outcome]
    ]


@pytest.mark.issue(1178)
def test_48_ct3_63_configuration_returns_twelve_values(monkeypatch, tmp_path):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    store = saved(tmp_path, monkeypatch)

    values = without_version(vehicle_exit_entry.create().configuration(CAMERA, store))

    assert len(values) == LATE_DEFAULTS["count"]
    assert {name: values.get(name) for name in LATE_DEFAULTS["values"]} == (
        LATE_DEFAULTS["values"]
    )


@pytest.mark.issue(1178)
@pytest.mark.parametrize(("setting", "value", "outcome"), late_filter_cases())
def test_48_ct3_64_invalid_late_entry_filter_defaults_stop_the_rule(
    monkeypatch, tmp_path, caplog, setting, value, outcome
):
    store = saved(tmp_path, monkeypatch)
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    defaults = load_defaults(RULE)
    assert setting in defaults, f"#1178 adds {setting} to the defaults file"
    if value == "missing":
        del defaults[setting]
    else:
        value = float(value) if isinstance(value, str) else value
        defaults[setting]["default"] = value
    directory = tmp_path / "defaults"
    directory.mkdir()
    (directory / f"{RULE}.json").write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))

    configuration = vehicle_exit_entry.create().configuration(CAMERA, store)

    if outcome == "accepted":
        assert configuration is not None
        assert configuration[setting] == value
        return
    assert configuration is None
    named = f"{setting} = " if value == "missing" else f"{setting} = {value!r},"
    assert any(named in message for message in errors(caplog))
