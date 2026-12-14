"""#1164, FR-196/200: Camera obstruction registered in the frame rules
runtime. 48-CT5-14 (test issue #1172).

Test contract, derived from #1164 and the frame adapter contract of
#832-#834 (docs/deployment/README.md). The developer of #1164 may revise it:

company1.derivation.frame_detectors.camera_obstruction declares NAME
"camera_obstruction", EVENT_FILES ("camera_obstruction.statistical.jsonl",)
and create(). Its detector has the six adapter methods and
input_readiness(camera_id), with the meaning of the level 1 tests in
tests/python/level1/ct5/test_ct5_obstruction_windows.py. It returns no
events before #1165. reset(camera_id, "missing_buffer") is a gap the frame
reader reports. W comes from the camera's settings (#1170), so the test
gives the detector a configuration with window_seconds and version.

The frames go through CT1's FrameRulesRuntime with its Detectors harness
(#832), written as the frame.v1 messages capture stores. The first frame
file is deleted before it is read on, as when it is pruned, so the reader
reports a gap. A missing adapter raises MissingObstructionAdapter.
"""

import importlib.util
from datetime import UTC, datetime

import pytest
from tests.python.ct5_support import (
    OBSTRUCTION,
    OBSTRUCTION_EXPECTED,
    obstruction_frames,
    obstruction_record,
)
from tests.python.level2.ct1.test_ct1_frame_detectors import Detectors, file_name
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

from company1.config import load_settings
from company1.ingestion.frame_buffer import TIME_FORMAT, read_frames
from company1.ingestion.receiver import Receiver, Refused

MODULE = "company1.derivation.frame_detectors.camera_obstruction"
NAME = "camera_obstruction"
EVENT_FILE = "camera_obstruction.statistical.jsonl"
CASE = OBSTRUCTION["runtime"]
CAMERA = CASE["camera_id"]

pytestmark = [
    pytest.mark.issue(1164),
]


class MissingObstructionAdapter(AssertionError):
    """The #1164 frame adapter of Camera obstruction is not implemented."""


def write(detectors, part, file, line):
    """Append the part's frames to the camera's frame file; the next line."""
    frames = obstruction_frames([{"stream": CASE[part]}])
    for seconds in sorted(frames):
        record = obstruction_record(CAMERA, seconds, frames[seconds], line)
        detectors.write_line(CAMERA, raw_line(record), file=file)
        line += 1
    return line


def test_48_ct5_14_runtime_registers_adapter_and_reader_gap_gives_data_unavailable(
    tmp_path, monkeypatch
):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingObstructionAdapter(f"#1164 requires {MODULE}")
    detectors = Detectors(tmp_path, monkeypatch, [], cameras=(CAMERA,))
    line = write(detectors, "first_file", 0, 1)
    runtime = detectors.start()
    assert NAME in runtime.adapters
    assert runtime.adapter_files[NAME] == {EVENT_FILE}
    detector = runtime.adapters[NAME]
    configuration = {
        "window_seconds": OBSTRUCTION["window_seconds"],
        "version": "test-1172",
    }
    monkeypatch.setattr(
        detector, "configuration", lambda camera_id, store: dict(configuration)
    )
    expected = OBSTRUCTION_EXPECTED["runtime_readiness"]

    runtime.step()
    assert detector.input_readiness(CAMERA) == expected["first_file"]

    (detectors.frames / str(CAMERA) / file_name(0)).unlink()  # pruned
    write(detectors, "second_file", 1, line)
    runtime.step()
    assert detector.input_readiness(CAMERA) == expected["second_file"]


def test_refused_staging_upload_invalidates_window_with_short_timestamp_gap(
    tmp_path, monkeypatch
):
    case = CASE["refused_upload"]
    monkeypatch.setenv(
        "CAMERA_OBSTRUCTION_WINDOW_SECONDS", str(OBSTRUCTION["window_seconds"])
    )
    monkeypatch.setenv("FRAME_UPLOAD_GAPS", "1")
    detectors = Detectors(tmp_path, monkeypatch, [], cameras=(CAMERA,))
    line = write(detectors, "first_file", 0, 1)
    runtime = detectors.start()
    runtime.step()
    assert runtime.adapters[NAME].input_readiness(CAMERA) == "Available"

    refused_file = file_name(1)
    started = datetime.strptime(refused_file, TIME_FORMAT).replace(tzinfo=UTC)
    receiver = Receiver(
        load_settings({"FRAMES_DIR": str(detectors.frames)}),
        detectors.cameras,
        now=lambda: started.timestamp() + case["receiver_age_seconds"],
    )
    target = receiver.target(f"/uplink/frames/{CAMERA}/{refused_file}")
    frame = obstruction_record(CAMERA, case["frame_time"], [], line)
    with pytest.raises(Refused, match="expired"):
        receiver.put(target, (raw_line(frame) + "\n").encode(), offset=0, mtime=None)

    stream = obstruction_frames([{"stream": case["after_refusal"]}])
    for seconds, detections in sorted(stream.items()):
        line += 1
        frame = obstruction_record(CAMERA, seconds, detections, line)
        detectors.write_line(CAMERA, raw_line(frame), file=2)

    # The refusal is visible even after a runtime restart from before the gap.
    runtime = detectors.start()
    assert runtime.step()[NAME] == []
    assert runtime.adapters[NAME].input_readiness(CAMERA) == "Data unavailable"
    assert runtime.adapter_positions[NAME][CAMERA]["cursor"] == (
        file_name(2),
        len(stream),
    )
    assert all(
        kind == "frame"
        for kind, _, _ in read_frames(detectors.frames, detectors.cameras[0])
    )
