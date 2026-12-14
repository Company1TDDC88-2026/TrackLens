"""Tests for capture with the frame topic, against a fake camera
(tests/python/ct1_fake_camera.py, frames=): #595 CT1-FR138-01 (46-311 to
46-316), the prunes of #596 CT1-FR140-01 (46-320, 46-321), the latency of
#597 CT1-FR139-03 (46-330) and #600 CT1-FR141-01 (46-345 to 46-350). The
frames entry of GET /health/cameras (46-351) is in level2/api/test_api.py.

#595, #596, #597 and #600 are implemented; none remains marked xfail.
Tests 46-347 and 46-348 preserve the independent connection behaviour
introduced by #595.
What the tests rely on, from the issues and ADR 0018, decisions 1, 2 and 8:
- camera 7 of CAMERA_CONFIG lists com.axis.scene.frame.v1, so capture holds a
  second connection that subscribes to the frame topic only;
- frame-topic messages go through company1.ingestion.frame_buffer.append into
  <FRAMES_DIR>/7/, everything else to the raw store; capture calls
  frame_buffer.prune(frames_dir, now) through the module, so 46-320 can watch
  the calls;
- the frame connection's status is <STATUS_DIR>/7.frames.json, with the
  fields of <camera_id>.json; FRAME_TIMEOUT_S in company1.ingestion.capture,
  lowered here except in 46-349, which keeps the real 5 s.
Frames are synthetic (R3, #467). Imports of company1 stay inside the tests, so
a missing module fails the test instead of the whole test run.
"""

import asyncio
import dataclasses
import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from tests.python.ct1_fake_camera import FakeCamera, prepare, run_until
from tests.python.ct1_support import (
    CAMERA_CONFIG,
    FRAMES,
    HOST,
    TRACKS,
    capture_lines,
    frame_lines,
    frame_name,
)

FRAME_TOPIC = "com.axis.scene.frame.v1"
STATUS_KEYS = {"camera_id", "connected", "since", "reason", "http_status", "updated_at"}


def numbered(line, count, key):
    """count copies of a camera message, each with its own time, in order."""
    out = []
    for number in range(count):
        message = json.loads(line)
        stamp = f"2026-11-10T09:{15 + number // 60:02d}:{number % 60:02d}.000000Z"
        if key == "frame":
            message["params"]["data"]["timestamp"] = stamp
        else:
            message["params"]["data"]["id"] = f"00000000-0000-4000-8000-{number:012d}"
        message["params"]["timestamp"] = stamp[:-4] + "Z"
        out.append(json.dumps(message, separators=(",", ":")))
    return out


FRAME_MESSAGES = numbered(frame_lines()[1], 40, "frame")
TRACK_MESSAGES = numbered(capture_lines()[0], 40, "track")


def frames_camera(monkeypatch, tmp_path, camera, frame_timeout_s=None, **timing):
    """Capture against camera 7 with both topics, buffer under tmp_path."""
    capture = prepare(monkeypatch, tmp_path, camera, **timing)
    monkeypatch.setenv("CAMERA_CONFIG", str(CAMERA_CONFIG))
    if frame_timeout_s is not None:
        monkeypatch.setattr(capture, "FRAME_TIMEOUT_S", frame_timeout_s, raising=False)
    return capture


def buffered(tmp_path):
    """Every line in the frame buffer, file by file."""
    return [
        line
        for path in sorted((tmp_path / "frames").rglob("*.jsonl"))
        for line in path.read_text().splitlines()
    ]


def raw(tmp_path, folder=TRACKS):
    files = sorted((tmp_path / "raw" / HOST / folder).glob("*.jsonl"))
    return [line for f in files for line in f.read_text().splitlines()]


def every_raw_line(tmp_path):
    return [
        line
        for path in sorted((tmp_path / "raw").rglob("*"))
        if path.is_file()
        for line in path.read_text().splitlines()
    ]


def frames_status(tmp_path):
    try:
        return json.loads((tmp_path / "status/7.frames.json").read_text())
    except (FileNotFoundError, ValueError):
        return None


def track_status(tmp_path):
    try:
        return json.loads((tmp_path / "status/7.json").read_text())
    except (FileNotFoundError, ValueError):
        return None


def run(capture, condition, timeout_s=5.0, camera=None):
    """Run capture until condition holds. With camera, it also stops after 1 s
    if capture holds no connection of the frame topic alone, so the tests fail
    fast before #595."""
    started = time.monotonic()

    def until():
        if camera is not None and time.monotonic() - started > 1.0:
            if [FRAME_TOPIC] not in camera.connections["frames"]:
                return True
        return condition()

    asyncio.run(run_until(capture, until, timeout_s))


@pytest.mark.issue(595)
def test_46_311_frames_have_their_own_connection(monkeypatch, tmp_path):
    from company1.video import clock

    calls = []

    async def set_clock(session, camera):
        calls.append((camera.camera_id, time.monotonic()))
        return 0.0

    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),
        frames=[("send", FRAME_MESSAGES[:1], "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera)
    monkeypatch.setattr(clock, "sync_camera_time", set_clock)

    run(capture, lambda: buffered(tmp_path) and raw(tmp_path), camera=camera)

    assert camera.connections["frames"] == [[FRAME_TOPIC]]
    assert camera.connections["tracks"] == [[TRACKS]]
    assert len(camera.tokens) == 2  # each connection gets its own token
    # the clock is set once, before the first connection
    assert [camera_id for camera_id, _ in calls] == [7]
    assert calls[0][1] <= min(moment for _, moment in camera.events)


@pytest.mark.issue(595)
def test_46_312_frame_connection_reconnects_alone(monkeypatch, tmp_path):
    camera = FakeCamera(
        ("every", TRACK_MESSAGES[:6], 0.1, "stay"),
        frames=[
            ("send", FRAME_MESSAGES[:2], "close"),
            ("send", FRAME_MESSAGES[2:4], "stay"),
        ],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera, retry_delay_s=0.2)

    run(
        capture,
        lambda: len(buffered(tmp_path)) == 4 and len(raw(tmp_path)) == 6,
        camera=camera,
    )

    assert len(camera.connections["frames"]) == 2
    assert len(camera.connections["tracks"]) == 1
    assert raw(tmp_path) == TRACK_MESSAGES[:6]
    assert buffered(tmp_path) == FRAME_MESSAGES[:4]


@pytest.mark.issue(595)
def test_46_313_track_connection_reconnects_alone(monkeypatch, tmp_path):
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "close"),
        ("send", TRACK_MESSAGES[1:2], "stay"),
        frames=[("every", FRAME_MESSAGES[:6], 0.1, "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera, retry_delay_s=0.2)

    run(
        capture,
        lambda: len(buffered(tmp_path)) == 6 and len(raw(tmp_path)) == 2,
        camera=camera,
    )

    assert len(camera.connections["tracks"]) == 2
    assert len(camera.connections["frames"]) == 1
    assert raw(tmp_path) == TRACK_MESSAGES[:2]
    assert buffered(tmp_path) == FRAME_MESSAGES[:6]


@pytest.mark.issue(595)
def test_46_314_frame_connection_does_not_write_the_camera_status(
    monkeypatch, tmp_path
):
    # the track connection closes and is then never acknowledged again, while
    # the frame connection closes and subscribes again
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "close"),
        frames=[
            ("send", FRAME_MESSAGES[:1], "close"),
            ("send", FRAME_MESSAGES[1:2], "stay"),
        ],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera, retry_delay_s=0.3)
    seen = []

    def settled():
        written = track_status(tmp_path)
        if written:
            seen.append((written["connected"], written["reason"]))
        if len(buffered(tmp_path)) == 2 and not hasattr(settled, "at"):
            settled.at = time.monotonic()
        return hasattr(settled, "at") and time.monotonic() - settled.at > 0.3

    run(capture, settled, camera=camera)

    assert len(camera.connections["frames"]) == 2
    assert seen[-1] == (False, "closed")
    # the frame connection's second subscription did not mark the camera
    # connected again
    assert (True, None) not in seen[seen.index((False, "closed")) :]


@pytest.mark.issue(595)
def test_46_315_frame_messages_go_to_the_buffer_from_either_connection(
    monkeypatch, tmp_path
):
    camera = FakeCamera(
        ("send", [TRACK_MESSAGES[0], FRAME_MESSAGES[0], TRACK_MESSAGES[1]], "stay"),
        frames=[("send", [FRAME_MESSAGES[1], TRACK_MESSAGES[2]], "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera)

    run(
        capture,
        lambda: len(buffered(tmp_path)) == 2 and len(raw(tmp_path)) == 3,
        camera=camera,
    )

    assert sorted(buffered(tmp_path)) == sorted(FRAME_MESSAGES[:2])
    assert sorted(raw(tmp_path)) == sorted(TRACK_MESSAGES[:3])
    assert not (tmp_path / "raw" / HOST / FRAMES).exists()
    assert [p.name for p in (tmp_path / "frames").iterdir()] == ["7"]


@pytest.mark.issue(595)
def test_46_316_tracks_reach_the_raw_store_and_frames_only_the_buffer(
    monkeypatch, tmp_path
):
    camera = FakeCamera(
        ("every", TRACK_MESSAGES[:8], 0.05, "stay"),
        frames=[("every", FRAME_MESSAGES[:20], 0.02, "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera)

    run(
        capture,
        lambda: len(buffered(tmp_path)) == 20 and len(raw(tmp_path)) == 8,
        camera=camera,
    )

    # nothing of the frame stream anywhere under RAW_DIR
    assert every_raw_line(tmp_path) == TRACK_MESSAGES[:8]
    assert all(FRAMES not in line for line in every_raw_line(tmp_path))
    # every frame, unchanged, in the order received
    assert buffered(tmp_path) == FRAME_MESSAGES[:20]
    assert raw(tmp_path) == TRACK_MESSAGES[:8]


def old_frame_file(tmp_path, age_s):
    path = tmp_path / "frames" / "7"
    path.mkdir(parents=True, exist_ok=True)
    moment = datetime.now(timezone.utc) - timedelta(seconds=age_s)
    path = path / frame_name(moment)
    path.write_text(FRAME_MESSAGES[0] + "\n")
    return path


@pytest.mark.issue(596)
def test_46_320_capture_prunes_at_start_before_the_first_frame(monkeypatch, tmp_path):
    from company1.ingestion import frame_buffer

    old = old_frame_file(tmp_path, age_s=700)  # left while capture was stopped
    calls = []
    real_prune, real_append = frame_buffer.prune, frame_buffer.append

    def prune(*args, **kwargs):
        calls.append(("prune", old.exists()))
        return real_prune(*args, **kwargs)

    def append(*args, **kwargs):
        calls.append(("append", old.exists()))
        return real_append(*args, **kwargs)

    monkeypatch.setattr(frame_buffer, "prune", prune)
    monkeypatch.setattr(frame_buffer, "append", append)
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),
        frames=[("send", FRAME_MESSAGES[1:2], "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera)

    run(capture, lambda: any(kind == "append" for kind, _ in calls), camera=camera)

    assert calls[0] == ("prune", True)
    first_append = [kind for kind, _ in calls].index("append")
    assert ("append", False) == calls[first_append]
    assert not old.exists()


@pytest.mark.issue(596)
def test_46_321_capture_prunes_every_10_s(monkeypatch, tmp_path):
    # kept at start (585 s), more than 590 s old 5 s later, so the prune that
    # follows within 10 s of the start deletes it
    aging = old_frame_file(tmp_path, age_s=585)
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),
        frames=[("every", FRAME_MESSAGES[:30], 0.5, "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera, frame_timeout_s=5)
    started = time.monotonic()

    run(capture, lambda: not aging.exists(), timeout_s=12.0, camera=camera)

    gone_after = time.monotonic() - started
    assert not aging.exists(), "not pruned within 12 s"
    assert 4.5 <= gone_after <= 11.0


@pytest.mark.issue(597)
def test_46_330_a_frame_is_on_disk_within_1_s_and_normalises(monkeypatch, tmp_path):
    from company1.config import load_camera_config
    from company1.ingestion.normaliser import normalise_frame

    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),
        frames=[("send", FRAME_MESSAGES[1:2], "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera)
    complete = {}

    def on_disk():
        for path in (tmp_path / "frames").rglob("*.jsonl"):
            if path.read_text() == FRAME_MESSAGES[1] + "\n":
                complete.setdefault("at", time.monotonic())
                complete["path"] = path
        return "at" in complete

    run(capture, on_disk, camera=camera)

    (sent_at,) = [at for kind, _, at in camera.sent if kind == "frames"]
    assert complete["at"] - sent_at < 1.0
    seven = dataclasses.replace(
        load_camera_config(CAMERA_CONFIG), image={"width": 2688, "height": 1512}
    )
    raw_ref = f"7/{complete['path'].name}:1"
    result = normalise_frame(FRAME_MESSAGES[1], seven, raw_ref)
    from tests.python.ct1_support import as_kind

    kind, record = as_kind(result)
    assert kind == "frame"
    assert record["raw_ref"] == raw_ref


@pytest.mark.issue(600)
def test_46_345_silent_frame_stream_reconnects_only_the_frame_connection(
    monkeypatch, tmp_path
):
    camera = FakeCamera(
        ("every", TRACK_MESSAGES[:12], 0.15, "stay"),
        frames=[
            ("send", FRAME_MESSAGES[:1], "stay"),  # then silent
            ("send", FRAME_MESSAGES[1:2], "stay"),
        ],
    )
    capture = frames_camera(
        monkeypatch, tmp_path, camera, frame_timeout_s=0.5, retry_delay_s=0.4
    )
    reasons = []

    def done():
        written = frames_status(tmp_path)
        if written:
            reasons.append((written["connected"], written["reason"]))
        return len(buffered(tmp_path)) == 2 and len(raw(tmp_path)) == 12

    run(capture, done, camera=camera)

    assert len(camera.connections["frames"]) == 2
    assert len(camera.connections["tracks"]) == 1
    assert (False, "frame_timeout") in reasons
    assert raw(tmp_path) == TRACK_MESSAGES[:12]
    assert buffered(tmp_path) == FRAME_MESSAGES[:2]


@pytest.mark.issue(600)
def test_46_346_frame_status_file_is_refreshed_and_stopped(monkeypatch, tmp_path):
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),
        frames=[("every", FRAME_MESSAGES[:30], 0.2, "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera, frame_timeout_s=1.0)
    updates = []

    def five_seconds():
        written = frames_status(tmp_path)
        if written and written["connected"] is True:
            if not updates:
                five_seconds.start = time.monotonic()
            if not updates or updates[-1] != written:
                updates.append(written)
        return bool(updates) and time.monotonic() - five_seconds.start > 5.0

    run(capture, five_seconds, timeout_s=10.0, camera=camera)

    assert updates, "no frames status while frames arrived"
    assert set(updates[0]) == STATUS_KEYS
    assert updates[0]["camera_id"] == 7
    assert (updates[0]["reason"], updates[0]["http_status"]) == (None, None)
    # refreshed every 2 s: at least two more writes in 5 s, one state all along
    assert len({u["updated_at"] for u in updates}) >= 3
    assert len({u["since"] for u in updates}) == 1
    stopped = frames_status(tmp_path)
    assert (stopped["connected"], stopped["reason"]) == (False, "stopped")


@pytest.mark.issue(600)
def test_46_347_quiet_track_connection_is_not_timed_out(monkeypatch, tmp_path):
    # frames every 0.25 s against a 0.75 s timeout: a busy runner's stalls stay
    # inside the margin (#1030)
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),  # then quiet: nobody walks past
        frames=[("every", FRAME_MESSAGES[:15], 0.25, "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera, frame_timeout_s=0.75)
    statuses = []

    def done():
        written = track_status(tmp_path)
        if written:
            statuses.append({k: written[k] for k in ("connected", "since", "reason")})
        return len(buffered(tmp_path)) == 15

    run(capture, done, timeout_s=10.0, camera=camera)

    assert len(camera.connections["tracks"]) == 1
    assert len(camera.connections["frames"]) == 1
    assert statuses and all(s == statuses[0] for s in statuses)
    assert (statuses[0]["connected"], statuses[0]["reason"]) == (True, None)


@pytest.mark.issue(600)
def test_46_348_running_frame_stream_never_times_out(monkeypatch, tmp_path):
    # frames every 2 s for 20 s against the 5 s timeout, scaled by 0.25 so a
    # busy runner cannot stall longer than the timeout's margin (#1030)
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),
        frames=[("every", FRAME_MESSAGES[:11], 0.5, "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera, frame_timeout_s=1.25)
    reasons = set()

    def done():
        written = frames_status(tmp_path)
        if written:
            reasons.add(written["reason"])
        return len(buffered(tmp_path)) == 11

    run(capture, done, timeout_s=10.0, camera=camera)

    assert len(camera.connections["frames"]) == 1
    assert "frame_timeout" not in reasons
    assert buffered(tmp_path) == FRAME_MESSAGES[:11]


@pytest.mark.issue(600)
def test_46_349_stopped_frames_show_in_health_within_7_s(
    monkeypatch, tmp_path, test_url
):
    # the real 5 s timeout; tracks go on every 0.5 s
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    camera = FakeCamera(
        ("every", TRACK_MESSAGES[:20], 0.5, "stay"),
        frames=[("send", FRAME_MESSAGES[:1], "stay")],
    )
    capture = frames_camera(monkeypatch, tmp_path, camera)
    app = create_app(dsn=test_url, clips_dir=tmp_path, video_dir=tmp_path / "video")
    seen = {}

    with TestClient(app) as client:

        def health():
            if time.monotonic() - seen.get("asked", 0) < 0.25:
                return False
            seen["asked"] = time.monotonic()
            body = client.get("/health/cameras").json()
            if isinstance(body, dict):
                [body] = [v for v in body.values() if isinstance(v, list)]
            (entry,) = [e for e in body if e["camera_id"] == 7]
            frames = entry.get("frames") or {}
            if frames.get("reason") == "frame_timeout":
                seen["entry"] = entry
                seen["at"] = time.monotonic()
                seen["tracks_sent"] = [m for k, m, _ in camera.sent if k == "tracks"]
                return True
            return False

        run(capture, health, timeout_s=10.0, camera=camera)

    (last_frame,) = [at for kind, _, at in camera.sent if kind == "frames"]
    assert "at" in seen, "frames never showed frame_timeout"
    assert seen["at"] - last_frame <= 7.0
    assert seen["entry"]["frames"]["ok"] is False
    assert seen["entry"]["metadata"]["ok"] is True
    # every track sent so far is in the raw store, unchanged and in order
    assert raw(tmp_path)[: len(seen["tracks_sent"])] == seen["tracks_sent"]
    assert raw(tmp_path) == TRACK_MESSAGES[: len(raw(tmp_path))]


@pytest.mark.issue(600)
def test_46_350_frames_are_ok_again_after_the_reconnect(monkeypatch, tmp_path):
    camera = FakeCamera(
        ("send", TRACK_MESSAGES[:1], "stay"),
        frames=[
            ("send", FRAME_MESSAGES[:1], "stay"),
            ("every", FRAME_MESSAGES[1:6], 0.1, "stay"),
        ],
    )
    capture = frames_camera(
        monkeypatch, tmp_path, camera, frame_timeout_s=0.5, retry_delay_s=0.3
    )
    reasons = []

    def done():
        written = frames_status(tmp_path)
        if written:
            reasons.append((written["connected"], written["reason"]))
        return len(buffered(tmp_path)) == 6 and reasons[-1:] == [(True, None)]

    run(capture, done, camera=camera)

    assert (False, "frame_timeout") in reasons
    assert reasons[-1] == (True, None)
    assert reasons.index((False, "frame_timeout")) < len(reasons) - 1
