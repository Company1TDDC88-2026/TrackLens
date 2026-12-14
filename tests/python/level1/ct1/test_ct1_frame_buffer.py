"""Tests for the frame buffer's files: append of #595 CT1-FR138-01 (46-308 to
46-310) and prune of #596 CT1-FR140-01 (46-317 to 46-319). Capture's use of
both is tested in level2/ct1/test_ct1_frame_capture.py.

#595 and #596 are implemented; none of these tests is marked xfail.
company1.ingestion.frame_buffer has
  append(frames_dir, camera_id, line, now) -> the path written, and
  prune(frames_dir, now) -> the number of files deleted,
where now is the capture computer's UTC time as an aware datetime, as
raw_store.append takes it. The layout is ADR 0018, decisions 1 and 2:
<FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl, a new file once the
newest name is 10 s or more before now, and a file deleted once its name is
more than 590 s before now. Imports of company1 stay inside the tests, so a
missing module fails the test instead of the whole test run.
"""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from tests.python.ct1_support import frame_lines, frame_name

LINES = frame_lines()
T0 = datetime(2026, 11, 10, 12, 0, 0, 123456, tzinfo=timezone.utc)


def append(frames_dir, line, now, camera_id=7):
    from company1.ingestion.frame_buffer import append

    return Path(append(frames_dir, camera_id, line, now))


def files(folder):
    return sorted(p.name for p in folder.glob("*.jsonl"))


def frame_file(frames_dir, moment, camera_id=7, text="x\n"):
    path = frames_dir / str(camera_id) / frame_name(moment)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


@pytest.mark.issue(595)
def test_46_308_append_writes_the_line_unchanged_to_a_file_named_now(tmp_path):
    first = append(tmp_path, LINES[0], T0)
    # a trailing newline is not doubled; the file is complete once append returns
    second = append(tmp_path, LINES[1] + "\n", T0 + timedelta(seconds=1))
    other = append(tmp_path, LINES[2], T0, camera_id=9)

    assert first == second == tmp_path / "7" / "20261110T120000.123456Z.jsonl"
    assert first.read_text() == LINES[0] + "\n" + LINES[1] + "\n"
    assert other == tmp_path / "9" / "20261110T120000.123456Z.jsonl"
    assert other.read_text() == LINES[2] + "\n"


@pytest.mark.issue(595)
def test_46_309_new_file_once_the_newest_is_10_s_old(tmp_path):
    first = append(tmp_path, LINES[0], T0)
    same = append(tmp_path, LINES[1], T0 + timedelta(seconds=9.999999))
    new = append(tmp_path, LINES[2], T0 + timedelta(seconds=10))
    still = append(tmp_path, LINES[3], T0 + timedelta(seconds=19.999999))

    assert same == first
    assert new.name == frame_name(T0 + timedelta(seconds=10))
    assert still == new
    assert files(tmp_path / "7") == [first.name, new.name]
    assert new.read_text() == LINES[2] + "\n" + LINES[3] + "\n"


@pytest.mark.issue(595)
def test_46_310_clock_behind_the_newest_name_keeps_the_newest_file(tmp_path):
    # e.g. after an NTP correction: never a name earlier than an existing one
    later = frame_file(tmp_path, T0 + timedelta(seconds=100), text="")
    frame_file(tmp_path, T0, text="")

    behind = append(tmp_path, LINES[0], T0 + timedelta(seconds=50))
    just_after = append(tmp_path, LINES[1], T0 + timedelta(seconds=109.999999))
    moved_on = append(tmp_path, LINES[2], T0 + timedelta(seconds=115))

    assert behind == just_after == later
    assert later.read_text() == LINES[0] + "\n" + LINES[1] + "\n"
    assert moved_on.name == frame_name(T0 + timedelta(seconds=115))
    assert max(files(tmp_path / "7")) == moved_on.name


def prune(frames_dir, now):
    from company1.ingestion.frame_buffer import prune

    return prune(frames_dir, now)


@pytest.mark.issue(596)
def test_46_317_files_named_more_than_590_s_ago_are_deleted(tmp_path):
    now = T0 + timedelta(hours=1)
    kept = [
        frame_file(tmp_path, now - timedelta(seconds=590)),
        frame_file(tmp_path, now - timedelta(seconds=5), camera_id=9),
    ]
    deleted = [
        frame_file(tmp_path, now - timedelta(seconds=590, microseconds=1)),
        # written just now, but its oldest frame is 600 s old
        frame_file(tmp_path, now - timedelta(seconds=600), camera_id=9),
    ]
    # an old modification time does not matter either
    old = (now - timedelta(hours=2)).timestamp()
    os.utime(kept[0], (old, old))

    assert prune(tmp_path, now) == 2
    assert all(p.exists() for p in kept)
    assert not any(p.exists() for p in deleted)
    assert prune(tmp_path, now) == 0


@pytest.mark.issue(596)
def test_46_318_files_that_are_not_frame_files_are_kept(tmp_path):
    now = T0 + timedelta(hours=1)
    old = frame_file(tmp_path, now - timedelta(seconds=900))
    others = [
        tmp_path / "7" / "notes.txt",
        tmp_path / "7" / "20261110T120000Z.jsonl",
        tmp_path / "7" / f"{old.name}.tmp",
        tmp_path / "7" / "replay.jsonl",
        tmp_path / old.name,  # not in a camera folder
    ]
    stamp = (now - timedelta(hours=2)).timestamp()
    for path in others:
        path.write_text("x\n")
        os.utime(path, (stamp, stamp))

    assert prune(tmp_path, now) == 1
    assert not old.exists()
    assert all(path.exists() for path in others)


@pytest.mark.issue(596)
def test_46_319_prune_does_not_wait_for_a_reader(tmp_path):
    now = T0 + timedelta(hours=1)
    old = frame_file(tmp_path, now - timedelta(seconds=600), text=LINES[0] + "\n")

    with open(old) as reader:
        assert prune(tmp_path, now) == 1
        assert not old.exists()
        assert reader.readline() == LINES[0] + "\n"  # the reader still reads it
        written = append(tmp_path, LINES[1], now)

    assert written.read_text() == LINES[1] + "\n"
