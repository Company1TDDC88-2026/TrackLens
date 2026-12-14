"""Tests for #104: delete a camera's saved CT2 forbidden movement rule.

Each test uses a unique store namespace. The restart check opens that namespace
from a separate Python process, so an in-memory deletion cannot pass it.
"""

import copy
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


class RuleContractNotImplemented(AssertionError):
    """An explicit ADR 0016 contract is not implemented yet (TDD red)."""


SAMPLES = ROOT / "tests/data/samples_data/ct2/delete.json"


def sample():
    return json.loads(SAMPLES.read_text())


def isolated_store(tmp_path, monkeypatch):
    from company1.rules.config import ConfigurationStore

    monkeypatch.chdir(tmp_path)
    namespace = f"ct2-delete-{uuid.uuid4().hex}"
    return ConfigurationStore(namespace=namespace), namespace


def save_rule(store, rule):
    store.save(
        rule["camera_id"],
        "wrong_direction",
        {k: v for k, v in rule.items() if k != "camera_id"},
    )


def rule_exists_in_new_process(namespace, camera_id, cwd):
    script = (
        "import sys\n"
        "from company1.rules.config import ConfigurationStore\n"
        "store = ConfigurationStore(namespace=sys.argv[1])\n"
        "print(store.get(int(sys.argv[2]), 'wrong_direction') is not None)\n"
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(ROOT / "src/main/python"), env.get("PYTHONPATH")) if part
    )
    result = subprocess.run(
        [sys.executable, "-c", script, namespace, str(camera_id)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    output = result.stdout.strip()
    assert output in {"True", "False"}, output
    return output == "True"


@pytest.mark.issue(104)
def test_41_104_delete_removes_selected_camera_rule(tmp_path, monkeypatch):
    store, _ = isolated_store(tmp_path, monkeypatch)
    selected = sample()["rules"]["selected_camera"]
    save_rule(store, selected)
    assert store.get(selected["camera_id"], "wrong_direction") is not None

    store.delete(selected["camera_id"], "wrong_direction")

    assert store.get(selected["camera_id"], "wrong_direction") is None


@pytest.mark.issue(104)
def test_41_105_delete_preserves_other_camera_rule(tmp_path, monkeypatch):
    store, _ = isolated_store(tmp_path, monkeypatch)
    rules = sample()["rules"]
    selected = rules["selected_camera"]
    other = rules["other_camera"]
    save_rule(store, selected)
    save_rule(store, other)
    other_before = copy.deepcopy(store.get(other["camera_id"], "wrong_direction"))
    assert other_before is not None

    store.delete(selected["camera_id"], "wrong_direction")

    assert store.get(selected["camera_id"], "wrong_direction") is None
    assert store.get(other["camera_id"], "wrong_direction") == other_before


@pytest.mark.issue(104)
def test_41_106_deleted_rule_stays_absent_after_restart(tmp_path, monkeypatch):
    store, namespace = isolated_store(tmp_path, monkeypatch)
    selected = sample()["rules"]["selected_camera"]
    camera_id = selected["camera_id"]
    save_rule(store, selected)
    assert rule_exists_in_new_process(namespace, camera_id, tmp_path)

    store.delete(camera_id, "wrong_direction")

    assert store.get(camera_id, "wrong_direction") is None
    assert not rule_exists_in_new_process(namespace, camera_id, tmp_path)


@pytest.mark.issue(104)
def test_41_107_new_track_after_delete_has_no_configured_event(tmp_path, monkeypatch):
    from company1.derivation.rules import evaluate_track

    store, _ = isolated_store(tmp_path, monkeypatch)
    data = sample()
    selected = data["rules"]["selected_camera"]
    save_rule(store, selected)
    assert evaluate_track(data["tracks"]["before_delete"], store)

    store.delete(selected["camera_id"], "wrong_direction")

    assert evaluate_track(data["tracks"]["after_delete"], store) == []


# ADR 0016 multi-type deletion tests for #281, preserving #104 regressions.
ADR_DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct2/issue-281-integration.json").read_text()
)


def require_rule_store(store):
    """Assert the declared call contract in the test body, before persistence."""
    import inspect

    try:
        inspect.signature(store.save).bind(1, "long_dwell", {"max_seconds": 10})
        inspect.signature(store.get).bind(1, "long_dwell")
        inspect.signature(store.delete).bind(1, "long_dwell")
    except TypeError as error:
        raise RuleContractNotImplemented(
            "ADR 0016 requires save(camera_id, type, configuration), "
            "get(camera_id, type), delete(camera_id, type)"
        ) from error


@pytest.fixture
def adr_store(tmp_path, monkeypatch):
    """Isolate real storage; missing contract assertions belong in the test."""

    from company1.rules.config import ConfigurationStore

    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("RECORDS_DIR", str(tmp_path / "records"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    store = ConfigurationStore(namespace="adr16-tests")
    return store, tmp_path / "rules" / "adr16-tests"


def file_bytes(directory):
    return {
        str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*.json")
    }


# Forbidden zone and Long dwell are evaluated on frames since #640 (46-444).
@pytest.mark.issue(281)
@pytest.mark.parametrize("rule_type", ["wrong_direction"])
def test_42_49_deleted_rule_stops_future_detection(adr_store, rule_type):
    from company1.derivation.rules import evaluate_track

    store, _ = adr_store
    require_rule_store(store)
    for kind, configuration in ADR_DATA["initial_configurations"]["1"].items():
        store.save(1, kind, configuration)
    before = {
        event["event_type"] for event in evaluate_track(ADR_DATA["records"][1], store)
    }
    assert rule_type in before
    store.delete(1, rule_type)
    after = evaluate_track(ADR_DATA["records"][1], store)
    assert {event["event_type"] for event in after} == before - {rule_type}


@pytest.mark.issue(281)
@pytest.mark.parametrize("rule_type", ["wrong_direction"])
def test_42_50_deleting_rule_keeps_published_events(adr_store, rule_type, tmp_path):
    from company1.derivation import watch

    store, _ = adr_store
    require_rule_store(store)
    for kind, configuration in ADR_DATA["initial_configurations"]["1"].items():
        store.save(1, kind, configuration)
    records_dir = tmp_path / "records"
    source = records_dir / "1" / "track_completed" / "v1" / "2026-10-14T09.jsonl"
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps(ADR_DATA["records"][0]) + "\n")
    out = tmp_path / "derived"
    out.mkdir()
    assert watch.step(records_dir, out, 1, store, log=lambda message: None) == 1
    snapshot = out / "micro_event" / f"{rule_type}.rule.jsonl"
    assert snapshot.is_file()
    before = [json.loads(line) for line in snapshot.read_text().splitlines()]
    assert len(before) == 1 and before[0]["event_type"] == rule_type
    store.delete(1, rule_type)
    with source.open("a") as stream:
        stream.write(json.dumps(ADR_DATA["records"][1]) + "\n")
    assert watch.step(records_dir, out, 1, store, log=lambda message: None) == 1
    after = [json.loads(line) for line in snapshot.read_text().splitlines()]
    assert after == before
    for other in snapshot.parent.glob("*.rule.jsonl"):
        if other == snapshot:
            continue
        rows = [json.loads(line) for line in other.read_text().splitlines()]
        assert {row["object_track_id"] for row in rows} == {
            record["payload"]["track_id"] for record in ADR_DATA["records"]
        }
