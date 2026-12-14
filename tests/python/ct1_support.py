"""Test data and small helpers shared by the CT1 tests in level1/ct1 and
level2/ct1. Imported as tests.python.ct1_support, like tests.ci.

Two sets of camera configs are used:
- CAMERA_CONFIG and SECOND_CAMERA (cameras 7 and 9 at HOST and SECOND_HOST)
  for capture, the video buffer and the camera clock;
- HALLWAY_CAMERA and HALLWAY_SECOND_CAMERA (cameras 1 and 2 at HALLWAY_HOST
  and HALLWAY_SECOND_HOST) for the normaliser and the records, matching the
  hallway recording.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "tests/data"

CAMERA_CONFIG = DATA / "samples_data/ct1/config/camera.json"
SECOND_CAMERA = DATA / "samples_data/ct1/config/camera_2.json"
# CAMERA_CONFIG without the frame topic: the track capture tests hold one
# connection per camera, which a camera with frames does not (#595)
TRACK_CAMERA = DATA / "samples_data/ct1/config/camera_tracks.json"
HOST = "mock-camera.invalid"  # the host in CAMERA_CONFIG
SECOND_HOST = "mock-camera-2.invalid"  # the host in SECOND_CAMERA

NORMALISER = DATA / "samples_data/ct1/normaliser"
HALLWAY_CAMERA = NORMALISER / "camera.json"
HALLWAY_SECOND_CAMERA = NORMALISER / "camera_2.json"
HALLWAY_HOST = "hallway-camera.invalid"
HALLWAY_SECOND_HOST = "hallway-camera-2.invalid"  # the host of HALLWAY_SECOND_CAMERA
HALLWAY = DATA / "samples_data/derivation/hallway-3-away-3-toward.jsonl"

MESSAGES = DATA / "samples_data/ct1/raw_store/messages.jsonl"
# track messages only, for capture: frame messages go to the frame buffer (#595)
CAPTURE_MESSAGES = DATA / "samples_data/ct1/capture/messages.jsonl"
INVALID = NORMALISER / "invalid-lines.json"
UNFINISHED = DATA / "samples_data/ct1/unfinished-line"

# the video buffer, clips and camera clock (#47 to #50, #141, #320)
VIDEO = json.loads((DATA / "samples_data/ct1/video/events.json").read_text())
START = VIDEO["capture_start"]
NO_CREDENTIALS = "AXIS_USER and AXIS_PASSWORD must be set, see .env.example"

FRAMES = "com.axis.scene.frame.v1"
TRACKS = "com.axis.scene.object_track.v1"


def message_lines():
    """The sample camera messages of the raw store tests."""
    return MESSAGES.read_text().splitlines()


def capture_lines():
    """Four track messages, as the camera sends them, for the capture tests."""
    return CAPTURE_MESSAGES.read_text().splitlines()


def hallway_lines():
    """The anonymised hallway recording from #109, one message per line."""
    return HALLWAY.read_text().splitlines()


def raw_lines(tmp_path):
    """Every line capture stored under tmp_path/raw, file by file."""
    return [
        line
        for path in sorted((tmp_path / "raw").rglob("*.jsonl"))
        for line in path.read_text().splitlines()
    ]


def with_credentials(monkeypatch):
    """Fictional camera credentials, as .env gives them."""
    monkeypatch.setenv("AXIS_USER", "fictional-user")
    monkeypatch.setenv("AXIS_PASSWORD", "fictional-password")


def without_credentials(monkeypatch):
    """The environment of a terminal where .env was never loaded."""
    for name in ["AXIS_USER", "AXIS_PASSWORD", "VIDEO_SOURCE"]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CAMERA_CONFIG", str(CAMERA_CONFIG))


def record_segments(buffer_dir, until_offset_s):
    """Write a buffer that recorded from capture start to start + until_offset_s,
    in the index format of company1.video.segments."""
    buffer_dir.mkdir(parents=True, exist_ok=True)
    step = VIDEO["segment_s"]
    rows = []
    for i in range(int(until_offset_s / step)):
        name = f"run-{i:06d}.ts"
        (buffer_dir / name).write_bytes(b"video")
        rows.append(f"{name},{START + i * step:.6f},{START + (i + 1) * step:.6f}\n")
    (buffer_dir / "run.csv").write_text("".join(rows))


# the frame buffer (#595 to #600, #605, ADR 0018); frames are synthetic (R3, #467)
FRAME_DATA = DATA / "samples_data/ct1/frames"
FRAME_CAMERA = FRAME_DATA / "camera.json"  # camera 9, with image, no frame topic
FRAME_LINES = FRAME_DATA / "frames.jsonl"
FRAME_CASES = json.loads((FRAME_DATA / "frame-cases.json").read_text())
FRAME_RECORDS = DATA / "expected_results/ct1/frames/records.jsonl"
# every frame file name: the capture computer's UTC time, fixed width
FRAME_NAME = "%Y%m%dT%H%M%S.%fZ.jsonl"


def frame_lines():
    """The five synthetic frame messages of #599, one per line."""
    return FRAME_LINES.read_text().splitlines()


def expected_frame_records():
    return [json.loads(line) for line in FRAME_RECORDS.read_text().splitlines()]


def frame_camera(**changes):
    """Camera 9 of FRAME_CAMERA, as load_camera_config gives it."""
    import dataclasses

    from company1.config import load_camera_config

    return dataclasses.replace(load_camera_config(FRAME_CAMERA), **changes)


def frame_name(moment):
    """The frame-file name for a UTC datetime."""
    return moment.strftime(FRAME_NAME)


def as_kind(result):
    """normalise_frame's result as (kind, item): the issue fixes the record and
    the rejection, not the wrapping, so a bare record or rejection is accepted
    as well as a ("frame" | "rejection", item) pair."""
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[0], str):
        kind, item = result
        return ("frame" if kind in ("frame", "record") else kind), item
    assert isinstance(result, dict), result
    return ("rejection" if "rejection_id" in result else "frame"), result
