"""#970: group media from synthetic footage through the existing clip service."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from tests.python.ct4_gathering_delivery_support import assert_evidence, deliver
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
from company1.video import clips  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct4/gathering_delivery.json").read_text()
)
pytestmark = pytest.mark.issue(888)


@needs_ffmpeg
@pytest.mark.parametrize("path", ["frame", "track"])
def test_47_ct4_146_group_media_moment_and_box(conn, tmp_path, path):
    moment = datetime.fromtimestamp(
        IMAGE["start"] + IMAGE["events"]["green"]["offset_s"], timezone.utc
    )
    event = deliver(
        conn,
        tmp_path / "derived",
        path,
        camera_id=IMAGE["camera_id"],
        moment=moment.isoformat(),
        bounding_box=IMAGE["event_box"],
    )
    video, target, records = (tmp_path / name for name in ("video", "clips", "records"))
    lay_image_video(video)
    # Deliberately attractive representative-only best image at another moment.
    record = json.loads(json.dumps(CASE["completed_record"]))
    record["camera_id"] = event["camera_id"]
    record["payload"]["track_id"] = event["object_track_id"]
    record["payload"]["path"] = [
        {
            "t": (moment - timedelta(seconds=CASE["best_image_before_s"])).isoformat(),
            "box": CASE["representative_best_box"],
        }
    ]
    folder = records / str(event["camera_id"]) / "track_completed/v1"
    folder.mkdir(parents=True)
    (folder / moment.strftime("%Y-%m-%dT%H.jsonl")).write_text(
        json.dumps(record) + "\n"
    )
    for _ in range(2):
        clip_pass(conn, video, target, records)
    image = target / f"{event['event_id']}.jpg"
    assert image_path(conn, event["event_id"]) == f"clips/{image.name}"
    assert_green_image_with_event_box(rgb_frame(image))
    original = image.read_bytes()
    clip_pass(conn, video, target, records)
    assert image.read_bytes() == original


@needs_ffmpeg
def test_47_ct4_148_expired_footage_delivery(conn, test_url, tmp_path):
    current = datetime.fromtimestamp(
        IMAGE["start"] + IMAGE["events"]["green"]["offset_s"], timezone.utc
    )
    moment = current - timedelta(seconds=CASE["track_finalisation_s"])
    event = deliver(
        conn,
        tmp_path / "derived",
        "track",
        camera_id=IMAGE["camera_id"],
        moment=moment.isoformat(),
    )
    assert (current - moment).total_seconds() > CASE["video_buffer_s"]
    video, target = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video)
    other = {
        **event,
        "event_type": "wrong_direction",
        "detector": "rule",
        "anomaly": None,
        "attributes": {},
        "event_time": current.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }
    names = (
        "camera_id",
        "object_track_id",
        "event_type",
        "detector",
        "event_time",
        "schema_version",
        "config_version",
    )
    other["event_id"] = event_id(**{key: other[key] for key in names})
    publish(tmp_path / "derived/micro_event", [other])
    step(conn, tmp_path / "derived", log=lambda _: None)
    for _ in range(2):
        clips.step(
            conn,
            video,
            target,
            pre_s=IMAGE["pre_s"],
            post_s=IMAGE["post_s"],
            now=IMAGE["start"] + IMAGE["now_offset_s"],
            log=lambda _: None,
        )
    with TestClient(create_app(dsn=test_url, clips_dir=target)) as client:
        served = client.get(f"/events/{event['event_id']}").json()
        assert_evidence(served, event)
        assert served["clip"] == {
            "status": "unavailable",
            "path": None,
            "start_time": None,
        }
        assert served["image_path"] is None
        assert (
            client.get(f"/events/{other['event_id']}").json()["clip"]["status"]
            == "ready"
        )
        assert {
            e["event_id"]
            for e in client.get("/events/feed", params={"after": 0}).json()["events"]
        } == {event["event_id"], other["event_id"]}
