"""#1169, FR-198/201: GET /cameras/{id}/baselines reports Camera
obstruction's input and baseline readiness. 48-CT5-42 and 48-CT5-43 (test
issue #1176).

Test contract, derived from #1169, FR-201 (#743), FR-205 (#747) and the
route's other frame baselines (Dead Zone, #1077), with the copy of
tests/python/level1/ct5/test_ct5_obstruction_baseline.py. The developer of
#1169 may revise it:

The route adds one entry with feature "activity_count" and input "frame"
when <BASELINE_DIR>/<camera_id>/camera_obstruction/ holds the camera's copy,
read on every request. It holds the copy's baseline_id, timezone,
window_seconds and input_readiness, counts_by_hour (the copy's
sample_counts), hour_of_day (the current local hour in the copy's
timezone), and n, expected and readiness of that hour. Other fields, such
as detector_enabled, n_min and a_min from #1170's saved settings, may be
present and are not checked. Without a copy there is no entry, and one
camera's copy never changes another camera's entry.

The copies come from the level 2 runtime test's run of the two_cameras
case (cameras 1 and 2 of CT1's camera configs); the API lists cameras 1 and
2 of CT3's camera configs.
"""

import shutil
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from tests.python.level1.ct5.test_ct5_obstruction_baseline import (
    DATA,
    EXPECTED,
    INSUFFICIENT,
    NAME,
    per_hour,
)
from tests.python.level2.ct5.test_ct5_obstruction_baseline_runtime import Runs

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CT3 = ROOT / "tests/data/samples_data/ct3"
CASE = "two_cameras"
TIMEZONE = DATA["settings"]["timezone"]

pytestmark = [
    pytest.mark.issue(1169),
]


@pytest.fixture
def api(tmp_path, monkeypatch):
    """The two_cameras copies under BASELINE_DIR and a client for cameras 1
    and 2. Returns the client and the runs."""
    runs = Runs(tmp_path / "run", monkeypatch, CASE).run()
    cameras = CT3 / "cameras"
    monkeypatch.setenv(
        "CAMERA_CONFIG", ",".join(str(cameras / f"camera_{n}.json") for n in (1, 2))
    )
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, runs
    client.close()


def entries(client, camera_id):
    """The camera's activity_count entries and the local hours around the
    request in the expected timezone."""
    zone = ZoneInfo(TIMEZONE)
    before = datetime.now(UTC).astimezone(zone).hour
    response = client.get(f"/cameras/{camera_id}/baselines")
    after = datetime.now(UTC).astimezone(zone).hour
    assert response.status_code == 200, response.text
    found = [
        entry
        for entry in response.json()["baselines"]
        if entry.get("feature") == EXPECTED["feature"]
    ]
    return found, {before, after}


def check_entry(entry, copy, spec, hours):
    counts, readiness = per_hour(spec)
    assert entry["input"] == EXPECTED["input"]
    assert entry["baseline_id"] == copy["baseline_id"]
    assert entry["timezone"] == TIMEZONE
    assert entry["window_seconds"] == copy["window_seconds"]
    assert entry["input_readiness"] == spec["input_readiness"]
    assert entry["counts_by_hour"] == counts
    hour = entry["hour_of_day"]
    assert hour in hours
    assert entry["n"] == counts[hour]
    assert entry["readiness"] == readiness[hour]
    if readiness[hour] != INSUFFICIENT:
        assert entry["expected"] == spec["expected"][str(hour)]


def test_48_ct5_42_baselines_route_exposes_input_and_baseline_readiness(api):
    client, runs = api
    found, hours = entries(client, 1)
    assert len(found) == 1, found
    check_entry(found[0], runs.copy(1), EXPECTED["copies"][CASE]["1"], hours)


def test_48_ct5_43_baselines_route_isolates_cameras_and_omits_without_copy(api):
    client, runs = api
    found, hours = entries(client, 2)
    assert len(found) == 1, found
    check_entry(found[0], runs.copy(2), EXPECTED["copies"][CASE]["2"], hours)

    shutil.rmtree(runs.baselines / "2" / NAME)
    found, _ = entries(client, 2)
    assert found == []
    found, hours = entries(client, 1)
    assert len(found) == 1, found
    check_entry(found[0], runs.copy(1), EXPECTED["copies"][CASE]["1"], hours)
