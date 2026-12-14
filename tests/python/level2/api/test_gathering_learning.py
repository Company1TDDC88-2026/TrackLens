"""#1014 versioned, per-camera Gathering learning settings."""

import json

import pytest
from tests.python.level2.api.test_gathering_settings import (
    CASES,
    EXPECTED,
    ROOT,
    SETTINGS,
    URL,
    files,
)
from tests.python.level2.api.test_gathering_settings import (
    gathering_settings_api as gathering_settings_api,
)
from tests.python.level2.api.test_gathering_settings import (
    protected_gathering_api as protected_gathering_api,
)

CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_learning.json").read_text()
)
pytestmark = pytest.mark.issue(1014)


class MissingLearningControl(AssertionError):
    """The implemented endpoint does not yet enforce a #1014 behavior."""


def require_learning(condition, message):
    if not condition:
        raise MissingLearningControl(message)


@pytest.mark.parametrize("legacy", [False, True], ids=["unsaved", "legacy"])
def test_48_ct4_13_learning_defaults_on_with_parameter_metadata(
    gathering_settings_api, legacy
):
    client, directory = gathering_settings_api
    if legacy:
        path = directory / "default" / str(EXPECTED["camera_id"]) / "gathering.json"
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                SETTINGS
                | {
                    "camera_id": EXPECTED["camera_id"],
                    "version": "pre-learning-flag",
                }
            )
        )
    before = files(directory)
    response = client.get(URL)
    assert response.status_code == 200, response.text
    state = response.json()
    metadata = state["parameters"].get("learning_enabled", {})
    require_learning(
        state.get("learning_enabled") is True
        and metadata.get("default") is True
        and metadata.get("label") == "Enable learning"
        and bool(metadata.get("help")),
        "GET must default learning to true and provide control metadata",
    )
    assert state["saved"] is legacy
    assert files(directory) == before


def save_frozen(client):
    response = client.put(URL, json=CASES["first_save"] | {"learning_enabled": False})
    require_learning(
        response.status_code == 200
        and response.json().get("learning_enabled") is False,
        "valid false should be accepted as an independent Gathering setting",
    )
    return response.json()


VALID_FLAG = object()


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(VALID_FLAG, id="valid-false"),
        *(
            pytest.param(value, id=name)
            for name, value in zip(
                ("null", "zero", "one", "string", "list", "object"),
                CASE["invalid_flags"],
                strict=True,
            )
        ),
    ],
)
def test_48_ct4_14_learning_flag_validation_and_versioned_save(
    protected_gathering_api, value
):
    client, directory = protected_gathering_api
    before = files(directory)
    if value is not VALID_FLAG:
        response = client.put(
            URL, json=CASES["first_save"] | {"learning_enabled": value}
        )
        assert response.status_code == 422, response.text
        assert any(
            error["field"] == "learning_enabled" for error in response.json()["errors"]
        )
        assert files(directory) == before
        return

    saved = save_frozen(client)
    state = client.get(URL).json()
    assert state["version"] == saved["version"]
    assert state["learning_enabled"] is False
    own = f"default/{EXPECTED['camera_id']}/gathering.json"
    after = files(directory)
    assert json.loads(after[own])["learning_enabled"] is False
    assert {name: value for name, value in after.items() if name != own} == before

    stale = client.put(URL, json=CASES["first_save"] | {"learning_enabled": True})
    assert stale.status_code == 409, stale.text
    assert stale.json()["current_version"] == saved["version"]
    assert files(directory) == after


@pytest.mark.parametrize("field,value", CASE["incompatible_changes"].items())
def test_48_ct4_15_frozen_camera_requires_reenabling_to_change_definition(
    protected_gathering_api, field, value
):
    client, directory = protected_gathering_api
    saved = save_frozen(client)
    request = CASES["first_save"] | {
        "version": saved["version"],
        "learning_enabled": False,
    }
    before = files(directory)
    rejected = client.put(URL, json=request | {field: value})
    require_learning(
        rejected.status_code == 422 and "enable learning" in rejected.text.lower(),
        f"changing {field} while learning is frozen must explain how to unlock it",
    )
    assert files(directory) == before

    sensitivity = client.put(
        URL,
        json=request
        | {
            "sensitivity_level": "custom",
            "gathering_percentile": CASE["compatible_percentile"],
        },
    )
    assert sensitivity.status_code == 200, sensitivity.text
    assert sensitivity.json()["learning_enabled"] is False
    assert sensitivity.json()["gathering_percentile"] == CASE["compatible_percentile"]

    resumed = client.put(
        URL,
        json=request
        | {
            "version": sensitivity.json()["version"],
            field: value,
            "learning_enabled": True,
        },
    )
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["learning_enabled"] is True
    assert client.get(URL).json()[field] == value
