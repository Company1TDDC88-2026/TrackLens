"""Tests for #105 CT2: keep the saved rule active while a replacement is edited.

The draft represents CT4 editor state. It is never submitted to the store
until a successful save. Track receipt always goes through evaluate_track so
the detector must select the saved rule for the record's camera.
"""

import json
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/samples_data/ct2/editing.json"
# the rule routes answer 404 for a camera not in CAMERA_CONFIG (#387)
CAMERA = ROOT / "tests/data/samples_data/ct2/config/cameras/camera-41.json"


def scenario():
    return json.loads(DATA.read_text())


@pytest.mark.issue(183)
@pytest.mark.issue(387)
def test_41_277_saved_rule_changes_detection(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app
    from company1.rules.config import ConfigurationStore

    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    monkeypatch.setenv("CAMERA_CONFIG", str(CAMERA))
    case = scenario()
    store = ConfigurationStore()
    client = TestClient(create_app())

    def submit(rule):
        return client.put(
            f"/cameras/{rule['camera_id']}/rules/wrong_direction",
            json={key: value for key, value in rule.items() if key != "camera_id"},
        )

    try:
        response = submit(case["saved_rule"])
        assert response.status_code == 200
        original = response.json()
        camera = original["camera_id"]
        path = tmp_path / "default" / str(camera) / "wrong_direction.json"
        previous = path.read_bytes()
        tracks = case["tracks"]
        first = events_for(tracks["left_to_right_1"], store)
        assert len(first) == 1
        assert first[0]["config_version"] == original["version"]
        assert events_for(tracks["right_to_left"], store) == []

        # Draft state is deliberately never submitted until the final save.
        draft = case["draft_rule"]
        assert draft["source_cells"] != original["source_cells"]
        assert path.read_bytes() == previous
        second = events_for(tracks["left_to_right_2"], store)
        assert len(second) == 1
        assert second[0]["config_version"] == original["version"]
        assert events_for(tracks["right_to_left"], store) == []

        assert submit(case["rejected_rule"]).status_code == 422
        assert path.read_bytes() == previous
        assert events_for(tracks["left_to_right_2"], store) == second
        assert events_for(tracks["right_to_left"], store) == []

        response = submit(draft)
        assert response.status_code == 200
        replacement = response.json()
        assert replacement.pop("warnings") == []
        assert replacement["version"] != original["version"]
        assert store.get(camera, "wrong_direction") == replacement
        assert events_for(tracks["left_to_right_2"], store) == []
        changed = events_for(tracks["right_to_left"], store)
        assert len(changed) == 1
        assert changed[0]["camera_id"] == camera
        assert changed[0]["config_version"] == replacement["version"]
    finally:
        client.close()


@pytest.mark.issue(183)
@pytest.mark.issue(387)
def test_41_284_api_save_changes_live_watch_events(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app
    from company1.derivation import watch
    from company1.rules.config import ConfigurationStore

    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("CAMERA_CONFIG", str(CAMERA))
    case = scenario()
    camera_id = case["saved_rule"]["camera_id"]
    records_dir = tmp_path / "records"
    records_file = (
        records_dir / str(camera_id) / "track_completed/v1/2026-09-25T14.jsonl"
    )
    records_file.parent.mkdir(parents=True)
    output = tmp_path / "derived"
    store = ConfigurationStore()

    def append_track(name):
        with records_file.open("a") as sink:
            sink.write(json.dumps(case["tracks"][name]) + "\n")

    def events():
        path = output / "micro_event/wrong_direction.rule.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()]

    client = TestClient(create_app())
    try:

        def submit(rule):
            return client.put(
                f"/cameras/{camera_id}/rules/wrong_direction",
                json={key: value for key, value in rule.items() if key != "camera_id"},
            )

        initial = submit(case["saved_rule"])
        assert initial.status_code == 200
        append_track("left_to_right_1")
        assert (
            watch.step(records_dir, output, camera_id, store, log=lambda _: None) == 1
        )
        assert [event["config_version"] for event in events()] == [
            initial.json()["version"]
        ]

        assert submit(case["rejected_rule"]).status_code == 422
        append_track("left_to_right_2")
        assert (
            watch.step(records_dir, output, camera_id, store, log=lambda _: None) == 1
        )
        assert [event["config_version"] for event in events()] == [
            initial.json()["version"],
            initial.json()["version"],
        ]

        replacement = submit(case["draft_rule"])
        assert replacement.status_code == 200
        assert replacement.json()["version"] != initial.json()["version"]
        append_track("right_to_left")
        assert (
            watch.step(records_dir, output, camera_id, store, log=lambda _: None) == 1
        )
        assert [event["config_version"] for event in events()] == [
            initial.json()["version"],
            initial.json()["version"],
            replacement.json()["version"],
        ]
        assert (
            events()[-1]["object_track_id"]
            == case["tracks"]["right_to_left"]["payload"]["track_id"]
        )
    finally:
        client.close()


def saved_store(rule):
    from company1.rules.config import ConfigurationStore

    store = ConfigurationStore(namespace=f"ct2-edit-{uuid4().hex}")
    store.save(
        rule["camera_id"],
        "wrong_direction",
        {k: v for k, v in rule.items() if k != "camera_id"},
    )
    return store


def events_for(track, store):
    from company1.derivation.rules import evaluate_track

    return evaluate_track(track, store)


@pytest.mark.issue(105)
def test_41_108_unsaved_edits_leave_saved_rule_active():
    case = scenario()
    store = saved_store(case["saved_rule"])
    draft = case["draft_rule"]

    assert draft != store.get(case["saved_rule"]["camera_id"], "wrong_direction")
    assert events_for(case["tracks"]["left_to_right_1"], store)
    assert events_for(case["tracks"]["left_to_right_2"], store)


@pytest.mark.issue(105)
def test_41_109_draft_only_match_does_not_change_detection():
    case = scenario()
    store = saved_store(case["saved_rule"])
    draft = case["draft_rule"]

    assert draft["source_cells"] == case["saved_rule"]["destination_cells"]
    assert draft["destination_cells"] == case["saved_rule"]["source_cells"]
    assert events_for(case["tracks"]["right_to_left"], store) == []
    assert events_for(case["tracks"]["left_to_right_1"], store)


@pytest.mark.issue(105)
def test_41_110_successful_save_changes_subsequent_track_evaluation():
    case = scenario()
    store = saved_store(case["saved_rule"])

    assert events_for(case["tracks"]["left_to_right_1"], store)
    store.save(
        case["draft_rule"]["camera_id"],
        "wrong_direction",
        {k: v for k, v in case["draft_rule"].items() if k != "camera_id"},
    )
    assert events_for(case["tracks"]["left_to_right_2"], store) == []
    assert events_for(case["tracks"]["right_to_left"], store)


@pytest.mark.issue(105)
def test_41_111_rejected_save_keeps_previous_rule_active():
    case = scenario()
    store = saved_store(case["saved_rule"])

    assert events_for(case["tracks"]["left_to_right_1"], store)
    with pytest.raises(ValueError):
        store.save(
            case["rejected_rule"]["camera_id"],
            "wrong_direction",
            {k: v for k, v in case["rejected_rule"].items() if k != "camera_id"},
        )
    assert events_for(case["tracks"]["left_to_right_2"], store)
    assert events_for(case["tracks"]["right_to_left"], store) == []


@pytest.mark.issue(105)
def test_41_112_deletion_during_editing_removes_active_rule():
    case = scenario()
    store = saved_store(case["saved_rule"])
    draft = case["draft_rule"]

    assert draft != case["saved_rule"]
    assert events_for(case["tracks"]["left_to_right_1"], store)
    store.delete(case["saved_rule"]["camera_id"], "wrong_direction")
    assert events_for(case["tracks"]["left_to_right_2"], store) == []
