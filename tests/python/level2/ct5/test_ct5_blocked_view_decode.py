"""#1285, FR-400/402/414: Blocked camera view on real video segments.
49-CT5-21 (test issue #1299).

Test contract, as in tests/python/level1/ct5/test_ct5_blocked_view_sampling.py,
plus: company1.video.blocked_view.decode(path) decodes the segment's first
frame with ffmpeg, in memory, as 64 x 36 greyscale bytes, and
Check(buffer_dir) uses it by default.

ffmpeg encodes the fictional scenes of tests/data/samples_data/ct5/
blocked_view.json into MPEG-TS segments under tmp_path, indexed as the video
buffer indexes them (company1.video.segments). Skipped without ffmpeg; the
level 2 job installs it.
"""

import importlib
import importlib.util
import shutil
import subprocess

import pytest
from tests.python.ct5_support import BLOCKED_VIEW, blocked_view_pixels

MODULE = "company1.video.blocked_view"
TIMES = BLOCKED_VIEW["buffer"]
VIDEO = BLOCKED_VIEW["video"]
WIDTH, HEIGHT = BLOCKED_VIEW["width"], BLOCKED_VIEW["height"]

pytestmark = [
    pytest.mark.issue(1285),
    pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="no ffmpeg"),
]


class MissingBlockedView(AssertionError):
    """The #1285 visual check is not implemented."""


def blocked_view():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingBlockedView(f"#1285 requires {MODULE}")
    module = importlib.import_module(MODULE)
    for name in ("decode", "Check"):
        if not hasattr(module, name):
            raise MissingBlockedView(f"#1285 requires {MODULE}.{name}")
    return module


def segment(scene):
    """One second of the scene, each pixel scaled up, as MPEG-TS bytes."""
    scale = VIDEO["scale"]
    pixels = blocked_view_pixels(scene)
    rows = [
        bytes(
            value for value in pixels[y * WIDTH : (y + 1) * WIDTH] for _ in range(scale)
        )
        for y in range(HEIGHT)
    ]
    frame = b"".join(row for row in rows for _ in range(scale))
    rate = VIDEO["frame_rate"]
    result = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-s",
            f"{WIDTH * scale}x{HEIGHT * scale}",
            "-r",
            str(rate),
            "-i",
            "pipe:0",
            "-c:v",
            "mpeg2video",
            "-q:v",
            "2",
            "-pix_fmt",
            "yuv420p",
            "-f",
            "mpegts",
            "pipe:1",
        ],
        input=frame * rate,
        capture_output=True,
        check=True,
    )
    return result.stdout


def test_49_ct5_21_real_segment_decoded_in_memory_and_classified(tmp_path):
    module = blocked_view()
    folder = tmp_path / "buffer"
    folder.mkdir()
    encoded = {scene: segment(scene) for scene in ("clear", "cover")}
    scenes = ["clear"] * TIMES["reference_samples"] + ["cover", "clear"]
    check = module.Check(folder)
    lines = []
    observations = []
    for k, scene in enumerate(scenes, 1):
        name = f"run-{k:06d}.ts"
        (folder / name).write_bytes(encoded[scene])
        end = TIMES["start"] + k * TIMES["interval"]
        lines.append(f"{name},{end - TIMES['segment_seconds']},{end}\n")
        (folder / "run.csv").write_text("".join(lines))
        observations.append(check.sample(end + TIMES["sample_lag"], enabled=True))

    pixels = module.decode(folder / "run-000001.ts")
    assert isinstance(pixels, bytes | bytearray)
    assert len(pixels) == WIDTH * HEIGHT
    assert all(observation.valid for observation in observations)
    *_, covered, cleared = observations
    assert covered.classification.blocked is True
    assert cleared.classification.blocked is False

    written = {folder / "run.csv"} | {
        folder / f"run-{k:06d}.ts" for k in range(1, len(scenes) + 1)
    }
    assert {path for path in tmp_path.rglob("*") if path.is_file()} == written
