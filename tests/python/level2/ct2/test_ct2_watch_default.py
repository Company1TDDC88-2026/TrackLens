"""#172 developer additions: saved rules and the rule file layout.

The default-rule test was superseded by #280 W-T 42-47 (ADR 0016).
A saved rule is kept. Saved rule files read like config/camera_1.json.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
WATCH = ROOT / "tests/data/samples_data/ct2/watch"
pytestmark = [pytest.mark.issue(172)]


@pytest.fixture
def env(tmp_path, monkeypatch):
    data = json.loads((WATCH / "cases.json").read_text())
    config = tmp_path / "camera.json"
    config.write_text(json.dumps(data["camera"]))
    monkeypatch.setenv("CAMERA_CONFIG", str(config))
    monkeypatch.setenv("RECORDS_DIR", str(tmp_path / "records"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    records = tmp_path / "records/1/track_completed/v1/2026-10-06T09.jsonl"
    records.parent.mkdir(parents=True)
    records.write_text("".join(json.dumps(r) + "\n" for r in data["records"][:2]))
    return data, tmp_path


def run(monkeypatch):
    from company1.derivation import watch

    monkeypatch.setattr(sys, "argv", ["watch", "--once"])
    watch.main()


def test_watch_keeps_saved_rule(env, monkeypatch):
    from company1.rules.config import ConfigurationStore

    data, _ = env
    store = ConfigurationStore()
    store.save(
        data["rule"]["camera_id"],
        "wrong_direction",
        {k: v for k, v in data["rule"].items() if k != "camera_id"},
    )
    before = store.path(1, "wrong_direction").read_bytes()
    run(monkeypatch)
    assert store.path(1, "wrong_direction").read_bytes() == before


def test_rule_file_reads_like_camera_config(env):
    from company1.rules.config import ConfigurationStore

    data, _ = env
    store = ConfigurationStore()
    store.save(
        data["rule"]["camera_id"],
        "wrong_direction",
        {k: v for k, v in data["rule"].items() if k != "camera_id"},
    )
    text = store.path(1, "wrong_direction").read_text()
    assert list(json.loads(text))[:2] == ["version", "camera_id"]
    assert text.startswith('{\n  "version": ')
