"""#1008, case 13 (FR-344, #999): the bag handover defaults file (test issue
#1100). 48-CT3-1 to 48-CT3-8.

Test contract agreed in #1100 (ADR 0016, ADR 0021 update of 2026-11-19):

    config/defaults/bag_handover.json
        {name: {"default": value, "allowed": {...}}, ...}, flat as
        vehicle_exit_entry.json, for minimum_class_score, bag_frame_count,
        bag_window, no_bag_time, minimum_time_seen, meeting_margin,
        handover_window and max_gap_seconds (the gap tolerance).
    checked_rule("bag_handover", values, defaults, thresholds_only=True)
        enforces FR-344's ranges.
    company1.rules.bag_handover.configuration() returns the checked values,
        or None with an ERROR log naming the missing file, the missing
        setting, or the invalid setting and value.

A version key in configuration() is allowed and not checked (#1013).
FR-364 (#1012) supersedes the original ban on per-camera configuration:
only enabled may be saved, while the eight thresholds remain file-only.
Malformed JSON is not tested, as
FR-344 does not name it.
"""

import importlib
import json
import logging
from pathlib import Path

import pytest

from company1.rules.config import (
    CONFIGURATION_TYPES,
    ConfigurationStore,
    RuleErrors,
    checked_rule,
    load_defaults,
)

ROOT = Path(__file__).resolve().parents[4]
RULE = "bag_handover"
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/bag-handover-1227-defaults.json"
    ).read_text()
)
# the values of config/defaults/bag_handover.json since #1291
CURRENT = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/bag-handover-1291-defaults.json"
    ).read_text()
)["values"]
pytestmark = pytest.mark.issue(1008)


def defaults_and_values(monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    defaults = load_defaults(RULE)
    return defaults, {
        name: entry["default"] for name, entry in defaults.items() if name != "enabled"
    }


def configuration():
    # imported here, so this file collects before #1008 adds the module
    return importlib.import_module("company1.rules.bag_handover").configuration()


def errors(caplog):
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]


@pytest.mark.issue(1291)
def test_48_ct3_1_defaults_file_holds_the_eight_values(monkeypatch):
    defaults, values = defaults_and_values(monkeypatch)

    assert defaults["enabled"]["default"] is False
    assert values == CURRENT
    assert type(values["bag_frame_count"]) is int


def test_48_ct3_2_checked_rule_accepts_the_defaults(monkeypatch):
    defaults, values = defaults_and_values(monkeypatch)

    assert checked_rule(RULE, values, defaults, thresholds_only=True) == values


@pytest.mark.parametrize("setting", EXPECTED["limits"])
def test_48_ct3_3_checked_rule_enforces_the_ranges(monkeypatch, setting):
    defaults, values = defaults_and_values(monkeypatch)
    limits = EXPECTED["limits"][setting]

    for accepted in limits["accepted"]:
        at_limit = {**values, setting: accepted}
        assert (
            checked_rule(RULE, at_limit, defaults, thresholds_only=True)[setting]
            == accepted
        )
    for rejected in limits["rejected"]:
        with pytest.raises(RuleErrors) as raised:
            checked_rule(
                RULE, {**values, setting: rejected}, defaults, thresholds_only=True
            )
        assert {error["field"] for error in raised.value.errors} == {setting}


def test_48_ct3_4_no_per_camera_configuration(monkeypatch, tmp_path):
    defaults, values = defaults_and_values(monkeypatch)
    assert checked_rule(RULE, values, defaults, thresholds_only=True) == values
    monkeypatch.setenv("RULES_DIR", str(tmp_path))

    assert RULE in CONFIGURATION_TYPES
    with pytest.raises(RuleErrors):
        ConfigurationStore().save(1, RULE, values)
    assert not list(tmp_path.rglob("*.json"))
    store = ConfigurationStore()
    store.save(1, RULE, {"enabled": True})
    saved = store.get(1, RULE)
    assert set(saved) == {"version", "camera_id", "enabled"}
    assert saved["enabled"] is True


@pytest.mark.issue(1291)
def test_48_ct3_5_configuration_returns_the_eight_values(monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))

    checked = configuration()

    assert isinstance(checked, dict)
    assert {
        name: value for name, value in checked.items() if name != "version"
    } == CURRENT


def test_48_ct3_6_missing_defaults_file_stops_the_rule(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert configuration() is None
    assert any(
        f"{RULE}.json" in message and "missing" in message for message in errors(caplog)
    )


@pytest.mark.parametrize("setting", EXPECTED["values"])
def test_48_ct3_7_missing_setting_stops_the_rule(
    monkeypatch, tmp_path, caplog, setting
):
    defaults, _ = defaults_and_values(monkeypatch)
    del defaults[setting]
    (tmp_path / f"{RULE}.json").write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert configuration() is None
    assert any(setting in message for message in errors(caplog))


@pytest.mark.parametrize("setting", EXPECTED["limits"])
def test_48_ct3_8_invalid_default_stops_the_rule(
    monkeypatch, tmp_path, caplog, setting
):
    defaults, _ = defaults_and_values(monkeypatch)
    rejected = EXPECTED["limits"][setting]["rejected"][0]
    defaults[setting]["default"] = rejected
    (tmp_path / f"{RULE}.json").write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert configuration() is None
    assert any(
        setting in message and str(rejected) in message for message in errors(caplog)
    )


@pytest.mark.issue(1227)
@pytest.mark.issue(1291)
def test_48_ct3_70_runtime_defaults_follow_the_calibrated_limits(monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    assert configuration() == CURRENT
    defaults = json.loads((ROOT / "config/defaults/bag_handover.json").read_text())
    assert defaults["enabled"]["default"] is False


@pytest.mark.issue(1291)
def test_50_ct5_1_only_bag_window_and_frame_count_change(monkeypatch):
    # the defaults file as #1227 left it
    expected = json.loads(
        (
            ROOT / "tests/data/samples_data/ct3/bag-handover-1227/defaults"
            "/bag_handover.json"
        ).read_text()
    )
    for setting in ("bag_window", "bag_frame_count"):
        expected[setting]["default"] = CURRENT[setting]
    defaults, _ = defaults_and_values(monkeypatch)

    assert defaults == expected
    checked = configuration()
    assert (checked["bag_window"], checked["bag_frame_count"]) == (4, 2)
    assert type(checked["bag_frame_count"]) is int
