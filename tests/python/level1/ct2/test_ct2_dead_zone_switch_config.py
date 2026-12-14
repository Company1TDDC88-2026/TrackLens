"""#1181 (FR-294, #984): Dead Zone events switched on or off per camera, the
defaults entry, the saved setting and the adapter's configuration (test issue
for #1181). 48-CT2-22 to 48-CT2-24.

Approved test contract (issue #1181, decisions; ADR 0016 as #1181 updates it):

    config/defaults/dead_zone.json
        settings.enabled = {"default": false, "label": ..., "help": ...}, the
        label and help of the issue. The four detector settings stay (#1075).
    ConfigurationStore.save(camera_id, "dead_zone", {"enabled": bool})
        saves <RULES_DIR>/default/<camera_id>/dead_zone.json with version,
        camera_id and enabled only, as for overcrowding (#1146). Any other
        field, or a non-boolean or missing enabled, raises and writes nothing.
    company1.derivation.frame_detectors.dead_zone, configuration()
        the four defaults with their version plus the camera's enabled (false
        without a saved setting). enabled is not part of the version: it is
        the version of config/defaults/dead_zone.json on main before #1181, so
        the runtime neither resets the camera nor changes config_version or
        event ids (#832).

The tests are in their own file, as the defaults tests are marked for #1075.
"""

import importlib
import json
from pathlib import Path

import pytest

from company1.rules.config import ConfigurationStore, load_defaults

ROOT = Path(__file__).resolve().parents[4]
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-1181.json").read_text()
)
VALUES = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-defaults.json").read_text()
)["values"]
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct2/dead-zone-1181/api.json").read_text()
)
RULE = "dead_zone"
pytestmark = [
    pytest.mark.issue(1181),
]


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    return ConfigurationStore()


def saved(store, camera_id):
    return json.loads((store.dir / str(camera_id) / f"{RULE}.json").read_text())


def test_48_ct2_22_defaults_file_has_enabled_off_with_its_label_and_help(store):
    settings = load_defaults(RULE)["settings"]

    assert settings.get("enabled") == EXPECTED["enabled"]
    assert type(settings["enabled"]["default"]) is bool
    assert {name: settings[name]["default"] for name in VALUES} == VALUES


def test_48_ct2_23_the_saved_setting_holds_only_enabled(store):
    for case in CASES["invalid"]:
        with pytest.raises(ValueError):
            store.save(1, RULE, case["body"])
    assert not list(store.dir.parent.rglob("*.json")), "an invalid body was saved"

    version = store.save(1, RULE, CASES["enable"])

    assert isinstance(version, str) and version
    assert saved(store, 1) == {"version": version, "camera_id": 1, "enabled": True}


def test_48_ct2_24_configuration_adds_enabled_without_changing_the_version(store):
    adapter = importlib.import_module(f"company1.derivation.frame_detectors.{RULE}")
    detector = adapter.create()
    store.save(2, RULE, CASES["enable"])
    store.save(3, RULE, CASES["disable"])  # camera 1 has no saved setting

    for camera_id, enabled in ((1, False), (2, True), (3, False)):
        configuration = detector.configuration(camera_id, store)
        assert isinstance(configuration, dict), camera_id
        assert configuration.get("enabled") is enabled, camera_id
        assert configuration["version"] == EXPECTED["version"], camera_id
        assert {name: configuration.get(name) for name in VALUES} == VALUES
