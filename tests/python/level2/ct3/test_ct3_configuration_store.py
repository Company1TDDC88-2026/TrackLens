"""Tests for #523: one configuration store with per-type defaults (FR-093, FR-118).

These are Cleanup Tasks Tests 2, 3, 6 and 14 from "CT3 Sprint 3 - Cleanup tasks"
(8 Nov), the rule part that C4a builds. The statistics part of Test 2 and the
version checks (FR-117) belong to #524.

    PUT /cameras/{camera_id}/rules/{type}

- 46-40 (Test 2): a rule save writes a temp file in the camera's folder, syncs
  it and replaces the saved file; the folder holds no temp file afterwards.
- 46-41 (Test 3): a save interrupted before the replace leaves the previous
  file complete and valid, and removes its temp file.
- 46-42 (Test 6): the manual Long dwell limit is read from its defaults file,
  config/defaults/long_dwell.json, not from the code.
- 46-43 (Test 14): a missing defaults file for a rule type stops the API at
  start, with an error naming the file.

The defaults files are read from config/defaults/ relative to the working
directory, as config/detector_defaults.json is today (DETECTOR_DEFAULTS). So
46-42 and 46-43 copy config/ into a temporary folder and run from there. The
tests go through the HTTP routes and read the files, so they do not depend on
the store's interface. The routes need no database, so TestClient does not
enter the lifespan, except in 46-43, where starting is the point.
"""

import json
import os
import shutil
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct1/config"
CAMERAS = f"{CONFIG / 'camera.json'},{CONFIG / 'camera_2.json'}"  # ids 7 and 9
RULES = json.loads(
    (ROOT / "tests/data/samples_data/ct1/rules/configurations.json").read_text()
)
LONG_DWELL_MAX_300 = ROOT / "tests/data/mocks_data/ct3/defaults/long_dwell_max_300.json"
CAMERA = 7
RULE_TYPES = ("wrong_direction", "forbidden_zone", "long_dwell")


@pytest.fixture
def rules(tmp_path, monkeypatch):
    """A client for the rule routes and the folder the rules are saved in."""
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, tmp_path / "rules"
    client.close()


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    """A copy of config/ to run the API from, so a test can change the defaults."""
    shutil.copytree(ROOT / "config", tmp_path / "config")
    (tmp_path / "config/defaults").mkdir(exist_ok=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DEFAULTS_DIR", str(tmp_path / "config/defaults"))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    return tmp_path


def put(client, rule_type, body, camera=CAMERA):
    return client.put(f"/cameras/{camera}/rules/{rule_type}", json=body)


def rule_path(directory, rule_type, camera=CAMERA):
    return directory / "default" / str(camera) / f"{rule_type}.json"


def files_in(folder):
    return sorted(p.name for p in folder.iterdir())


@pytest.mark.issue(523)
@pytest.mark.parametrize("rule_type", RULE_TYPES)
def test_46_40_rule_save_syncs_a_temp_file_and_replaces_the_saved_file(
    rules, monkeypatch, rule_type
):
    client, directory = rules
    target = rule_path(directory, rule_type)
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

    response = put(client, rule_type, RULES[str(CAMERA)][rule_type])

    assert response.status_code == 200, response.text
    into_target = [
        i for i, e in enumerate(events) if e[0] == "replace" and e[2] == target
    ]
    assert into_target, f"the saved file was not replaced: {events}"
    last = into_target[-1]
    assert events[last][1].parent == target.parent, "temp file outside the folder"
    assert ("fsync",) in events[:last], f"no fsync before the replace: {events}"
    assert files_in(target.parent) == [target.name], "a temp file was left behind"
    saved = json.loads(target.read_text())
    assert {k: v for k, v in saved.items() if k != "version"} == {
        "camera_id": CAMERA,
        **RULES[str(CAMERA)][rule_type],
    }


@pytest.mark.issue(523)
@pytest.mark.parametrize("rule_type", RULE_TYPES)
def test_46_41_interrupted_save_keeps_the_previous_file_and_no_temp_file(
    rules, monkeypatch, rule_type
):
    client, directory = rules
    target = rule_path(directory, rule_type)
    assert put(client, rule_type, RULES[str(CAMERA)][rule_type]).status_code == 200
    before = target.read_bytes()

    def interrupted(*args, **kwargs):
        raise OSError("interrupted before the replace")

    for owner, name in (
        (os, "replace"),
        (os, "rename"),
        (Path, "replace"),
        (Path, "rename"),
    ):
        monkeypatch.setattr(owner, name, interrupted)
    response = put(client, rule_type, RULES["9"][rule_type])

    assert response.status_code >= 400, response.text
    assert target.read_bytes() == before
    assert json.loads(before)["camera_id"] == CAMERA
    assert files_in(target.parent) == [target.name], "the temp file was not removed"


@pytest.mark.issue(523)
def test_46_42_long_dwell_limit_is_read_from_its_defaults_file(workdir):
    shutil.copy(LONG_DWELL_MAX_300, workdir / "config/defaults/long_dwell.json")
    target = rule_path(workdir / "rules", "long_dwell")

    client = TestClient(create_app(), raise_server_exceptions=False)
    try:
        over = put(client, "long_dwell", {"max_seconds": 400})
        just_over = put(client, "long_dwell", {"max_seconds": 301})
        stored_above_limit = target.exists()
        at_limit = put(client, "long_dwell", {"max_seconds": 300})
    finally:
        client.close()

    assert over.status_code == 422, over.text
    assert just_over.status_code == 422, just_over.text
    assert not stored_above_limit, "a save above the file's limit was stored"
    assert at_limit.status_code == 200, at_limit.text
    assert json.loads(target.read_text())["max_seconds"] == 300


@pytest.mark.issue(523)
@pytest.mark.parametrize("rule_type", RULE_TYPES)
def test_46_43_missing_defaults_file_stops_the_api_at_start(workdir, rule_type):
    missing = workdir / "config/defaults" / f"{rule_type}.json"
    missing.unlink(missing_ok=True)

    with pytest.raises((Exception, SystemExit)) as stopped:
        with TestClient(create_app()):
            pass

    assert f"{rule_type}.json" in str(stopped.value)


# #577 (test issue #642): one validation function, checked_rule, for the API
# and the store (ADR 0016, update of 2026-11-09). A body with several wrong
# fields gives one error per field, from the API and from the store, and both
# report the same fields and messages. The bodies are in
# samples_data/ct3/config/invalid-rules.json, with the fields each one gets
# wrong. The API's answers do not change, so 46-422 holds today and runs
# without xfail.

INVALID = json.loads(
    (ROOT / "tests/data/samples_data/ct3/config/invalid-rules.json").read_text()
)


def api_errors(client, rule_type):
    response = put(client, rule_type, INVALID[rule_type]["body"])
    assert response.status_code == 422, response.text
    return response.json()["errors"]


def store_errors(rule_type):
    from company1.rules.config import ConfigurationStore

    with pytest.raises(ValueError) as rejected:
        ConfigurationStore().save(CAMERA, rule_type, INVALID[rule_type]["body"])
    errors = getattr(rejected.value, "errors", None)
    assert errors is not None, f"no errors per field: {rejected.value}"
    return errors


def pairs(errors):
    return sorted((error["field"], error["message"]) for error in errors)


@pytest.mark.issue(577)
@pytest.mark.parametrize("rule_type", RULE_TYPES)
def test_46_422_api_answers_one_error_per_wrong_field(rules, rule_type):
    client, directory = rules

    errors = api_errors(client, rule_type)

    assert sorted(error["field"] for error in errors) == INVALID[rule_type]["fields"]
    assert all(error["message"] for error in errors)
    assert not directory.exists() or not list(directory.rglob("*.json"))


@pytest.mark.issue(577)
@pytest.mark.parametrize("rule_type", RULE_TYPES)
def test_46_423_store_reports_every_wrong_field_and_writes_nothing(rules, rule_type):
    _, directory = rules

    errors = store_errors(rule_type)

    assert sorted(error["field"] for error in errors) == INVALID[rule_type]["fields"]
    assert all(error["message"] for error in errors)
    assert not directory.exists() or not list(directory.rglob("*.json"))


@pytest.mark.issue(577)
@pytest.mark.parametrize("rule_type", RULE_TYPES)
def test_46_424_api_and_store_report_the_same_errors(rules, rule_type):
    client, _ = rules

    assert pairs(store_errors(rule_type)) == pairs(api_errors(client, rule_type))
