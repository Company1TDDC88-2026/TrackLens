"""Video buffer and clip service tests. The ffmpeg tests record a synthetic
live stream (ffmpeg's test pattern, encoded like the camera's: H.264 with a
keyframe per second) instead of the camera, and are skipped without ffmpeg.

The clip service and the stills read each camera's video from
<VIDEO_BUFFER_DIR>/<camera_id>/ (#320). The event image tests of #328 and
#635 use data in mocks_data/ct1/event-image."""

import json
import shutil
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest

from company1.video import buffer, clips, segments

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="no ffmpeg")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def feed(port):
    """A live stream like the camera's, served once on port."""
    return subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-re",
         "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=15",
         "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
         "-g", "15", "-f", "mpegts", f"tcp://127.0.0.1:{port}?listen=1"],
    )  # fmt: skip


def wait_for(condition, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.2)
    return False


def start_buffer(port, out):
    stop = threading.Event()
    thread = threading.Thread(
        target=buffer.run,
        args=(f"tcp://127.0.0.1:{port}", out),
        kwargs={"segment_s": 1.0, "keep_s": 120, "stop": stop, "log": lambda _: None},
    )
    thread.start()
    return stop, thread


@pytest.fixture(scope="module")
def recording(tmp_path_factory):
    """About eight seconds of buffered test video, in camera 1's folder."""
    out = tmp_path_factory.mktemp("video") / "1"
    out.mkdir()
    port = free_port()
    feeder = feed(port)
    stop, thread = start_buffer(port, out)
    try:
        assert wait_for(lambda: len(segments.read(out)) >= 8, 30)
    finally:
        stop.set()
        thread.join(10)
        feeder.kill()
    return out


@needs_ffmpeg
@pytest.mark.issue(110)
def test_41_64_buffer_records_wall_clock_segments(recording):
    found = segments.read(recording)
    now = time.time()
    assert all(now - 60 < s.start < s.end <= now for s in found)
    for a, b in zip(found, found[1:]):
        assert b.start - a.end < clips.GAP_S  # continuous
        assert 0.5 < a.end - a.start < 1.5  # one keyframe interval each


@needs_ffmpeg
@pytest.mark.issue(110)
def test_41_65_buffer_restarts_when_the_stream_drops(tmp_path):
    port = free_port()
    first = feed(port)
    stop, thread = start_buffer(port, tmp_path)
    try:
        assert wait_for(lambda: len(segments.read(tmp_path)) >= 2, 20)
        first.kill()
        first.wait()
        second = feed(port)
        try:
            runs = lambda: {s.path.name.split("-")[0] for s in segments.read(tmp_path)}  # noqa: E731
            assert wait_for(lambda: len(runs()) >= 2, 30), "no second run"
        finally:
            second.kill()
    finally:
        stop.set()
        thread.join(10)


def store_event(conn, event_id, moment, **fields):
    from company1.store.load import INSERT, row

    stamp = datetime.fromtimestamp(moment, timezone.utc).isoformat()
    conn.execute(
        INSERT,
        row(
            {
                "event_id": event_id,
                "camera_id": 1,
                "object_track_id": "00000000-0000-0000-0000-000000000001",
                "event_type": "wrong_direction",
                "event_time": stamp,
                "bounding_box": {"left": 0, "right": 1, "top": 0, "bottom": 1},
                "config_version": "cfg-test",
                **fields,
            }
        ),
    )


def clip_row(conn, event_id):
    return conn.execute(
        "SELECT clip_status, clip_path, clip_start_time FROM micro_event"
        " WHERE event_id = %s",
        (event_id,),
    ).fetchone()


@needs_ffmpeg
@pytest.mark.issue(110)
@pytest.mark.issue(320)
def test_41_66_clip_service_settles_every_kind_of_event(conn, recording, tmp_path):
    found = segments.read(recording)
    middle = (found[0].start + found[-1].end) / 2
    store_event(conn, "inside", middle)
    store_event(conn, "early", found[0].start + 0.5)  # pre-window before the video
    store_event(conn, "old", found[0].start - 3600)
    store_event(conn, "future", found[-1].end + 3600)
    clips_dir = tmp_path / "clips"

    settled = clips.step(
        conn, recording.parent, clips_dir, pre_s=1.5, post_s=1.5, log=lambda _: None
    )

    assert settled == 3
    status, path, start = clip_row(conn, "inside")
    assert (status, path) == ("ready", "clips/inside.mp4")
    assert start.timestamp() <= middle - 1.5 + clips.GAP_S
    duration = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(clips_dir / "inside.mp4")],
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    assert 3.0 <= float(duration) <= 5.5
    assert clip_row(conn, "early")[0] == "partial"
    assert clip_row(conn, "old") == ("unavailable", None, None)
    assert clip_row(conn, "future")[0] == "pending"  # its video is not there yet


@needs_ffmpeg
@pytest.mark.issue(118)
@pytest.mark.issue(110)
def test_41_139_clip_preserves_indexed_segment_timing(tmp_path):
    fixture = (
        Path(__file__).resolve().parents[3]
        / "data/samples_data/ct1/video/concat-timing.json"
    )
    timing = json.loads(fixture.read_text())
    source = tmp_path / "segment.ts"
    # Each indexed second contains a slightly shorter probed media duration,
    # as when host-timestamped frames arrive with gaps at segment boundaries.
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size=160x90:rate={timing['frame_rate']}",
            "-frames:v",
            str(timing["frame_count"]),
            "-vf",
            f"settb=1/{timing['time_base']},setpts=N*{timing['frame_ticks']}",
            "-fps_mode",
            "passthrough",
            "-enc_time_base",
            f"1:{timing['time_base']}",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-tune",
            "zerolatency",
            "-g",
            str(timing["frame_count"]),
            "-f",
            "mpegts",
            str(source),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    found = [
        segments.Segment(
            source,
            timing["start_epoch"] + i * timing["segment_s"],
            timing["start_epoch"] + (i + 1) * timing["segment_s"],
        )
        for i in range(timing["segment_count"])
    ]
    event = timing["start_epoch"] + timing["event_offset_s"]
    status, chosen = clips.plan(
        found,
        event - timing["pre_s"],
        event + timing["post_s"],
        now=found[-1].end,
        grace_s=30,
    )
    assert status == "ready"
    target = tmp_path / "clip.mp4"
    clips.cut(chosen, target)
    duration = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(target),
            ],
            text=True,
        )
    )
    pre_s = event - chosen[0].start
    assert pre_s >= timing["pre_s"]
    assert duration - pre_s >= timing["post_s"] - 1 / timing["frame_rate"]


@needs_ffmpeg
@pytest.mark.issue(173)
@pytest.mark.issue(320)
def test_41_304_snapshot_extracts_newest_segment(test_url, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    data = (
        Path(__file__).resolve().parents[4]
        / "tests/data/mocks_data/ct1/camera-snapshot"
    )
    scenario = json.loads((data / "scenario.json").read_text())
    video_dir = tmp_path / "video"
    camera_dir = video_dir / str(scenario["camera_id"])
    camera_dir.mkdir(parents=True)
    for filename, color in [("older.ts", "red"), ("newest.ts", "green")]:
        (camera_dir / filename).write_bytes((data / f"{color}.ts").read_bytes())
    (camera_dir / "fictional.csv").write_text(
        "".join(
            f"{s['file']},{scenario['now'] + s['start_offset']},{scenario['now'] + s['end_offset']}\n"
            for s in scenario["segments"]
        )
    )
    monkeypatch.setenv("CAMERA_CONFIG", str(data / "camera.json"))
    monkeypatch.setenv("SNAPSHOT_DIR", str(tmp_path / "snapshots"))
    monkeypatch.delenv("AXIS_USER", raising=False)
    monkeypatch.delenv("AXIS_PASSWORD", raising=False)
    monkeypatch.setattr(time, "time", lambda: scenario["now"])
    with TestClient(
        create_app(dsn=test_url, video_dir=video_dir, clips_dir=tmp_path / "clips")
    ) as client:
        response = client.post(f"/cameras/{scenario['camera_id']}/snapshot")
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].split(";")[0] == "image/jpeg"
        target = tmp_path / "snapshots" / f"{scenario['camera_id']}.jpg"
        assert target.read_bytes() == response.content
    decoded = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(target),
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    ).stdout
    assert len(decoded) == scenario["width"] * scenario["height"] * 3
    means = [sum(decoded[channel::3]) / (len(decoded) / 3) for channel in range(3)]
    assert means[1] > means[0] + 30 and means[1] > means[2] + 30, (
        "newest segment must be green, not older red"
    )


@needs_ffmpeg
@pytest.mark.issue(191)
@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="#191 not implemented yet"
)
def test_41_314_referenced_clip_is_never_overwritten(conn, tmp_path):
    from company1.store.load import INSERT, row

    data = (
        Path(__file__).resolve().parents[4]
        / "tests/data/mocks_data/ct1/clip-preservation"
    )
    scenario = json.loads((data / "cases.json").read_text())
    old, new = scenario["alias"]["old"], scenario["alias"]["new"]
    conn.execute(INSERT, row(old))
    conn.execute(INSERT, row(new))
    clip_dir = tmp_path / "clips"
    clip_dir.mkdir()
    target = clip_dir / f"{new['event_id']}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(data / "red.ts"),
            "-c",
            "copy",
            str(target),
        ],
        capture_output=True,
        check=True,
    )
    original = target.read_bytes()
    conn.execute(
        "UPDATE micro_event SET clip_status='ready',clip_path=%s,clip_start_time=event_time WHERE event_id=%s",
        (f"clips/{target.name}", old["event_id"]),
    )
    moment = datetime.fromisoformat(new["event_time"]).timestamp()
    video_dir = tmp_path / "video"
    start = moment - scenario["buffer_pre_s"]
    end = moment + scenario["buffer_post_s"]
    # in the root and in the camera's folder (#320), so this test of #191
    # does not depend on whether #320 is implemented
    for folder in [video_dir, video_dir / str(new["camera_id"])]:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "green.ts").write_bytes((data / "green.ts").read_bytes())
        (folder / "fictional.csv").write_text(
            "".join(
                f"green.ts,{start + i},{start + i + 1}\n"
                for i in range(int(end - start))
            )
        )
    clips.step(conn, video_dir, clip_dir, now=end + 1, log=lambda _: None)
    assert target.read_bytes() == original, (
        "a clip referenced by another event was overwritten"
    )
    assert (
        conn.execute(
            "SELECT clip_path FROM micro_event WHERE event_id=%s", (old["event_id"],)
        ).fetchone()[0]
        == f"clips/{target.name}"
    )


IMAGE_DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/ct1"
IMAGE = json.loads((IMAGE_DATA / "event-image/scenario.json").read_text())


def lay_image_video(root):
    """The scenario's buffer, in the root and in the camera's folder (#320), so
    the #328 tests do not depend on whether #320 is implemented."""
    for folder in [root, root / str(IMAGE["camera_id"])]:
        folder.mkdir(parents=True, exist_ok=True)
        rows = []
        for i, color in enumerate(IMAGE["segments"]):
            name = f"run-{i:06d}.ts"
            media = IMAGE_DATA / "camera-snapshot" / f"{color}.ts"
            (folder / name).write_bytes(media.read_bytes())
            start = IMAGE["start"] + i * IMAGE["segment_s"]
            rows.append(f"{name},{start:.6f},{start + IMAGE['segment_s']:.6f}\n")
        (folder / "run.csv").write_text("".join(rows))


def store_image_events(conn, *names, **fields):
    for name in names:
        data = IMAGE["events"][name]
        store_event(conn, data["event_id"], IMAGE["start"] + data["offset_s"], **fields)
    return [IMAGE["events"][name]["event_id"] for name in names]


def clip_pass(conn, root, clips_dir, records_dir=None):
    return clips.step(
        conn,
        root,
        clips_dir,
        pre_s=IMAGE["pre_s"],
        post_s=IMAGE["post_s"],
        now=IMAGE["start"] + IMAGE["now_offset_s"],
        log=lambda _: None,
        records_dir=records_dir,
    )


def image_path(conn, event_id):
    return conn.execute(
        "SELECT image_path FROM micro_event WHERE event_id = %s", (event_id,)
    ).fetchone()[0]


def rgb_frame(path):
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip


def color_of(path):
    """red or green, and the size in pixels, of an image decoded by ffmpeg."""
    frame = rgb_frame(path)
    pixels = len(frame) // 3
    red, green, _ = (sum(frame[c::3]) / pixels for c in range(3))
    return ("red" if red > green + 30 else "green" if green > red + 30 else "?"), pixels


@needs_ffmpeg
@pytest.mark.issue(328)
def test_42_105_image_is_the_frame_at_the_event_moment(conn, tmp_path):
    names = ["red", "green"]
    event_ids = store_image_events(conn, *names)
    lay_image_video(tmp_path / "video")
    clips_dir = tmp_path / "clips"

    # the image may be made in the clip's pass or in the next one
    for _ in range(2):
        clip_pass(conn, tmp_path / "video", clips_dir)

    for name, event_id in zip(names, event_ids):
        assert image_path(conn, event_id) == f"clips/{event_id}.jpg"
        color, pixels = color_of(clips_dir / f"{event_id}.jpg")
        assert color == IMAGE["events"][name]["color"], name
        assert pixels == IMAGE["width"] * IMAGE["height"]  # full resolution
    # written to a temporary file and renamed: nothing else is left
    assert {p.name for p in clips_dir.iterdir()} == {
        f"{event_id}.{kind}" for event_id in event_ids for kind in ["mp4", "jpg"]
    }


@needs_ffmpeg
@pytest.mark.issue(328)
def test_42_106_no_image_without_video_at_the_event(conn, tmp_path):
    after_video, old = store_image_events(conn, "after_video", "old")
    lay_image_video(tmp_path / "video")
    clips_dir = tmp_path / "clips"

    for _ in range(2):
        clip_pass(conn, tmp_path / "video", clips_dir)

    # a clip that ends before the event, and no clip at all
    assert clip_row(conn, after_video)[0] in {"ready", "partial"}
    assert clip_row(conn, old)[0] == "unavailable"
    assert image_path(conn, after_video) is None
    assert image_path(conn, old) is None
    assert not list(clips_dir.glob("*.jpg"))


@needs_ffmpeg
@pytest.mark.issue(328)
def test_42_107_clip_without_image_gets_it_on_a_later_pass(conn, tmp_path, monkeypatch):
    import os

    [event_id] = store_image_events(conn, "red")
    lay_image_video(tmp_path / "video")
    clips_dir = tmp_path / "clips"
    path = os.environ["PATH"]
    monkeypatch.setenv("REAL_FFMPEG", shutil.which("ffmpeg"))
    monkeypatch.setenv("PATH", f"{IMAGE_DATA / 'event-image/failing-ffmpeg'}:{path}")

    # the image fails: the clip is still settled, without an image
    clip_pass(conn, tmp_path / "video", clips_dir)
    clip = clip_row(conn, event_id)
    clip_bytes = (clips_dir / f"{event_id}.mp4").read_bytes()
    assert clip[0] == "ready"
    assert image_path(conn, event_id) is None
    assert not (clips_dir / f"{event_id}.jpg").exists()

    # the next passes, as after a fix, a crash or an upgrade, make the image
    monkeypatch.setenv("PATH", path)
    for _ in range(2):
        clip_pass(conn, tmp_path / "video", clips_dir)

    assert image_path(conn, event_id) == f"clips/{event_id}.jpg"
    assert color_of(clips_dir / f"{event_id}.jpg")[0] == "red"
    # making the image never changes the clip
    assert clip_row(conn, event_id) == clip
    assert (clips_dir / f"{event_id}.mp4").read_bytes() == clip_bytes


def lay_tracks(records_dir):
    """track.json's tracks as track_completed records, in the event's hour."""
    from company1.ingestion.records import hour_of

    data = json.loads((IMAGE_DATA / "event-image/track.json").read_text())
    moment = IMAGE["start"] + IMAGE["events"][data["event"]]["offset_s"]
    folder = records_dir / str(IMAGE["camera_id"]) / "track_completed/v1"
    folder.mkdir(parents=True)
    lines = [
        json.dumps(
            {
                "record_type": "track_completed",
                "camera_id": IMAGE["camera_id"],
                "payload": {
                    "track_id": track["track_id"],
                    "path": [
                        {
                            "t": datetime.fromtimestamp(
                                IMAGE["start"] + point["offset_s"], timezone.utc
                            ).isoformat(),
                            "box": point["box"],
                        }
                        for point in track["points"]
                    ],
                },
            }
        )
        for track in data["tracks"]
    ]
    hour = hour_of(datetime.fromtimestamp(moment, timezone.utc))
    (folder / f"{hour}.jsonl").write_text("\n".join(lines) + "\n")
    return data["event"]


@needs_ffmpeg
@pytest.mark.issue(328)
def test_42_234_image_is_the_frame_where_the_person_is_seen_best(conn, tmp_path):
    name = lay_tracks(tmp_path / "records")
    [event_id] = store_image_events(conn, name)
    lay_image_video(tmp_path / "video")
    clips_dir = tmp_path / "clips"

    for _ in range(2):
        clip_pass(conn, tmp_path / "video", clips_dir, tmp_path / "records")

    # the event is in a green segment; only the best view, at 2.0 s, is red
    color, pixels = color_of(clips_dir / f"{event_id}.jpg")
    assert color == "red"
    assert pixels == IMAGE["width"] * IMAGE["height"]


def assert_green_image_with_event_box(rgb):
    width, height = IMAGE["width"], IMAGE["height"]
    assert len(rgb) == width * height * 3
    green = sum(rgb[1::3])
    for channel in (0, 2):
        assert green > sum(rgb[channel::3]) + 30 * width * height, (
            "the event frame must have a green background"
        )

    def pixel(point):
        x, y = point
        start = (y * width + x) * 3
        return rgb[start : start + 3]

    for point in IMAGE["event_box_edge_pixels"]:
        r, g, b = pixel(point)
        assert r > max(g, b) + 30, f"the saved box's edge must be red at {point}"
    r, g, b = pixel(IMAGE["event_box_interior_pixel"])
    assert g > max(r, b) + 30, "the box's interior must still show the video"


@needs_ffmpeg
@pytest.mark.issue(635)
def test_46_397_rule_image_uses_event_time_and_saved_box(conn, tmp_path):
    records_dir = tmp_path / "records"
    name = lay_tracks(records_dir)
    [event_id] = store_image_events(
        conn, name, detector="rule", bounding_box=IMAGE["event_box"]
    )
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)
    image = clips_dir / f"{event_id}.jpg"

    clip_pass(conn, video_dir, clips_dir)
    assert image_path(conn, event_id) == f"clips/{image.name}"
    without_track = rgb_frame(image)
    assert_green_image_with_event_box(without_track)

    # Let the same settled clip get its missing image again, now with a track.
    conn.execute(
        "UPDATE micro_event SET image_path = NULL WHERE event_id = %s", (event_id,)
    )
    image.unlink()
    clip_pass(conn, video_dir, clips_dir, records_dir)

    assert image_path(conn, event_id) == f"clips/{image.name}"
    with_track = rgb_frame(image)
    assert_green_image_with_event_box(with_track)
    assert with_track == without_track, "track data must not affect a rule image"


@needs_ffmpeg
@pytest.mark.issue(635)
@pytest.mark.parametrize(
    "detector", ["statistical", None], ids=["statistical", "legacy"]
)
def test_46_400_statistical_and_legacy_images_use_seen_best(
    conn, tmp_path, monkeypatch, detector
):
    records_dir = tmp_path / "records"
    name = lay_tracks(records_dir)
    [event_id] = store_image_events(
        conn, name, detector=detector, bounding_box=IMAGE["event_box"]
    )
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)
    frame = Mock(wraps=clips.frame)
    monkeypatch.setattr(clips, "frame", frame)

    clip_pass(conn, video_dir, clips_dir, records_dir)

    # The fixture's first point for the event track is 2.0 s into the buffer.
    # The clip starts at 1.0 s, so the frame is 1.0 s into the clip.
    track = json.loads((IMAGE_DATA / "event-image/track.json").read_text())["tracks"][1]
    best_box = track["points"][0]["box"]
    frame.assert_called_once_with(clips_dir / f"{event_id}.mp4", 1.0, best_box)
    assert image_path(conn, event_id) == f"clips/{event_id}.jpg"


@needs_ffmpeg
@pytest.mark.issue(635)
@pytest.mark.parametrize(
    "detector", ["statistical", None], ids=["statistical", "legacy"]
)
def test_46_401_statistical_and_legacy_images_fall_back_to_the_event(
    conn, tmp_path, detector
):
    [event_id] = store_image_events(
        conn, "green", detector=detector, bounding_box=IMAGE["event_box"]
    )
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)
    records_dir = tmp_path / "records"
    records_dir.mkdir()

    clip_pass(conn, video_dir, clips_dir, records_dir)

    assert image_path(conn, event_id) == f"clips/{event_id}.jpg"
    assert_green_image_with_event_box(rgb_frame(clips_dir / f"{event_id}.jpg"))


@needs_ffmpeg
@pytest.mark.issue(635)
def test_46_402_stored_rule_image_is_preserved(conn, tmp_path, monkeypatch):
    [event_id] = store_image_events(
        conn, "green", detector="rule", bounding_box=IMAGE["event_box"]
    )
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)
    clip_pass(conn, video_dir, clips_dir)
    image = clips_dir / f"{event_id}.jpg"
    assert image_path(conn, event_id) == f"clips/{image.name}"
    # Simulate a previously stored view whose bytes differ from a new frame.
    original = (IMAGE_DATA / "camera-snapshot/red.jpg").read_bytes()
    image.write_bytes(original)
    frame = Mock(wraps=clips.frame)
    monkeypatch.setattr(clips, "frame", frame)

    clip_pass(conn, video_dir, clips_dir)

    frame.assert_not_called()
    assert image_path(conn, event_id) == f"clips/{image.name}"
    assert image.read_bytes() == original


# #1167 CT5-FR212-02 (FR-216, ADR 0022 decision 5): a camera-level event has
# no track, so its image is the whole-image box at event_time. Test issue #1175.
CT5_DATA = Path(__file__).resolve().parents[4] / "tests/data/samples_data/ct5"
OBSTRUCTION = json.loads((CT5_DATA / "obstruction_delivery.json").read_text())["event"]


def store_trackless_event(conn):
    keys = ("event_type", "detector", "bounding_box", "attributes")
    fields = {key: OBSTRUCTION[key] for key in keys}
    return store_image_events(conn, "green", object_track_id=None, **fields)


@needs_ffmpeg
@pytest.mark.issue(1167)
def test_48_ct5_21_trackless_image_skips_track_lookup_and_uses_whole_image_box(
    conn, tmp_path, monkeypatch
):
    records_dir = tmp_path / "records"
    lay_tracks(records_dir)
    [event_id] = store_trackless_event(conn)
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)
    lookup = Mock(wraps=clips.track_path)
    monkeypatch.setattr(clips, "track_path", lookup)
    frame = Mock(wraps=clips.frame)
    monkeypatch.setattr(clips, "frame", frame)

    for _ in range(2):  # the image may come in the clip's pass or the next
        clip_pass(conn, video_dir, clips_dir, records_dir)

    lookup.assert_not_called()
    _, _, start = clip_row(conn, event_id)
    moment = IMAGE["start"] + IMAGE["events"]["green"]["offset_s"]
    frame.assert_called_once_with(
        clips_dir / f"{event_id}.mp4",
        moment - start.timestamp(),
        OBSTRUCTION["bounding_box"],
    )
    assert image_path(conn, event_id) == f"clips/{event_id}.jpg"


@needs_ffmpeg
@pytest.mark.issue(1167)
def test_48_ct5_22_trackless_clip_is_cut_around_event_time(conn, tmp_path):
    [event_id] = store_trackless_event(conn)
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)

    clip_pass(conn, video_dir, clips_dir)

    status, path, start = clip_row(conn, event_id)
    assert (status, path) == ("ready", f"clips/{event_id}.mp4")
    moment = IMAGE["start"] + IMAGE["events"]["green"]["offset_s"]
    # cut at a segment boundary up to one segment before event_time - pre_s
    window_start = moment - IMAGE["pre_s"]
    assert window_start - IMAGE["segment_s"] <= start.timestamp() <= window_start
    assert (clips_dir / f"{event_id}.mp4").exists()


# #1289 CT5-FR413-01 (FR-413): Blocked camera view gets its media the same way.
# The clip service needs no change for it, so these are not xfail. Test issue
# #1311.
BLOCKED_VIEW = json.loads((CT5_DATA / "blocked_view_event.json").read_text())


def store_blocked_view(conn, derived, name):
    from company1.derivation.watch import publish
    from company1.store.event_id import event_id
    from company1.store.load import step
    from company1.video.blocked_view import EVENT_FILE

    moment = IMAGE["start"] + BLOCKED_VIEW["event_offsets_s"][name]
    event = {**BLOCKED_VIEW["event"], "camera_id": IMAGE["camera_id"]}
    event["event_time"] = datetime.fromtimestamp(moment, timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ"
    )
    confirmation = moment + event["attributes"]["confirmation_seconds"]
    event["attributes"] = {
        **event["attributes"],
        "confirmation_time": datetime.fromtimestamp(
            confirmation, timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
    }
    event["event_id"] = event_id(
        camera_id=event["camera_id"],
        event_type=event["event_type"],
        detector=event["detector"],
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
    )
    events_dir = derived / "micro_event"
    events_dir.mkdir()
    publish(events_dir, [event], filename=EVENT_FILE)
    assert step(conn, derived) == 1
    return event


@needs_ffmpeg
@pytest.mark.issue(1289)
def test_49_ct5_99_blocked_view_image_uses_whole_image_box_without_track_lookup(
    conn, tmp_path, monkeypatch
):
    records_dir = tmp_path / "records"
    lay_tracks(records_dir)
    event = store_blocked_view(conn, tmp_path, "green")
    event_id = event["event_id"]
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)
    lookup = Mock(wraps=clips.track_path)
    monkeypatch.setattr(clips, "track_path", lookup)
    frame = Mock(wraps=clips.frame)
    monkeypatch.setattr(clips, "frame", frame)

    for _ in range(2):  # the image may come in the clip's pass or the next
        clip_pass(conn, video_dir, clips_dir, records_dir)

    lookup.assert_not_called()
    _, _, start = clip_row(conn, event_id)
    moment = IMAGE["start"] + BLOCKED_VIEW["event_offsets_s"]["green"]
    frame.assert_called_once_with(
        clips_dir / f"{event_id}.mp4",
        moment - start.timestamp(),
        event["bounding_box"],
    )
    assert image_path(conn, event_id) == f"clips/{event_id}.jpg"


@needs_ffmpeg
@pytest.mark.issue(1289)
def test_49_ct5_100_blocked_view_clip_is_cut_around_event_time(
    conn, test_url, tmp_path
):
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    event = store_blocked_view(conn, tmp_path, "green")
    event_id = event["event_id"]
    video_dir, clips_dir = tmp_path / "video", tmp_path / "clips"
    lay_image_video(video_dir)

    clip_pass(conn, video_dir, clips_dir)

    status, path, start = clip_row(conn, event_id)
    assert (status, path) == ("ready", f"clips/{event_id}.mp4")
    moment = IMAGE["start"] + BLOCKED_VIEW["event_offsets_s"]["green"]
    # cut at a segment boundary up to one segment before event_time - pre_s
    window_start = moment - IMAGE["pre_s"]
    assert window_start - IMAGE["segment_s"] <= start.timestamp() <= window_start
    assert (clips_dir / f"{event_id}.mp4").exists()

    with TestClient(create_app(dsn=test_url, clips_dir=clips_dir)) as client:
        feed = client.get("/events/feed", params={"event_type": "blocked_view"})
        assert feed.status_code == 200
        [notification] = feed.json()["events"]
        assert notification["event_id"] == event_id
        response = client.get(f"/events/{event_id}")
        assert response.status_code == 200
        detail = response.json()
        for field in ("event_time", "object_track_id", "attributes", "bounding_box"):
            assert detail[field] == event[field]
        confirmation = datetime.fromisoformat(detail["attributes"]["confirmation_time"])
        assert confirmation.timestamp() > moment + IMAGE["post_s"]
        assert detail["clip"]["path"] == path
        assert client.get(f"/{path}").status_code == 200
        assert client.get(f"/{detail['image_path']}").status_code == 200


@needs_ffmpeg
@pytest.mark.issue(1289)
def test_49_ct5_101_blocked_view_without_video_keeps_its_event(conn, tmp_path):
    event = store_blocked_view(conn, tmp_path, "old")
    event_id = event["event_id"]
    lay_image_video(tmp_path / "video")

    for _ in range(2):
        clip_pass(conn, tmp_path / "video", tmp_path / "clips")

    assert clip_row(conn, event_id) == ("unavailable", None, None)
    assert image_path(conn, event_id) is None
    stored = conn.execute(
        "SELECT event_type, detector, bounding_box, attributes FROM micro_event"
        " WHERE event_id = %s",
        (event_id,),
    ).fetchone()
    assert stored == tuple(
        event[key] for key in ("event_type", "detector", "bounding_box", "attributes")
    )
