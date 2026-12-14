"""#930, FR-189: GET /cameras/{id}/baselines reports High speed readiness.

Test contract (test issue #966), derived from #930, FR-189 (#731), data model
02 section 2.10 (#527), #917 and #928; the developer of #930 may revise it:

The route adds, after direction and dwell, an entry with feature
"high_speed" when <BASELINE_DIR>/<camera_id>/high_speed/ holds the camera's
#928 baseline (one file here; which of several is used is not pinned). It
holds baseline_id, the baseline's timezone, n_min from the camera's
high_speed.json through ConfigurationStore, or the High speed defaults
before a save (never statistics.json), and classes {Vehicle, Human:
{statistical_enabled, sample_counts[24], active[24]}} with active =
sample_counts >= n_min, read on every request, so a saved n_min changes it
without a rebuild. The other entry fields of section 2.10 may be present.
The top-level n_min, the direction and dwell entries and rule High speed
(GET /cameras/{id}/rules/high_speed) are unchanged. Without a readable High
speed baseline there is no entry (an unreadable file is logged). The route
creates or changes no file. Suppression and compatibility are #902's.
"""

import importlib
import importlib.util
import json
import logging
import shutil
from pathlib import Path

import pytest
from tests.python.ct5_support import READINESS, readiness_baseline

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.rules.config import ConfigurationStore  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CT3 = ROOT / "tests/data/samples_data/ct3"
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_readiness.json").read_text()
)
CAMERA = READINESS["camera_id"]
OTHER = READINESS["other_camera_id"]
FEATURE = EXPECTED["feature"]
MODULE = "company1.statistics.high_speed"


class MissingHighSpeedReadiness(AssertionError):
    """The #930 readiness, which the route reports, is not implemented."""


def required():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingHighSpeedReadiness(f"#930 requires {MODULE}.high_speed_readiness")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "high_speed_readiness"):
        raise MissingHighSpeedReadiness(f"#930 requires {MODULE}.high_speed_readiness")


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Cameras 1 and 2 of CT3's configs, empty BASELINE_DIR, RULES_DIR and
    DETECTOR_CONFIG_DIR. Returns the client and tmp_path."""
    required()
    cameras = CT3 / "cameras"
    monkeypatch.setenv(
        "CAMERA_CONFIG", ",".join(str(cameras / f"camera_{n}.json") for n in (1, 2))
    )
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, tmp_path
    client.close()


def place(tmp_path, camera):
    built = readiness_baseline(camera)
    folder = tmp_path / "baselines" / str(camera) / FEATURE
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{built['id']}.json"
    path.write_text(json.dumps(built, indent=2) + "\n", encoding="utf-8")
    return path


def save(camera, n_min=None):
    values = {
        key: value
        for key, value in READINESS["configuration"].items()
        if key not in ("version", "camera_id")
    }
    if n_min is not None:
        values["n_min"] = n_min
    return ConfigurationStore().save(camera, "high_speed", values)


def entries(client, camera):
    response = client.get(f"/cameras/{camera}/baselines")
    assert response.status_code == 200, response.text
    return response.json()


def entry(client, camera):
    found = [e for e in entries(client, camera)["baselines"] if e["feature"] == FEATURE]
    assert len(found) == 1, found
    return found[0]


def active_hours(found, class_type):
    flags = found["classes"][class_type]["active"]
    return [hour for hour, active in enumerate(flags) if active]


def expect_hours(found, camera, n_min):
    expected = EXPECTED["active_hours"][str(camera)][str(n_min)]
    for class_type, hours in expected.items():
        assert active_hours(found, class_type) == hours, (camera, n_min, class_type)


def files(directory):
    if not directory.exists():
        return {}
    return {
        str(path): path.read_bytes() for path in directory.rglob("*") if path.is_file()
    }


@pytest.mark.issue(930)
def test_47_ct5_102_baselines_route_reports_high_speed_readiness_per_class_and_hour(
    api,
):
    client, tmp_path = api
    place(tmp_path, CAMERA)
    save(CAMERA)
    answer = entries(client, CAMERA)
    assert answer["baselines"][-1]["feature"] == FEATURE
    found = entry(client, CAMERA)
    assert set(EXPECTED["entry_fields"]) <= set(found)
    built = readiness_baseline(CAMERA)
    assert found["baseline_id"] == built["id"]
    assert found["timezone"] == built["timezone"]
    assert found["n_min"] == READINESS["configuration"]["n_min"]
    assert found["n"] == EXPECTED["total_samples"][str(CAMERA)]
    for class_type, values in built["classes"].items():
        shown = found["classes"][class_type]
        assert set(EXPECTED["class_fields"]) <= set(shown)
        assert shown["sample_counts"] == values["sample_counts"]
        assert len(shown["active"]) == 24
    expect_hours(found, CAMERA, READINESS["configuration"]["n_min"])


@pytest.mark.issue(930)
def test_47_ct5_103_saved_n_min_changes_readiness_without_rebuild(api):
    client, tmp_path = api
    place(tmp_path, CAMERA)
    before = files(tmp_path / "baselines")
    for n_min in (11, 10, 50):
        save(CAMERA, n_min)
        found = entry(client, CAMERA)
        assert found["n_min"] == n_min
        expect_hours(found, CAMERA, n_min)
        assert files(tmp_path / "baselines") == before


@pytest.mark.issue(930)
def test_47_ct5_104_readiness_uses_high_speed_defaults_without_saved_file(api):
    client, tmp_path = api
    place(tmp_path, CAMERA)
    legacy = tmp_path / "statistics" / f"{CAMERA}.json"
    legacy.parent.mkdir(parents=True)
    settings = json.loads((CT3 / "config/statistics/1.json").read_text())
    legacy.write_text(
        json.dumps(settings | {"n_min": 10, "timezone": "UTC"}), encoding="utf-8"
    )
    found = entry(client, CAMERA)
    assert found["n_min"] == EXPECTED["defaults_n_min"]
    expect_hours(found, CAMERA, EXPECTED["defaults_n_min"])
    for class_type in found["classes"]:
        assert found["classes"][class_type]["statistical_enabled"] is False
    assert not (tmp_path / "rules").exists()


@pytest.mark.issue(930)
@pytest.mark.parametrize("case", ["missing", "unreadable"])
def test_47_ct5_105_camera_without_readable_high_speed_baseline_has_no_entry(
    api, caplog, case
):
    client, tmp_path = api
    save(CAMERA)
    if case == "unreadable":
        folder = tmp_path / "baselines" / str(CAMERA) / FEATURE
        folder.mkdir(parents=True)
        broken = folder / "hsready1broken.json"
        broken.write_text(READINESS["unreadable"], encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        answer = entries(client, CAMERA)
    assert all(e["feature"] != FEATURE for e in answer["baselines"])
    if case == "unreadable":
        assert any(broken.name in record.getMessage() for record in caplog.records)


@pytest.mark.issue(930)
def test_47_ct5_106_other_cameras_baseline_and_settings_stay_apart(api):
    client, tmp_path = api
    place(tmp_path, CAMERA)
    place(tmp_path, OTHER)
    save(CAMERA)
    save(OTHER, READINESS["other_n_min"])
    expect_hours(entry(client, CAMERA), CAMERA, READINESS["configuration"]["n_min"])
    expect_hours(entry(client, OTHER), OTHER, READINESS["other_n_min"])
    save(CAMERA, READINESS["other_n_min"])
    expect_hours(entry(client, OTHER), OTHER, READINESS["other_n_min"])
    save(OTHER, READINESS["configuration"]["n_min"])
    expect_hours(entry(client, CAMERA), CAMERA, READINESS["other_n_min"])
    other = entry(client, OTHER)
    assert other["baseline_id"] == readiness_baseline(OTHER)["id"]
    expect_hours(other, OTHER, READINESS["configuration"]["n_min"])


@pytest.mark.issue(930)
def test_47_ct5_107_readiness_leaves_rule_and_other_detectors_unchanged(api):
    client, tmp_path = api
    shutil.copytree(CT3 / "baselines/1", tmp_path / "baselines" / str(CAMERA))
    save(CAMERA)
    rule = client.get(f"/cameras/{CAMERA}/rules/high_speed")
    assert rule.status_code == 200, rule.text
    without = entries(client, CAMERA)
    rules_before = files(tmp_path / "rules")
    place(tmp_path, CAMERA)
    with_high_speed = entries(client, CAMERA)
    others = [e for e in with_high_speed["baselines"] if e["feature"] != FEATURE]
    assert others == without["baselines"]
    assert with_high_speed["n_min"] == without["n_min"]
    assert entry(client, CAMERA)["feature"] == FEATURE
    assert client.get(f"/cameras/{CAMERA}/rules/high_speed").json() == rule.json()
    assert files(tmp_path / "rules") == rules_before
