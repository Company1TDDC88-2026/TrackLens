"""W-T 41-54–63: fast video configuration, planning and clock unit tests.
47-CT1-130 (#949): the clip service never reads a deleted event.

The existing five-second partial-coverage behavior is preserved; the requirement
conflict in #62 remains unresolved and is not settled by these tests.
"""

import os

import pytest

from company1.video import buffer, clips, clock, segments
from company1.video.segments import Segment

pytestmark = pytest.mark.issue(110)


def seg(start, end):
    return Segment(path=None, start=start, end=end)


def test_41_54_camera_url_quotes_credentials_and_logs_hide_them():
    url = buffer.camera_url("192.168.0.95", "stu dent", "p@ss:word")
    assert url.startswith("rtsp://stu%20dent:p%40ss%3Aword@192.168.0.95/")
    assert "videocodec=h264" in url
    assert buffer.redact(url).startswith("rtsp://***@192.168.0.95/")
    assert "p%40ss" not in buffer.redact(url)


def test_41_55_rtsp_options_only_for_rtsp_sources(tmp_path):
    rtsp = buffer.command("rtsp://cam/x", tmp_path, "1", 1.0, 10)
    other = buffer.command("tcp://127.0.0.1:1", tmp_path, "1", 1.0, 10)
    assert "-rtsp_transport" in rtsp
    assert "-rtsp_transport" not in other
    assert other[other.index("-segment_list_size") + 1] == "10"


def test_41_56_read_skips_unusable_rows(tmp_path):
    for name in ["1-000000.ts", "1-000001.ts", "1-000003.ts"]:
        (tmp_path / name).write_bytes(b"")
    (tmp_path / "1.csv").write_text(
        "1-000000.ts,0.000000,100.5\n"  # first of a run: start reported as 0
        "1-000001.ts,100.5,101.5\n"
        "1-000002.ts,101.5,102.5\n"  # already pruned
        "1-000003.ts,102.5,103.5\n"
        "half a row\n"
    )
    assert [(s.path.name, s.start) for s in segments.read(tmp_path)] == [
        ("1-000001.ts", 100.5),
        ("1-000003.ts", 102.5),
    ]


def test_41_57_plan_waits_until_the_window_is_recorded():
    found = [seg(100, 101), seg(101, 102)]
    assert clips.plan(found, 100, 104, now=105, grace_s=30) is None


def test_41_58_plan_ready_partial_unavailable():
    found = [seg(t, t + 1) for t in range(100, 120)]
    assert clips.plan(found, 105, 115, now=200, grace_s=30)[0] == "ready"
    # window starts before the buffer did (FR-010)
    assert clips.plan(found, 95, 105, now=200, grace_s=30)[0] == "partial"
    holed = [s for s in found if s.start != 110]
    assert clips.plan(holed, 105, 115, now=200, grace_s=30)[0] == "partial"
    assert clips.plan(found, 50, 60, now=200, grace_s=30) == ("unavailable", [])


def test_41_59_five_second_pre_event_window_determines_incomplete_label():
    found = [seg(t, t + 1) for t in range(100, 116)]
    assert clips.plan(found, 99, 109, now=120, grace_s=30)[0] == "partial"
    # At six seconds after capture began the entire required pre-window exists.
    assert clips.plan(found, 101, 111, now=120, grace_s=30)[0] == "ready"


def test_41_60_five_seconds_of_video_survive_buffer_pruning(tmp_path):
    for t in range(96, 102):
        path = tmp_path / f"{t}.ts"
        path.write_bytes(b"video")
        os.utime(path, (t, t))
    assert buffer.prune(tmp_path, keep_s=5, now=101) == 0
    assert len(list(tmp_path.glob("*.ts"))) == 6
    assert buffer.prune(tmp_path, keep_s=5, now=102) == 1


def test_41_61_plan_settles_after_grace_when_the_buffer_is_down():
    found = [seg(100, 101), seg(101, 102)]  # recording stopped at 102
    assert clips.plan(found, 101, 105, now=120, grace_s=30) is None
    assert clips.plan(found, 101, 105, now=140, grace_s=30)[0] == "partial"


def test_41_62_prune_by_age(tmp_path):
    old, new = tmp_path / "1-000001.ts", tmp_path / "1-000002.ts"
    old.write_bytes(b""), new.write_bytes(b"")
    os.utime(old, (1000, 1000))
    os.utime(new, (2000, 2000))
    assert buffer.prune(tmp_path, keep_s=500, now=2100) == 1
    assert not old.exists() and new.exists()


def test_41_63_camera_time_is_sent_as_the_next_second_begins():
    assert clock.next_second(1790329286.25) == (1790329287, pytest.approx(0.75))
    assert clock.next_second(1790329286.0) == (1790329287, pytest.approx(1.0))


class Recorded:
    """A connection that records each query and finds no rows."""

    def __init__(self):
        self.queries = []

    def execute(self, sql, params=None):
        self.queries.append(" ".join(sql.lower().split()))
        return self

    def fetchall(self):
        return []


@pytest.mark.issue(949)
def test_47_ct1_130_clip_service_reads_no_deleted_event(tmp_path):
    conn = Recorded()

    clips.step(conn, tmp_path, tmp_path, now=0, log=lambda _: None)

    reads = [sql for sql in conn.queries if sql.startswith("select")]
    assert reads  # the pending clips and the missing images
    assert all("deleted_at is null" in sql for sql in reads), reads
