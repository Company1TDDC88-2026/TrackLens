"""#551, FR-177 to FR-179 and FR-181: the camera's Man down configuration
through /cameras/{camera_id}/rules/man_down (test issue #602).

What these tests rely on, and where it comes from:

- The route, one man_down.json per camera beside its rule files, defaults in
  config/defaults/man_down.json and no keys in statistics.json: #551 and data
  model 01, section 5.
- The version rules of the rule routes: #524 (FR-117). Omitted means no
  check, null expects no saved file, a match saves, a mismatch gets 409
  {"error": "version_conflict", "current_version": ...}.
- 422 {"errors": [{"field", "message"}]}: data model 01, section 8.
- The field names, and a GET without a saved file answering the defaults with
  "saved": false and "version": null: data model 01, section 5 (#547, !333),
  whose names match CT5's #511 fixture. They are read from
  tests/data/samples_data/ct4/man_down_configuration.json, so a later change
  changes one file.
- The default values wait for the camera check (#606), so they
  are always read from config/defaults/man_down.json and never written here.
  G_max (max_gap_seconds) is a backend setting that never appears in the API.

46-221 checks the completed-track watcher, which works today. It runs without
xfail and guards the existing rules while Man down is added. Like the other
route tests, TestClient does not enter the database lifespan.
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
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct4/man_down_configuration.json").read_text()
)
CAMERAS = ROOT / "tests/data/samples_data/ct3/cameras"
RULES = json.loads((ROOT / "tests/data/samples_data/ct3/config/rules.json").read_text())
RULE_TYPES = ("wrong_direction", "forbidden_zone", "long_dwell")
DEFAULTS = ROOT / "config/defaults/man_down.json"
ROUTE = "/cameras/{}/rules/man_down"


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Cameras 1, 2 and 3 listed, nothing saved. Returns the client and the
    temporary data folder."""
    (tmp_path / "statistics").mkdir()
    (tmp_path / "baselines").mkdir()
    monkeypatch.setenv(
        "CAMERA_CONFIG",
        ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2, 3)),
    )
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, tmp_path
    client.close()


def defaults():
    """The default settings, as the defaults file states them today."""
    return {
        name: value["default"]
        for name, value in json.loads(DEFAULTS.read_text()).items()
        if name not in DATA["backend_only"]
    }


def saved_file(tmp_path, camera):
    return tmp_path / "rules" / "default" / str(camera) / "man_down.json"


def put(client, camera, settings, **version):
    """A Man down PUT; version=... adds the version field, None included."""
    return client.put(ROUTE.format(camera), json=settings | version)


def put_raw(client, camera, text):
    return client.put(
        ROUTE.format(camera),
        content=text,
        headers={"content-type": "application/json"},
    )


def with_literal(field, literal):
    """The valid body as JSON text, with one field replaced by a raw literal."""
    body = {**DATA["valid"], field: "__LITERAL__"}
    return json.dumps(body).replace('"__LITERAL__"', literal)


def settings_of(body):
    return {name: body[name] for name in DATA["settings"]}


def files(tmp_path):
    """Every file under the data folder, by path, with its bytes."""
    return {
        str(path.relative_to(tmp_path)): path.read_bytes()
        for path in sorted(tmp_path.rglob("*"))
        if path.is_file()
    }


def error_fields(response):
    assert response.status_code == 422, response.text
    errors = response.json()["errors"]
    for error in errors:
        assert isinstance(error["message"], str) and error["message"].strip()
    return {error["field"].removeprefix("body.") for error in errors}


@pytest.mark.issue(551)
def test_46_214_camera_without_saved_configuration_gets_the_defaults(api):
    client, tmp_path = api

    response = client.get(ROUTE.format(1))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["saved"] is False
    assert body["version"] is None
    assert settings_of(body) == defaults()
    for name in DATA["backend_only"]:
        assert name not in body
    assert not saved_file(tmp_path, 1).exists(), "a GET created the file"


@pytest.mark.issue(551)
def test_46_215_valid_save_is_kept_with_its_version(api):
    client, tmp_path = api
    for rule_type in RULE_TYPES:
        response = client.put(f"/cameras/1/rules/{rule_type}", json=RULES[rule_type])
        assert response.status_code == 200, response.text

    response = put(client, 1, DATA["valid"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["saved"] is True
    assert settings_of(body) == DATA["valid"]
    version = body["version"]
    assert isinstance(version, str) and version

    path = saved_file(tmp_path, 1)
    assert sorted(p.name for p in path.parent.iterdir()) == [
        "forbidden_zone.json",
        "long_dwell.json",
        "man_down.json",
        "wrong_direction.json",
    ]
    stored = json.loads(path.read_text())
    assert settings_of(stored) == DATA["valid"]
    assert stored["version"] == version
    for name in DATA["backend_only"]:
        assert name not in stored
    for statistics in tmp_path.rglob("statistics.json"):
        assert not set(json.loads(statistics.read_text())) & set(DATA["settings"])

    fresh = TestClient(create_app(), raise_server_exceptions=False)
    again = fresh.get(ROUTE.format(1)).json()
    fresh.close()
    assert again["saved"] is True
    assert again["version"] == version
    assert settings_of(again) == DATA["valid"]

    from company1.rules.config import ConfigurationStore

    assert settings_of(ConfigurationStore().get(1, "man_down")) == DATA["valid"]

    # the same values give the same version, other values another one
    assert put(client, 1, DATA["valid"]).json()["version"] == version
    changed = put(client, 1, DATA["changed"]).json()["version"]
    assert changed != version


@pytest.mark.issue(551)
def test_46_216_save_changes_only_that_cameras_man_down_file(api):
    client, tmp_path = api
    for camera in (1, 2):
        for rule_type in RULE_TYPES:
            response = client.put(
                f"/cameras/{camera}/rules/{rule_type}", json=RULES[rule_type]
            )
            assert response.status_code == 200, response.text
        assert put(client, camera, DATA["valid"]).status_code == 200
    before = files(tmp_path)

    response = put(client, 1, DATA["changed"])

    assert response.status_code == 200, response.text
    after = files(tmp_path)
    changed = {
        path
        for path in before.keys() | after.keys()
        if before.get(path) != after.get(path)
    }
    assert changed == {"rules/default/1/man_down.json"}
    assert settings_of(client.get(ROUTE.format(2)).json()) == DATA["valid"]


@pytest.mark.issue(551)
@pytest.mark.parametrize("literal", DATA["invalid_literals"])
@pytest.mark.parametrize("field", DATA["numeric"])
def test_46_217_invalid_value_is_rejected_for_its_field(api, field, literal):
    client, tmp_path = api
    assert put(client, 1, DATA["changed"]).status_code == 200
    before = files(tmp_path)
    saved = client.get(ROUTE.format(1)).json()

    response = put_raw(client, 1, with_literal(field, literal))

    assert field in error_fields(response)
    assert files(tmp_path) == before
    assert client.get(ROUTE.format(1)).json() == saved


@pytest.mark.issue(551)
@pytest.mark.parametrize("order", DATA["threshold_orders"], ids=lambda o: o["id"])
def test_46_218_lying_threshold_not_below_upright_names_both(api, order):
    client, tmp_path = api
    assert put(client, 1, DATA["changed"]).status_code == 200
    before = files(tmp_path)
    body = {**DATA["valid"], **{k: v for k, v in order.items() if k != "id"}}

    response = put(client, 1, body)

    assert {"upright_ratio_threshold", "lying_ratio_threshold"} <= error_fields(
        response
    )
    assert files(tmp_path) == before


@pytest.mark.issue(551)
def test_46_219_rejected_first_save_creates_nothing(api):
    client, tmp_path = api

    response = put_raw(client, 1, with_literal("lying_ratio_threshold", "0"))

    assert "lying_ratio_threshold" in error_fields(response)
    assert not saved_file(tmp_path, 1).exists()
    assert client.get(ROUTE.format(1)).json()["saved"] is False


def conflict(response, current):
    assert response.status_code == 409, response.text
    assert response.json() == {"error": "version_conflict", "current_version": current}


@pytest.mark.issue(551)
def test_46_220_saves_follow_the_rule_version_check(api):
    client, tmp_path = api
    path = saved_file(tmp_path, 1)

    # null expects no saved file
    first = put(client, 1, DATA["valid"], version=None)
    assert first.status_code == 200, first.text
    loaded = first.json()["version"]
    conflict(put(client, 1, DATA["changed"], version=None), loaded)

    # two saves from the same loaded version: one 200, one 409
    winner = put(client, 1, DATA["changed"], version=loaded)
    assert winner.status_code == 200, winner.text
    current = winner.json()["version"]
    kept = path.read_bytes()
    conflict(put(client, 1, DATA["valid"], version=loaded), current)
    assert path.read_bytes() == kept

    # omitted keeps the compatibility meaning: no check
    assert put(client, 1, DATA["valid"]).status_code == 200
    current = client.get(ROUTE.format(1)).json()["version"]

    # a stale save after a delete: 409 with no current version, nothing saved
    assert client.delete(ROUTE.format(1)).status_code == 204
    conflict(put(client, 1, DATA["changed"], version=current), None)
    assert not path.exists()
    body = client.get(ROUTE.format(1)).json()
    assert body["saved"] is False and body["version"] is None
    assert settings_of(body) == defaults()


@pytest.mark.issue(551)
def test_46_221_watcher_ignores_a_saved_man_down_file(tmp_path, monkeypatch):
    """Regression: the completed-track watcher gives the same rule events
    with an enabled man_down.json beside them, and no Man down event."""
    from company1.derivation import watch
    from company1.rules.config import ConfigurationStore

    integration = json.loads(
        (ROOT / "tests/data/samples_data/ct2/issue-283-integration.json").read_text()
    )
    record = integration["records"][0]
    camera = record["camera_id"]
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    store = ConfigurationStore()
    for rule_type, configuration in integration["initial_configurations"][
        str(camera)
    ].items():
        store.save(camera, rule_type, copy.deepcopy(configuration))
    records_dir = tmp_path / "records"
    hour = (
        records_dir
        / str(camera)
        / "track_completed"
        / f"v{record['schema_version']}"
        / "2026-10-06T09.jsonl"
    )
    hour.parent.mkdir(parents=True)
    hour.write_text(json.dumps(record) + "\n")

    def published(out):
        watch.step(records_dir, out, camera, store, log=lambda _: None)
        return {
            path.name: path.read_text()
            for path in sorted((out / "micro_event").iterdir())
        }

    without = published(tmp_path / "without")
    man_down = {"version": "md-regression", **DATA["saved_elsewhere"]}
    man_down["camera_id"] = camera
    target = tmp_path / "rules" / "default" / str(camera) / "man_down.json"
    target.write_text(json.dumps(man_down, indent=2) + "\n")
    with_man_down = published(tmp_path / "with")

    # Forbidden zone and Long dwell are evaluated on frames since #640 (46-449)
    assert "wrong_direction.rule.jsonl" in without
    assert "man_down.rule.jsonl" not in without
    assert with_man_down == without
    assert target.read_text() == json.dumps(man_down, indent=2) + "\n"
