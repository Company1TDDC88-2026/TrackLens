"""#883 / FR-239, FR-241, FR-242, FR-282: Gathering's real GET/PUT and store.

TestClient stays outside the database lifespan, as in test_rule_routes.py.
The expected defaults are pinned to #883's agreed response, independently of
the production defaults delivered by #882. The PUT contract requires !582;
this test change is verified on that implementation together with current main.
"""

import json
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.rules.config import ConfigurationStore, load_defaults  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct4/gathering_settings_unsaved.json"
    ).read_text()
)
DEFAULTS = json.loads(
    (ROOT / "tests/data/expected_results/ct4/gathering_defaults.json").read_text()
)
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_settings_api.json").read_text()
)
STORE_CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_configuration.json").read_text()
)
SETTINGS = {name: entry["default"] for name, entry in DEFAULTS["settings"].items()}
URL = f"/cameras/{EXPECTED['camera_id']}/rules/gathering"


def files(directory):
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def assert_saved(client, directory, response, settings, level):
    """The effective settings agree in PUT, the following GET and the real file."""
    assert response.status_code == 200, response.text
    body = response.json()
    assert {name: body[name] for name in settings} == settings
    assert body["camera_id"] == EXPECTED["camera_id"]
    assert body["saved"] is True
    assert body["sensitivity_level"] == level
    assert isinstance(body["version"], str) and body["version"]
    assert body["warnings"] == []
    assert client.get(URL).json() == {
        name: value for name, value in body.items() if name != "warnings"
    }
    path = directory / "default" / str(EXPECTED["camera_id"]) / "gathering.json"
    assert json.loads(path.read_text()) == {
        "camera_id": EXPECTED["camera_id"],
        "version": body["version"],
        **settings,
    }


def assert_other_files_unchanged(directory, before):
    own = f"default/{EXPECTED['camera_id']}/gathering.json"
    assert {name: data for name, data in files(directory).items() if name != own} == {
        name: data for name, data in before.items() if name != own
    }


@pytest.fixture
def gathering_settings_api(tmp_path, monkeypatch):
    """A listed fictional camera with no saved rules in its isolated store."""
    directory = tmp_path / "rules"
    monkeypatch.setenv("RULES_DIR", str(directory))
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv(
        "CAMERA_CONFIG", str(ROOT / "tests/data/samples_data/ct1/config/camera.json")
    )
    client = TestClient(create_app())
    yield client, directory
    client.close()


@pytest.fixture
def protected_gathering_api(gathering_settings_api):
    """Other event, statistics, camera and namespace files must survive every PUT."""
    client, directory = gathering_settings_api
    store = ConfigurationStore()
    store.save(STORE_CASES["other_camera"], "gathering", SETTINGS)
    store.save(EXPECTED["camera_id"], "long_dwell", STORE_CASES["other_configuration"])
    statistics = load_defaults("statistics")["settings"]
    store.save(
        EXPECTED["camera_id"],
        "statistics",
        {k: v["default"] for k, v in statistics.items()},
    )
    ConfigurationStore(STORE_CASES["other_namespace"]).save(
        EXPECTED["camera_id"], "gathering", SETTINGS
    )
    return client, directory


@pytest.mark.issue(883)
def test_47_ct4_3_unsaved_gathering_returns_defaults_without_creating_files(
    gathering_settings_api,
):
    client, directory = gathering_settings_api
    assert not any(path.is_file() for path in directory.rglob("*"))

    response = client.get(URL)

    assert response.status_code == 200, response.text
    body = response.json()
    assert {name: body[name] for name in EXPECTED} == EXPECTED
    assert body["version"] is None
    assert body["saved"] is False
    assert body["enabled"] is False
    assert not any(path.is_file() for path in directory.rglob("*"))


@pytest.mark.issue(883)
@pytest.mark.parametrize("level,percentile", DEFAULTS["levels"].items())
@pytest.mark.parametrize("sent_percentile", CASES["named_percentiles"])
def test_47_ct4_114_named_gathering_level_replaces_sent_percentile(
    protected_gathering_api, level, percentile, sent_percentile
):
    client, directory = protected_gathering_api
    before = files(directory)
    body = CASES["first_save"] | {
        "sensitivity_level": level,
        "gathering_percentile": sent_percentile,
    }

    response = client.put(URL, json=body)

    assert_saved(
        client,
        directory,
        response,
        SETTINGS | {"gathering_percentile": percentile},
        level,
    )
    assert_other_files_unchanged(directory, before)


@pytest.mark.issue(883)
@pytest.mark.parametrize("case", CASES["custom_cases"], ids=lambda case: case["id"])
def test_47_ct4_115_custom_gathering_percentile_is_saved_or_rejected(
    protected_gathering_api, case
):
    client, directory = protected_gathering_api
    first = client.put(URL, json=CASES["first_save"])
    assert_saved(client, directory, first, SETTINGS, "rare")
    loaded = client.get(URL).json()
    before = files(directory)
    body = CASES["first_save"] | {
        "version": loaded["version"],
        "sensitivity_level": "custom",
        "gathering_percentile": case["value"],
    }

    response = client.put(URL, json=body)

    assert response.status_code == case["status"], response.text
    if case["status"] == 200:
        assert_saved(
            client,
            directory,
            response,
            SETTINGS | {"gathering_percentile": case["value"]},
            case["level"],
        )
        assert_other_files_unchanged(directory, before)
    else:
        assert [error["field"] for error in response.json()["errors"]] == [
            "gathering_percentile"
        ]
        assert files(directory) == before
        assert client.get(URL).json() == loaded


@pytest.mark.issue(883)
@pytest.mark.parametrize("state", CASES["file_states"])
def test_47_ct4_116_missing_gathering_version_is_422_without_writes(
    protected_gathering_api, state
):
    client, directory = protected_gathering_api
    if state == "saved":
        first = client.put(URL, json=CASES["first_save"])
        assert_saved(client, directory, first, SETTINGS, "rare")
    loaded = client.get(URL).json()
    before = files(directory)
    body = {
        name: value for name, value in CASES["first_save"].items() if name != "version"
    } | STORE_CASES["replacement"]

    response = client.put(URL, json=body)

    assert response.status_code == 422, response.text
    assert [error["field"] for error in response.json()["errors"]] == ["version"]
    assert files(directory) == before
    assert client.get(URL).json() == loaded


@pytest.mark.issue(883)
@pytest.mark.parametrize("stale", CASES["stale_versions"])
def test_47_ct4_117_stale_gathering_version_is_409_without_writes(
    protected_gathering_api, stale
):
    client, directory = protected_gathering_api
    first = client.put(URL, json=CASES["first_save"])
    assert_saved(client, directory, first, SETTINGS, "rare")
    loaded = client.get(URL).json()
    replacement = (
        CASES["first_save"]
        | STORE_CASES["replacement"]
        | {"version": loaded["version"]}
    )
    second = client.put(URL, json=replacement)
    assert_saved(
        client, directory, second, SETTINGS | STORE_CASES["replacement"], "rare"
    )
    current = client.get(URL).json()
    assert current["version"] != loaded["version"]
    before = files(directory)
    body = CASES["first_save"] | {
        "version": loaded["version"] if stale == "previously-loaded" else None
    }

    response = client.put(URL, json=body)

    assert response.status_code == 409, response.text
    assert response.json() == {
        "error": "version_conflict",
        "current_version": current["version"],
    }
    assert files(directory) == before
    assert client.get(URL).json() == current


@pytest.mark.issue(1005)
def test_48_ct4_1_gathering_metadata_has_operator_copy(gathering_settings_api):
    client, _ = gathering_settings_api
    expected = json.loads(
        (ROOT / "tests/data/mocks_data/ui/gathering-usability.json").read_text()
    )
    response = client.get(URL)
    if response.status_code != 200:
        pytest.fail(f"Gathering settings GET failed: {response.text}")
    parameters = response.json()["parameters"]

    assert (
        parameters["enabled"]["label"],
        parameters["gathering_percentile"]["help"],
    ) == (expected["activation_label"], expected["sensitivity_help"])
