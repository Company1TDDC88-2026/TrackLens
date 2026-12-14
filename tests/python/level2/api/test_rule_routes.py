"""#315 (with #206 folded in): the rule routes of ADR 0016, section 4.

    PUT|GET|DELETE /cameras/{camera_id}/rules/{type}

type is wrong_direction, forbidden_zone or long_dwell. #315 is being
rewritten to match ADR 0016, so these tests follow the ADR and the CT1
decision of 2026-10-16:
- 404 for a type with no saved configuration, for an unknown type and for a
  camera that is not in CAMERA_CONFIG. 204 for every DELETE.
- 422 on the new routes is {"errors": [...]}, other errors {"error": "<code>",
  ...}, like the statistics routes.

#387 removes the old PUT /cameras/{camera_id}/rule: 45-9 replaces 42-136,
which checked that it kept its {"detail": ...} errors.

CT2 tests saving one type without touching the others, the 600 s warning and
the 422 that keeps the files (42-48, 42-70 to 42-73). These tests cover the
rest: readback, status codes, error bodies, restart and CORS.

#671 (Clear all rules) adds DELETE of tailgating and man_down: 46-486 to 46-488.

The routes need no database, so TestClient does not enter the lifespan.
"""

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
CONFIGURATIONS = json.loads(
    (ROOT / "tests/data/samples_data/ct1/rules/configurations.json").read_text()
)
INVALID = json.loads(
    (ROOT / "tests/data/mocks_data/api/invalid-rule-configurations.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct1/rule-routes.json").read_text()
)
OLD_ROUTE = json.loads(
    (ROOT / "tests/data/mocks_data/api/old-rule-route.json").read_text()
)
STATUS = EXPECTED["status"]
# #671: Clear all rules also deletes Tailgating and Man down
TAILGATING = json.loads(
    (ROOT / "tests/data/samples_data/ct2/tailgating/passage-cases.json").read_text()
)
MAN_DOWN = json.loads(
    (ROOT / "tests/data/samples_data/ct4/man_down_configuration.json").read_text()
)["valid"]
MAN_DOWN_DEFAULTS = json.loads((ROOT / "config/defaults/man_down.json").read_text())
TYPES = ("wrong_direction", "forbidden_zone", "long_dwell")
UI_ORIGIN = "http://localhost:5173"


@pytest.fixture
def rules(tmp_path, monkeypatch):
    """A client for the rule routes and the folder the rules are saved in."""
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app())
    yield client, tmp_path / "rules"
    client.close()


def saved_file(directory, camera, rule_type):
    return json.loads(
        (directory / "default" / camera / f"{rule_type}.json").read_text()
    )


def file_bytes(directory):
    return {
        str(p.relative_to(directory)): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file()
    }


def save_all(client):
    for camera, configurations in CONFIGURATIONS.items():
        for rule_type, configuration in configurations.items():
            response = client.put(
                f"/cameras/{camera}/rules/{rule_type}", json=configuration
            )
            assert response.status_code == 200, response.text


@pytest.mark.issue(315)
@pytest.mark.parametrize("rule_type", TYPES)
def test_42_130_get_returns_each_saved_type(rules, rule_type):
    client, directory = rules
    save_all(client)
    for camera, configurations in CONFIGURATIONS.items():
        stored = {
            "version": EXPECTED["versions"][camera][rule_type],
            "camera_id": int(camera),
            **configurations[rule_type],
        }
        assert saved_file(directory, camera, rule_type) == stored
        response = client.put(
            f"/cameras/{camera}/rules/{rule_type}", json=configurations[rule_type]
        )
        assert response.status_code == 200, response.text
        assert response.json() == {**stored, "warnings": []}
        response = client.get(f"/cameras/{camera}/rules/{rule_type}")
        assert response.status_code == 200, response.text
        # #206: Admin opens on the saved grid, A cells and B cells
        assert response.json() == stored


@pytest.mark.issue(315)
def test_42_131_saved_types_are_returned_after_restart(rules):
    client, _ = rules
    save_all(client)
    before = {
        (camera, rule_type): client.get(f"/cameras/{camera}/rules/{rule_type}")
        for camera in CONFIGURATIONS
        for rule_type in TYPES
    }
    restarted = TestClient(create_app())
    for (camera, rule_type), response in before.items():
        assert response.status_code == 200, response.text
        again = restarted.get(f"/cameras/{camera}/rules/{rule_type}")
        assert again.status_code == 200, again.text
        assert again.json() == response.json()
        assert again.json()["version"] == EXPECTED["versions"][camera][rule_type]
    restarted.close()


def assert_error(response, status):
    """{"error": "<code>", ...}, the format of the statistics routes."""
    assert response.status_code == status, response.text
    body = response.json()
    assert isinstance(body.get("error"), str) and body["error"], body
    assert "detail" not in body and "errors" not in body, body


@pytest.mark.issue(315)
@pytest.mark.parametrize("rule_type", TYPES)
def test_42_132_get_without_saved_configuration_is_404(rules, rule_type):
    client, _ = rules
    assert_error(client.get(f"/cameras/7/rules/{rule_type}"), STATUS["missing"])
    response = client.put(
        f"/cameras/7/rules/{rule_type}", json=CONFIGURATIONS["7"][rule_type]
    )
    assert response.status_code == 200, response.text
    response = client.delete(f"/cameras/7/rules/{rule_type}")
    assert response.status_code == STATUS["delete"], response.text
    assert_error(client.get(f"/cameras/7/rules/{rule_type}"), STATUS["missing"])


@pytest.mark.issue(315)
@pytest.mark.parametrize("rule_type", TYPES)
def test_42_133_delete_is_204_also_when_nothing_is_saved(rules, rule_type):
    client, _ = rules
    response = client.delete(f"/cameras/9/rules/{rule_type}")  # never saved
    assert response.status_code == STATUS["delete"], response.text
    assert response.content == b""
    save_all(client)
    for _ in range(2):  # the saved one, then nothing left to delete
        response = client.delete(f"/cameras/7/rules/{rule_type}")
        assert response.status_code == STATUS["delete"], response.text
        assert response.content == b""
    response = client.get(f"/cameras/7/rules/{rule_type}")
    assert response.status_code == STATUS["missing"], response.text


@pytest.mark.issue(315)
@pytest.mark.parametrize("rule_type", EXPECTED["unknown_types"])
def test_42_134_unknown_type_is_404_on_every_route(rules, rule_type):
    client, directory = rules
    route = f"/cameras/7/rules/{rule_type}"
    body = CONFIGURATIONS["7"]["long_dwell"]
    assert_error(client.put(route, json=body), STATUS["unknown_type"])
    assert_error(client.get(route), STATUS["unknown_type"])
    assert_error(client.delete(route), STATUS["unknown_type"])
    assert file_bytes(directory) == {}


@pytest.mark.issue(315)
@pytest.mark.parametrize("rule_type", TYPES)
def test_42_135_unknown_camera_is_404_on_every_route(rules, rule_type):
    client, directory = rules
    camera = EXPECTED["unknown_camera"]
    route = f"/cameras/{camera}/rules/{rule_type}"
    expected = {"error": "unknown_camera", "camera_id": camera}
    for response in (
        client.put(route, json=CONFIGURATIONS["7"][rule_type]),
        client.get(route),
        client.delete(route),
    ):
        assert response.status_code == STATUS["unknown_camera"], response.text
        assert response.json() == expected
    assert file_bytes(directory) == {}


@pytest.mark.issue(387)
def test_45_9_old_rule_route_saves_nothing(rules):
    client, directory = rules
    camera = OLD_ROUTE["camera_id"]
    response = client.put(f"/cameras/{camera}/rule", json=OLD_ROUTE["rule"])
    assert response.status_code in (404, 405), response.text
    assert file_bytes(directory) == {}
    save_all(client)
    before = file_bytes(directory)
    response = client.put(f"/cameras/{camera}/rule", json=OLD_ROUTE["rule"])
    assert response.status_code in (404, 405), response.text
    assert file_bytes(directory) == before
    response = client.get(f"/cameras/{camera}/rules/wrong_direction")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "version": EXPECTED["versions"][str(camera)]["wrong_direction"],
        "camera_id": camera,
        **CONFIGURATIONS[str(camera)]["wrong_direction"],
    }


@pytest.mark.issue(315)
@pytest.mark.parametrize("case", INVALID, ids=[case["name"] for case in INVALID])
def test_42_137_invalid_save_lists_errors(rules, case):
    client, directory = rules
    save_all(client)
    before = file_bytes(directory)
    response = client.put(f"/cameras/7/rules/{case['type']}", json=case["body"])
    assert response.status_code == STATUS["invalid"], response.text
    body = response.json()
    assert set(body) == {"errors"}, body
    assert body["errors"], body
    for error in body["errors"]:
        assert isinstance(error["field"], str) and error["field"], error
        assert isinstance(error["message"], str) and error["message"], error
    assert any(error["field"] in case["fields"] for error in body["errors"]), body
    assert file_bytes(directory) == before


@pytest.mark.issue(315)
def test_42_138_cors_allows_delete_from_the_ui(rules):
    client, _ = rules
    response = client.options(
        "/cameras/7/rules/long_dwell",
        headers={"Origin": UI_ORIGIN, "Access-Control-Request-Method": "DELETE"},
    )
    assert response.status_code == 200, response.text
    assert "DELETE" in response.headers["access-control-allow-methods"]


def save_every_type(client):
    """The three older types on both cameras, Tailgating and Man down too."""
    save_all(client)
    tailgating = {
        str(TAILGATING["camera"]): TAILGATING["valid"],
        str(TAILGATING["other_camera"]): TAILGATING["valid_for_other_camera"],
    }
    for camera in CONFIGURATIONS:
        for rule_type, body in (
            ("tailgating", tailgating[camera]),
            ("man_down", MAN_DOWN),
        ):
            response = client.put(f"/cameras/{camera}/rules/{rule_type}", json=body)
            assert response.status_code == 200, response.text


@pytest.mark.issue(671)
def test_46_486_deleted_tailgating_is_204_and_then_rule_not_found(rules):
    client, _ = rules
    save_every_type(client)
    response = client.delete("/cameras/7/rules/tailgating")
    assert response.status_code == STATUS["delete"], response.text
    assert response.content == b""
    response = client.get("/cameras/7/rules/tailgating")
    assert response.status_code == STATUS["missing"], response.text
    assert response.json()["error"] == "rule_not_found"


@pytest.mark.issue(671)
def test_46_487_deleted_man_down_answers_its_defaults_unsaved(rules):
    client, _ = rules
    save_every_type(client)
    response = client.delete("/cameras/7/rules/man_down")
    assert response.status_code == STATUS["delete"], response.text
    assert response.content == b""
    response = client.get("/cameras/7/rules/man_down")
    assert response.status_code == 200, response.text
    defaults = {
        name: entry["default"]
        for name, entry in MAN_DOWN_DEFAULTS.items()
        if name != "max_gap_seconds"  # stays in the backend
    }
    assert response.json() == {
        "version": None,
        "camera_id": 7,
        **defaults,
        "saved": False,
    }


@pytest.mark.issue(671)
@pytest.mark.parametrize("rule_type", ["tailgating", "man_down"])
def test_46_488_delete_leaves_the_other_rule_files(rules, rule_type):
    client, directory = rules
    save_every_type(client)
    before = file_bytes(directory)
    response = client.delete(f"/cameras/7/rules/{rule_type}")
    assert response.status_code == STATUS["delete"], response.text
    after = file_bytes(directory)
    removed = sorted(set(before) - set(after))
    assert len(removed) == 1 and removed[0].endswith(f"/7/{rule_type}.json"), removed
    assert {name: before[name] for name in after} == after
