"""#282: production event results, identities, and loader integration."""

import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


class RuleContractNotImplemented(AssertionError):
    """An explicit ADR 0016 contract is not implemented yet (TDD red)."""


class SavedConfigurations:
    """Read-only fixture boundary for current and ADR per-type lookup calls."""

    def __init__(self, rules):
        self.rules = copy.deepcopy(rules)

    def get(self, camera_id, type="wrong_direction"):
        configuration = self.rules.get(str(camera_id), {}).get(type)
        if configuration is None:
            return None
        return {
            "camera_id": camera_id,
            "version": DATA["initial_versions"][str(camera_id)][type],
            **copy.deepcopy(configuration),
        }


def require_rule_store(store):
    """Assert the declared call contract in the test body, before persistence."""
    import inspect

    try:
        inspect.signature(store.save).bind(1, "long_dwell", {"max_seconds": 10})
        inspect.signature(store.get).bind(1, "long_dwell")
    except TypeError as error:
        raise RuleContractNotImplemented(
            "ADR 0016 requires save(camera_id, type, configuration), "
            "get(camera_id, type)"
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


DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct2/issue-282-integration.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/issue-282.json").read_text()
)["expected"]

IDS = {
    kind: vector["event_id"]
    for kind, vector in json.loads(
        (ROOT / "tests/data/expected_results/ct2/issue-282.json").read_text()
    )["event_id_vectors"].items()
}


def emitted(store):
    from company1.derivation.rules import evaluate_track

    return evaluate_track(DATA["record"], store)


# Forbidden zone and Long dwell are evaluated on frames since #640 (46-447).
@pytest.mark.issue(282)
@pytest.mark.parametrize("rule_type", ["wrong_direction"])
def test_42_51_every_violation_exposes_camera_track_and_type(rule_type):
    rules = {"1": {rule_type: DATA["initial_configurations"]["1"][rule_type]}}
    output = emitted(SavedConfigurations(rules))
    assert len(output) == 1
    event = output[0]
    assert event["event_type"] == rule_type
    for field in (
        "detector",
        "camera_id",
        "object_track_id",
        "anomaly",
        "zone_id",
        "schema_version",
    ):
        assert event[field] == EXPECTED[field]
    assert event["event_time"] == EXPECTED["event_times"][rule_type]
    assert event["config_version"] == DATA["initial_versions"]["1"][rule_type]
    # Independently stored hash vectors below pin the shared event-id recipe.
    assert event["event_id"] == IDS[rule_type]


@pytest.mark.issue(282)
def test_42_75_published_rule_events_are_loadable(adr_store, request, tmp_path):
    from company1.store.load import step

    store, _ = adr_store
    require_rule_store(store)
    for rule_type, configuration in DATA["initial_configurations"]["1"].items():
        store.save(1, rule_type, configuration)
    # the completed-track rules; frame rule events are loaded in 46-450 (#640)
    (event,) = [e for e in emitted(store) if e["event_type"] == "wrong_direction"]
    directory = tmp_path / "derived" / "micro_event"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "wrong_direction.rule.jsonl").write_text(json.dumps(event) + "\n")
    conn = request.getfixturevalue("conn")
    assert step(conn, directory.parent, log=lambda message: None) == 1
    (row,) = conn.execute(
        "SELECT event_id, camera_id, object_track_id, event_type, attributes, config_version, detector, zone_id, anomaly FROM micro_event ORDER BY event_type"
    ).fetchall()
    assert row[0] == event["event_id"]
    assert row[1] == event["camera_id"]
    assert str(row[2]) == event["object_track_id"]
    assert row[3:] == (
        event["event_type"],
        event["attributes"],
        event["config_version"],
        "rule",
        None,
        None,
    )
