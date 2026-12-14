"""Tests for the rolling video buffer: #47 CT1: FR-007 Maintain rolling video
buffer from the monitored camera, its credentials check from #141 CT1: Clear
error when camera credentials are missing in clock and video buffer, and one
ffmpeg per camera from #320 CT1: FR-048 Record video, cut clips and take
stills for every configured camera.

All of them are implemented, so none is marked xfail. Recording a real stream
needs ffmpeg and is covered by level3/video/test_video.py. The #320 tests
start python -m company1.video.buffer with the fake ffmpeg of
mocks_data/ct1/fake-ffmpeg first on PATH, so they do not depend on how the
buffer runs one ffmpeg per camera. Imports of company1 stay inside the tests,
so a missing module fails the test instead of the whole test run. Shared CT1
test data and helpers are in tests/python/ct1_support.py.
"""

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from tests.python.ct1_support import (
    CAMERA_CONFIG,
    DATA,
    NO_CREDENTIALS,
    ROOT,
    SECOND_CAMERA,
    START,
    VIDEO,
    record_segments,
    without_credentials,
)

FAKE_FFMPEG = DATA / "mocks_data/ct1/fake-ffmpeg"


@pytest.mark.issue(47)
def test_41_113_buffer_copies_video_without_reencoding_in_configured_segments():
    from company1.video import buffer

    args = buffer.command("rtsp://camera.invalid/x", Path("/buffer"), "run", 2.0, 9)
    pairs = set(zip(args, args[1:]))

    assert ("-c", "copy") in pairs
    assert ("-map", "0:v") in pairs
    assert ("-segment_time", "2.0") in pairs
    # stamped with this computer's clock as video arrives (ADR 0008)
    assert ("-use_wallclock_as_timestamps", "1") in pairs


@pytest.mark.issue(47)
@pytest.mark.parametrize("keep_s", [5, 600])
def test_41_114_pruning_never_removes_the_last_five_seconds(tmp_path, keep_s):
    from company1.video import buffer

    now = START + 1000
    for age in [0, 1, 2, 3, 4, 5, keep_s + 1, keep_s + 10]:
        path = tmp_path / f"age-{age}.ts"
        path.write_bytes(b"video")
        os.utime(path, (now - age, now - age))

    buffer.prune(tmp_path, keep_s=keep_s, now=now)

    left = sorted(int(p.stem.split("-")[1]) for p in tmp_path.glob("*.ts"))
    assert left[:6] == [0, 1, 2, 3, 4, 5]
    assert keep_s + 1 not in left and keep_s + 10 not in left


@pytest.mark.issue(47)
def test_41_115_buffered_segments_cover_the_last_five_seconds(tmp_path):
    from company1.video import segments

    record_segments(tmp_path, until_offset_s=10)
    end = START + 10

    found = [s for s in segments.read(tmp_path) if s.end > end - 5]

    assert found[0].start <= end - 5
    assert found[-1].end >= end
    assert all(b.start - a.end <= 0.001 for a, b in zip(found, found[1:]))


@pytest.fixture
def recording(monkeypatch):
    """Replaces recording and ffmpeg in the video buffer; holds the source of
    every recording and the arguments of every process that was started."""
    import signal

    from company1.video import buffer

    started = {"run": [], "ffmpeg": []}

    def run(source, *args, **options):
        started["run"].append(source)

    def popen(args, **options):
        started["ffmpeg"].append(args)
        raise OSError("no ffmpeg in this test")

    monkeypatch.setattr(buffer, "run", run)
    monkeypatch.setattr(buffer.subprocess, "Popen", popen)
    # main reads its options from the command line and takes over SIGTERM
    monkeypatch.setattr(sys, "argv", ["buffer"])
    monkeypatch.setattr(signal, "signal", lambda *_: None)
    return started


@pytest.mark.issue(141)
def test_41_156_buffer_exits_with_credentials_message_and_starts_no_ffmpeg(
    monkeypatch, recording
):
    from company1.video import buffer

    without_credentials(monkeypatch)

    with pytest.raises(SystemExit) as stopped:
        buffer.main()
    assert stopped.value.code == NO_CREDENTIALS
    assert recording == {"run": [], "ffmpeg": []}


@pytest.mark.issue(141)
def test_41_157_buffer_with_video_source_needs_no_credentials(monkeypatch, recording):
    from company1.video import buffer

    without_credentials(monkeypatch)
    monkeypatch.setenv("VIDEO_SOURCE", VIDEO["other_source"])

    buffer.main()

    assert recording["run"] == [VIDEO["other_source"]]


def run_buffer(tmp_path, condition, timeout_s=10.0, **env):
    """Run python -m company1.video.buffer for both cameras, with the fake
    ffmpeg, until condition holds; then stop it as the container does.
    Returns what the buffer printed."""
    environment = dict(os.environ)
    environment.pop("VIDEO_SOURCE", None)
    environment.update(
        PATH=f"{FAKE_FFMPEG}{os.pathsep}{os.environ['PATH']}",
        PYTHONPATH=str(ROOT / "src/main/python"),
        PYTHONUNBUFFERED="1",
        FAKE_FFMPEG_LOG=str(tmp_path / "ffmpeg.log"),
        CAMERA_CONFIG=f"{CAMERA_CONFIG},{SECOND_CAMERA}",
        VIDEO_BUFFER_DIR=str(tmp_path / "video"),
        AXIS_USER="fictional-user",
        AXIS_PASSWORD="fictional-password",
        **env,
    )
    buffer = subprocess.Popen(
        [sys.executable, "-m", "company1.video.buffer"],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    deadline = time.monotonic() + timeout_s
    try:
        while not condition() and buffer.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
    finally:
        buffer.terminate()  # SIGTERM
        try:
            out, _ = buffer.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            buffer.kill()
            out, _ = buffer.communicate()
    return out


def ffmpeg_runs(tmp_path):
    """The arguments of every fake ffmpeg started so far."""
    log = tmp_path / "ffmpeg.log"
    if not log.exists():
        return []
    complete = log.read_text().split("\n")[:-1]
    return [line.rstrip("\x1f").split("\x1f") for line in complete]


def ffmpeg_output(args):
    """The input of one ffmpeg, and the folders of its segments and index."""
    source = args[args.index("-i") + 1]
    index = Path(args[args.index("-segment_list") + 1])
    return source, Path(args[-1]).parent, index.parent


def runs_for(tmp_path, host):
    from urllib.parse import urlsplit

    return [
        args
        for args in ffmpeg_runs(tmp_path)
        if urlsplit(ffmpeg_output(args)[0]).hostname == host
    ]


def old_segment(folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "old-000001.ts"
    path.write_bytes(b"video")
    long_ago = time.time() - 3600
    os.utime(path, (long_ago, long_ago))
    return path


@pytest.mark.issue(320)
@pytest.mark.parametrize("source", ["camera", "video_source"])
def test_42_93_buffer_records_every_camera_into_its_own_folder(tmp_path, source):
    video = tmp_path / "video"
    old = [old_segment(video / "7"), old_segment(video / "9")]
    from_before = old_segment(video)  # recorded before #320, in the root
    env = {"VIDEO_SOURCE": VIDEO["other_source"]} if source == "video_source" else {}

    def started_and_pruned():
        return len(ffmpeg_runs(tmp_path)) >= 2 and not any(p.exists() for p in old)

    run_buffer(tmp_path, started_and_pruned, **env)

    runs = [ffmpeg_output(args) for args in ffmpeg_runs(tmp_path)]
    # one ffmpeg per camera, each into its own folder
    assert sorted((segments, index) for _, segments, index in runs) == [
        (video / "7", video / "7"),
        (video / "9", video / "9"),
    ]
    inputs = {folder.name: url for url, folder, _ in runs}
    if source == "camera":
        assert "@mock-camera.invalid/" in inputs["7"]
        assert "@mock-camera-2.invalid/" in inputs["9"]
    else:
        assert inputs == {"7": VIDEO["other_source"], "9": VIDEO["other_source"]}
    # each camera's folder is pruned; the root is no longer read or pruned
    assert not any(p.exists() for p in old)
    assert from_before.exists()


@pytest.mark.issue(320)
def test_42_94_one_failing_stream_is_retried_while_the_other_records(tmp_path):
    out = run_buffer(
        tmp_path,
        lambda: len(runs_for(tmp_path, "mock-camera.invalid")) >= 2,
        FAKE_FFMPEG_FAIL_HOST="mock-camera.invalid",
    )

    # camera 7's stream failed and was retried; camera 9 kept its one ffmpeg
    assert len(runs_for(tmp_path, "mock-camera.invalid")) >= 2
    assert len(runs_for(tmp_path, "mock-camera-2.invalid")) == 1
    assert any(
        re.search(r"\b7\b", line) and re.search(r"stop|fail|retr|exit|error", line)
        for line in out.lower().splitlines()
    )
