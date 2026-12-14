"""#887/#1214: read-only frame baseline status and distribution contracts.

Copies are written by the real Gathering adapter, then read by the API.
"""

import copy
import importlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python import ct4_frames_only_support as bundle

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")
from fastapi.testclient import TestClient  # noqa: E402

from company1.api import app as api_module  # noqa: E402
from company1.rules.config import ConfigurationStore  # noqa: E402
from company1.statistics import gathering  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_readiness.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/gathering_readiness.json").read_text()
)


class Frozen(datetime):
    current = datetime.fromisoformat(CASE["now"])

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz) if tz else cls.current.replace(tzinfo=None)


def files(directory):
    return {
        str(p.relative_to(directory)): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file()
    }


class API:
    def __init__(self, tmp_path, monkeypatch):
        self.root = tmp_path
        self.monkeypatch = monkeypatch
        for name, folder in (
            ("BASELINE_DIR", "baselines"),
            ("RULES_DIR", "rules"),
            ("DERIVED_DIR", "derived"),
            ("DETECTOR_CONFIG_DIR", "statistics"),
        ):
            monkeypatch.setenv(name, str(tmp_path / folder))
        monkeypatch.setenv(
            "CAMERA_CONFIG",
            ",".join(
                str(ROOT / f"tests/data/samples_data/ct1/config/{p}")
                for p in ("camera.json", "camera_2.json")
            ),
        )
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        Frozen.current = datetime.fromisoformat(CASE["now"])
        self.store = ConfigurationStore()
        self.version = 0
        self.seed(CASE["sizes"])
        self.client = TestClient(api_module.create_app(), raise_server_exceptions=False)
        monkeypatch.setattr(api_module, "datetime", Frozen)

    def seed(self, sizes, camera=7):
        self.version += 1
        settings = copy.deepcopy(CASE["settings"])
        self.store.save(camera, "gathering", settings)
        detector = importlib.import_module(
            "company1.derivation.frame_detectors.gathering"
        ).Gathering()
        counts = {str(size): sizes.count(size) for size in set(sizes)}
        detector.restore_state(
            {
                "baselines": [
                    {
                        "camera_id": camera,
                        "baseline_id": f"frame-{camera}-{self.version}",
                        "timezone": settings["timezone"],
                        "buckets": [
                            {
                                "date": CASE["now"][:10],
                                "hour": CASE["hour"],
                                "size_counts": counts,
                            }
                        ],
                    }
                ]
            }
        )
        detector.export_state()
        detector.export_state()
        return detector.baseline_snapshot(camera)

    def distribution(self, **params):
        return self.client.get(
            f"/cameras/{params.pop('camera', 7)}/baselines/gathering/distribution",
            params={"hour": CASE["hour"], "input": "frame", **params},
        )


@pytest.fixture
def api(tmp_path, monkeypatch):
    subject = API(tmp_path, monkeypatch)
    yield subject
    subject.client.close()


@pytest.mark.issue(887)
def test_47_ct4_136_baseline_status_contract(api):
    before = {name: files(api.root / name) for name in ("baselines", "derived")}
    response = api.client.get("/cameras/7/baselines")
    assert response.status_code == 200, response.text
    body = response.json()
    entries = [b for b in body["baselines"] if b["feature"] == "gathering"]
    assert entries, "#887 has no Gathering status entry"
    frame = next(b for b in entries if b["input"] == "frame")
    assert all(key in frame for key in EXPECTED["status_fields"])
    assert frame["n"] == len(CASE["sizes"])
    assert frame["n_min"] == CASE["settings"]["n_min_baseline"]
    assert len(frame["counts_by_hour"]) == 24
    assert frame["counts_by_hour"][CASE["hour"]] == len(CASE["sizes"])
    assert frame["active"] is True
    assert "gathering_path" not in body
    assert len(entries) == 1
    assert frame["hour"] == CASE["hour"]
    assert {name: files(api.root / name) for name in before} == before, (
        "status GET wrote detector state or baseline copies"
    )


@pytest.mark.parametrize("count", CASE["boundary_counts"])
@pytest.mark.issue(887)
def test_47_ct4_137_readiness_minimum_boundary(api, count):
    api.seed(
        CASE["sizes"][:count]
        if count <= len(CASE["sizes"])
        else CASE["sizes"] + [CASE["sizes"][-1]]
    )
    response = api.distribution(gathering_percentile=CASE["percentile"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["n"] == count
    assert body["n_min"] == CASE["settings"]["n_min_baseline"]
    ready = count >= CASE["settings"]["n_min_baseline"]
    assert body["active"] is ready
    if not ready:
        assert body["threshold"] is None
        assert all(b["flagged"] is None for b in body["bins"])
    else:
        assert type(body["threshold"]) is int


@pytest.mark.issue(887)
def test_47_ct4_138_camera_hour_input_selection(api):
    first = api.distribution()
    assert first.status_code == 200, first.text
    initial = first.json()["baseline_id"]
    api.seed(CASE["other_sizes"], camera=9)
    other = api.distribution(camera=9)
    assert other.status_code == 200, other.text
    assert other.json()["baseline_id"] != initial
    assert other.json()["n"] == len(CASE["other_sizes"])
    next_hour = (CASE["hour"] + 1) % 24
    Frozen.current += timedelta(hours=1)
    status = api.client.get("/cameras/7/baselines").json()
    frame = next(
        b
        for b in status["baselines"]
        if b.get("feature") == "gathering" and b.get("input") == "frame"
    )
    assert frame["n"] == 0 and frame["active"] is False
    assert frame["hour"] == next_hour


@pytest.mark.issue(887)
def test_47_ct4_139_distribution_matches_detector(api):
    score = getattr(gathering, "score_group_size", None)
    assert callable(score), "#887 requires #878 shared scoring contract"
    for golden in EXPECTED["previews"]:
        response = api.distribution(gathering_percentile=golden["percentile"])
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["threshold"] == golden["threshold"]
        assert body["bins"] == golden["bins"]
        for b in body["bins"]:
            scored = score(
                b["size"],
                CASE["sizes"],
                gathering_percentile=golden["percentile"],
                n_min_group=CASE["settings"]["n_min_group"],
            )
            assert b["flagged"] is scored["qualifies"]
            assert body["threshold"] == scored["group_size_threshold"]


@pytest.mark.issue(887)
def test_47_ct4_140_distribution_error_contract(api):
    valid = api.distribution()
    assert valid.status_code == 200, valid.text
    for params in CASE["invalid_parameters"]:
        response = api.distribution(**params)
        assert response.status_code == 422, response.text
    response = api.distribution(camera=99999)
    assert response.status_code == 404
    assert response.json()["error"] == "unknown_camera"
    response = api.distribution(camera=9)
    assert response.status_code == 404
    assert response.json()["error"] == "baseline_not_found"


@pytest.mark.issue(1216)
def test_48_ct4_175_gathering_frame_status_filters_saved_minimum(tmp_path, monkeypatch):
    from tests.python import ct4_readiness_support as frame

    with frame.status_client(tmp_path, monkeypatch, "gathering") as client:
        info = frame.gathering_copy(tmp_path)
        before = frame.snapshot(tmp_path / "baselines")
        _, entries = frame.status(client, "gathering")
        assert len(entries) == 1
        entry = entries[0]
        frame.assert_status(entry, frame.EXPECTED["filtered"])
        assert entry["baseline_id"] == info["baseline"]["baseline_id"]
        assert frame.snapshot(tmp_path / "baselines") == before
        # A different local hour and camera must not borrow this hour's n.
        monkeypatch.setattr(
            frame.Frozen, "current", datetime.fromisoformat(frame.CASE["later"])
        )
        _, later = frame.status(client, "gathering")
        frame.assert_status(later[0], frame.EXPECTED["other_hour"])
        _, absent = frame.status(client, "gathering", frame.CASE["other_camera_id"])
        assert absent == []


@pytest.mark.issue(1216)
def test_48_ct4_176_gathering_minimum_change_preserves_baseline_id(
    tmp_path, monkeypatch
):
    from tests.python import ct4_readiness_support as frame

    with frame.status_client(tmp_path, monkeypatch, "gathering") as client:
        info = frame.gathering_copy(tmp_path)
        _, initial = frame.status(client, "gathering")
        frame.assert_status(initial[0], frame.EXPECTED["filtered"])
        store = ConfigurationStore()
        values = frame.settings("gathering")
        store.save(
            frame.CASE["camera_id"],
            "gathering",
            values | {"n_min_group": frame.CASE["changed_minimum"]},
        )
        before = frame.snapshot(tmp_path / "baselines")
        _, entries = frame.status(client, "gathering")
        assert len(entries) == 1
        frame.assert_status(entries[0], frame.EXPECTED["lowered"])
        assert entries[0]["baseline_id"] == info["baseline"]["baseline_id"]
        assert frame.snapshot(tmp_path / "baselines") == before


@pytest.mark.issue(1214)
def test_48_ct4_116_status_ignores_obsolete_gathering_artifacts(api, monkeypatch):
    folder = api.root / "baselines/7/gathering"
    original = {}
    for name in bundle.CASE["legacy_files"]:
        path = folder / name
        path.write_bytes(b"obsolete unreadable artifact\n")
        original[path] = path.read_bytes()
    read_text, read_bytes = Path.read_text, Path.read_bytes

    def checked_text(path, *args, **kwargs):
        assert path not in original, "obsolete Gathering artifact was read"
        return read_text(path, *args, **kwargs)

    def checked_bytes(path, *args, **kwargs):
        assert path not in original, "obsolete Gathering artifact was read"
        return read_bytes(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", checked_text)
    monkeypatch.setattr(Path, "read_bytes", checked_bytes)
    response = api.client.get("/cameras/7/baselines")
    assert response.status_code == 200, response.text
    body = response.json()
    assert "gathering_path" not in body
    entries = [b for b in body["baselines"] if b["feature"] == "gathering"]
    assert len(entries) == 1 and entries[0]["input"] == "frame"
    assert api.distribution().status_code == 200
    assert api.distribution(input="track").status_code == 422
    assert {p: read_bytes(p) for p in original} == original


@pytest.mark.issue(1216)
def test_48_ct4_177_gathering_distribution_scores_from_saved_minimum(api):
    minimum = CASE["settings"]["n_min_group"]
    api.seed(CASE["pairs"] + CASE["sizes"])
    body = api.distribution(gathering_percentile=CASE["percentile"]).json()
    assert body["n"] == len(CASE["sizes"]) and body["active"] is True
    pairs = next(b for b in body["bins"] if b["size"] == CASE["pairs"][0])
    assert pairs == {
        "size": CASE["pairs"][0],
        "count": len(CASE["pairs"]),
        "flagged": False,
    }
    for b in body["bins"]:
        if b["size"] < minimum:
            continue
        scored = gathering.score_group_size(
            b["size"],
            CASE["sizes"],
            gathering_percentile=CASE["percentile"],
            n_min_group=minimum,
        )
        assert b["flagged"] is scored["qualifies"]
        assert body["threshold"] == scored["group_size_threshold"]
    # Learned pairs never make a short hour ready.
    api.seed(CASE["pairs"] + CASE["sizes"][:-1])
    short = api.distribution().json()
    assert short["n"] == len(CASE["sizes"]) - 1 and short["active"] is False
    assert any(b["size"] == CASE["pairs"][0] for b in short["bins"])
