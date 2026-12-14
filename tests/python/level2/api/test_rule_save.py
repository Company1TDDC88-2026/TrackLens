"""#183: the HTTP save contract uses the real per-camera/type file store.

#387 removes the old PUT /cameras/{camera_id}/rule, so these tests save through
PUT /cameras/{camera_id}/rules/wrong_direction (ADR 0016), whose answer carries
"warnings" (the 422 body is 42-137's subject). The route answers 404
for a camera not in CAMERA_CONFIG, so the test cameras are listed there.

The rule endpoint has no database dependency. TestClient deliberately does not
enter the application's database lifespan; request validation and storage run.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.issue(183), pytest.mark.issue(387)]
pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CASES = ROOT / "tests/data/samples_data/ct2/config/save-cases.json"
INVALID = ROOT / "tests/data/mocks_data/api/invalid-rules.json"
EXPECTED = ROOT / "tests/data/expected_results/rule-save.json"
CAMERAS = ",".join(
    str(ROOT / f"tests/data/samples_data/ct2/config/cameras/camera-{camera}.json")
    for camera in (98102, 98103)
)
URL = "/cameras/{}/rules/wrong_direction"


@pytest.fixture
def rule_api(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, tmp_path / "default", json.loads(CASES.read_text())
    client.close()


def save(client, rule):
    return client.put(
        URL.format(rule["camera_id"]),
        json={key: value for key, value in rule.items() if key != "camera_id"},
    )


def test_41_272_save_response_matches_file(rule_api):
    client, directory, cases = rule_api
    expected = json.loads(EXPECTED.read_text())
    for name in ("initial", "initial", "replacement"):
        response = save(client, cases[name])
        assert response.status_code == 200, response.text
        saved = {**cases[name], "version": expected[name]}
        assert response.json() == {**saved, "warnings": []}
        assert (
            json.loads(
                (
                    directory / str(saved["camera_id"]) / "wrong_direction.json"
                ).read_text()
            )
            == saved
        )
    assert expected["initial"] != expected["replacement"]


def test_41_273_save_replaces_only_selected_camera(rule_api, monkeypatch):
    client, directory, cases = rule_api
    for name in ("initial", "other_camera"):
        assert save(client, cases[name]).status_code == 200
    selected = directory / str(cases["initial"]["camera_id"]) / "wrong_direction.json"
    other = directory / str(cases["other_camera"]["camera_id"]) / "wrong_direction.json"
    previous, untouched = selected.read_bytes(), other.read_bytes()
    replace = Path.replace
    replacements = []

    def observe_replace(source, target):
        if Path(target) == selected:
            assert selected.read_bytes() == previous
            pending = json.loads(source.read_text())
            assert pending["source_cells"] == cases["replacement"]["source_cells"]
            replacements.append(target)
        return replace(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", observe_replace)
        assert save(client, cases["replacement"]).status_code == 200
    assert replacements == [selected]
    assert selected.read_bytes() != previous
    assert other.read_bytes() == untouched
    previous = selected.read_bytes()

    def refuse_replace(source, target):
        if Path(target) == selected:
            raise OSError("injected replacement failure")
        return replace(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", refuse_replace)
        assert save(client, cases["initial"]).status_code >= 500
    assert selected.read_bytes() == previous
    assert other.read_bytes() == untouched


@pytest.mark.parametrize(
    "case", json.loads(INVALID.read_text()), ids=lambda c: c["name"]
)
def test_41_274_invalid_save_preserves_rule(rule_api, case):
    client, directory, cases = rule_api
    rule = cases["initial"]
    assert save(client, rule).status_code == 200
    before = {
        p.relative_to(directory): p.read_bytes() for p in directory.rglob("*.json")
    }
    response = client.put(
        URL.format(rule["camera_id"]),
        content=case["body"],
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422, response.text
    assert {
        p.relative_to(directory): p.read_bytes() for p in directory.rglob("*.json")
    } == before


def test_41_275_api_saved_rule_survives_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    monkeypatch.setenv("CAMERA_CONFIG", CAMERAS)
    cases = json.loads(CASES.read_text())
    # The writer exits before the reader starts: no in-memory state can survive.
    writer = """
import json, sys
from fastapi.testclient import TestClient
from company1.api.app import create_app
client = TestClient(create_app())
for rule in json.load(sys.stdin):
    camera = rule.pop('camera_id')
    response = client.put(f'/cameras/{camera}/rules/wrong_direction', json=rule)
    assert response.status_code == 200, response.text
client.close()
"""
    reader = """
import json, sys
from company1.rules.config import ConfigurationStore
store = ConfigurationStore()
print(json.dumps([store.get(camera, "wrong_direction") for camera in json.load(sys.stdin)]))
"""
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src/main/python")}
    subprocess.run(
        [sys.executable, "-c", writer],
        input=json.dumps(
            [cases[n] for n in ("initial", "other_camera", "replacement")]
        ),
        text=True,
        capture_output=True,
        check=True,
        env=env,
        cwd=tmp_path,
    )
    rules = [cases[n] for n in ("replacement", "other_camera")]
    result = subprocess.run(
        [sys.executable, "-c", reader],
        input=json.dumps([r["camera_id"] for r in rules]),
        text=True,
        capture_output=True,
        check=True,
        env=env,
        cwd=tmp_path,
    )
    restored = json.loads(result.stdout)
    expected = json.loads(EXPECTED.read_text())
    assert restored == [
        {**rule, "version": expected[name]}
        for rule, name in zip(rules, ("replacement", "other_camera"))
    ]
