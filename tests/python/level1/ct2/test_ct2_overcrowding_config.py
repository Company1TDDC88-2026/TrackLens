"""#848 (FR-252, FR-256, FR-257): Overcrowding's defaults and its frame
adapter (test issue #1003). 47-CT2-91 to 47-CT2-98.

Approved test contract, after CT3's vehicle_exit_entry (#861) and the
adapter contract of #832 (docs/deployment/README.md):

    config/defaults/overcrowding.json
        {"settings": {name: {"default": value, "allowed": {...}}, ...}, ...}
        for interval_seconds, percentile, min_samples and timezone. Its other
        keys (that Overcrowding has no saved per-camera file and runs on every
        configured camera, ADR 0016, update of 2026-11-16) are not checked.
    checked_rule("overcrowding", values, defaults)
        returns the four values, or raises RuleErrors naming the wrong field
    company1.derivation.frame_detectors.overcrowding
        NAME, EVENT_FILES and create(); create().configuration(camera_id,
        store) gives the four values and "version", the first 16 hex
        characters of the SHA-256 of the defaults as JSON with sorted keys,
        for any camera without a saved rule. A missing, unreadable or invalid
        defaults file gives None and an ERROR log line naming it or the value.
        Since #1146 (test issue #1157) a camera may have a saved setting
        with only enabled: its configuration keeps the four values and the
        version, so the runtime neither resets nor stops learning (#832).

The rejected values in tests/data/expected_results/ct2/overcrowding-defaults.json
are invalid under any allowed range #848 can choose. Every test needs only
#848's code (#838 is merged), so each has one issue and one xfail marker.
"""

import hashlib
import importlib
import json
import logging
from pathlib import Path

import pytest

from company1.rules.config import (
    ConfigurationStore,
    RuleErrors,
    checked_rule,
    load_defaults,
)

ROOT = Path(__file__).resolve().parents[4]
RULE = "overcrowding"
ADAPTER = "company1.derivation.frame_detectors.overcrowding"
INVALID_JSON = ROOT / "tests/data/mocks_data/ct2/overcrowding-invalid.json"
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/overcrowding-defaults.json").read_text()
)
pytestmark = pytest.mark.issue(848)


def defaults_and_values(monkeypatch):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    defaults = load_defaults(RULE)
    settings = defaults["settings"]
    return defaults, {name: entry["default"] for name, entry in settings.items()}


def version(defaults):
    content = json.dumps(defaults, sort_keys=True).encode()
    return hashlib.sha256(content).hexdigest()[:16]


def adapter():
    return importlib.import_module(ADAPTER).create()


def errors(caplog):
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]


def test_47_ct2_91_defaults_file_holds_the_four_values(monkeypatch):
    defaults, values = defaults_and_values(monkeypatch)

    assert values == EXPECTED["values"]
    for name in ("interval_seconds", "percentile", "min_samples"):
        assert defaults["settings"][name]["allowed"], name


def test_47_ct2_92_checked_rule_accepts_the_defaults(monkeypatch):
    defaults, values = defaults_and_values(monkeypatch)

    assert checked_rule(RULE, values, defaults) == values


@pytest.mark.parametrize("setting", EXPECTED["rejected"])
def test_47_ct2_93_checked_rule_rejects_an_invalid_value(monkeypatch, setting):
    defaults, values = defaults_and_values(monkeypatch)
    invalid = {**values, setting: EXPECTED["rejected"][setting]}

    with pytest.raises(RuleErrors) as rejected:
        checked_rule(RULE, invalid, defaults)
    assert {error["field"] for error in rejected.value.errors} == {setting}


def test_47_ct2_94_adapter_declares_name_event_file_and_methods():
    module = importlib.import_module(ADAPTER)

    assert module.NAME == RULE
    assert tuple(module.EVENT_FILES) == ("overcrowding.statistical.jsonl",)
    detector = module.create()
    for method in (
        "configuration",
        "process",
        "rejected",
        "reset",
        "export_state",
        "restore_state",
    ):
        assert callable(getattr(detector, method, None)), method


@pytest.mark.issue(1146)
def test_47_ct2_95_configuration_has_the_defaults_with_or_without_a_saved_setting(
    monkeypatch, tmp_path
):
    defaults, values = defaults_and_values(monkeypatch)
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    store.save(2, RULE, {"enabled": False})  # camera 1 has no saved setting
    detector = adapter()

    for camera_id in (1, 2):
        configuration = detector.configuration(camera_id, store)
        assert isinstance(configuration, dict), camera_id
        assert configuration["version"] == version(defaults), camera_id
        assert {name: configuration.get(name) for name in values} == values
    assert [path.name for path in tmp_path.rglob("*.json")] == [f"{RULE}.json"]


def test_47_ct2_96_missing_defaults_file_disables_overcrowding(
    monkeypatch, tmp_path, caplog
):
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert adapter().configuration(1, None) is None
    assert any(
        f"{RULE}.json" in message and "missing" in message for message in errors(caplog)
    )


@pytest.mark.parametrize("setting", EXPECTED["rejected"])
def test_47_ct2_97_invalid_default_disables_overcrowding_and_logs_it(
    monkeypatch, tmp_path, caplog, setting
):
    defaults, _ = defaults_and_values(monkeypatch)
    rejected = EXPECTED["rejected"][setting]
    defaults["settings"][setting]["default"] = rejected
    (tmp_path / f"{RULE}.json").write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert adapter().configuration(1, None) is None
    assert any(
        setting in message and str(rejected) in message for message in errors(caplog)
    )


def test_47_ct2_98_unreadable_defaults_file_disables_overcrowding(
    monkeypatch, tmp_path, caplog
):
    (tmp_path / f"{RULE}.json").write_text(INVALID_JSON.read_text())
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path))

    assert adapter().configuration(1, None) is None
    assert any(f"{RULE}.json" in message for message in errors(caplog))
