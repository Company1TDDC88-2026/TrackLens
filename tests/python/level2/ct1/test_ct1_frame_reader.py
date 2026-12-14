"""Tests for reading the frame buffer: read_frames of #598 CT1-FR139-04
(46-331 to 46-339) and replay of #599 CT1-FR142-01 (46-340 to 46-344).

#598 and #599 are implemented; none of these tests is marked xfail.
company1.ingestion.frame_buffer has
  read_frames(frames_dir, camera, cursor=None), yielding (kind, item, cursor)
    with kind "frame" (a frame record), "rejection" or "gap" (item is the
    name of the frame file lost), and a cursor (file name, complete lines
    read) to pass back;
  replay(lines, frames_dir, camera, now), now a function giving the UTC time;
  and the command python -m company1.ingestion.frame_buffer replay <file>
    --camera <id>.
The signature is fixed by #598; the layout and rules are ADR 0018, decisions
1 to 5, and data model 02, section 12. Where #598 leaves something open, the
tests assume: a file is read when the reader reaches it, so a file deleted
after the call listed the folder and before the reader got to it is a gap.
The frames are the synthetic ones of #599 (R3, #467). Imports of company1
stay inside the tests, so a missing module fails the test instead of the
whole test run.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from tests.python.ct1_support import (
    FRAME_CAMERA,
    FRAME_CASES,
    FRAME_LINES,
    expected_frame_records,
    frame_camera,
    frame_lines,
    frame_name,
)

LINES = frame_lines()
T0 = datetime(2026, 11, 10, 12, 0, 0, tzinfo=timezone.utc)
F1, F2, F3 = (frame_name(T0 + timedelta(seconds=10 * n)) for n in range(3))
FRAME_TOPIC = "com.axis.scene.frame.v1"


def write(frames_dir, name, lines, tail=""):
    path = frames_dir / "9" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write("".join(line + "\n" for line in lines) + tail)
    return path


def read(frames_dir, cursor=None, camera=None):
    from company1.ingestion.frame_buffer import read_frames

    return list(read_frames(frames_dir, camera or frame_camera(), cursor))


def refs(items):
    return [item["raw_ref"] for kind, item, _ in items if kind != "gap"]


def buffer(tmp_path):
    """F1 with frames 1 and 2, F2 with 3 to 5."""
    write(tmp_path, F1, LINES[:2])
    write(tmp_path, F2, LINES[2:])
    return tmp_path


@pytest.mark.issue(598)
def test_46_331_frames_come_in_file_and_line_order_with_cursors(tmp_path):
    items = read(buffer(tmp_path))

    assert [kind for kind, _, _ in items] == ["frame"] * 5
    assert refs(items) == [
        f"9/{F1}:1", f"9/{F1}:2", f"9/{F2}:1", f"9/{F2}:2", f"9/{F2}:3"
    ]  # fmt: skip
    assert [tuple(c) for _, _, c in items] == [
        (F1, 1), (F1, 2), (F2, 1), (F2, 2), (F2, 3)
    ]  # fmt: skip
    times = [json.loads(line)["params"]["data"]["timestamp"] for line in LINES]
    assert [item["frame_time"] for _, item, _ in items] == times
    assert all(item["camera_id"] == 9 for _, item, _ in items)
    # a camera folder that does not exist, or a buffer that does not exist
    assert read(tmp_path, camera=frame_camera(camera_id=4)) == []
    assert read(tmp_path / "missing") == []


@pytest.mark.issue(598)
def test_46_332_last_cursor_resumes_without_repeats_or_skips(tmp_path):
    whole = read(buffer(tmp_path))
    first = whole[:3]
    rest = read(tmp_path, first[-1][2])
    assert refs(first + rest) == refs(whole)

    # new lines in the last file and a new file are read once, after the cursor
    end = whole[-1][2]
    write(tmp_path, F2, LINES[:1])
    write(tmp_path, F3, LINES[1:2])
    later = read(tmp_path, end)
    assert refs(later) == [f"9/{F2}:4", f"9/{F3}:1"]
    assert read(tmp_path, later[-1][2]) == []


@pytest.mark.issue(598)
def test_46_333_only_frame_files_are_read(tmp_path):
    buffer(tmp_path)
    for name in ["notes.jsonl", "20261110T115959Z.jsonl", f"{F1}.tmp", "a.txt"]:
        (tmp_path / "9" / name).write_text(LINES[0] + "\n")

    assert refs(read(tmp_path)) == refs(read(buffer(tmp_path / "clean")))


@pytest.mark.issue(598)
def test_46_334_half_written_last_line_waits_until_it_is_complete(tmp_path):
    half = LINES[2][:40]
    path = write(tmp_path, F1, LINES[:2], tail=half)

    items = read(tmp_path)
    assert refs(items) == [f"9/{F1}:1", f"9/{F1}:2"]
    assert tuple(items[-1][2]) == (F1, 2)

    with open(path, "a") as f:
        f.write(LINES[2][40:] + "\n")
    (item,) = read(tmp_path, items[-1][2])
    assert item[0] == "frame"
    assert item[1]["raw_ref"] == f"9/{F1}:3"
    assert tuple(item[2]) == (F1, 3)


@pytest.mark.issue(598)
def test_46_335_missing_cursor_file_gives_one_gap_then_the_oldest_file(tmp_path):
    whole = read(buffer(tmp_path))
    write(tmp_path, F3, LINES[:1])
    (tmp_path / "9" / F1).unlink()  # pruned before the reader came back

    items = read(tmp_path, whole[1][2])  # cursor (F1, 2)

    assert [kind for kind, _, _ in items[:1]] == ["gap"]
    assert items[0][1] == F1
    assert refs(items) == [f"9/{F2}:1", f"9/{F2}:2", f"9/{F2}:3", f"9/{F3}:1"]
    assert [kind for kind, _, _ in items].count("gap") == 1
    # the gap's cursor resumes after the lost file: the gap is not repeated
    again = read(tmp_path, items[0][2])
    assert [kind for kind, _, _ in again] == ["frame"] * 4
    assert refs(again) == refs(items)


@pytest.mark.issue(598)
def test_46_336_file_deleted_while_reading_gives_a_gap_and_goes_on(tmp_path):
    from company1.ingestion.frame_buffer import read_frames

    write(tmp_path, F1, LINES[:2])
    write(tmp_path, F2, LINES[2:4])
    write(tmp_path, F3, LINES[4:])
    reader = read_frames(tmp_path, frame_camera())
    seen = [next(reader), next(reader)]  # all of F1
    (tmp_path / "9" / F2).unlink()

    seen += list(reader)  # never raises

    assert [kind for kind, _, _ in seen] == ["frame", "frame", "gap", "frame"]
    assert seen[2][1] == F2
    assert refs(seen) == [f"9/{F1}:1", f"9/{F1}:2", f"9/{F3}:1"]
    again = read(tmp_path, seen[2][2])
    assert [(kind, item["raw_ref"]) for kind, item, _ in again] == [
        ("frame", f"9/{F3}:1")
    ]


@pytest.mark.issue(598)
def test_46_337_cursor_beyond_its_file_raises(tmp_path):
    buffer(tmp_path)

    with pytest.raises(ValueError):
        read(tmp_path, (F1, 3))


@pytest.mark.issue(598)
def test_46_338_frame_time_stepping_back_or_jumping_is_no_gap(tmp_path):
    jump = json.loads(LINES[1])
    jump["params"]["data"]["timestamp"] = "2026-11-10T09:16:40.100000Z"  # +100 s
    jump["params"]["timestamp"] = "2026-11-10T09:16:40.805Z"
    write(tmp_path, F1, LINES[3:5] + [json.dumps(jump)])  # back 2.6 s, then on

    items = read(tmp_path)

    assert [kind for kind, _, _ in items] == ["frame"] * 3
    assert [item["frame_time"] for _, item, _ in items] == [
        "2026-11-10T09:15:00.300000Z",
        "2026-11-10T09:14:57.700000Z",
        "2026-11-10T09:16:40.100000Z",
    ]


@pytest.mark.issue(598)
def test_46_339_invalid_line_comes_as_a_rejection_with_its_cursor(tmp_path):
    bad = FRAME_CASES["invalid"][0]
    write(tmp_path, F1, [LINES[0], bad["line"], LINES[1]])

    items = read(tmp_path)

    assert [kind for kind, _, _ in items] == ["frame", "rejection", "frame"]
    assert items[1][1]["reason"] == bad["reason"]
    assert items[1][1]["raw_ref"] == f"9/{F1}:2"
    assert [tuple(c) for _, _, c in items] == [(F1, 1), (F1, 2), (F1, 3)]
    assert read(tmp_path, items[1][2])[0][1]["raw_ref"] == f"9/{F1}:3"


def replay(tmp_path, lines=LINES, camera=None, times=None):
    from company1.ingestion.frame_buffer import replay

    times = iter(times or [T0] * len(lines))
    return replay(lines, tmp_path, camera or frame_camera(), lambda: next(times))


def frame_files(frames_dir):
    return sorted(
        p.relative_to(frames_dir).as_posix() for p in frames_dir.rglob("*.jsonl")
    )


@pytest.mark.issue(599)
def test_46_340_replayed_frames_read_back_as_the_expected_records(tmp_path):
    replay(tmp_path)

    assert frame_files(tmp_path) == ["9/20261110T120000.000000Z.jsonl"]
    items = read(tmp_path)
    assert [kind for kind, _, _ in items] == ["frame"] * 5
    assert [item for _, item, _ in items] == expected_frame_records()


@pytest.mark.issue(599)
def test_46_341_replay_appends_every_line_unchanged_and_in_order(tmp_path):
    # now is asked for each line, as capture names its files
    times = [T0 + timedelta(seconds=6 * n) for n in range(5)]

    written = replay(tmp_path, times=times)

    names = [frame_name(times[n]) for n in (0, 2, 4)]
    assert frame_files(tmp_path) == [f"9/{name}" for name in names]
    assert list(dict.fromkeys(Path(p).name for p in written)) == names
    text = "".join((tmp_path / "9" / name).read_text() for name in names)
    assert text == "".join(line + "\n" for line in LINES)


@pytest.mark.issue(599)
def test_46_342_replay_refuses_and_writes_nothing(tmp_path):
    captured = frame_camera(
        capture_topics=[FRAME_TOPIC, "com.axis.scene.object_track.v1"]
    )
    with pytest.raises(ValueError):
        replay(tmp_path, camera=captured)
    track = json.loads(LINES[1])
    track["params"]["topic"] = "com.axis.scene.object_track.v1"
    with pytest.raises(ValueError):
        replay(tmp_path, lines=LINES[:2] + [json.dumps(track)] + LINES[2:])
    assert frame_files(tmp_path) == []

    # the command exits with 2, for a camera whose frames capture writes
    config = json.loads(FRAME_CAMERA.read_text())
    config["capture_topics"].append(FRAME_TOPIC)
    camera_file = tmp_path / "camera.json"
    camera_file.write_text(json.dumps(config))
    result = command(tmp_path / "frames", camera_file)
    assert result.returncode == 2, result.stderr
    assert not (tmp_path / "frames").exists() or frame_files(tmp_path / "frames") == []


def command(frames_dir, camera_file):
    env = dict(os.environ, CAMERA_CONFIG=str(camera_file), FRAMES_DIR=str(frames_dir))
    run = [sys.executable, "-m", "company1.ingestion.frame_buffer", "replay"]
    return subprocess.run(
        [*run, str(FRAME_LINES), "--camera", "9"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.issue(599)
def test_46_343_command_replays_into_frames_dir_at_the_real_time(tmp_path):
    before = datetime.now(timezone.utc)
    result = command(tmp_path, FRAME_CAMERA)
    after = datetime.now(timezone.utc)

    assert result.returncode == 0, result.stderr
    (name,) = frame_files(tmp_path)
    assert name.startswith("9/")
    started = datetime.strptime(name[2:], "%Y%m%dT%H%M%S.%fZ.jsonl")
    assert before <= started.replace(tzinfo=timezone.utc) <= after
    assert (tmp_path / name).read_text() == FRAME_LINES.read_text()


@pytest.mark.issue(599)
def test_46_344_replayed_files_are_pruned_like_any_other(tmp_path):
    from company1.ingestion.frame_buffer import prune

    replay(tmp_path)

    assert prune(tmp_path, T0 + timedelta(seconds=590)) == 0
    assert prune(tmp_path, T0 + timedelta(seconds=600)) == 1
    assert frame_files(tmp_path) == []
