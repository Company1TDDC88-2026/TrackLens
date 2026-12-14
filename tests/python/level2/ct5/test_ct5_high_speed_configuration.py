"""#917: High speed settings in one validated, versioned, atomic file."""

import copy
import json
import os
import re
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
    (ROOT / "tests/data/samples_data/ct5/high_speed_configuration.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_defaults.json").read_text()
)
FACTS = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_help_facts.json").read_text()
)
VALUES = CASES["configuration"]
CAMERA = CASES["camera"]
CLASSES = EXPECTED["classes"]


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


def url():
    return f"/cameras/{CAMERA}/rules/high_speed"


def with_class(class_type, changes, base=VALUES):
    """A copy of the configuration with one class's settings changed."""
    body = copy.deepcopy(base)
    body[class_type] |= changes
    return body


def field(class_type, name):
    return CASES["class_field"].format(class_type=class_type, name=name)


def invalid_bodies(nonfinite=True):
    """Every invalid submitted configuration with the one field it names.
    JSON cannot carry NaN or infinity, so the API test leaves them out."""
    numbers = CASES["nonfinite_values"] if nonfinite else []
    for class_type in CLASSES:
        for name, values in CASES["invalid_class_values"].items():
            for value in values:
                yield with_class(class_type, {name: value}), field(class_type, name)
        numeric = set(CASES["invalid_class_values"]) - {
            "rule_enabled",
            "statistical_enabled",
        }
        for name in sorted(numeric):
            for number in numbers:
                body = with_class(class_type, {name: float(number)})
                yield body, field(class_type, name)
        for name in EXPECTED["class_settings"]:
            body = copy.deepcopy(VALUES)
            del body[class_type][name]
            yield body, field(class_type, name)
        yield {k: v for k, v in VALUES.items() if k != class_type}, class_type
    for name, values in CASES["invalid_camera_values"].items():
        for value in values:
            yield VALUES | {name: value}, name
    for number in numbers:
        yield VALUES | {"n_min": float(number)}, "n_min"
    for name in EXPECTED["camera_settings"]:
        yield {k: v for k, v in VALUES.items() if k != name}, name
    yield VALUES | CASES["unknown_class"], next(iter(CASES["unknown_class"]))


@pytest.mark.issue(917)
def test_47_ct5_1_high_speed_defaults_match_issue():
    defaults = load_defaults("high_speed")
    assert defaults["classes"] == CLASSES
    settings = defaults["settings"]
    assert set(settings) == set(EXPECTED["class_settings"]) | set(
        EXPECTED["camera_settings"]
    )
    for name, expected in EXPECTED["settings"].items():
        entry = settings[name]
        assert {key: entry.get(key) for key in expected} == expected, name
        assert entry["label"] and entry["help"], name
        if name in EXPECTED["without_default"]:
            assert "default" not in entry, name


@pytest.mark.issue(917)
def test_47_ct5_2_high_speed_accepts_allowed_boundaries(store):
    for class_type in CLASSES:
        for name, values in CASES["valid_class_values"].items():
            for value in values:
                store.save(CAMERA, "high_speed", with_class(class_type, {name: value}))
                assert store.get(CAMERA, "high_speed")[class_type][name] == value
    defaults = load_defaults("high_speed")
    for name, values in CASES["valid_camera_values"].items():
        for value in values:
            body = VALUES | {name: value}
            checked = checked_rule("high_speed", body, defaults)
            store.save(CAMERA, "high_speed", body)
            assert store.get(CAMERA, "high_speed")[name] == value
            if name in EXPECTED["integer_settings"]:
                assert type(checked[name]) is int


@pytest.mark.issue(917)
def test_47_ct5_3_high_speed_invalid_fields_rejected_with_field_errors(store):
    defaults = load_defaults("high_speed")
    store.save(CAMERA, "high_speed", VALUES)
    before = files(store.dir)
    for body, name in invalid_bodies():
        with pytest.raises(RuleErrors) as direct:
            checked_rule("high_speed", body, defaults)
        with pytest.raises(RuleErrors) as saved:
            store.save(CAMERA, "high_speed", body)
        assert direct.value.errors == saved.value.errors
        assert [error["field"] for error in direct.value.errors] == [name], body
        assert files(store.dir) == before


@pytest.mark.issue(917)
def test_47_ct5_4_high_speed_stale_version_conflicts(store):
    first = store.save(CAMERA, "high_speed", VALUES, expected_version=None)
    changed = with_class(CLASSES[0], CASES["rule_change"])
    second = store.save(CAMERA, "high_speed", changed, expected_version=first)
    assert second != first
    before = files(store.dir)
    for stale in (None, first):
        with pytest.raises(VersionConflict) as conflict:
            store.save(CAMERA, "high_speed", VALUES, expected_version=stale)
        assert conflict.value.current_version == second
        assert files(store.dir) == before
    assert store.get(CAMERA, "high_speed")["version"] == second


@pytest.mark.issue(917)
def test_47_ct5_5_high_speed_save_is_atomic(store, monkeypatch):
    store.save(CAMERA, "high_speed", VALUES)
    target = store.path(CAMERA, "high_speed")
    assert target == store.dir / str(CAMERA) / "high_speed.json"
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
        store.save(CAMERA, "high_speed", VALUES)
    assert calls == ["sync", "replace"]

    def interrupted(*args):
        raise OSError("injected High speed write failure")

    changed = with_class(CLASSES[0], CASES["rule_change"])
    for owner, name in ((os, "fsync"), (Path, "replace")):
        with monkeypatch.context() as patch:
            patch.setattr(owner, name, interrupted)
            with pytest.raises(OSError, match="injected High speed"):
                store.save(CAMERA, "high_speed", changed)
        assert files(store.dir) == before


@pytest.mark.issue(917)
def test_47_ct5_6_high_speed_classes_and_methods_are_independent(store):
    vehicle, human = CLASSES
    statistical = with_class(vehicle, CASES["statistical_change"])
    store.save(CAMERA, "high_speed", statistical)
    both = with_class(vehicle, CASES["rule_change"], base=statistical)
    store.save(CAMERA, "high_speed", both)
    saved = store.get(CAMERA, "high_speed")
    assert saved[vehicle] == (
        VALUES[vehicle] | CASES["statistical_change"] | CASES["rule_change"]
    )
    assert saved[vehicle]["rule_enabled"] and saved[vehicle]["statistical_enabled"]
    assert saved[human] == VALUES[human]
    store.save(
        CAMERA, "high_speed", with_class(human, CASES["human_change"], base=both)
    )
    saved = store.get(CAMERA, "high_speed")
    assert saved[vehicle] == both[vehicle]
    assert saved[human] == VALUES[human] | CASES["human_change"]
    assert not saved[human]["rule_enabled"] and not saved[human]["statistical_enabled"]


@pytest.mark.issue(917)
def test_47_ct5_7_high_speed_camera_and_type_files_are_independent(store):
    store.save(CASES["other_camera"], "high_speed", VALUES)
    store.save(CAMERA, "long_dwell", CASES["other_configuration"])
    before = files(store.dir)
    store.save(CAMERA, "high_speed", VALUES)
    own = str(store.path(CAMERA, "high_speed"))
    assert {k: v for k, v in files(store.dir).items() if k != own} == before
    store.delete(CAMERA, "high_speed")
    assert files(store.dir) == before
    assert store.get(CAMERA, "high_speed") is None
    assert store.get(CASES["other_camera"], "high_speed") is not None


@pytest.mark.issue(917)
def test_47_ct5_8_high_speed_settings_restored_after_restart(store):
    version = store.save(CAMERA, "high_speed", VALUES)
    restarted = ConfigurationStore(CASES["namespace"])
    saved = restarted.get(CAMERA, "high_speed")
    assert saved == store.get(CAMERA, "high_speed")
    assert saved["version"] == version
    assert {name: saved[name] for name in VALUES} == VALUES


@pytest.mark.issue(917)
def test_47_ct5_9_high_speed_api_answers_404_without_saved_file(client, tmp_path):
    response = client.get(url())
    assert response.status_code == 404, response.text
    assert response.json() == {"error": "rule_not_found"}
    assert not files(tmp_path / "rules")
    assert client.put(url(), json=VALUES).status_code == 200
    assert client.get(url()).status_code == 200
    assert client.delete(url()).status_code == 204
    assert client.get(url()).status_code == 404
    assert not files(tmp_path / "rules")


@pytest.mark.issue(917)
def test_47_ct5_10_high_speed_api_validates_like_store(client):
    response = client.put(url(), json=VALUES)
    assert response.status_code == 200, response.text
    saved = {k: v for k, v in response.json().items() if k != "warnings"}
    assert client.get(url()).json() == saved
    assert {name: saved[name] for name in VALUES} == VALUES
    store = ConfigurationStore()
    before = files(store.dir)
    defaults = load_defaults("high_speed")
    for body, _ in invalid_bodies(nonfinite=False):
        with pytest.raises(RuleErrors) as rejected:
            checked_rule("high_speed", body, defaults)
        response = client.put(url(), json=body)
        assert response.status_code == 422, response.text
        assert response.json()["errors"] == rejected.value.errors
        assert files(store.dir) == before
    stale = with_class(CLASSES[0], CASES["rule_change"]) | {"version": "0" * 16}
    response = client.put(url(), json=stale)
    assert response.status_code == 409, response.text
    assert response.json() == {
        "error": "version_conflict",
        "current_version": saved["version"],
    }
    assert files(store.dir) == before
    with new_client() as restarted:
        assert restarted.get(url()).json() == saved


@pytest.mark.issue(917)
def test_47_ct5_11_high_speed_defaults_follow_defaults_dir(
    store, tmp_path, monkeypatch
):
    directory = tmp_path / "custom-defaults"
    directory.mkdir()
    defaults = load_defaults("high_speed")
    changed = CASES["changed_defaults"]["t_speed"]
    defaults["settings"]["t_speed"].update(changed)
    (directory / "high_speed.json").write_text(json.dumps(defaults))
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    loaded = load_defaults("high_speed")["settings"]["t_speed"]
    assert loaded == defaults["settings"]["t_speed"]
    before = files(store.dir)
    with pytest.raises(RuleErrors):
        store.save(CAMERA, "high_speed", VALUES)
    assert files(store.dir) == before
    body = VALUES
    for class_type in CLASSES:
        body = with_class(class_type, {"t_speed": changed["default"]}, base=body)
    store.save(CAMERA, "high_speed", body)
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from company1.api.app import create_app

    missing = tmp_path / "defaults"
    shutil.copytree(ROOT / "config/defaults", missing)
    (missing / "high_speed.json").unlink()
    monkeypatch.setenv("DEFAULTS_DIR", str(missing))
    with pytest.raises(FileNotFoundError, match="high_speed.json"):
        create_app()


# #919 (FR-194, FR-195, FR-209): the editor reads labels, help, defaults and
# ranges from GET /cameras/{id}/rules/high_speed/parameters, which answers
# also before a save, from config/defaults/high_speed.json (decided in test
# issue #973); the five class settings are editable, n_min and timezone are
# not. The rule GET keeps its 404 without a saved file (47-CT5-9).
@pytest.mark.issue(919)
def test_47_ct5_112_high_speed_parameters_route_serves_labels_help_and_ranges(
    client, tmp_path, monkeypatch
):
    defaults = load_defaults("high_speed")
    response = client.get(f"{url()}/parameters")
    assert response.status_code == 200, response.text
    answer = response.json()
    assert answer["classes"] == defaults["classes"]
    assert set(answer["parameters"]) == set(defaults["settings"])
    for name, entry in defaults["settings"].items():
        shown = answer["parameters"][name]
        assert shown["label"] == entry["label"], name
        assert shown["help"] == entry["help"], name
        assert shown["default"] == entry.get("default"), name
        assert shown["editable"] is (name in defaults["class_settings"]), name
        for bound, value in entry.get("allowed", {}).items():
            assert shown[bound] == value, (name, bound)
    assert client.get(url()).status_code == 404
    assert not files(tmp_path / "rules")
    unknown = client.get("/cameras/999/rules/high_speed/parameters")
    assert unknown.status_code == 404
    assert unknown.json()["error"] == "unknown_camera"
    directory = tmp_path / "custom-defaults"
    shutil.copytree(ROOT / "config/defaults", directory)
    changed = copy.deepcopy(defaults)
    changed["settings"]["t_speed"].update(CASES["changed_defaults"]["t_speed"])
    (directory / "high_speed.json").write_text(json.dumps(changed))
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    with new_client() as restarted:
        shown = restarted.get(f"{url()}/parameters").json()["parameters"]["t_speed"]
    expected = CASES["changed_defaults"]["t_speed"]
    assert shown["default"] == expected["default"]
    for bound, value in expected["allowed"].items():
        assert shown[bound] == value


@pytest.mark.issue(919)
def test_47_ct5_113_high_speed_help_texts_state_the_required_facts():
    settings = load_defaults("high_speed")["settings"]
    for name, patterns in FACTS["facts"].items():
        text = settings[name]["help"]
        for pattern in patterns:
            assert re.search(pattern, text, re.IGNORECASE), (name, pattern, text)


@pytest.mark.issue(1246)
def test_49_ct5_4_limit_saved_in_image_units_is_cleared(store):
    old = json.loads(
        (ROOT / "tests/data/samples_data/ct5/high_speed_box_heights.json").read_text()
    )["old_saved"]
    path = store.path(old["camera_id"], "high_speed")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(old), encoding="utf-8")
    values, version = store.get_versioned(old["camera_id"], "high_speed")
    assert version == old["version"]
    for class_type in CLASSES:
        assert values[class_type]["speed_limit"] is None
        assert values[class_type]["rule_enabled"] is False
        kept = ("t_speed", "statistical_enabled", "percentile")
        assert {name: values[class_type][name] for name in kept} == {
            name: old[class_type][name] for name in kept
        }
    assert json.loads(path.read_text(encoding="utf-8")) == old
    store.save(old["camera_id"], "high_speed", VALUES, expected_version=version)
    saved = store.get(old["camera_id"], "high_speed")
    assert saved["speed_unit"] == "box heights per second"
    assert {name: saved[name] for name in VALUES} == VALUES
