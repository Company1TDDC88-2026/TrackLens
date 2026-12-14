"""Tests for #527 CT3-FR083-01: GET /cameras/{camera_id}/baselines (FR-083).

US-014 Brief Test 16, and the route's other criteria in #527. The route lists
the baselines a camera's statistical run uses now, one entry per feature,
direction first, in the shape decided on 8 Nov and sent to CT5.

- 46-54 (Test 16): camera 1 has a learned direction baseline and a built dwell
  baseline. Both are listed with feature, baseline id, sample count, build
  time, data period and learned or built.
- 46-55 (Test 16): an unknown camera gets 404 {"error": "unknown_camera",
  "camera_id": 7}.
- 46-56: a camera with no baselines gets "baselines": [], not 404.
- 46-57: a baseline file that can't be read leaves out its entry and is logged.

The baselines in tests/data/samples_data/ct3/baselines/1 were built with the
baseline command from the ct3 simulation records. The run has not read a record
yet, so there is no history.json, and the route reads the current
direction.json and track_duration_s.hourly.json (#527). The direction baseline
is made to look learned: its manifest has "source": "learned" and the learning
window as window_start and window_end, and its built_at is a record time. The
learning rebuild (#528) decides those manifest keys; the test follows them if
they are named differently. Times are compared as instants, so 07:59:50Z and
07:59:50.000000Z are the same.
"""

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CT3 = ROOT / "tests/data/samples_data/ct3"
BASELINES = CT3 / "baselines/1"
CAMERAS = CT3 / "cameras"
SETTINGS = json.loads((CT3 / "config/statistics/1.json").read_text())
FIELDS = {
    "feature",
    "detector_enabled",
    "baseline_id",
    "source",
    "n",
    "active",
    "built_at",
    "data_from",
    "data_to",
}


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Cameras 1 and 2 listed; camera 1 has saved settings and both
    baselines, camera 2 has neither. Returns the client and BASELINE_DIR."""
    baselines = tmp_path / "baselines"
    shutil.copytree(BASELINES, baselines / "1")
    statistics = tmp_path / "statistics"
    statistics.mkdir()
    (statistics / "1.json").write_text(json.dumps(SETTINGS))
    monkeypatch.setenv(
        "CAMERA_CONFIG", ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2))
    )
    monkeypatch.setenv("BASELINE_DIR", str(baselines))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(statistics))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, baselines
    client.close()


def read(name):
    return json.loads((BASELINES / name).read_text())


def instant(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


@pytest.mark.issue(527)
def test_46_54_camera_lists_its_learned_direction_and_built_dwell_baseline(api):
    client, _ = api
    direction, direction_manifest = (
        read("direction.json"),
        read("direction.manifest.json"),
    )
    dwell = read("track_duration_s.hourly.json")

    response = client.get("/cameras/1/baselines")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["camera_id"] == 1
    assert body["learning_enabled"] is SETTINGS["learning_enabled"]
    assert body["n_min"] == SETTINGS["n_min"]
    assert [entry["feature"] for entry in body["baselines"]] == ["direction", "dwell"]
    first, second = body["baselines"]

    assert set(first) == FIELDS
    assert first["detector_enabled"] is SETTINGS["direction_enabled"]
    assert first["baseline_id"] == direction["id"]
    assert first["source"] == "learned"
    assert first["n"] == direction["n"]
    assert first["active"] is (direction["n"] >= SETTINGS["n_min"])
    assert instant(first["built_at"]) == instant(direction["built_at"])
    assert instant(first["data_from"]) == instant(direction_manifest["window_start"])
    assert instant(first["data_to"]) == instant(direction_manifest["window_end"])

    assert set(second) == FIELDS | {"counts_by_hour"}
    assert second["detector_enabled"] is SETTINGS["dwell_enabled"]
    assert second["baseline_id"] == dwell["id"]
    assert second["source"] == "built"
    assert second["n"] == dwell["n"]
    assert second["active"] is (dwell["n"] >= SETTINGS["n_min"])
    assert instant(second["built_at"]) == instant(dwell["built_at"])
    assert instant(second["data_from"]) == instant(dwell["period_start"])
    assert instant(second["data_to"]) == instant(dwell["period_end"])
    assert second["counts_by_hour"] == dwell["counts"]


@pytest.mark.issue(527)
def test_46_55_unknown_camera_gets_404(api):
    client, _ = api

    response = client.get("/cameras/7/baselines")

    assert response.status_code == 404, response.text
    assert response.json() == {"error": "unknown_camera", "camera_id": 7}


@pytest.mark.issue(527)
def test_46_56_camera_without_baselines_gets_an_empty_list(api):
    client, _ = api

    response = client.get("/cameras/2/baselines")

    assert response.status_code == 200, response.text
    assert response.json()["camera_id"] == 2
    assert response.json()["baselines"] == []


@pytest.mark.issue(527)
def test_46_57_unreadable_baseline_is_left_out_and_logged(api, caplog):
    client, baselines = api
    broken = baselines / "1/track_duration_s.hourly.json"
    broken.write_text("{not json")

    with caplog.at_level(logging.WARNING):
        response = client.get("/cameras/1/baselines")

    assert response.status_code == 200, response.text
    assert [entry["feature"] for entry in response.json()["baselines"]] == ["direction"]
    assert any(
        record.levelno >= logging.WARNING and broken.name in record.getMessage()
        for record in caplog.records
    ), caplog.text
