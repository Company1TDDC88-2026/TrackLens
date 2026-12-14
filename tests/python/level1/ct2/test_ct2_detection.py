"""CT2 source-to-destination detection tests for #101 and #284.

The configured detector consumes a normalized ``track_completed`` v1 record
and one camera's saved grid rule. These tests check whether the completed
person track contains a source cell at t1 and a destination cell at t2 > t1.
Each separate passage emits an event at destination entry.
A new source visit rearms detection.
"""

import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

DATA = (
    Path(__file__).resolve().parents[4] / "tests/data/samples_data/ct2/detection.json"
)


def sample():
    return json.loads(DATA.read_text())


def track(data, scenario, class_type=None, camera_id=None):
    record = copy.deepcopy(data["base_track"])
    if camera_id is not None:
        record["camera_id"] = camera_id
    record["payload"]["path"] = [
        {"t": point["t"], "box": data["boxes"][point["box"]]}
        for point in data["scenarios"][scenario]
    ]
    if class_type is not None:
        record["payload"]["class_type"] = class_type
        record["payload"]["classes"] = [
            {"type": class_type, "score": 0.9, "attributes": {}}
        ]
    path = record["payload"]["path"]
    record["payload"]["start_time"] = path[0]["t"]
    record["payload"]["end_time"] = path[-1]["t"]
    record["payload"]["duration_s"] = (
        datetime.fromisoformat(path[-1]["t"]) - datetime.fromisoformat(path[0]["t"])
    ).total_seconds()
    key = f"track_completed|{record['camera_id']}|{record['payload']['track_id']}"
    record["record_id"] = hashlib.sha256(key.encode()).hexdigest()[:16]
    return record


def has_track_event(events, record):
    return any(
        event["object_track_id"] == record["payload"]["track_id"]
        and event["event_type"] == "wrong_direction"
        for event in events
    )


class SavedRules:
    """A camera-indexed store stub holding Wrong way rules only (ADR 0016)."""

    def __init__(self, rules):
        self.rules = {rule["camera_id"]: rule for rule in rules}
        self.lookups = []

    def get(self, camera_id, type):
        self.lookups.append(camera_id)
        return self.rules.get(camera_id) if type == "wrong_direction" else None


@pytest.mark.issue(101)
@pytest.mark.parametrize(
    "scenario", ["source_then_destination", "destination_source_destination"]
)
def test_41_91_source_then_destination_identifies_configured_event(scenario):
    data = sample()
    record = track(data, scenario)
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    events = detect_configured_wrong_way(record, data["configurations"]["forward"])

    assert has_track_event(events, record)


@pytest.mark.issue(101)
def test_41_92_match_with_start_and_end_outside_selected_cells():
    data = sample()
    record = track(data, "outside_source_destination_outside")
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    events = detect_configured_wrong_way(record, data["configurations"]["forward"])

    assert has_track_event(events, record)


@pytest.mark.issue(101)
@pytest.mark.parametrize(
    "scenario",
    [
        "alternate_source_then_alternate_destination",
        "source_then_alternate_destination",
        "alternate_source_then_destination",
    ],
)
def test_41_93_any_selected_source_and_destination_can_match(scenario):
    data = sample()
    record = track(data, scenario)
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    events = detect_configured_wrong_way(record, data["configurations"]["multiple"])

    assert has_track_event(events, record)


@pytest.mark.issue(101)
@pytest.mark.parametrize(
    "scenario",
    ["destination_then_source", "source_only", "destination_only", "neither"],
)
def test_41_94_track_without_ordered_pair_has_no_configured_event(scenario):
    data = sample()
    record = track(data, scenario)
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    assert detect_configured_wrong_way(record, data["configurations"]["forward"]) == []


@pytest.mark.issue(101)
def test_41_95_destination_at_equal_timestamp_is_not_later():
    data = sample()
    record = track(data, "equal_timestamp")
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    assert detect_configured_wrong_way(record, data["configurations"]["forward"]) == []


@pytest.mark.issue(101)
@pytest.mark.parametrize("class_type", sample()["non_person_classes"])
def test_41_96_non_person_tracks_do_not_produce_person_wrong_way_event(class_type):
    data = sample()
    record = track(data, "source_then_destination", class_type)
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    assert detect_configured_wrong_way(record, data["configurations"]["forward"]) == []


@pytest.mark.issue(101)
def test_41_97_receipt_uses_saved_rule_for_tracks_camera():
    data = sample()
    forward = data["configurations"]["forward"]
    reverse = data["configurations"]["reverse_camera"]
    store = SavedRules([forward, reverse])
    forward_track = track(
        data, "source_then_destination", camera_id=forward["camera_id"]
    )
    reverse_track = track(
        data, "source_then_destination", camera_id=reverse["camera_id"]
    )
    from company1.derivation.rules import evaluate_track

    assert has_track_event(evaluate_track(forward_track, store), forward_track)
    assert evaluate_track(reverse_track, store) == []
    assert set(store.lookups) == {forward["camera_id"], reverse["camera_id"]}
    assert evaluate_track(forward_track, SavedRules([])) == []


@pytest.mark.issue(101)
@pytest.mark.parametrize(
    "scenario",
    json.loads((DATA.parents[2] / "expected_results/ct2/detection.json").read_text()),
)
def test_41_91_separate_passages_emit_destination_entry_events(scenario):
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    data = sample()
    record = track(data, scenario)
    original = copy.deepcopy(record)
    expected = json.loads(
        (DATA.parents[2] / "expected_results/ct2/detection.json").read_text()
    )[scenario]
    events = detect_configured_wrong_way(record, data["configurations"]["multiple"])

    assert [event["event_time"] for event in events] == [
        record["payload"]["path"][index]["t"] for index in expected
    ]
    assert [event["bounding_box"] for event in events] == [
        record["payload"]["path"][index]["box"] for index in expected
    ]
    assert all(event["event_type"] == "wrong_direction" for event in events)
    assert all(
        event["object_track_id"] == record["payload"]["track_id"] for event in events
    )
    assert all(event["camera_id"] == record["camera_id"] for event in events)
    assert all(event["config_version"] == "ct2-multiple" for event in events)
    assert len({event["event_id"] for event in events}) == len(expected)
    assert events == detect_configured_wrong_way(
        record, data["configurations"]["multiple"]
    )
    assert record == original


@pytest.mark.issue(158)
def test_41_287_grid_detector_uses_shared_id():
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    data = sample()
    record = track(data, "source_then_destination")
    expected = json.loads(
        (DATA.parents[2] / "expected_results/ct1/grid-canonical-id.json").read_text()
    )
    result = detect_configured_wrong_way(record, data["configurations"]["forward"])
    assert len(result) == 1
    for key in (
        "camera_id",
        "object_track_id",
        "event_type",
        "event_time",
        "zone_id",
        "schema_version",
        "config_version",
    ):
        assert result[0][key] == expected["input"][key]
    assert result[0]["event_id"] == expected["event_id"]


@pytest.mark.issue(284)
def test_42_59_wrong_way_requires_enabled_rule():
    """Both empty cell selections disable detection of the same matching track."""
    from company1.derivation.configured_wrong_way import detect_configured_wrong_way

    data = json.loads((DATA.parent / "issue-284-enabled-rule.json").read_text())
    expected = json.loads(
        (
            DATA.parents[2] / "expected_results/ct2/issue-284-enabled-rule.json"
        ).read_text()
    )
    record = data["track"]

    for state, configuration in data["configurations"].items():
        events = detect_configured_wrong_way(record, configuration)
        assert [
            {
                "camera_id": event["camera_id"],
                "object_track_id": event["object_track_id"],
                "event_type": event["event_type"],
                "event_time": event["event_time"],
                "bounding_box": event["bounding_box"],
            }
            for event in events
        ] == expected[state], state
