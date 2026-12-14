"""#882: shared Gathering validation, defaults and independent atomic saves."""

import hashlib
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
    (ROOT / "tests/data/samples_data/ct4/gathering_configuration.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/gathering_defaults.json").read_text()
)
VALUES = {name: entry["default"] for name, entry in EXPECTED["settings"].items()}
CAMERA = CASES["camera"]


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    return ConfigurationStore(CASES["namespace"])


@pytest.fixture
def client(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    config = ROOT / "tests/data/samples_data/ct1/config"
    monkeypatch.setenv(
        "CAMERA_CONFIG", f"{config / 'camera.json'},{config / 'camera_2.json'}"
    )
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    with_client = TestClient(create_app(), raise_server_exceptions=False)
    yield with_client
    with_client.close()


def files(directory):
    return {
        str(path): path.read_bytes() for path in directory.rglob("*") if path.is_file()
    }


def url():
    return f"/cameras/{CAMERA}/rules/gathering"


@pytest.mark.issue(882)
def test_47_ct4_93_gathering_accepts_allowed_boundaries_and_tuning_values(store):
    defaults = load_defaults("gathering")
    for name, values in CASES["valid_values"].items():
        for value in values:
            body = VALUES | {name: value}
            checked = checked_rule("gathering", body, defaults)
            store.save(CAMERA, "gathering", body)
            assert store.get(CAMERA, "gathering")[name] == value
            if name in EXPECTED["integer_settings"]:
                assert type(checked[name]) is int


@pytest.mark.issue(882)
def test_47_ct4_94_gathering_invalid_fields_rejected_by_store_and_validator(store):
    defaults = load_defaults("gathering")
    store.save(CAMERA, "gathering", VALUES)
    before = files(store.dir)
    for name, values in CASES["invalid_values"].items():
        for value in values:
            body = VALUES | {name: value}
            with pytest.raises(RuleErrors) as direct:
                checked_rule("gathering", body, defaults)
            with pytest.raises(RuleErrors) as saved:
                store.save(CAMERA, "gathering", body)
            assert direct.value.errors == saved.value.errors
            assert [error["field"] for error in direct.value.errors] == [name]
            assert files(store.dir) == before


@pytest.mark.issue(882)
def test_47_ct4_95_gathering_rejects_nonfinite_numbers_and_invalid_shapes(store):
    defaults = load_defaults("gathering")
    numeric = set(VALUES) - {"enabled", "timezone"}
    for name in numeric:
        for number in CASES["nonfinite_values"]:
            with pytest.raises(RuleErrors) as rejected:
                store.save(CAMERA, "gathering", VALUES | {name: float(number)})
            assert rejected.value.errors[0]["field"] == name
    # A JSON integer can be larger than a float; it must still be rejected cleanly.
    huge = 10 ** int(CASES["oversized_number"].split("e")[1])
    for name in numeric:
        with pytest.raises(RuleErrors):
            store.save(CAMERA, "gathering", VALUES | {name: huge})
    for body in CASES["invalid_bodies"]:
        with pytest.raises(RuleErrors) as rejected:
            checked_rule("gathering", body, defaults)
        assert rejected.value.errors[0]["field"] == "body"
    for name in VALUES:
        with pytest.raises(RuleErrors) as rejected:
            store.save(
                CAMERA, "gathering", {k: v for k, v in VALUES.items() if k != name}
            )
        assert rejected.value.errors[0]["field"] == name
    with pytest.raises(RuleErrors) as rejected:
        store.save(CAMERA, "gathering", VALUES | CASES["unknown_fields"])
    assert {error["field"] for error in rejected.value.errors} == set(
        CASES["unknown_fields"]
    )
    assert not files(store.dir)


@pytest.mark.issue(882)
def test_47_ct4_96_gathering_content_versions_reject_stale_saves(store):
    first = store.save(CAMERA, "gathering", VALUES, expected_version=None)
    checked = checked_rule("gathering", VALUES, load_defaults("gathering"))
    content = json.dumps({"camera_id": CAMERA, **checked}, sort_keys=True).encode()
    assert first == hashlib.sha256(content).hexdigest()[:16]
    assert store.save(CAMERA, "gathering", VALUES, expected_version=first) == first
    second = store.save(
        CAMERA, "gathering", VALUES | CASES["replacement"], expected_version=first
    )
    assert second != first
    before = files(store.dir)
    for stale in (None, first):
        with pytest.raises(VersionConflict) as conflict:
            store.save(CAMERA, "gathering", VALUES, expected_version=stale)
        assert conflict.value.current_version == second
        assert files(store.dir) == before
    assert store.save(CAMERA, "gathering", VALUES) == first


@pytest.mark.issue(882)
def test_47_ct4_97_gathering_syncs_before_replace_and_cleans_failed_writes(
    store, monkeypatch
):
    store.save(CAMERA, "gathering", VALUES)
    target = store.path(CAMERA, "gathering")
    assert target == store.dir / str(CAMERA) / "gathering.json"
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
        store.save(CAMERA, "gathering", VALUES)
    assert calls == ["sync", "replace"]

    def interrupted(*args):
        raise OSError("injected Gathering write failure")

    for owner, name in ((os, "fsync"), (Path, "replace")):
        with monkeypatch.context() as patch:
            patch.setattr(owner, name, interrupted)
            with pytest.raises(OSError, match="injected Gathering"):
                store.save(CAMERA, "gathering", VALUES | CASES["replacement"])
        assert files(store.dir) == before


@pytest.mark.issue(882)
def test_47_ct4_98_gathering_camera_type_and_namespace_files_are_independent(store):
    other = CASES["other_camera"]
    store.save(other, "gathering", VALUES)
    store.save(CAMERA, "long_dwell", CASES["other_configuration"])
    statistics = load_defaults("statistics")["settings"]
    store.save(CAMERA, "statistics", {k: v["default"] for k, v in statistics.items()})
    separate = ConfigurationStore(CASES["other_namespace"])
    separate.save(CAMERA, "gathering", VALUES)
    before = files(store.dir.parent)
    version = store.save(CAMERA, "gathering", VALUES)
    own = str(store.path(CAMERA, "gathering"))
    assert {k: v for k, v in files(store.dir.parent).items() if k != own} == before
    store.save(CAMERA, "gathering", VALUES | CASES["replacement"])
    assert store.get(CAMERA, "gathering")["version"] != version
    store.delete(CAMERA, "gathering")
    assert files(store.dir.parent) == before
    assert store.get(CAMERA, "gathering") is None


@pytest.mark.issue(882)
def test_47_ct4_99_gathering_defaults_and_limits_follow_defaults_dir(
    store, tmp_path, monkeypatch
):
    directory = tmp_path / "custom-defaults"
    directory.mkdir()
    defaults = load_defaults("gathering")
    defaults["settings"]["t_confirm"].update(CASES["changed_defaults"]["t_confirm"])
    (directory / "gathering.json").write_text(json.dumps(defaults))
    monkeypatch.chdir(tmp_path)
    for value in (str(directory), directory.name):
        monkeypatch.setenv("DEFAULTS_DIR", value)
        assert load_defaults("gathering")["settings"]["t_confirm"]["default"] == 2
        with pytest.raises(RuleErrors):
            store.save(CAMERA, "gathering", VALUES)
        store.save(CAMERA, "gathering", VALUES | {"t_confirm": 2})
    monkeypatch.delenv("DEFAULTS_DIR")
    before = files(store.dir)
    with pytest.raises(FileNotFoundError, match="gathering.json"):
        store.save(CAMERA, "gathering", VALUES)
    assert files(store.dir) == before
    with pytest.raises(FileNotFoundError, match="gathering.json"):
        load_defaults("gathering")
    shutil.copytree(directory, tmp_path / "config/defaults")
    assert load_defaults("gathering") == defaults


@pytest.mark.issue(882)
@pytest.mark.issue(883)
def test_47_ct4_100_gathering_api_reads_defaults_without_writing(client, tmp_path):
    response = client.get(url())
    assert response.status_code == 200, response.text
    body = response.json()
    expected = {
        "camera_id": CAMERA,
        "version": None,
        "saved": False,
        "sensitivity_level": "rare",
        **VALUES,
    }
    assert {name: body[name] for name in expected} == expected
    # learning_enabled is #1014's, checked in test_gathering_learning.py
    assert set(body["parameters"]) == set(VALUES) | {"learning_enabled"}
    for name, setting in EXPECTED["settings"].items():
        parameter = body["parameters"][name]
        metadata = {"default": setting["default"], "editable": name != "timezone"}
        metadata |= setting.get("allowed", {})
        metadata |= {
            f"recommended_{bound}": value
            for bound, value in setting.get("recommended", {}).items()
        }
        if name in EXPECTED["integer_settings"]:
            metadata["integer"] = True
        assert {k: v for k, v in parameter.items() if k not in ("label", "help")} == (
            metadata
        )
        for text in ("label", "help"):
            assert isinstance(parameter[text], str) and parameter[text].strip()
    assert len(body["levels"]) == len(EXPECTED["levels"])
    assert {
        level["level"]: level["gathering_percentile"] for level in body["levels"]
    } == EXPECTED["levels"]
    assert all(
        isinstance(level["label"], str) and level["label"].strip()
        for level in body["levels"]
    )
    assert not files(tmp_path / "rules")
    response = client.put(
        url(), json=VALUES | {"version": None, "sensitivity_level": "rare"}
    )
    assert response.status_code == 200, response.text
    assert client.get(url()).json()["saved"] is True
    assert client.delete(url()).status_code == 204
    assert client.get(url()).json()["saved"] is False
    assert not files(tmp_path / "rules")


@pytest.mark.issue(882)
@pytest.mark.issue(883)
def test_47_ct4_101_gathering_api_and_store_report_the_same_validation(client):
    response = client.put(
        url(), json=VALUES | {"version": None, "sensitivity_level": "custom"}
    )
    assert response.status_code == 200, response.text
    version = client.get(url()).json()["version"]
    assert version == response.json()["version"]
    store = ConfigurationStore()
    before = files(store.dir)
    defaults = load_defaults("gathering")
    for name, values in CASES["invalid_values"].items():
        for value in values:
            body = VALUES | {name: value}
            with pytest.raises(RuleErrors) as rejected:
                checked_rule("gathering", body, defaults)
            response = client.put(
                url(), json=body | {"version": version, "sensitivity_level": "custom"}
            )
            assert response.status_code == 422, response.text
            assert response.json()["errors"] == rejected.value.errors
            assert files(store.dir) == before


@pytest.mark.issue(882)
def test_47_ct4_102_missing_gathering_defaults_stops_api_startup(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from company1.api.app import create_app

    directory = tmp_path / "defaults"
    shutil.copytree(ROOT / "config/defaults", directory)
    (directory / "gathering.json").unlink()
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    with pytest.raises(FileNotFoundError, match="gathering.json"):
        create_app()
