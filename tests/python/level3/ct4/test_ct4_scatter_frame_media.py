"""#1220 / FR-327, FR-330: Sudden scatter frame events with a clip and an image,
through the event store, the clip service and the Query API.

Synthetic footage from tests/python/level3/video/test_video.py; the frame
scenario is placed so that its origin moment is the footage's green moment.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from tests.python.ct4_gathering_delivery_support import assert_evidence
from tests.python.ct4_scatter_frame_support import (
    EVENT_FILE,
    Runtime,
    fixture,
    load_module,
    seed,
    stamp,
)
from tests.python.level3.video.test_video import (
    IMAGE,
    assert_green_image_with_event_box,
    clip_pass,
    image_path,
    lay_image_video,
    needs_ffmpeg,
    rgb_frame,
)

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")
from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.derivation.watch import publish  # noqa: E402
from company1.store.event_id import event_id  # noqa: E402
from company1.store.load import step  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
SAMPLE = fixture("frame_events")
DELIVERY = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_delivery.json").read_text()
)
pytestmark = pytest.mark.issue(1220)


def green_moment():
    return datetime.fromtimestamp(
        IMAGE["start"] + IMAGE["events"]["green"]["offset_s"], UTC
    )


@needs_ffmpeg
def test_48_ct4_150_frame_event_gets_ready_clip_and_api_evidence(
    conn, test_url, tmp_path, monkeypatch
):
    for name, folder in [
        ("DERIVED_DIR", "derived"),
        ("BASELINE_DIR", "baselines"),
        ("RULES_DIR", "rules"),
    ]:
        monkeypatch.setenv(name, str(tmp_path / folder))
    module = load_module(1220)
    moment = green_moment()
    base = (moment + timedelta(seconds=SAMPLE["media_base_offset_s"])).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ"
    )
    camera_id = IMAGE["camera_id"]
    h = Runtime(tmp_path, monkeypatch, module, camera_id, SAMPLE["settings"])
    seeded = module.create()
    seed(
        seeded,
        h.configuration | {"enabled": False},
        camera_id,
        stamp(base, -60),
        SAMPLE["seeds"]["ready"],
        1220,
    )
    h.append(SAMPLE["scenarios"]["scatter3"], base)
    h.start(seeded)
    h.step()
    [event] = h.events()
    assert datetime.fromisoformat(event["event_time"]) == moment
    assert step(conn, h.out, log=lambda _: None) == 1
    video, target = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video)
    for _ in range(2):
        clip_pass(conn, video, target)
    with TestClient(create_app(dsn=test_url, clips_dir=target)) as client:
        served = client.get(f"/events/{event['event_id']}").json()
        assert_evidence(served, event)
        assert served["clip"]["status"] == "ready" and served["clip"]["path"]
        assert served["image_path"]
        feed = client.get("/events/feed", params={"after": 0}).json()["events"]
        [notified] = [e for e in feed if e["event_id"] == event["event_id"]]
        assert_evidence(notified, event)


@needs_ffmpeg
def test_48_ct4_151_image_uses_event_moment_and_group_box(conn, tmp_path):
    moment = green_moment()
    # A canonical frame event at the footage's green moment, with its box.
    event = SAMPLE["image_event"] | {
        "camera_id": IMAGE["camera_id"],
        "event_time": moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "bounding_box": IMAGE["event_box"],
    }
    event["event_id"] = event_id(
        **{
            key: event[key]
            for key in (
                "camera_id",
                "object_track_id",
                "event_type",
                "detector",
                "event_time",
                "schema_version",
                "config_version",
                "related_track_id",
            )
        },
        baseline_id=event["anomaly"]["baseline_id"],
    )
    folder = tmp_path / "derived" / "micro_event"
    folder.mkdir(parents=True)
    publish(folder, [event], filename=EVENT_FILE)
    assert step(conn, folder.parent, log=lambda _: None) == 1
    video, target, records = (tmp_path / name for name in ("video", "clips", "records"))
    lay_image_video(video)
    # A larger box clear of the frame edge, at another moment, for one member.
    record = json.loads(json.dumps(DELIVERY["completed_record"]))
    record["camera_id"] = event["camera_id"]
    record["payload"]["track_id"] = event["object_track_id"]
    record["payload"]["path"] = [
        {
            "t": (
                moment - timedelta(seconds=DELIVERY["best_image_before_s"])
            ).isoformat(),
            "box": DELIVERY["representative_best_box"],
        }
    ]
    target_records = records / str(event["camera_id"]) / "track_completed/v1"
    target_records.mkdir(parents=True)
    (target_records / moment.strftime("%Y-%m-%dT%H.jsonl")).write_text(
        json.dumps(record) + "\n"
    )
    for _ in range(2):
        clip_pass(conn, video, target, records)
    image = target / f"{event['event_id']}.jpg"
    assert image_path(conn, event["event_id"]) == f"clips/{image.name}"
    assert_green_image_with_event_box(rgb_frame(image))
