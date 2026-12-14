"""Tests for #1292: Statistical Tailgating (statistical proximity) is removed.
49-CT2-13.

US-021 and FR-127 to FR-131, FR-135, FR-137 and FR-182 were retired on
3 December 2026. #1292 removes `proximity` from the rule types, with
PROXIMITY_FIELDS and config/defaults/proximity.json, so the rule
configuration refuses it as any unknown type (ValueError "unknown rule type")
and no proximity defaults exist. The statistical run, the baseline command and
the API are tested in tests/python/level2/ct2/test_ct2_proximity_removed.py.
"""

from pathlib import Path

import pytest

from company1.rules import config
from company1.rules.config import (
    CONFIGURATION_TYPES,
    ConfigurationStore,
    load_defaults,
)

ROOT = Path(__file__).resolve().parents[4]
SAVED = {"percentile": 0.1, "n_min": 50, "timezone": "Europe/Stockholm"}

pytestmark = pytest.mark.issue(1292)


def test_49_ct2_13_proximity_is_not_a_rule_type(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    store = ConfigurationStore()

    assert "proximity" not in CONFIGURATION_TYPES
    assert not hasattr(config, "PROXIMITY_FIELDS")
    with pytest.raises(ValueError, match="unknown rule type"):
        store.get(1, "proximity")
    with pytest.raises(ValueError, match="unknown rule type"):
        store.save(1, "proximity", dict(SAVED))
    assert not (tmp_path / "rules").exists()
    with pytest.raises(FileNotFoundError):
        load_defaults("proximity")
