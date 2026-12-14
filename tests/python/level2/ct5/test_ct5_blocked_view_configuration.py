"""#1286, FR-403/FR-404: Blocked camera view settings in one validated,
versioned, atomic file per camera. 49-CT5-22 to 49-CT5-31 (test issue #1301).

Test contract, derived from #1286, FR-403 (#1270), FR-404 (#1271), ADR 0016,
ADR 0024 (decision 4) and Camera obstruction's settings (#1170, test issue
#1186) as precedent. The values are in tests/data/expected_results/ct5/
blocked_view_defaults.json. The developer of #1286 may revise it:

- config/defaults/blocked_view.json has, in "settings", enabled (default
  false) and confirmation_seconds (default 6, allowed min 2 and max 540),
  each with a label and help; integer_settings names confirmation_seconds.
  FR-403 does not name the duration's key: confirmation_seconds is this
  contract's.
- checked_rule("blocked_view", body, defaults) raises RuleErrors with one
  error naming the field for each invalid input.
- ConfigurationStore saves <RULES_DIR>/<namespace>/<camera>/blocked_view.json
  with fsync before replace, as for every type.
- GET /cameras/{id}/rules/blocked_view without a saved file answers 200 with
  {"version": null, "camera_id": id, every default, "saved": false} and the
  screen's parameters table ({label, help, default, min, max} per setting),
  and saves nothing. After a PUT, GET answers the saved file with "saved":
  true. PUT answers 422 with checked_rule's errors, and 409 with
  {"error": "version_conflict", "current_version": ...} for a stale version.

The settings are independent of camera_obstruction's (ADR 0024, decision 2).
"""

import copy
import json
import os
from pathlib import Path

import pytest

from company1.rules.config import (
    ConfigurationStore,
    RuleErrors,
    VersionConflict,
    checked_rule,
    load_defaults,
)

ROOT = Path(__file__).resolve().parents[4]
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct5/blocked_view_configuration.json").read_text(
        encoding="utf-8"
    )
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/blocked_view_defaults.json").read_text(
        encoding="utf-8"
    )
)
TYPE = "blocked_view"
VALUES = CASES["configuration"]
CAMERA = CASES["camera"]

pytestmark = [
    pytest.mark.issue(1286),
]


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    return ConfigurationStore(CASES["namespace"])


def new_client():
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    return TestClient(create_app(), raise_server_exceptions=False)


@pytest.fixture
def client(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    config = ROOT / "tests/data/samples_data/ct1/config"
    monkeypatch.setenv(
        "CAMERA_CONFIG", f"{config / 'camera.json'},{config / 'camera_2.json'}"
    )
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    with_client = new_client()
    yield with_client
    with_client.close()


def files(directory):
    return {
        str(path): path.read_bytes() for path in directory.rglob("*") if path.is_file()
    }


def url(camera=CAMERA, rule_type=TYPE):
    return f"/cameras/{camera}/rules/{rule_type}"


def defaults_view(camera=CAMERA):
    """What GET answers before the camera's first save."""
    settings = EXPECTED["settings"]
    return {"version": None, "camera_id": camera} | {
        name: settings[name]["default"] for name in EXPECTED["settings_order"]
    }


def without_warnings(answer):
    return {k: v for k, v in answer.items() if k != "warnings"}


def invalid_bodies(nonfinite=True):
    """Every invalid submitted configuration with the one field it names.
    JSON cannot carry NaN or infinity, so the API test leaves them out."""
    for name, values in CASES["invalid_values"].items():
        for value in values:
            yield VALUES | {name: value}, name
    if nonfinite:
        for name in CASES["numeric_settings"]:
            for number in CASES["nonfinite_values"]:
                yield VALUES | {name: float(number)}, name
    for name in EXPECTED["settings_order"]:
        yield {k: v for k, v in VALUES.items() if k != name}, name
    yield VALUES | CASES["unknown_field"], next(iter(CASES["unknown_field"]))


def test_49_ct5_22_defaults_limits_labels_and_help_come_from_defaults_file(
    store, tmp_path, monkeypatch
):
    defaults = load_defaults(TYPE)
    settings = defaults["settings"]
    assert set(settings) == set(EXPECTED["settings_order"])
    for name, expected in EXPECTED["settings"].items():
        entry = settings[name]
        assert {key: entry.get(key) for key in expected} == expected, name
        assert entry["label"] and entry["help"], name
    assert settings["enabled"]["default"] is False
    # the longest duration still leaves the first blocked moment in the video
    longest = settings["confirmation_seconds"]["allowed"]["max"]
    assert longest < EXPECTED["retention_seconds"]

    directory = tmp_path / "custom-defaults"
    directory.mkdir()
    changed_defaults = copy.deepcopy(defaults)
    changed = CASES["changed_defaults"]["confirmation_seconds"]
    changed_defaults["settings"]["confirmation_seconds"].update(changed)
    (directory / f"{TYPE}.json").write_text(json.dumps(changed_defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    assert load_defaults(TYPE) == changed_defaults
    before = files(store.dir)
    with pytest.raises(RuleErrors):
        store.save(CAMERA, TYPE, VALUES)
    assert files(store.dir) == before
    store.save(CAMERA, TYPE, VALUES | {"confirmation_seconds": changed["default"]})


def test_49_ct5_23_whole_seconds_2_and_540_are_accepted_and_saved(store):
    defaults = load_defaults(TYPE)
    for name, values in CASES["valid_values"].items():
        for value in values:
            body = VALUES | {name: value}
            checked = checked_rule(TYPE, body, defaults)
            store.save(CAMERA, TYPE, body)
            assert store.get(CAMERA, TYPE)[name] == value, (name, value)
            if name in EXPECTED["integer_settings"]:
                assert type(checked[name]) is int, name


def test_49_ct5_24_invalid_values_rejected_with_field_errors_keeping_the_file(store):
    defaults = load_defaults(TYPE)
    store.save(CAMERA, TYPE, VALUES)
    before = files(store.dir)
    for body, name in invalid_bodies():
        with pytest.raises(RuleErrors) as direct:
            checked_rule(TYPE, body, defaults)
        with pytest.raises(RuleErrors) as saved:
            store.save(CAMERA, TYPE, body)
        assert direct.value.errors == saved.value.errors
        assert [error["field"] for error in direct.value.errors] == [name], body
        assert all(error["message"] for error in direct.value.errors), body
        assert files(store.dir) == before
    assert {name: store.get(CAMERA, TYPE)[name] for name in VALUES} == VALUES


def test_49_ct5_25_stale_version_conflicts_and_keeps_the_saved_settings(store):
    first = store.save(CAMERA, TYPE, VALUES, expected_version=None)
    second = store.save(CAMERA, TYPE, VALUES | CASES["change"], expected_version=first)
    assert second != first
    before = files(store.dir)
    for stale in (None, first):
        with pytest.raises(VersionConflict) as conflict:
            store.save(CAMERA, TYPE, VALUES, expected_version=stale)
        assert conflict.value.current_version == second
        assert files(store.dir) == before
    saved = store.get(CAMERA, TYPE)
    assert saved["version"] == second
    assert saved["confirmation_seconds"] == CASES["change"]["confirmation_seconds"]


def test_49_ct5_26_save_is_atomic(store, monkeypatch):
    store.save(CAMERA, TYPE, VALUES)
    target = store.path(CAMERA, TYPE)
    assert target == store.dir / str(CAMERA) / f"{TYPE}.json"
    before = files(store.dir)
    fsync, replace = os.fsync, Path.replace
    calls = []

    def synced(fd):
        calls.append("sync")
        fsync(fd)

    def replaced(path, destination):
        assert calls == ["sync"]
        assert destination == target and path.parent == target.parent
        calls.append("replace")
        return replace(path, destination)

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", synced)
        patch.setattr(Path, "replace", replaced)
        store.save(CAMERA, TYPE, VALUES)
    assert calls == ["sync", "replace"]

    def interrupted(*args):
        raise OSError("injected blocked view write failure")

    for owner, name in ((os, "fsync"), (Path, "replace")):
        with monkeypatch.context() as patch:
            patch.setattr(owner, name, interrupted)
            with pytest.raises(OSError, match="injected blocked view"):
                store.save(CAMERA, TYPE, VALUES | CASES["change"])
        assert files(store.dir) == before


def test_49_ct5_27_save_leaves_other_cameras_and_camera_obstruction_untouched(store):
    store.save(CASES["other_camera"], TYPE, VALUES)
    store.save(CAMERA, CASES["other_type"], CASES["other_configuration"])
    before = files(store.dir)
    store.save(CAMERA, TYPE, VALUES | CASES["change"])
    own = str(store.path(CAMERA, TYPE))
    assert {k: v for k, v in files(store.dir).items() if k != own} == before
    other = store.get(CASES["other_camera"], TYPE)
    assert {name: other[name] for name in VALUES} == VALUES
    obstruction = store.get(CAMERA, CASES["other_type"])
    configuration = CASES["other_configuration"]
    assert {name: obstruction[name] for name in configuration} == configuration


def test_49_ct5_28_settings_restored_after_restart(store):
    version = store.save(CAMERA, TYPE, VALUES | CASES["change"])
    restarted = ConfigurationStore(CASES["namespace"])
    saved = restarted.get(CAMERA, TYPE)
    assert saved == store.get(CAMERA, TYPE)
    assert saved["version"] == version
    assert {name: saved[name] for name in VALUES} == VALUES | CASES["change"]


def test_49_ct5_29_api_first_use_returns_defaults_disabled_and_unsaved_without_a_file(
    client, tmp_path
):
    settings = load_defaults(TYPE)["settings"]
    for _ in range(2):
        response = client.get(url())
        assert response.status_code == 200, response.text
        answer = response.json()
        assert answer["enabled"] is False and answer["saved"] is False
        assert {key: answer.get(key) for key in defaults_view()} == defaults_view()
        parameters = answer["parameters"]
        assert set(parameters) == set(EXPECTED["settings_order"])
        for name, parameter in parameters.items():
            entry = settings[name]
            assert parameter["label"] == entry["label"], name
            assert parameter["help"] == entry["help"], name
            assert parameter["default"] == entry["default"], name
            for bound, value in entry.get("allowed", {}).items():
                assert parameter[bound] == value, (name, bound)
    # reading the defaults saves nothing, so the check stays off
    assert not files(tmp_path / "rules")
    assert ConfigurationStore().get(CAMERA, TYPE) is None
    unknown = client.get(url(999))
    assert unknown.status_code == 404
    assert unknown.json()["error"] == "unknown_camera"


def test_49_ct5_30_api_put_saves_and_get_returns_the_saved_version_after_restart(
    client,
):
    response = client.put(url(), json=VALUES)
    assert response.status_code == 200, response.text
    saved = without_warnings(response.json())
    assert saved["version"] and saved["saved"] is True
    assert {name: saved[name] for name in VALUES} == VALUES
    assert without_warnings(client.get(url()).json()) == saved
    # the other camera and Camera obstruction still answer their defaults
    other = client.get(url(CASES["other_camera"])).json()
    assert other["saved"] is False and other["enabled"] is False
    obstruction = client.get(url(rule_type=CASES["other_type"])).json()
    assert obstruction["saved"] is False and obstruction["enabled"] is False
    with new_client() as restarted:
        assert without_warnings(restarted.get(url()).json()) == saved


def test_49_ct5_31_api_rejects_invalid_with_422_and_stale_with_409_keeping_the_file(
    client,
):
    response = client.put(url(), json=VALUES)
    assert response.status_code == 200, response.text
    saved = without_warnings(response.json())
    store = ConfigurationStore()
    before = files(store.dir)
    defaults = load_defaults(TYPE)
    for body, _ in invalid_bodies(nonfinite=False):
        with pytest.raises(RuleErrors) as rejected:
            checked_rule(TYPE, body, defaults)
        response = client.put(url(), json=body)
        assert response.status_code == 422, response.text
        assert response.json()["errors"] == rejected.value.errors
        assert files(store.dir) == before
    change = VALUES | CASES["change"]
    for stale in (change, change | {"version": None}, change | {"version": "0" * 16}):
        response = client.put(url(), json=stale)
        assert response.status_code == 409, response.text
        assert response.json() == {
            "error": "version_conflict",
            "current_version": saved["version"],
        }
        assert files(store.dir) == before
    assert without_warnings(client.get(url()).json()) == saved
