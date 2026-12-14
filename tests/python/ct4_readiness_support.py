"""Bundle C: real status routes and frame-owned baseline copies.

Gathering uses its committed-state writer. Scatter uses Bundle B's proposed
judge_candidate and read_frame_baseline_copy seams, without pinning its state
or on-disk schema. Neither setup feeds completed-track records. Judged sample
inputs are fictional projections of frame candidates, kept under tests/data/.
"""

import copy
import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from company1.rules.config import ConfigurationStore, load_defaults

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "tests/data"
CASE = json.loads((DATA / "samples_data/ct4/readiness_admin.json").read_text())
EXPECTED = json.loads((DATA / "expected_results/ct4/readiness_admin.json").read_text())


class Frozen(datetime):
    current = datetime.fromisoformat(CASE["now"])

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz) if tz else cls.current.replace(tzinfo=None)


def isolate(tmp_path, monkeypatch):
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
            str(ROOT / f"tests/data/samples_data/ct1/normaliser/{name}")
            for name in ("camera.json", "camera_2.json")
        ),
    )
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.setattr(Frozen, "current", datetime.fromisoformat(CASE["now"]))


def settings(event):
    minimum = "n_min_group" if event == "gathering" else "n_min_scatter"
    return {
        key: value["default"] for key, value in load_defaults(event)["settings"].items()
    } | {
        minimum: CASE["minimum"],
        "n_min_baseline": CASE["n_min_baseline"],
        "enabled": True,
        "timezone": CASE["timezone"],
    }


@contextmanager
def status_client(tmp_path, monkeypatch, event):
    from fastapi.testclient import TestClient

    from company1.api import app as api_module

    isolate(tmp_path, monkeypatch)
    store = ConfigurationStore()
    for camera in (CASE["camera_id"], CASE["other_camera_id"]):
        store.save(camera, event, settings(event))
    app = api_module.create_app()
    monkeypatch.setattr(api_module, "datetime", Frozen)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def gathering_copy(tmp_path, camera=None):
    from company1.derivation.frame_detectors.gathering import (
        Gathering,
        read_frame_baseline_copy,
    )

    camera = CASE["camera_id"] if camera is None else camera
    detector = Gathering()
    detector.restore_state(
        {
            "baselines": [
                {
                    "camera_id": camera,
                    "baseline_id": f"{CASE['baseline_id']}-{camera}",
                    "timezone": CASE["timezone"],
                    "buckets": [
                        {
                            "date": CASE["date"],
                            "hour": hour,
                            "size_counts": copy.deepcopy(counts),
                        }
                        for hour, counts in (
                            (CASE["hour"], CASE["size_counts"]),
                            (CASE["other_hour"], CASE["other_counts"]),
                        )
                    ],
                }
            ]
        }
    )
    # restore_state receives committed state; export publishes its copy.
    detector.export_state()
    return read_frame_baseline_copy(tmp_path / "baselines", camera)


def scatter_copy(tmp_path, camera=None):
    """Use the same candidate seam as #1225, not an invented copy schema."""
    from tests.python.ct4_scatter_frame_support import load_module, seed, stamp

    module = load_module(1222)
    camera = CASE["camera_id"] if camera is None else camera
    configuration = ConfigurationStore().get(camera, "sudden_scatter")
    detector = module.create()
    reader = getattr(module, "read_frame_baseline_copy", None)
    assert callable(reader), "#1222 requires #1219 read_frame_baseline_copy"
    for hour, counts in (
        (CASE["hour"], CASE["size_counts"]),
        (CASE["other_hour"], CASE["other_counts"]),
    ):
        seed(
            detector,
            configuration | {"enabled": False},
            camera,
            stamp(CASE["now"], (hour - CASE["hour"]) * 3600),
            [
                [int(size), CASE["scatter_value"], count]
                for size, count in counts.items()
            ],
            1222,
        )
    # As in Gathering/#1219, the runtime commits the first exported state
    # before the next export publishes its reader copy.
    committed = detector.export_state()
    detector.restore_state(committed)
    detector.export_state()
    detector.export_state()
    info = reader(tmp_path / "baselines", camera)
    assert Path(info["baseline_path"]) == (
        tmp_path / "baselines" / str(camera) / "sudden_scatter" / "frame.json"
    )
    return info


def status(client, feature, camera=None):
    camera = CASE["camera_id"] if camera is None else camera
    response = client.get(f"/cameras/{camera}/baselines")
    assert response.status_code == 200, response.text
    body = response.json()
    return body, [item for item in body["baselines"] if item["feature"] == feature]


def assert_status(entry, expected):
    assert entry["input"] == "frame"
    actual = {key: entry[key] for key in expected}
    assert actual == expected, {"actual": actual, "expected": expected}


def snapshot(tmp_path):
    return {
        path.relative_to(tmp_path).as_posix(): path.read_bytes()
        for path in tmp_path.rglob("*")
        if path.is_file()
    }
