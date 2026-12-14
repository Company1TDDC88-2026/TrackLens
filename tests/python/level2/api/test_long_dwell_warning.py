"""#287: real save/read handlers and the structured 600-second warning."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]


class RuleContractNotImplemented(AssertionError):
    """An explicit ADR 0016 contract is not implemented yet (TDD red)."""


@pytest.fixture
def adr_api(tmp_path, monkeypatch):
    """Call the declared routes through the real application before implementation."""
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("RECORDS_DIR", str(tmp_path / "records"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv(
        "CAMERA_CONFIG",
        ",".join(
            str(ROOT / f"tests/data/samples_data/ct2/issue-287-camera-{camera}.json")
            for camera in (1, 2)
        ),
    )
    app = create_app()
    # These routes need no database. Do not enter the database lifespan.
    with_client = TestClient(app)
    try:
        yield with_client, tmp_path / "rules" / "default"
    finally:
        with_client.close()


def save(client, camera, rule_type, configuration):
    response = client.put(f"/cameras/{camera}/rules/{rule_type}", json=configuration)
    if response.status_code == 404:
        raise RuleContractNotImplemented(
            f"ADR 0016 PUT /cameras/{camera}/rules/{rule_type}: HTTP 404"
        )

    assert 200 <= response.status_code < 300, response.text
    saved = response.json()
    assert saved["camera_id"] == camera
    assert all(saved[key] == value for key, value in configuration.items())
    assert isinstance(saved["version"], str) and saved["version"]
    return saved


def file_bytes(directory):
    return {
        str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*.json")
    }


DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct2/issue-287-configurations.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/issue-287.json").read_text()
)["expected"]


def assert_readback(client, saved):
    response = client.get("/cameras/1/rules/long_dwell")
    assert 200 <= response.status_code < 300, response.text
    assert all(
        response.json()[key] == saved[key]
        for key in ("camera_id", "max_seconds", "version")
    )


def assert_warnings(saved, empty):
    warnings = saved["warnings"]
    assert isinstance(warnings, list)
    assert all(isinstance(warning, str) and warning.strip() for warning in warnings)
    assert (warnings == []) == empty


@pytest.mark.issue(287)
def test_42_70_below_maximum_saves_without_split_warning(adr_api):
    client, _ = adr_api
    for configuration, empty in zip(
        DATA["warning_sequence"], EXPECTED["warning_sequence"]["warnings_empty"]
    ):
        saved = save(client, 1, "long_dwell", configuration)
        assert_warnings(saved, empty)
        assert_readback(client, saved)


@pytest.mark.issue(287)
def test_42_71_maximum_saves_with_split_warning(adr_api):
    client, _ = adr_api
    saved = save(client, 1, "long_dwell", DATA["warning_sequence"][1])
    assert_warnings(saved, False)
    text = " ".join(saved["warnings"]).lower()
    # Check meaning without pinning the ADR's illustrative English sentence.
    assert "split" in text and ("10 minute" in text or "600" in text)
    assert "limit" in text and "never" in text and "exceed" in text
    assert_readback(client, saved)


@pytest.mark.issue(287)
def test_42_72_above_maximum_rejected_without_change(adr_api):
    client, directory = adr_api
    for camera, rules in DATA["initial_configurations"].items():
        for rule_type, configuration in rules.items():
            save(client, int(camera), rule_type, configuration)
    saved = save(client, 1, "long_dwell", DATA["rejected_then_valid_sequence"][0])
    before = file_bytes(directory)
    response = client.put(
        "/cameras/1/rules/long_dwell", json=DATA["rejected_then_valid_sequence"][1]
    )
    assert (
        response.status_code
        == EXPECTED["rejected_then_valid_sequence"]["second_status"]
    ), response.text
    assert response.json().get("detail", response.json().get("errors"))
    assert file_bytes(directory) == before
    assert_readback(client, saved)
    for configuration, empty in zip(
        DATA["rejected_then_valid_sequence"][2:],
        EXPECTED["rejected_then_valid_sequence"]["valid_save_warnings_empty"][1:],
    ):
        valid = save(client, 1, "long_dwell", configuration)
        assert_warnings(valid, empty)
        assert_readback(client, valid)
