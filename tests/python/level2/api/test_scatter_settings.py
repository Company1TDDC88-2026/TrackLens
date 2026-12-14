"""#1142 / FR-317, FR-319–322: real Scatter settings routes and file writes."""

import json

import pytest
from tests.python.ct4_scatter_support import (
    CAMERA,
    DATA,
    OTHER_CAMERA,
    SETTINGS,
    SETTINGS_CASES,
    SETTINGS_SPEC,
    TYPE,
    MissingScatter,
    files,
)

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.rules.config import ConfigurationStore  # noqa: E402

URL = f"/cameras/{CAMERA}/rules/{TYPE}"
pytestmark = pytest.mark.issue(1142)


@pytest.fixture
def scatter_api(tmp_path, monkeypatch):
    cameras = DATA / "samples_data/ct1/config"
    monkeypatch.setenv(
        "CAMERA_CONFIG", f"{cameras / 'camera.json'},{cameras / 'camera_2.json'}"
    )
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    store.save(CAMERA, "long_dwell", {"max_seconds": 120})
    client = TestClient(create_app())
    assert client.get(f"/cameras/{CAMERA}/rules/long_dwell").status_code == 200
    yield client, store
    client.close()


def get_scatter(client, camera=CAMERA):
    response = client.get(f"/cameras/{camera}/rules/{TYPE}")
    if (
        response.status_code == 404
        and response.json().get("error") == "unknown_rule_type"
    ):
        raise MissingScatter(f"GET {URL} returned unknown_rule_type (#1142)")
    assert response.status_code == 200, response.text
    return response.json()


def put(client, values, version):
    return client.put(URL, json=values | {"version": version})


def assert_settings(body, settings):
    assert {name: body[name] for name in SETTINGS} == settings
    assert "t_sync" not in body


def test_48_ct4_58_defaults_and_versioned_round_trip(scatter_api):
    client, store = scatter_api
    before = files(store.dir)
    initial = get_scatter(client)
    assert_settings(initial, SETTINGS)
    assert initial["camera_id"] == CAMERA
    assert initial["saved"] is False and initial["version"] is None
    parameters = initial["parameters"]
    assert "t_sync" not in parameters
    for name, spec in SETTINGS_SPEC["settings"].items():
        # The sensitivity selector can be represented by the Gathering levels table.
        if name == "sensitivity_level" and name not in parameters:
            continue
        entry = parameters[name]
        assert entry["default"] == spec["default"], name
        assert entry["label"].strip() and entry["help"].strip(), name
        if "allowed" in spec:
            assert {key: entry[key] for key in spec["allowed"]} == spec["allowed"], name
            assert entry["unit"].strip(), name
            for key, value in spec["recommended"].items():
                assert entry.get(f"recommended_{key}", entry.get(key)) == value, name
    assert {
        entry["level"]: entry["scatter_percentile"]
        for entry in initial["levels"]
        if entry["level"] != "custom"
    } == SETTINGS_SPEC["levels"]
    assert before == files(store.dir), "GET created a rule file"

    assert get_scatter(client, OTHER_CAMERA)["saved"] is False
    store.save(OTHER_CAMERA, TYPE, SETTINGS | {"r_origin": 0.2})
    protected = files(store.dir)
    updated = SETTINGS | SETTINGS_CASES["replacement"]
    result = put(client, updated, initial["version"])
    assert result.status_code == 200, result.text
    saved = get_scatter(client)
    assert saved["saved"] is True and saved["version"]
    assert result.json()["version"] == saved["version"]
    assert_settings(saved, updated)
    assert_settings(store.get(CAMERA, TYPE), updated)
    after = files(store.dir)
    assert after.keys() - protected.keys() == {f"{CAMERA}/{TYPE}.json"}
    assert {path: after[path] for path in protected} == protected


@pytest.mark.parametrize(
    "case", SETTINGS_CASES["invalid_put"], ids=lambda case: case["id"]
)
@pytest.mark.parametrize("already_saved", [False, True])
def test_48_ct4_59_invalid_disabled_update_is_atomic(scatter_api, case, already_saved):
    client, store = scatter_api
    initial = get_scatter(client)
    if already_saved:
        result = put(client, SETTINGS, initial["version"])
        assert result.status_code == 200, result.text
        initial = get_scatter(client)
    before = files(store.dir)
    body = SETTINGS | {"version": initial["version"]} | case.get("values", {})
    for field in case.get("remove", []):
        del body[field]
    if "raw" in case:
        # Typical HTTP clients reject non-finite JSON before it reaches FastAPI.
        body["speed_floor"] = case["raw"]
        response = client.put(
            URL,
            content=json.dumps(body).replace(f'"{case["raw"]}"', case["raw"]),
            headers={"Content-Type": "application/json"},
        )
    else:
        response = client.put(URL, json=body)
    assert response.status_code == 422, response.text
    errors = {error["field"]: error for error in response.json()["errors"]}
    assert set(errors) == set(case["errors"])
    for field, error in errors.items():
        assert error["message"].strip(), field
        if field in {
            "r_origin",
            "t_window",
            "speed_floor",
            "n_min_scatter",
            "n_min_baseline",
            "learning_window_days",
        }:
            bounds = SETTINGS_SPEC["settings"][field]["allowed"]
            if "allowed" in error:
                assert error["allowed"] == bounds
            else:
                assert all(
                    str(value) in error["message"] for value in bounds.values()
                ), field
    assert files(store.dir) == before
    assert get_scatter(client) == initial


def test_48_ct4_60_stale_version_preserves_winning_save(scatter_api):
    client, store = scatter_api
    empty = get_scatter(client)
    first = put(client, SETTINGS, empty["version"])
    assert first.status_code == 200, first.text
    with TestClient(create_app(), raise_server_exceptions=True) as other_client:
        stale = get_scatter(other_client)["version"]
        assert stale == get_scatter(client)["version"]
        winner = put(client, SETTINGS | SETTINGS_CASES["replacement"], stale)
        assert winner.status_code == 200, winner.text
        saved = get_scatter(client)
        assert saved["version"] != stale
        before = files(store.dir)
        loser = put(other_client, SETTINGS | {"speed_floor": 0.5}, stale)
    assert loser.status_code == 409, loser.text
    assert loser.json()["current_version"] == saved["version"]
    assert files(store.dir) == before
    assert get_scatter(client) == saved


@pytest.mark.parametrize(
    "level,submitted,expected",
    [(name, 0.123, rank) for name, rank in SETTINGS_SPEC["levels"].items()]
    + [
        ("custom", v, v if valid else None)
        for v, valid in SETTINGS_CASES["custom_percentile_cases"]
    ],
)
def test_48_ct4_61_named_and_custom_percentiles(
    scatter_api, level, submitted, expected
):
    client, store = scatter_api
    initial = get_scatter(client)
    before = files(store.dir)
    response = put(
        client,
        SETTINGS | {"sensitivity_level": level, "scatter_percentile": submitted},
        initial["version"],
    )
    if expected is None:
        assert response.status_code == 422, response.text
        assert {error["field"] for error in response.json()["errors"]} == {
            "scatter_percentile"
        }
        assert files(store.dir) == before
    else:
        assert response.status_code == 200, response.text
        assert get_scatter(client)["sensitivity_level"] == level
        assert get_scatter(client)["scatter_percentile"] == expected
