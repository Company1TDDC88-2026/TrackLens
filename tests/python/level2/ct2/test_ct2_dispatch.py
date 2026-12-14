"""#283: use the real existing dispatcher; no fake dispatcher or detector."""

import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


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


DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct2/issue-283-integration.json").read_text()
)


@pytest.fixture
def dispatcher(monkeypatch):
    from company1.derivation import configured_wrong_way, rules

    calls = []
    original = configured_wrong_way.detect_configured_wrong_way

    def observed(record, configuration):
        calls.append((copy.deepcopy(record), copy.deepcopy(configuration)))
        return original(record, configuration)

    monkeypatch.setattr(configured_wrong_way, "detect_configured_wrong_way", observed)
    return rules.evaluate_track, calls


@pytest.mark.issue(283)
def test_42_55_completed_person_track_reaches_each_enabled_rule(dispatcher):
    evaluate, calls = dispatcher
    record = DATA["records"][0]
    store = SavedConfigurations(DATA["initial_configurations"])
    events = evaluate(record, store)
    # The existing real Wrong way detector is also an input/setup control.
    assert calls and calls[0][1]["camera_id"] == record["camera_id"]
    # Forbidden zone and Long dwell are evaluated on frames since #640 (46-449)
    assert "wrong_direction" in {event["event_type"] for event in events}
    assert all(event["camera_id"] == record["camera_id"] for event in events)
    assert all(
        event["object_track_id"] == record["payload"]["track_id"] for event in events
    )


@pytest.mark.issue(283)
@pytest.mark.parametrize("kind", ["unfinished", "Car", "Animal"])
def test_42_56_incomplete_or_non_person_tracks_are_not_evaluated(dispatcher, kind):
    evaluate, calls = dispatcher
    store = SavedConfigurations(DATA["initial_configurations"])
    record = copy.deepcopy(DATA["records"][0])
    assert evaluate(record, store)  # an otherwise identical Human track matches
    calls.clear()
    if kind == "unfinished":
        record["record_type"] = "frame.v1"
    else:
        record["payload"]["class_type"] = kind
    events = evaluate(record, store)
    assert calls == []
    assert events == []


@pytest.mark.issue(283)
def test_42_57_receipt_uses_saved_configuration(tmp_path, monkeypatch):
    import inspect

    from company1.derivation.rules import evaluate_track
    from company1.rules.config import ConfigurationStore

    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("RECORDS_DIR", str(tmp_path / "records"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    store = ConfigurationStore(namespace="receipt-test")
    try:
        inspect.signature(store.save).bind(1, "wrong_direction", {})
        typed = True
    except TypeError:
        typed = False

    def persist(configuration):
        # Call the actual public store before/after the ADR signature transition.
        # This helper only translates arguments; it implements no persistence.
        if typed:
            store.save(1, "wrong_direction", configuration)
        else:
            store.save(1, **configuration)

    def restored():
        return store.get(1, "wrong_direction") if typed else store.get(1)

    persist(DATA["receipt_wrong_way"]["initial"])
    initial = restored()
    first = evaluate_track(DATA["records"][0], store)
    assert len(first) == 1 and first[0]["event_type"] == "wrong_direction"
    unsaved = restored()
    unsaved.update(DATA["receipt_wrong_way"]["unsaved"])
    assert unsaved != initial
    second = evaluate_track(DATA["records"][1], store)
    assert len(second) == 1
    assert (
        second[0]["config_version"] == first[0]["config_version"] == initial["version"]
    )
    assert restored() == initial
    persist(DATA["receipt_wrong_way"]["saved"])
    assert restored()["version"] != initial["version"]
    assert (
        DATA["records"][2]["payload"]["end_time"]
        < DATA["records"][0]["payload"]["end_time"]
    )
    assert evaluate_track(DATA["records"][2], store) == []


@pytest.mark.issue(283)
@pytest.mark.parametrize(
    "state",
    ["saved-empty", "deleted", "other_camera"],
)
def test_42_58_disabled_and_other_camera_rules_are_not_evaluated(dispatcher, state):
    evaluate, calls = dispatcher
    rules = copy.deepcopy(DATA["initial_configurations"])
    store = SavedConfigurations(rules)
    record = DATA["records"][0]
    assert evaluate(record, store)
    if state == "saved-empty":
        store.rules["1"] = {
            "wrong_direction": {
                **rules["1"]["wrong_direction"],
                "source_cells": [],
                "destination_cells": [],
            },
            "forbidden_zone": {**rules["1"]["forbidden_zone"], "forbidden_cells": []},
        }
    else:
        store.rules.pop("1")
        if state == "deleted":
            store.rules.clear()
    calls.clear()
    assert evaluate(record, store) == []
    assert calls == []
