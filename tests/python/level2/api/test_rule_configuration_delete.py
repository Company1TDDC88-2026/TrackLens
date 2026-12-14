"""#281: delete through real handlers; statuses pending CT1 are not pinned."""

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
            str(ROOT / f"tests/data/samples_data/ct2/issue-281-camera-{camera}.json")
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
    (ROOT / "tests/data/samples_data/ct2/issue-281-integration.json").read_text()
)


@pytest.mark.issue(281)
@pytest.mark.parametrize("rule_type", DATA["delete_types"])
def test_42_48_delete_only_removes_selected_rule(adr_api, rule_type):
    from company1.rules.config import ConfigurationStore

    client, directory = adr_api
    for camera, rules in DATA["initial_configurations"].items():
        for kind, configuration in rules.items():
            save(client, int(camera), kind, configuration)
    before = file_bytes(directory)
    response = client.delete(f"/cameras/1/rules/{rule_type}")
    assert 200 <= response.status_code < 300, response.text
    store = ConfigurationStore()
    assert store.get(1, rule_type) is None
    selected = f"1/{rule_type}.json"
    assert selected in before
    assert file_bytes(directory) == {
        key: value for key, value in before.items() if key != selected
    }
    for camera, rules in DATA["initial_configurations"].items():
        for kind, configuration in rules.items():
            if (camera, kind) != ("1", rule_type):
                response = client.get(f"/cameras/{camera}/rules/{kind}")
                assert 200 <= response.status_code < 300, response.text
                assert all(
                    response.json()[key] == value
                    for key, value in configuration.items()
                )
    # Missing GET, repeated DELETE and unknown-type statuses remain CT1 decisions.
