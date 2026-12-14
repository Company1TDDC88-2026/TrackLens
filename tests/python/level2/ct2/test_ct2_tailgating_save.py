"""Tests for #536: saving a camera's tailgating configuration (FR-122, US-019).

    PUT /cameras/{camera_id}/rules/tailgating

The file is <RULES_DIR>/<namespace>/<camera_id>/tailgating.json, like the other
rule types (AD-09, ADR 0016). #850 replaced the sprint 3 keys, so these tests
use the passage configuration: grid_resolution {rows, columns}, source_cells
and destination_cells [{row, column}], min_delta and max_delta in seconds and
enabled (a boolean), and the camera_id and version the other rule files carry.
The cases are those of test_ct2_tailgating_passage_save.py.

422 on the rule routes is {"errors": [...]} (ADR 0016, section 4). The tests do
not pin field names or messages. They go through the HTTP route and read the
files, so they do not depend on where ConfigurationStore lives. A stale
`version` in the request is FR-117, not tested here.

The routes need no database, so TestClient does not enter the lifespan.
"""

import hashlib
import json
import os
import threading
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
INVALID = {
    name: case["configuration"]
    for group in json.loads(
        (
            ROOT
            / "tests/data/mocks_data/ct2/tailgating/invalid-passage-configurations.json"
        ).read_text()
    ).values()
    for name, case in group.items()
}
OTHER_RULES = json.loads(
    (ROOT / "tests/data/samples_data/ct1/rules/configurations.json").read_text()
)
CAMERA = CASES["camera"]
OTHER_CAMERA = CASES["other_camera"]
OTHER_TYPES = ("wrong_direction", "forbidden_zone", "long_dwell")


@pytest.fixture
def rules(tmp_path, monkeypatch):
    """A client for the rule routes and the folder the rules are saved in."""
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app())
    yield client, tmp_path / "rules"
    client.close()


def tailgating_path(directory, camera=CAMERA):
    return directory / "default" / str(camera) / "tailgating.json"


def put(client, body, camera=CAMERA):
    """PUT the body as raw JSON, so null and a string are sent as they are."""
    return client.put(
        f"/cameras/{camera}/rules/tailgating",
        content=json.dumps(body),
        headers={"Content-Type": "application/json"},
    )


def saved(directory, camera=CAMERA):
    return json.loads(tailgating_path(directory, camera).read_text())


def file_bytes(directory):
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


def assert_saved(response, directory, configuration, camera=CAMERA):
    assert response.status_code == 200, response.text
    stored = {"camera_id": camera, **configuration}
    on_disk = saved(directory, camera)
    assert {k: v for k, v in on_disk.items() if k != "version"} == stored
    assert isinstance(on_disk["version"], str) and on_disk["version"]
    body = response.json()
    assert all(body[key] == value for key, value in stored.items()), body


@pytest.mark.issue(536)
def test_46_2_valid_configuration_is_stored_for_the_camera(rules):
    client, directory = rules

    response = put(client, CASES["valid"])

    assert_saved(response, directory, CASES["valid"])


@pytest.mark.issue(536)
def test_46_3_version_is_hashed_from_the_contents(rules):
    client, directory = rules

    first = put(client, CASES["valid"])
    assert first.status_code == 200, first.text
    first_version = saved(directory)["version"]
    again = put(client, CASES["valid"])
    assert again.status_code == 200, again.text
    changed = put(client, CASES["replacement"])
    assert changed.status_code == 200, changed.text

    assert first_version == expected_version(CAMERA, CASES["valid"])
    assert saved(directory)["version"] != first_version
    assert saved(directory)["version"] == expected_version(CAMERA, CASES["replacement"])
    assert again.json()["version"] == first_version
    assert changed.json()["version"] == saved(directory)["version"]


@pytest.mark.issue(536)
@pytest.mark.parametrize("name", sorted(INVALID))
def test_46_4_invalid_configuration_answers_422_and_keeps_the_saved_one(rules, name):
    client, directory = rules
    assert_saved(put(client, CASES["valid"]), directory, CASES["valid"])
    before = file_bytes(directory)

    response = put(client, INVALID[name])

    assert response.status_code == 422, response.text
    errors = response.json().get("errors")
    assert isinstance(errors, list) and errors, response.text
    assert file_bytes(directory) == before


@pytest.mark.issue(536)
@pytest.mark.parametrize("name", sorted(CASES["boundaries"]))
def test_46_5_boundary_values_are_accepted(rules, name):
    client, directory = rules

    response = put(client, CASES["boundaries"][name])

    assert_saved(response, directory, CASES["boundaries"][name])


@pytest.mark.issue(536)
@pytest.mark.parametrize("name", sorted(INVALID))
def test_46_6_invalid_first_save_creates_no_file(rules, name):
    client, directory = rules

    response = put(client, INVALID[name])

    assert response.status_code == 422, response.text
    assert file_bytes(directory) == {}


@pytest.mark.issue(536)
def test_46_7_camera_not_in_camera_config_answers_404_and_stores_nothing(rules):
    client, directory = rules
    # the route exists: a listed camera is saved, then the same body for 8
    assert_saved(put(client, CASES["valid"]), directory, CASES["valid"])
    before = file_bytes(directory)

    response = put(client, CASES["valid"], camera=8)

    assert response.status_code == 404, response.text
    assert response.json() == {"error": "unknown_camera", "camera_id": 8}
    assert file_bytes(directory) == before


@pytest.mark.issue(536)
def test_46_8_saving_tailgating_leaves_the_other_configurations_unchanged(rules):
    client, directory = rules
    for camera, configurations in OTHER_RULES.items():
        for rule_type, configuration in configurations.items():
            response = client.put(
                f"/cameras/{camera}/rules/{rule_type}", json=configuration
            )
            assert response.status_code == 200, response.text
    assert put(client, CASES["valid"]).status_code == 200
    assert (
        put(client, CASES["valid_for_other_camera"], camera=OTHER_CAMERA).status_code
        == 200
    )
    before = file_bytes(directory)
    own = str(tailgating_path(directory).relative_to(directory))
    assert own in before
    assert all(
        f"default/{CAMERA}/{rule_type}.json" in before for rule_type in OTHER_TYPES
    )

    response = put(client, CASES["replacement"])

    assert_saved(response, directory, CASES["replacement"])
    after = file_bytes(directory)
    assert after[own] != before[own]
    assert {k: v for k, v in after.items() if k != own} == {
        k: v for k, v in before.items() if k != own
    }


@pytest.mark.issue(536)
def test_46_9_a_second_save_replaces_the_first(rules):
    client, directory = rules
    assert_saved(put(client, CASES["valid"]), directory, CASES["valid"])

    response = put(client, CASES["replacement"])

    assert_saved(response, directory, CASES["replacement"])
    stored = saved(directory)
    assert stored["source_cells"] == CASES["replacement"]["source_cells"]
    assert stored["version"] != expected_version(CAMERA, CASES["valid"])
    assert sorted(stored) == [
        "camera_id",
        "destination_cells",
        "enabled",
        "grid_resolution",
        "max_delta",
        "min_delta",
        "source_cells",
        "version",
    ]


@pytest.mark.issue(536)
def test_46_10_interrupted_save_leaves_the_previous_file_valid(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    directory = tmp_path / "rules"
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        assert_saved(put(client, CASES["valid"]), directory, CASES["valid"])
        before = tailgating_path(directory).read_bytes()

        def interrupted(*args, **kwargs):
            raise OSError("interrupted before the replace")

        for owner, name in (
            (os, "replace"),
            (os, "rename"),
            (Path, "replace"),
            (Path, "rename"),
        ):
            monkeypatch.setattr(owner, name, interrupted)
        response = put(client, CASES["replacement"])

    assert response.status_code >= 400, response.text
    assert tailgating_path(directory).read_bytes() == before
    stored = json.loads(before)
    assert stored["source_cells"] == CASES["valid"]["source_cells"]


@pytest.mark.issue(536)
def test_46_11_a_reader_never_sees_a_partly_written_configuration(rules):
    client, directory = rules
    assert_saved(put(client, CASES["valid"]), directory, CASES["valid"])
    allowed = [
        {"camera_id": CAMERA, **CASES[name]} for name in ("valid", "replacement")
    ]
    seen, failures = [], []
    stop = threading.Event()

    def read():
        path = tailgating_path(directory)
        while not stop.is_set():
            try:
                stored = json.loads(path.read_text())
                stored.pop("version")
                seen.append(stored)
                if stored not in allowed:
                    failures.append(f"unexpected content: {stored}")
            except (OSError, ValueError, KeyError) as error:
                failures.append(f"{type(error).__name__}: {error}")

    reader = threading.Thread(target=read)
    reader.start()
    try:
        for index in range(30):
            name = "replacement" if index % 2 == 0 else "valid"
            assert put(client, CASES[name]).status_code == 200
    finally:
        stop.set()
        reader.join()

    assert seen, "the reader never read the file"
    assert failures == []
