"""Tests for #851: the rule routes and a tailgating file saved before A, B,
min_delta and max_delta existed (FR-285).

    GET|PUT /cameras/{camera_id}/rules/tailgating

A saved tailgating.json that lacks source_cells, destination_cells, min_delta
or max_delta, such as a sprint 3 file with tailgating_cells and
proximity_threshold, answers GET as a camera without a saved file (404), so
the Admin page opens an empty configuration. The file is neither deleted nor
rewritten until the operator saves a valid configuration. After a 404 the
Admin page saves without a version (Tailgating.jsx sends the version of the
loaded configuration, and there is none), and that save replaces the file.
Other cameras and other rule types answer as before (ADR 0016, update of
2026-11-16).

The routes need no database, so TestClient does not enter the lifespan.
"""

import copy
import json
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct1/config"
CAMERAS = f"{CONFIG / 'camera.json'},{CONFIG / 'camera_2.json'}"  # ids 7 and 9
DATA = ROOT / "tests/data/samples_data/ct2/tailgating-old-files"
CASES = json.loads((DATA / "cases.json").read_text())
SPRINT_3 = json.loads((DATA / "sprint-3-tailgating.json").read_text())
CAMERA = CASES["api_camera"]
OTHER_CAMERA = CASES["api_other_camera"]
OLD_KEYS = ("tailgating_cells", "proximity_threshold")
PASSAGE_KEYS = (
    "grid_resolution",
    "source_cells",
    "destination_cells",
    "min_delta",
    "max_delta",
    "enabled",
)

pytestmark = [
    pytest.mark.issue(851),
]


def old_file(name, camera):
    """The sprint 3 file, or the passage file without one key, for camera."""
    if name == "sprint_3":
        content = copy.deepcopy(SPRINT_3)
    else:
        content = copy.deepcopy(CASES["complete_file"])
        del content[name.removeprefix("without_")]
    return content | {"camera_id": camera}


OLD_FILES = ["sprint_3", *(f"without_{key}" for key in CASES["missing_keys"])]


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


def rule_path(directory, camera, rule_type="tailgating"):
    return directory / "default" / str(camera) / f"{rule_type}.json"


def write_old_file(directory, name, camera=CAMERA):
    """Save the old file as it lies on the lab computer; returns its bytes."""
    path = rule_path(directory, camera)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(old_file(name, camera), indent=2) + "\n")
    return path.read_bytes()


def put(client, rule_type, body, camera=CAMERA):
    """PUT as the Admin page does after a 404: the body without a version."""
    return client.put(f"/cameras/{camera}/rules/{rule_type}", json=body)


def get(client, rule_type, camera=CAMERA):
    return client.get(f"/cameras/{camera}/rules/{rule_type}")


@pytest.mark.parametrize("name", OLD_FILES)
def test_47_ct2_108_old_file_answers_as_no_saved_file(rules, name):
    client, directory = rules
    without_file = get(client, "tailgating", camera=OTHER_CAMERA)
    assert without_file.status_code == 404, without_file.text
    before = write_old_file(directory, name)

    response = get(client, "tailgating")

    assert response.status_code == 404, response.text
    assert response.json() == without_file.json()
    assert rule_path(directory, CAMERA).read_bytes() == before


def test_47_ct2_109_save_after_404_replaces_old_file(rules):
    client, directory = rules
    before = write_old_file(directory, "sprint_3")
    assert get(client, "tailgating").status_code == 404
    assert rule_path(directory, CAMERA).read_bytes() == before

    response = put(client, "tailgating", CASES["passage"])

    assert response.status_code == 200, response.text
    on_disk = json.loads(rule_path(directory, CAMERA).read_text())
    assert sorted(on_disk) == sorted(("version", "camera_id", *PASSAGE_KEYS))
    assert not set(OLD_KEYS) & set(on_disk)
    assert {key: on_disk[key] for key in PASSAGE_KEYS} == CASES["passage"]
    got = get(client, "tailgating")
    assert got.status_code == 200, got.text
    assert all(got.json()[key] == value for key, value in on_disk.items())


def test_47_ct2_110_other_cameras_and_rule_types_unaffected(rules):
    client, directory = rules
    assert put(client, "wrong_direction", CASES["wrong_direction"]).status_code == 200
    assert (
        put(client, "tailgating", CASES["passage"], camera=OTHER_CAMERA).status_code
        == 200
    )
    write_old_file(directory, "sprint_3")
    other_tailgating = json.loads(rule_path(directory, OTHER_CAMERA).read_text())
    wrong_direction = json.loads(
        rule_path(directory, CAMERA, "wrong_direction").read_text()
    )

    assert get(client, "tailgating").status_code == 404

    other = get(client, "tailgating", camera=OTHER_CAMERA)
    assert other.status_code == 200, other.text
    assert all(other.json()[key] == value for key, value in other_tailgating.items())
    rule = get(client, "wrong_direction")
    assert rule.status_code == 200, rule.text
    assert all(rule.json()[key] == value for key, value in wrong_direction.items())
