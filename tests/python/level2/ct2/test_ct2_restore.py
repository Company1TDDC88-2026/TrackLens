"""FR-026, FR-123: saved CT2 rules, and each camera's tailgating
configuration, survive a process restart.

The storage backend is deliberately unspecified. Each test saves rules in one
Python process and reads them in another through the public ConfigurationStore
contract. Each run uses a unique storage namespace and fictional camera IDs,
so concurrent runs do not read one another's configurations.
"""

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SCENARIO = ROOT / "tests/data/samples_data/ct2/config/restore.json"
RESULT_PREFIX = "CT2_RESULT:"

STORE_PROBE = """
import json
import sys

from company1.rules.config import ConfigurationStore

request = json.load(sys.stdin)
store = ConfigurationStore(namespace=request["namespace"])
if request["action"] == "save":
    for rule in request["rules"]:
        store.save(rule.pop("camera_id"), "wrong_direction", rule)
elif "configurations" in request:
    if request["action"] == "save_types":
        for camera, configurations in request["configurations"].items():
            for rule_type, configuration in configurations.items():
                store.save(int(camera), rule_type, configuration)
    restored = {
        camera: {rule_type: store.get(int(camera), rule_type) for rule_type in types}
        for camera, types in request["configurations"].items()
    }
    print("CT2_RESULT:" + json.dumps(restored))
else:
    restored = {camera_id: store.get(camera_id, "wrong_direction") for camera_id in request["camera_ids"]}
    print("CT2_RESULT:" + json.dumps(restored))
"""


def scenario():
    rules = json.loads(SCENARIO.read_text())
    run_id = 1_000_000_000 + uuid.uuid4().int % 1_000_000_000
    for rule in rules.values():
        rule["camera_id"] += run_id
    return rules


def run_store(tmp_path, namespace, request):
    request = {**request, "namespace": namespace}
    env = os.environ.copy()
    env["HOME"] = str(tmp_path)
    env["XDG_CONFIG_HOME"] = str(tmp_path)
    env["XDG_DATA_HOME"] = str(tmp_path)
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(ROOT / "src/main/python"), env.get("PYTHONPATH")) if part
    )
    process = subprocess.run(
        [sys.executable, "-c", STORE_PROBE],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        cwd=tmp_path,
        env=env,
        check=False,
    )
    assert process.returncode == 0, process.stderr
    if request["action"] == "save":
        return None
    results = [
        line.removeprefix(RESULT_PREFIX)
        for line in process.stdout.splitlines()
        if line.startswith(RESULT_PREFIX)
    ]
    assert len(results) == 1, process.stdout
    return json.loads(results[0])


def assert_restored(actual, expected):
    assert actual["camera_id"] == expected["camera_id"]
    assert actual["grid_resolution"] == expected["grid_resolution"]
    for cell_type in ("source_cells", "destination_cells"):
        assert {tuple(sorted(cell.items())) for cell in actual[cell_type]} == {
            tuple(sorted(cell.items())) for cell in expected[cell_type]
        }


@pytest.mark.issue(103)
def test_41_102_restart_restores_every_saved_camera_rule(tmp_path):
    rules = scenario()
    namespace = f"ct2_restore_{uuid.uuid4().hex}"
    first = rules["first_camera"]
    second = rules["second_camera"]

    run_store(tmp_path, namespace, {"action": "save", "rules": [first, second]})
    restored = run_store(
        tmp_path,
        namespace,
        {"action": "get", "camera_ids": [first["camera_id"], second["camera_id"]]},
    )

    assert_restored(restored[str(first["camera_id"])], first)
    assert_restored(restored[str(second["camera_id"])], second)


@pytest.mark.issue(103)
def test_41_103_restart_restores_latest_rule_and_other_camera(tmp_path):
    rules = scenario()
    namespace = f"ct2_restore_{uuid.uuid4().hex}"
    first = rules["first_camera"]
    second = rules["second_camera"]
    replacement = rules["replacement_for_first_camera"]

    run_store(
        tmp_path,
        namespace,
        {"action": "save", "rules": [first, second, replacement]},
    )
    restored = run_store(
        tmp_path,
        namespace,
        {"action": "get", "camera_ids": [first["camera_id"], second["camera_id"]]},
    )

    assert_restored(restored[str(first["camera_id"])], replacement)
    assert_restored(restored[str(second["camera_id"])], second)


@pytest.mark.issue(280)
def test_42_45_saved_rules_survive_process_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    data = json.loads(
        (ROOT / "tests/data/samples_data/ct2/issue-279-configurations.json").read_text()
    )
    configurations = data["initial_configurations"]
    request = {"action": "save_types", "configurations": configurations}
    saved = run_store(tmp_path, "restore-all", request)
    restored = run_store(
        tmp_path,
        "restore-all",
        {**request, "action": "get_types"},
    )
    assert restored == saved
    for camera, types in configurations.items():
        for rule_type, configuration in types.items():
            assert restored[camera][rule_type] == {
                "version": saved[camera][rule_type]["version"],
                "camera_id": int(camera),
                **configuration,
            }


@pytest.mark.issue(280)
def test_42_46_disabled_rules_remain_disabled_after_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    data = json.loads(
        (ROOT / "tests/data/samples_data/ct2/issue-279-configurations.json").read_text()
    )
    camera = next(iter(data["initial_configurations"]))
    configurations = {camera: data["disabled_grid_configurations"]}
    request = {"action": "save_types", "configurations": configurations}
    saved = run_store(tmp_path, "restore-disabled", request)
    restored = run_store(
        tmp_path,
        "restore-disabled",
        {**request, "action": "get_types"},
    )
    assert restored == saved
    for rule_type, configuration in configurations[camera].items():
        assert restored[camera][rule_type] == {
            "version": saved[camera][rule_type]["version"],
            "camera_id": int(camera),
            **configuration,
        }


TAILGATING = json.loads(
    (ROOT / "tests/data/samples_data/ct2/tailgating/passage-cases.json").read_text()
)


def tailgating_requests(configurations):
    """save_types and get_types requests for tailgating, keyed by camera."""
    request = {
        "configurations": {
            str(camera): {"tailgating": configuration}
            for camera, configuration in configurations.items()
        }
    }
    return {**request, "action": "save_types"}, {**request, "action": "get_types"}


def rule_files(directory):
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


@pytest.mark.issue(537)
@pytest.mark.parametrize("name", ["valid", "replacement"])
def test_46_12_restart_restores_the_saved_tailgating_configuration(
    tmp_path, monkeypatch, name
):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    camera = TAILGATING["camera"]
    configuration = TAILGATING[name]
    save, get = tailgating_requests({camera: configuration})

    saved = run_store(tmp_path, "default", save)
    restored = run_store(tmp_path, "default", get)

    rule = restored[str(camera)]["tailgating"]
    assert rule == {
        "version": saved[str(camera)]["tailgating"]["version"],
        "camera_id": camera,
        **configuration,
    }
    assert rule["enabled"] is configuration["enabled"]


@pytest.mark.issue(537)
def test_46_13_restart_restores_each_camera_its_own_configuration(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    configurations = {
        TAILGATING["camera"]: TAILGATING["valid"],
        TAILGATING["other_camera"]: TAILGATING["valid_for_other_camera"],
    }
    save, get = tailgating_requests(configurations)

    saved = run_store(tmp_path, "default", save)
    restored = run_store(tmp_path, "default", get)

    assert restored == saved
    for camera, configuration in configurations.items():
        assert restored[str(camera)]["tailgating"] == {
            "version": saved[str(camera)]["tailgating"]["version"],
            "camera_id": camera,
            **configuration,
        }


@pytest.mark.issue(537)
def test_46_14_camera_without_saved_configuration_has_none_after_restart(
    tmp_path, monkeypatch
):
    directory = tmp_path / "rules"
    monkeypatch.setenv("RULES_DIR", str(directory))
    camera, other = TAILGATING["camera"], TAILGATING["other_camera"]
    _, get_both = tailgating_requests({camera: None, other: None})

    # an empty store: the restart restores nothing and creates nothing
    assert run_store(tmp_path, "default", get_both) == {
        str(camera): {"tailgating": None},
        str(other): {"tailgating": None},
    }
    assert rule_files(directory) == {}

    save, _ = tailgating_requests({camera: TAILGATING["valid"]})
    run_store(tmp_path, "default", save)
    before = rule_files(directory)
    restored = run_store(tmp_path, "default", get_both)

    assert restored[str(other)] == {"tailgating": None}
    assert restored[str(camera)]["tailgating"]["camera_id"] == camera
    assert rule_files(directory) == before
    assert not (directory / "default" / str(other)).exists()


@pytest.mark.issue(537)
def test_46_15_restart_keeps_the_saved_version(tmp_path, monkeypatch):
    directory = tmp_path / "rules"
    monkeypatch.setenv("RULES_DIR", str(directory))
    camera = TAILGATING["camera"]
    save, get = tailgating_requests({camera: TAILGATING["valid"]})
    path = directory / "default" / str(camera) / "tailgating.json"

    version = run_store(tmp_path, "default", save)[str(camera)]["tailgating"]["version"]
    before = path.read_bytes()
    first = run_store(tmp_path, "default", get)
    second = run_store(tmp_path, "default", get)

    assert isinstance(version, str) and version
    assert json.loads(before)["version"] == version
    assert first[str(camera)]["tailgating"]["version"] == version
    assert second[str(camera)]["tailgating"]["version"] == version
    assert path.read_bytes() == before
