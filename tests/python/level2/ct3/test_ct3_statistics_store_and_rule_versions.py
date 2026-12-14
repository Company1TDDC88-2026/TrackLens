"""Tests for #524: statistics on the configuration store, and rule versions
(FR-096, FR-116, FR-117).

These are Cleanup Tasks Tests 1, 2 (the statistics part), 4, 5, 7, 11, 12 and
13 from "CT3 Sprint 3 - Cleanup tasks" (8 Nov), step C4b. 46-52, in
test_ct3_run.py, checks that the statistical run reads the same file.

    GET and PUT /cameras/{camera_id}/statistics
    PUT and DELETE /cameras/{camera_id}/rules/{type}

- 46-44 (Test 1): a camera with no statistics file gets the defaults, with
  saved false and no file version.
- 46-45 (Test 2): a statistics save writes a synced temp file and replaces
  <RULES_DIR>/default/<camera_id>/statistics.json; no temp file is left.
- 46-46 (Test 7): statistics.json sits beside the three rule files.
- 46-47 (Test 11): an old <DETECTOR_CONFIG_DIR>/<camera_id>.json is read while
  statistics.json is missing, and the next save writes statistics.json.
- 46-48, 46-49, 46-50, 46-51 (Tests 4, 5, 12, 13): the rule PUT's optional
  version. Left out: no check. A string must match the saved version. null
  expects no saved rule. A mismatch gets 409 {"error": "version_conflict",
  "current_version": ...} and leaves the file unchanged.

46-44 and 46-49 check behaviour that works today (FR-116 from #291, and rule
saves without a version), so they run without xfail and guard it through the
move. Like the other route tests, TestClient does not enter the database
lifespan. The statistics bodies are those of test_statistics_routes.py.
"""

import json
import os
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct3/config"
STATISTICS = CONFIG / "statistics"
RULES = json.loads((CONFIG / "rules.json").read_text())
CAMERAS = ROOT / "tests/data/samples_data/ct3/cameras"
RULE_TYPES = ("wrong_direction", "forbidden_zone", "long_dwell")
# the statistics defaults file before and after #523 renames it
DEFAULTS = next(
    path
    for path in (
        ROOT / "config/defaults/statistics.json",
        ROOT / "config/detector_defaults.json",
    )
    if path.is_file()
)


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Cameras 1, 2 and 3 listed, nothing saved. Returns the client, the
    rules folder and the old statistics folder."""
    rules, old = tmp_path / "rules", tmp_path / "statistics"
    old.mkdir()
    (tmp_path / "baselines").mkdir()
    monkeypatch.setenv(
        "CAMERA_CONFIG",
        ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2, 3)),
    )
    monkeypatch.setenv("RULES_DIR", str(rules))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(old))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, rules, old
    client.close()


def folder(rules, camera):
    return rules / "default" / str(camera)


def statistics(name="1.json"):
    """A fixture's settings, without the key removed in #525, which saving and
    loading drop (the fixtures still hold it, see 46-61)."""
    values = json.loads((STATISTICS / name).read_text())
    values.pop("learning_settling_minutes", None)
    return values


def save_statistics(client, camera, settings, file_version=None):
    return client.put(
        f"/cameras/{camera}/statistics",
        json={
            "file_version": file_version,
            "direction_sensitivity_level": "custom",
            "dwell_sensitivity_level": "custom",
            "statistics": settings,
        },
    )


def save_rule(client, camera, rule_type, body, **version):
    """A rule PUT; version=... adds the version field, None included."""
    return client.put(f"/cameras/{camera}/rules/{rule_type}", json=body | version)


def names(path):
    return sorted(p.name for p in path.iterdir())


# Cleanup Tasks Test 1


@pytest.mark.issue(524)
def test_46_44_camera_without_statistics_file_gets_the_defaults(api):
    client, rules, old = api
    for rule_type in RULE_TYPES:
        assert save_rule(client, 3, rule_type, RULES[rule_type]).status_code == 200
    defaults = {
        name: value["default"]
        for name, value in json.loads(DEFAULTS.read_text())["settings"].items()
    }

    response = client.get("/cameras/3/statistics")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["saved"] is False
    assert body["file_version"] is None
    assert body["statistics"] == defaults
    assert "statistics.json" not in names(folder(rules, 3))
    assert names(old) == []


# Cleanup Tasks Test 2, the statistics part


@pytest.mark.issue(524)
def test_46_45_statistics_save_syncs_a_temp_file_and_replaces_statistics_json(
    api, monkeypatch
):
    client, rules, _ = api
    target = folder(rules, 3) / "statistics.json"
    events = []
    fsync, replace, rename = os.fsync, os.replace, os.rename

    def synced(fd):
        events.append(("fsync",))
        return fsync(fd)

    def replaced(src, dst, *args, **kwargs):
        events.append(("replace", Path(src), Path(dst)))
        return replace(src, dst, *args, **kwargs)

    def renamed(src, dst, *args, **kwargs):
        events.append(("replace", Path(src), Path(dst)))
        return rename(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "fsync", synced)
    monkeypatch.setattr(os, "replace", replaced)
    monkeypatch.setattr(os, "rename", renamed)

    response = save_statistics(client, 3, statistics())

    assert response.status_code == 200, response.text
    into_target = [
        i for i, e in enumerate(events) if e[0] == "replace" and e[2] == target
    ]
    assert into_target, f"statistics.json was not replaced: {events}"
    last = into_target[-1]
    assert events[last][1].parent == target.parent, "temp file outside the folder"
    assert ("fsync",) in events[:last], f"no fsync before the replace: {events}"
    assert names(target.parent) == ["statistics.json"], "a temp file was left behind"
    assert json.loads(target.read_text()) == statistics()


# Cleanup Tasks Test 7


@pytest.mark.issue(524)
def test_46_46_statistics_json_sits_beside_the_three_rule_files(api):
    client, rules, old = api
    for rule_type in RULE_TYPES:
        assert save_rule(client, 1, rule_type, RULES[rule_type]).status_code == 200

    response = save_statistics(client, 1, statistics())

    assert response.status_code == 200, response.text
    assert names(folder(rules, 1)) == [
        "forbidden_zone.json",
        "long_dwell.json",
        "statistics.json",
        "wrong_direction.json",
    ]
    assert json.loads((folder(rules, 1) / "statistics.json").read_text()) == (
        statistics()
    )
    assert names(old) == [], "the settings were also saved in the old folder"


# Cleanup Tasks Test 11


@pytest.mark.issue(524)
def test_46_47_old_statistics_file_is_read_and_the_next_save_writes_statistics_json(
    api,
):
    client, rules, old = api
    (old / "1.json").write_bytes((STATISTICS / "1.json").read_bytes())

    loaded = client.get("/cameras/1/statistics")

    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["saved"] is True
    assert loaded.json()["statistics"] == statistics()
    assert loaded.json()["file_version"] is not None

    changed = statistics() | {"k": 12}
    response = save_statistics(
        client, 1, changed, file_version=loaded.json()["file_version"]
    )

    assert response.status_code == 200, response.text
    target = folder(rules, 1) / "statistics.json"
    assert target.is_file(), "the save did not write statistics.json"
    assert json.loads(target.read_text()) == changed
    reloaded = client.get("/cameras/1/statistics").json()
    assert reloaded["saved"] is True
    assert reloaded["statistics"] == changed


# Cleanup Tasks Tests 4, 5, 12 and 13: the rule PUT's version


@pytest.mark.issue(524)
def test_46_48_rule_save_with_an_outdated_version_gets_409_and_changes_nothing(api):
    client, rules, _ = api
    a = save_rule(client, 1, "long_dwell", RULES["long_dwell"]).json()["version"]
    b = save_rule(client, 1, "long_dwell", RULES["long_dwell_other"]).json()["version"]
    assert a != b
    target = folder(rules, 1) / "long_dwell.json"
    before = target.read_bytes()

    response = save_rule(client, 1, "long_dwell", RULES["long_dwell_third"], version=a)

    assert response.status_code == 409, response.text
    assert response.json()["error"] == "version_conflict"
    assert response.json()["current_version"] == b
    assert target.read_bytes() == before


@pytest.mark.issue(524)
def test_46_49_rule_save_without_a_version_is_saved_as_today(api):
    client, rules, _ = api
    first = save_rule(client, 1, "long_dwell", RULES["long_dwell"])
    second = save_rule(client, 1, "long_dwell", RULES["long_dwell_other"])

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    saved = json.loads((folder(rules, 1) / "long_dwell.json").read_text())
    assert saved["max_seconds"] == RULES["long_dwell_other"]["max_seconds"]
    assert saved["version"] == second.json()["version"]

    matching = save_rule(
        client,
        1,
        "long_dwell",
        RULES["long_dwell_third"],
        version=second.json()["version"],
    )

    assert matching.status_code == 200, matching.text
    saved = json.loads((folder(rules, 1) / "long_dwell.json").read_text())
    assert saved["max_seconds"] == RULES["long_dwell_third"]["max_seconds"]


@pytest.mark.issue(524)
def test_46_50_two_new_forbidden_zone_saves_with_version_null_give_200_then_409(api):
    client, rules, _ = api

    first = save_rule(
        client, 2, "forbidden_zone", RULES["forbidden_zone"], version=None
    )
    second = save_rule(
        client, 2, "forbidden_zone", RULES["forbidden_zone_other"], version=None
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 409, second.text
    assert second.json()["error"] == "version_conflict"
    assert second.json()["current_version"] == first.json()["version"]
    saved = json.loads((folder(rules, 2) / "forbidden_zone.json").read_text())
    assert saved["forbidden_cells"] == RULES["forbidden_zone"]["forbidden_cells"]
    assert saved["version"] == first.json()["version"]


@pytest.mark.issue(524)
def test_46_51_save_with_the_version_of_a_deleted_rule_gets_409_with_null(api):
    client, rules, _ = api
    a = save_rule(client, 1, "long_dwell", RULES["long_dwell"]).json()["version"]
    assert client.delete("/cameras/1/rules/long_dwell").status_code == 204

    response = save_rule(client, 1, "long_dwell", RULES["long_dwell_other"], version=a)

    assert response.status_code == 409, response.text
    assert response.json()["error"] == "version_conflict"
    assert response.json()["current_version"] is None
    assert not (folder(rules, 1) / "long_dwell.json").exists(), "the save was stored"
