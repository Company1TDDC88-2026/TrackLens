"""#279: field-related 422 responses preserve previously saved files."""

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
            str(ROOT / f"tests/data/samples_data/ct2/issue-279-camera-{camera}.json")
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
    (ROOT / "tests/data/samples_data/ct2/issue-279-configurations.json").read_text()
)


@pytest.mark.issue(279)
@pytest.mark.parametrize(
    "rule_type,index",
    [("wrong_direction", i) for i in range(3)] + [("long_dwell", i) for i in range(8)],
)
def test_42_73_invalid_save_names_the_invalid_input(adr_api, rule_type, index):
    client, directory = adr_api
    for camera, rules in DATA["initial_configurations"].items():
        for kind, configuration in rules.items():
            save(client, int(camera), kind, configuration)
    invalid = DATA[f"invalid_{rule_type}"][index]
    if rule_type == "wrong_direction":
        invalid = {**DATA["initial_configurations"]["1"][rule_type], **invalid}
    before = file_bytes(directory)
    response = client.put(f"/cameras/1/rules/{rule_type}", json=invalid)
    assert response.status_code == 422, response.text
    error = response.json()
    # Accept either of the error envelopes explicitly left open for CT1.
    detail = error.get("detail", error.get("errors"))
    assert detail
    explanation = json.dumps(detail).lower()
    fields = (
        ("max_seconds",)
        if rule_type == "long_dwell"
        else ("source", "destination", "cell")
    )
    assert any(field in explanation for field in fields), explanation
    assert file_bytes(directory) == before
