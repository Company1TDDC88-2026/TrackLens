"""Tests for #850: saving and restoring the passage tailgating configuration
(FR-122, FR-123).

    PUT|GET /cameras/{camera_id}/rules/tailgating

The file stays <RULES_DIR>/<namespace>/<camera_id>/tailgating.json (ADR 0016,
update of 2026-11-10) and holds camera_id, version and the six values:
grid_resolution, source_cells, destination_cells, min_delta, max_delta and
enabled (ADR 0016, update of 2026-11-16). The version check is that of every
rule save (FR-117): a stale version answers 409 version_conflict.

#850 says an invalid save answers 400. These tests pin 422 with the invalid
key in errors[].field, as ADR 0016 (section 4) and the other rule routes
answer: an error names one of the case's "fields", and every error one of its
"fields" or "may_name". The messages are not pinned. The cases are those of the level 1 tests in
test_ct2_tailgating_passage_config.py.

The routes need no database, so TestClient does not enter the lifespan. The
restart test runs the API in two Python processes, one after the other.
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct1/config"
CAMERAS = f"{CONFIG / 'camera.json'},{CONFIG / 'camera_2.json'}"  # ids 7 and 9
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct2/tailgating/passage-cases.json").read_text()
)
INVALID = json.loads(
    (
        ROOT
        / "tests/data/mocks_data/ct2/tailgating/invalid-passage-configurations.json"
    ).read_text()
)
INVALID_CASES = {**INVALID["values"], **INVALID["cells"]}
CAMERA = CASES["camera"]
OTHER_CAMERA = CASES["other_camera"]
KEYS = (
    "grid_resolution",
    "source_cells",
    "destination_cells",
    "min_delta",
    "max_delta",
    "enabled",
)
RESULT_PREFIX = "CT2_RESULT:"

# One API process: PUT or GET each camera's tailgating configuration.
API_PROBE = """
import json
import sys

from fastapi.testclient import TestClient

from company1.api.app import create_app

request = json.load(sys.stdin)
client = TestClient(create_app())
answers = {}
for camera, configuration in request["configurations"].items():
    url = f"/cameras/{camera}/rules/tailgating"
    response = client.put(url, json=configuration) if request["action"] == "put" else client.get(url)
    answers[camera] = {"status": response.status_code, "body": response.json()}
print("CT2_RESULT:" + json.dumps(answers))
"""

pytestmark = pytest.mark.issue(850)


@pytest.fixture
def rules(tmp_path, monkeypatch):
    """A client for the rule routes and the folder the rules are saved in."""
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app())
    yield client, tmp_path / "rules"
    client.close()


def tailgating_path(directory, camera=CAMERA):
    return directory / "default" / str(camera) / "tailgating.json"


def put(client, body, camera=CAMERA, **version):
    """PUT the body as raw JSON; version=... adds the version field, None included."""
    if version and isinstance(body, dict):
        body = body | version
    return client.put(
        f"/cameras/{camera}/rules/tailgating",
        content=json.dumps(body),
        headers={"Content-Type": "application/json"},
    )


def saved(directory, camera=CAMERA):
    return json.loads(tailgating_path(directory, camera).read_text())


def file_bytes(directory):
    if not directory.exists():
        return {}
    return {
        str(p.relative_to(directory)): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file()
    }


def expected_version(camera, configuration):
    """The first 16 hex characters of the SHA-256 of the other fields."""
    fields = {"camera_id": camera, **configuration}
    content = json.dumps(fields, sort_keys=True).encode()
    return hashlib.sha256(content).hexdigest()[:16]


def expected_file(camera, configuration):
    return {
        "version": expected_version(camera, configuration),
        "camera_id": camera,
        **configuration,
    }


def assert_saved(response, directory, configuration, camera=CAMERA):
    assert response.status_code == 200, response.text
    on_disk = saved(directory, camera)
    assert on_disk == expected_file(camera, configuration)
    assert sorted(on_disk) == sorted(("version", "camera_id", *KEYS))
    body = response.json()
    assert all(body[key] == value for key, value in on_disk.items()), body


def named(error, keys):
    """The error's field is one of the keys or a path below one."""
    return any(
        error["field"] == key or error["field"].startswith(f"{key}.") for key in keys
    )


def run_api(tmp_path, action, configurations):
    """Run one API process with the test's RULES_DIR and return its answers."""
    env = os.environ.copy()
    env["CAMERA_CONFIG"] = CAMERAS
    env["DEFAULTS_DIR"] = str(ROOT / "config/defaults")
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(ROOT / "src/main/python"), env.get("PYTHONPATH")) if part
    )
    env.pop("CORS_ORIGINS", None)
    process = subprocess.run(
        [sys.executable, "-c", API_PROBE],
        input=json.dumps(
            {
                "action": action,
                "configurations": {str(k): v for k, v in configurations.items()},
            }
        ),
        text=True,
        capture_output=True,
        cwd=tmp_path,
        env=env,
        check=False,
    )
    assert process.returncode == 0, process.stderr
    results = [
        line.removeprefix(RESULT_PREFIX)
        for line in process.stdout.splitlines()
        if line.startswith(RESULT_PREFIX)
    ]
    assert len(results) == 1, process.stdout
    return json.loads(results[0])


def test_47_ct2_39_put_stores_the_six_values_and_get_returns_them(rules):
    client, directory = rules
    other = put(client, CASES["valid_for_other_camera"], camera=OTHER_CAMERA)
    assert_saved(other, directory, CASES["valid_for_other_camera"], OTHER_CAMERA)
    other_before = tailgating_path(directory, OTHER_CAMERA).read_bytes()

    for name in ("valid", "replacement"):
        response = put(client, CASES[name])

        assert_saved(response, directory, CASES[name])
        got = client.get(f"/cameras/{CAMERA}/rules/tailgating")
        assert got.status_code == 200, got.text
        assert got.json() == expected_file(CAMERA, CASES[name])

    assert tailgating_path(directory, OTHER_CAMERA).read_bytes() == other_before
    got = client.get(f"/cameras/{OTHER_CAMERA}/rules/tailgating")
    assert got.json() == expected_file(OTHER_CAMERA, CASES["valid_for_other_camera"])


def test_47_ct2_40_stale_save_answers_409_and_keeps_the_file(rules):
    client, directory = rules
    first = put(client, CASES["valid"], version=None)
    assert first.status_code == 200, first.text
    a = first.json()["version"]
    matching = put(client, CASES["replacement"], version=a)
    assert_saved(matching, directory, CASES["replacement"])
    b = matching.json()["version"]
    assert a != b
    before = file_bytes(directory)

    outdated = put(client, CASES["third"], version=a)
    expects_none = put(client, CASES["third"], version=None)

    for response in (outdated, expects_none):
        assert response.status_code == 409, response.text
        assert response.json()["error"] == "version_conflict"
        assert response.json()["current_version"] == b
    assert file_bytes(directory) == before


@pytest.mark.parametrize("name", sorted(INVALID_CASES))
def test_47_ct2_41_invalid_save_answers_422_with_the_key_in_errors(rules, name):
    client, directory = rules
    case = INVALID_CASES[name]
    assert_saved(put(client, CASES["valid"]), directory, CASES["valid"])
    before = file_bytes(directory)

    response = put(client, case["configuration"])

    assert response.status_code == 422, response.text
    errors = response.json().get("errors")
    assert isinstance(errors, list) and errors, response.text
    assert any(named(error, case["fields"]) for error in errors), errors
    allowed = case["fields"] + case["may_name"]
    assert all(named(error, allowed) for error in errors), errors
    assert file_bytes(directory) == before


def test_47_ct2_42_restart_restores_each_cameras_configuration(tmp_path, monkeypatch):
    directory = tmp_path / "rules"
    monkeypatch.setenv("RULES_DIR", str(directory))
    configurations = {
        CAMERA: CASES["valid"],
        OTHER_CAMERA: CASES["valid_for_other_camera"],
    }

    saves = run_api(tmp_path, "put", configurations)
    before = file_bytes(directory)
    restored = run_api(tmp_path, "get", configurations)

    for camera, configuration in configurations.items():
        assert saves[str(camera)]["status"] == 200, saves
        answer = restored[str(camera)]
        assert answer["status"] == 200, restored
        assert answer["body"] == expected_file(camera, configuration)
        assert answer["body"]["version"] == saves[str(camera)]["body"]["version"]
    assert file_bytes(directory) == before
