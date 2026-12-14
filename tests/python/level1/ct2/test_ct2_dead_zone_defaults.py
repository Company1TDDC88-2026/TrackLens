"""#1075 (FR-296, #986): the Dead Zone Detector's defaults file (test issue
#1083). 47-CT2-121 and 47-CT2-122.

Approved test contract (ADR 0016, the settings convention of gathering.json):

    config/defaults/dead_zone.json
        {"settings": {name: {"default": value, ...}, ...}, ...}
        for timezone, min_coverage, min_observed_dates and max_presence_share.
        Shares are fractions, as FR-294 requires for value and threshold.
        Other keys, and allowed ranges, labels and help texts, are not checked.

That the detector reads these settings from this file only, with no API
route, saved rule or UI in Sprint 4, is verified by inspection (#1075).
"""

import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from company1.rules.config import load_defaults

ROOT = Path(__file__).resolve().parents[4]
DEFAULTS_DIR = ROOT / "config/defaults"
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-defaults.json").read_text()
)
pytestmark = pytest.mark.issue(1075)


def dead_zone_settings(monkeypatch):
    assert (DEFAULTS_DIR / "dead_zone.json").is_file(), (
        "#1075 requires config/defaults/dead_zone.json"
    )
    monkeypatch.setenv("DEFAULTS_DIR", str(DEFAULTS_DIR))
    settings = load_defaults("dead_zone").get("settings")
    assert isinstance(settings, dict), "Dead Zone must use the settings convention"
    return settings


def test_47_ct2_121_defaults_file_holds_the_four_values(monkeypatch):
    settings = dead_zone_settings(monkeypatch)

    values = {name: settings[name]["default"] for name in EXPECTED["values"]}
    assert values == EXPECTED["values"]
    for name in EXPECTED["integer_settings"]:
        assert type(values[name]) is int, f"{name} must be an integer"
    for name in EXPECTED["share_settings"]:
        assert type(values[name]) is float and 0 < values[name] <= 1, (
            f"{name} must be a fraction, not a percentage"
        )


def test_47_ct2_122_defaults_file_follows_the_settings_convention(monkeypatch):
    settings = dead_zone_settings(monkeypatch)

    for name in EXPECTED["values"]:
        entry = settings.get(name)
        assert isinstance(entry, dict) and "default" in entry, (
            f"missing Dead Zone setting: {name}"
        )
    timezone = settings["timezone"]["default"]
    ZoneInfo(timezone)
    for other in EXPECTED["timezone_from"]:
        assert load_defaults(other)["settings"]["timezone"]["default"] == timezone, (
            f"timezone differs from {other}.json"
        )
