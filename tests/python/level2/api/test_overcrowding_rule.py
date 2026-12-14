"""#1146 (FR-260): Overcrowding events switched on or off per camera (test
issue #1157). 48-CT2-6 to 48-CT2-10.

GET, PUT and DELETE /cameras/{id}/rules/overcrowding with a saved file that
holds only version, camera_id and enabled, as vehicle_exit_entry (FR-363,
#1110). Without a saved file the camera's events are on. The detector
settings stay in the defaults file. TestClient stays outside the database
lifespan, as in test_rule_routes.py.
"""

import json
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct2/overcrowding-1146/api.json").read_text()
)
UNSAVED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct2/overcrowding-1146-unsaved.json"
    ).read_text()
)
CAMERAS = ROOT / "tests/data/samples_data/ct3/cameras"
CAMERA = CASES["camera_id"]
OTHER = CASES["other_camera_id"]
RULE = "overcrowding"

pytestmark = [
    pytest.mark.issue(1146),
]


def url(camera_id):
    return f"/cameras/{camera_id}/rules/{RULE}"


def saved_path(directory, camera_id):
    return directory / "default" / str(camera_id) / f"{RULE}.json"


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Cameras 1 and 2 listed, with no saved rules in an isolated store."""
    directory = tmp_path / "rules"
    monkeypatch.setenv("RULES_DIR", str(directory))
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv(
        "CAMERA_CONFIG", f"{CAMERAS / 'camera_1.json'},{CAMERAS / 'camera_2.json'}"
    )
    client = TestClient(create_app())
    yield client, directory
    client.close()


def test_48_ct2_6_unsaved_camera_has_events_on_without_creating_files(api):
    client, directory = api

    response = client.get(url(CAMERA))

    assert response.status_code == 200, response.text
    assert response.json() == UNSAVED
    assert not any(path.is_file() for path in directory.rglob("*"))


def test_48_ct2_7_put_disabled_saves_only_enabled(api):
    client, directory = api

    response = client.put(url(CAMERA), json=CASES["disable"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["enabled"] is False
    assert body["saved"] is True
    assert body["camera_id"] == CAMERA
    assert isinstance(body["version"], str) and body["version"]
    saved = json.loads(saved_path(directory, CAMERA).read_text())
    assert saved == {"version": body["version"], "camera_id": CAMERA, "enabled": False}
    again = client.get(url(CAMERA))
    assert again.status_code == 200, again.text
    assert again.json() == saved | {"saved": True}


@pytest.mark.parametrize("case", CASES["invalid"], ids=lambda case: case["name"])
def test_48_ct2_8_invalid_body_is_422_with_the_field_and_keeps_the_setting(api, case):
    client, directory = api
    assert client.put(url(CAMERA), json=CASES["disable"]).status_code == 200
    before = saved_path(directory, CAMERA).read_bytes()

    response = client.put(url(CAMERA), json=case["body"])

    assert response.status_code == 422, response.text
    fields = {error["field"] for error in response.json()["errors"]}
    assert case["field"] in fields, response.text
    assert saved_path(directory, CAMERA).read_bytes() == before


def test_48_ct2_9_stale_version_is_409_and_keeps_the_setting(api):
    client, directory = api
    current = client.put(url(CAMERA), json=CASES["disable"]).json()["version"]
    before = saved_path(directory, CAMERA).read_bytes()

    response = client.put(
        url(CAMERA), json={**CASES["enable"], "version": CASES["stale_version"]}
    )

    assert response.status_code == 409, response.text
    assert response.json()["current_version"] == current
    assert saved_path(directory, CAMERA).read_bytes() == before


def test_48_ct2_10_delete_returns_the_camera_to_events_on(api):
    client, directory = api
    for camera_id in (CAMERA, OTHER):
        assert client.put(url(camera_id), json=CASES["disable"]).status_code == 200
    other = saved_path(directory, OTHER).read_bytes()

    response = client.delete(url(CAMERA))

    assert response.status_code == 204, response.text
    assert not saved_path(directory, CAMERA).exists()
    assert client.get(url(CAMERA)).json() == UNSAVED
    assert saved_path(directory, OTHER).read_bytes() == other
    assert client.get(url(OTHER)).json()["enabled"] is False
