"""#1170, FR-208/FR-209: Camera obstruction settings in one validated,
versioned, atomic file per camera. 48-CT5-93 to 48-CT5-104 (test issue #1186).

Test contract, derived from #1170, FR-208 (#750), FR-209 (#751), ADR 0016 and
#917's High speed configuration as precedent. The values are #1170's
recommended table (tests/data/expected_results/ct5/obstruction_defaults.json),
used until CT5 approves its own, and the keys are those #1169's tests give the
detector. The developer of #1170 may revise it:

- config/defaults/camera_obstruction.json has, per setting in "settings", a
  default, a label and help, and for numbers "allowed" with min and max. Its
  max_confirmation_seconds caps window_seconds × k_windows, so that
  event_time - 5 s is still inside the 590 s video retention when the episode
  is confirmed (ADR 0020, decision 4).
- checked_rule("camera_obstruction", body, defaults) raises RuleErrors with
  one error naming the field for each invalid input; window_seconds and
  k_windows that are valid alone but over the cap name k_windows.
  baseline_reset (#1169's Reset baseline) is accepted as null.
- ConfigurationStore saves <RULES_DIR>/<namespace>/<camera>/camera_obstruction.json
  with fsync before replace, as for every type.
- GET /cameras/{id}/rules/camera_obstruction without a saved file answers 200
  with {"version": null, "camera_id": id, every default, "saved": false},
  enabled false, and saves nothing (as vehicle_exit_entry, ADR 0016 update
  of 2026-11-23). After a PUT, GET answers the saved file with "saved": true.
  PUT answers 422 with checked_rule's errors, and 409 with
  {"error": "version_conflict", "current_version": ...} for a stale version.

Already covered elsewhere: detection and learning start only after a save as
enabled (48-CT5-32, #1169), and the local hour in the timezone (48-CT5-26).
"""

import copy
import json
import os
import shutil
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
    (ROOT / "tests/data/samples_data/ct5/obstruction_configuration.json").read_text(
        encoding="utf-8"
    )
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/obstruction_defaults.json").read_text(
        encoding="utf-8"
    )
)
TYPE = "camera_obstruction"
VALUES = CASES["configuration"]
CAMERA = CASES["camera"]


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


def url(camera=CAMERA):
    return f"/cameras/{camera}/rules/{TYPE}"


def defaults_view(camera=CAMERA):
    """What GET answers before the camera's first save."""
    settings = EXPECTED["settings"]
    return {"version": None, "camera_id": camera} | {
        name: settings[name]["default"] for name in EXPECTED["settings_order"]
    }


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
    for pair in CASES["above_cap"]:
        yield VALUES | pair, CASES["cap_field"]


@pytest.mark.issue(1170)
def test_48_ct5_93_obstruction_defaults_limits_labels_and_help_come_from_defaults_file():
    defaults = load_defaults(TYPE)
    settings = defaults["settings"]
    assert set(settings) == set(EXPECTED["settings_order"])
    for name, expected in EXPECTED["settings"].items():
        entry = settings[name]
        assert {key: entry.get(key) for key in expected} == expected, name
        assert entry["label"] and entry["help"], name
    assert settings["enabled"]["default"] is False
    assert defaults["max_confirmation_seconds"] == EXPECTED["max_confirmation_seconds"]
    # the longest confirmation still leaves the clip's lead-in inside retention
    assert (
        EXPECTED["max_confirmation_seconds"] + EXPECTED["clip_lead_seconds"]
        < EXPECTED["retention_seconds"]
    )


@pytest.mark.issue(1170)
def test_48_ct5_94_obstruction_accepts_allowed_boundaries(store):
    defaults = load_defaults(TYPE)
    for name, values in CASES["valid_values"].items():
        for value in values:
            body = VALUES | {name: value}
            checked = checked_rule(TYPE, body, defaults)
            store.save(CAMERA, TYPE, body)
            assert store.get(CAMERA, TYPE)[name] == value, (name, value)
            if name in EXPECTED["integer_settings"]:
                assert type(checked[name]) is int, name
    for pair in CASES["at_cap"]:
        assert (
            pair["window_seconds"] * pair["k_windows"]
            <= (EXPECTED["max_confirmation_seconds"])
        )
        store.save(CAMERA, TYPE, VALUES | pair)
        saved = store.get(CAMERA, TYPE)
        assert {name: saved[name] for name in pair} == pair


@pytest.mark.issue(1170)
def test_48_ct5_95_obstruction_invalid_fields_rejected_with_field_errors(store):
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


@pytest.mark.issue(1170)
def test_48_ct5_96_confirmation_period_above_cap_rejected(store):
    defaults = load_defaults(TYPE)
    store.save(CAMERA, TYPE, VALUES)
    before = files(store.dir)
    # alone: with the other factor of the product at its minimum
    shortest = {
        name: defaults["settings"][name]["allowed"]["min"]
        for name in ("window_seconds", "k_windows")
    }
    for pair in CASES["above_cap"]:
        # each value is allowed alone; only their product is too long
        for name, value in pair.items():
            checked_rule(TYPE, VALUES | shortest | {name: value}, defaults)
        assert (
            pair["window_seconds"] * pair["k_windows"]
            > (EXPECTED["max_confirmation_seconds"])
        )
        with pytest.raises(RuleErrors) as rejected:
            store.save(CAMERA, TYPE, VALUES | pair)
        assert [e["field"] for e in rejected.value.errors] == [CASES["cap_field"]]
        assert files(store.dir) == before


@pytest.mark.issue(1170)
def test_48_ct5_97_obstruction_stale_version_conflicts(store):
    first = store.save(CAMERA, TYPE, VALUES, expected_version=None)
    second = store.save(CAMERA, TYPE, VALUES | CASES["change"], expected_version=first)
    assert second != first
    before = files(store.dir)
    for stale in (None, first):
        with pytest.raises(VersionConflict) as conflict:
            store.save(CAMERA, TYPE, VALUES, expected_version=stale)
        assert conflict.value.current_version == second
        assert files(store.dir) == before
    assert store.get(CAMERA, TYPE)["version"] == second


@pytest.mark.issue(1170)
def test_48_ct5_98_obstruction_save_is_atomic(store, monkeypatch):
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
        raise OSError("injected obstruction write failure")

    for owner, name in ((os, "fsync"), (Path, "replace")):
        with monkeypatch.context() as patch:
            patch.setattr(owner, name, interrupted)
            with pytest.raises(OSError, match="injected obstruction"):
                store.save(CAMERA, TYPE, VALUES | CASES["change"])
        assert files(store.dir) == before


@pytest.mark.issue(1170)
def test_48_ct5_99_save_for_one_camera_leaves_other_cameras_and_types_untouched(
    store,
):
    store.save(CASES["other_camera"], TYPE, VALUES)
    store.save(CAMERA, CASES["other_type"], CASES["other_configuration"])
    before = files(store.dir)
    store.save(CAMERA, TYPE, VALUES | CASES["change"])
    own = str(store.path(CAMERA, TYPE))
    assert {k: v for k, v in files(store.dir).items() if k != own} == before
    other = store.get(CASES["other_camera"], TYPE)
    assert {name: other[name] for name in VALUES} == VALUES


@pytest.mark.issue(1170)
def test_48_ct5_100_obstruction_settings_restored_after_restart(store):
    version = store.save(CAMERA, TYPE, VALUES)
    restarted = ConfigurationStore(CASES["namespace"])
    saved = restarted.get(CAMERA, TYPE)
    assert saved == store.get(CAMERA, TYPE)
    assert saved["version"] == version
    assert {name: saved[name] for name in VALUES} == VALUES


@pytest.mark.issue(1170)
def test_48_ct5_101_api_first_use_returns_defaults_disabled_and_unsaved_without_a_file(
    client, tmp_path
):
    for _ in range(2):
        response = client.get(url())
        assert response.status_code == 200, response.text
        answer = response.json()
        assert answer["enabled"] is False and answer["saved"] is False
        assert {key: answer.get(key) for key in defaults_view()} == defaults_view()
    # reading the defaults saves nothing, so the detector stays off
    assert not files(tmp_path / "rules")
    assert ConfigurationStore().get(CAMERA, TYPE) is None
    unknown = client.get(url(999))
    assert unknown.status_code == 404
    assert unknown.json()["error"] == "unknown_camera"


@pytest.mark.issue(1170)
def test_48_ct5_102_api_put_saves_and_get_returns_saved_values_and_version(client):
    response = client.put(url(), json=VALUES)
    assert response.status_code == 200, response.text
    saved = {k: v for k, v in response.json().items() if k != "warnings"}
    assert saved["version"] and saved["saved"] is True
    assert {name: saved[name] for name in VALUES} == VALUES
    assert client.get(url()).json() == saved
    # the other camera still answers its defaults
    other = client.get(url(CASES["other_camera"])).json()
    assert other["saved"] is False and other["enabled"] is False
    with new_client() as restarted:
        assert restarted.get(url()).json() == saved


@pytest.mark.issue(1170)
def test_48_ct5_103_api_rejects_invalid_with_422_and_stale_with_409_keeping_the_file(
    client,
):
    response = client.put(url(), json=VALUES)
    assert response.status_code == 200, response.text
    saved = {k: v for k, v in response.json().items() if k != "warnings"}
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
    stale = VALUES | CASES["change"] | {"version": "0" * 16}
    response = client.put(url(), json=stale)
    assert response.status_code == 409, response.text
    assert response.json() == {
        "error": "version_conflict",
        "current_version": saved["version"],
    }
    assert files(store.dir) == before
    assert client.get(url()).json() == saved


@pytest.mark.issue(1170)
def test_48_ct5_104_obstruction_defaults_follow_defaults_dir(
    store, tmp_path, monkeypatch
):
    directory = tmp_path / "custom-defaults"
    directory.mkdir()
    defaults = copy.deepcopy(load_defaults(TYPE))
    changed = CASES["changed_defaults"]["window_seconds"]
    defaults["settings"]["window_seconds"].update(changed)
    (directory / f"{TYPE}.json").write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    loaded = load_defaults(TYPE)["settings"]["window_seconds"]
    assert loaded == defaults["settings"]["window_seconds"]
    before = files(store.dir)
    with pytest.raises(RuleErrors):
        store.save(CAMERA, TYPE, VALUES)
    assert files(store.dir) == before
    store.save(CAMERA, TYPE, VALUES | {"window_seconds": changed["default"]})
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from company1.api.app import create_app

    missing = tmp_path / "defaults"
    shutil.copytree(ROOT / "config/defaults", missing)
    (missing / f"{TYPE}.json").unlink()
    monkeypatch.setenv("DEFAULTS_DIR", str(missing))
    with pytest.raises(FileNotFoundError, match=f"{TYPE}.json"):
        create_app()


@pytest.mark.issue(1166)
def test_api_answers_obstruction_parameters_before_and_after_a_save(client):
    """#1166, FR-205/FR-206: GET and PUT answer the Admin screen's table of
    labels, help, defaults and limits from the defaults file, saved or not."""
    settings = load_defaults(TYPE)["settings"]
    before = client.get(url()).json()["parameters"]
    assert set(before) == set(EXPECTED["settings_order"])
    for name, parameter in before.items():
        entry = settings[name]
        assert parameter["label"] == entry["label"]
        assert parameter["help"] == entry["help"]
        assert parameter["default"] == entry["default"]
        assert parameter["editable"] is (name != "timezone")
        for bound, value in entry.get("allowed", {}).items():
            assert parameter[bound] == value
    response = client.put(url(), json=VALUES)
    assert response.status_code == 200, response.text
    assert response.json()["parameters"] == before
    assert client.get(url()).json()["parameters"] == before
