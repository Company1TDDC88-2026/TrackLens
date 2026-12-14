"""#849, FR-252, FR-258 to FR-260 and FR-286: Overcrowding end to end, from
synthetic frames to GET /events, with a restart (test issue #1031).
47-CT2-104 to 47-CT2-106.

The frame buffer in tests/data/simulations_data/overcrowding/ (see its
README) goes through CT1's frame-detector runtime (#832 to #834) with its
Detectors harness and the real overcrowding adapter of #848, for cameras 1
and 2 of CT1's camera configs. Camera 1 has 100 samples in local hour 10,
then high, high, high, low, high, high and a low frame that closes the last
interval: one event at each first high of two in a row (FR-258), none for
the third high (FR-259). Camera 2 is never above its own baseline. The
events are compared with tests/data/expected_results/overcrowding/events.json
on every FR-260 field; event_id, baseline_id and config_version (the first
16 hex characters of the SHA-256 of config/defaults/overcrowding.json as
JSON with sorted keys, #848) are computed here.

A restart is a new FrameRulesRuntime with the same out. The frames before
the restart point are in one buffer file, the rest in a second one, and the
run without a restart steps over the same two files.

The markers follow test_ct2_overcrowding_restart.py: an issue marker for
every issue whose code the checks need, and an xfail marker for each open
one except #843, which #844 is blocked by. #849 adds no detector code; its
developer removes the #849 marker once the scenario passes. The issue's
lab-computer run with the real camera is a manual Level 4 check, not
automated here (R3).
"""

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_overcrowding import EVENT_KEYS
from tests.python.level2.ct1.test_ct1_frame_detectors import Detectors

from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
FRAMES = ROOT / "tests/data/simulations_data/overcrowding"
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/overcrowding/events.json").read_text()
)
DEFAULTS = ROOT / "config/defaults/overcrowding.json"
ORIGIN = datetime.fromisoformat(EXPECTED["origin"])
EVENT_FILE = "overcrowding.statistical.jsonl"
FIELDS = (
    "camera_id",
    "event_time",
    "event_type",
    "detector",
    "class_type",
    "zone_id",
    "object_track_id",
    "related_track_id",
    "bounding_box",
)


def frames(camera):
    """The camera's frame.v1 lines with the t of each, in order."""
    (path,) = (FRAMES / str(camera)).glob("*.jsonl")
    lines = path.read_text().splitlines()
    return [
        (offset(json.loads(line)["params"]["data"]["timestamp"]), line)
        for line in lines
    ]


def offset(timestamp):
    return (datetime.fromisoformat(timestamp) - ORIGIN).total_seconds()


def run(folder, monkeypatch, restart=None, split=None):
    """Both cameras' frames, in one buffer file or split before t=split into
    two, with a step after each file and a restart between them if asked."""
    detectors = Detectors(folder, monkeypatch, [], cameras=tuple(EXPECTED["cameras"]))
    parts = [(None, split), (split, None)] if split is not None else [(None, None)]
    for index, (start, end) in enumerate(parts):
        if index and restart:
            detectors.start()
        name = frame_name(ORIGIN + timedelta(seconds=start or 0))
        for camera in EXPECTED["cameras"]:
            lines = [
                line
                for t, line in frames(camera)
                if (start is None or t >= start) and (end is None or t < end)
            ]
            path = detectors.frames / str(camera) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(line + "\n" for line in lines))
        detectors.step()
    assert "overcrowding" in detectors.runtime.adapters, "no overcrowding adapter"
    return detectors


def published(detectors):
    path = detectors.out / "micro_event" / EVENT_FILE
    lines = path.read_text().splitlines() if path.exists() else []
    return [json.loads(line) for line in lines]


def config_version():
    defaults = json.loads(DEFAULTS.read_text())
    return hashlib.sha256(json.dumps(defaults, sort_keys=True).encode()).hexdigest()[
        :16
    ]


def check_events(events):
    """The published events are exactly the expected ones, in order."""
    wanted = EXPECTED["events"]
    assert [(e["camera_id"], e["event_time"]) for e in events] == [
        (w["camera_id"], w["event_time"]) for w in wanted
    ]
    version = config_version()
    for event, expected in zip(events, wanted, strict=True):
        assert set(event) == EVENT_KEYS
        assert {key: event[key] for key in FIELDS} == {
            key: expected[key] for key in FIELDS
        }
        assert event["schema_version"] == EXPECTED["schema_version"]
        assert event["config_version"] == version
        assert event["attributes"]["track_ids"] == expected["track_ids"]
        anomaly = event["anomaly"]
        assert {key: anomaly.get(key) for key in expected["anomaly"]} == (
            expected["anomaly"]
        )
        baseline_id = anomaly.get("baseline_id")
        assert isinstance(baseline_id, str) and baseline_id
        assert event["event_id"] == event_id(
            camera_id=event["camera_id"],
            object_track_id=event["object_track_id"],
            event_type="overcrowding",
            detector="statistical",
            zone_id=None,
            event_time=event["event_time"],
            schema_version=EXPECTED["schema_version"],
            config_version=version,
            baseline_id=baseline_id,
        )


@pytest.mark.issue(844)
@pytest.mark.issue(845)
@pytest.mark.issue(846)
@pytest.mark.issue(848)
@pytest.mark.issue(849)
def test_47_ct2_104_the_scenario_gives_two_events_on_camera_1_only(
    tmp_path, monkeypatch
):
    detectors = run(tmp_path, monkeypatch)

    check_events(published(detectors))


@pytest.mark.issue(844)
@pytest.mark.issue(845)
@pytest.mark.issue(846)
@pytest.mark.issue(848)
@pytest.mark.issue(849)
def test_47_ct2_105_the_loader_stores_both_and_get_events_returns_them(
    conn, test_url, tmp_path, monkeypatch
):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app
    from company1.store.load import step

    detectors = run(tmp_path, monkeypatch)
    events = published(detectors)
    check_events(events)

    assert step(conn, detectors.out, log=lambda _: None) == len(events)
    assert step(conn, detectors.out, log=lambda _: None) == 0  # stored once
    with TestClient(create_app(dsn=test_url)) as client:
        served = client.get("/events", params={"event_type": "overcrowding"})
        assert served.status_code == 200
        found = served.json()["events"]
        assert sorted(e["event_id"] for e in found) == sorted(
            e["event_id"] for e in events
        )
        assert {e["event_type"] for e in found} == {"overcrowding"}
        assert {e["camera_id"] for e in found} == {1}
        other = client.get("/events", params={"camera_id": 2}).json()["events"]
        assert other == []


@pytest.mark.issue(844)
@pytest.mark.issue(845)
@pytest.mark.issue(846)
@pytest.mark.issue(847)
@pytest.mark.issue(848)
@pytest.mark.issue(849)
@pytest.mark.parametrize("split", EXPECTED["restarts"])
def test_47_ct2_106_a_restart_mid_scenario_gives_the_same_two_events(
    tmp_path, monkeypatch, split
):
    clean = run(tmp_path / "clean", monkeypatch, restart=False, split=split)
    restarted = run(tmp_path / "restart", monkeypatch, restart=True, split=split)

    check_events(published(restarted))
    path = Path("micro_event") / EVENT_FILE
    assert (restarted.out / path).read_bytes() == (clean.out / path).read_bytes()
