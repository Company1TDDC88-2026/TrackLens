"""Tests for the camera status files of #324 CT1: FR-049 Report each
camera's delivery status through the Query API: 42-119 to 42-122. Capture
runs against two fake cameras (tests/python/ct1_fake_camera.py) and writes
<STATUS_DIR>/<camera_id>.json for each.

#324 is implemented, so none is marked xfail. Imports of company1 stay inside
the tests, so a missing module fails the test instead of the whole test run.
"""

import asyncio
import json
import time
from datetime import datetime, timezone

import pytest
from tests.python.ct1_fake_camera import FakeCamera, run_until, two_cameras
from tests.python.ct1_support import capture_lines

MESSAGES = capture_lines()

STATUS_KEYS = {"camera_id", "connected", "since", "reason", "http_status", "updated_at"}


def status(tmp_path, camera_id):
    """The camera's status file as capture last wrote it, or None."""
    path = tmp_path / "status" / f"{camera_id}.json"
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):  # not there yet, or not replaced whole
        return None


def utc_time(stamp):
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    assert moment.utcoffset().total_seconds() == 0, stamp
    return moment


def with_status(monkeypatch, tmp_path):
    monkeypatch.setenv("STATUS_DIR", str(tmp_path / "status"))


def connected(tmp_path, *camera_ids):
    return all((status(tmp_path, c) or {}).get("connected") is True for c in camera_ids)


@pytest.mark.issue(324)
def test_42_119_capture_writes_a_status_file_per_camera(monkeypatch, tmp_path):
    first = FakeCamera(("send", MESSAGES[:1], "stay"))
    second = FakeCamera(("send", MESSAGES[1:2], "stay"))
    capture = two_cameras(monkeypatch, tmp_path, first, second)
    with_status(monkeypatch, tmp_path)
    started = datetime.now(timezone.utc)

    asyncio.run(run_until(capture, lambda: connected(tmp_path, 7, 9)))

    now = datetime.now(timezone.utc)
    for camera_id in [7, 9]:
        written = status(tmp_path, camera_id)
        assert written is not None, camera_id
        assert set(written) == STATUS_KEYS
        assert written["camera_id"] == camera_id
        # the state when capture was stopped is not checked here (42-121)
        assert started <= utc_time(written["since"]) <= now
        assert started <= utc_time(written["updated_at"]) <= now


@pytest.mark.issue(324)
@pytest.mark.parametrize(
    "failure, reason, http_status",
    [
        (("send", MESSAGES[:1], "close"), "closed", None),
        (("heartbeat", MESSAGES[:1]), "heartbeat", None),
        (("deny", 401), "refused", 401),
        (("refuse",), "failed", None),
        (("raise",), "failed", None),
    ],
    ids=["closed", "heartbeat", "refused", "failed", "unexpected"],
)
def test_42_120_status_gives_the_reason_a_camera_stopped(
    monkeypatch, tmp_path, failure, reason, http_status
):
    failing = FakeCamera(failure)  # then it hangs until the connect timeout
    working = FakeCamera(("send", MESSAGES[1:2], "stay"))
    capture = two_cameras(
        monkeypatch, tmp_path, failing, working, connect_timeout_s=5.0
    )
    with_status(monkeypatch, tmp_path)
    started = datetime.now(timezone.utc)
    seen = {}

    def stopped():
        written = status(tmp_path, 7)
        if written and written.get("reason") == reason and connected(tmp_path, 9):
            seen.update(written)
            seen["text"] = (tmp_path / "status/7.json").read_text()
        return bool(seen)

    asyncio.run(run_until(capture, stopped))

    assert seen, f"camera 7 never reported {reason}"
    assert seen["connected"] is False
    assert seen["http_status"] == http_status
    assert started <= utc_time(seen["since"])
    # only fixed codes: no error text, URL or session token
    assert set(seen) - {"text"} == STATUS_KEYS
    assert "token" not in seen["text"].lower()
    assert "error" not in seen["text"].lower()


@pytest.mark.issue(324)
def test_42_121_clean_stop_writes_stopped(monkeypatch, tmp_path):
    first = FakeCamera(("send", MESSAGES[:1], "stay"))
    second = FakeCamera(("send", MESSAGES[1:2], "stay"))
    capture = two_cameras(monkeypatch, tmp_path, first, second)
    with_status(monkeypatch, tmp_path)

    # stopped with Ctrl-C once both are connected
    asyncio.run(run_until(capture, lambda: connected(tmp_path, 7, 9)))

    for camera_id in [7, 9]:
        written = status(tmp_path, camera_id)
        assert written is not None, camera_id
        assert written["connected"] is False, camera_id
        assert written["reason"] == "stopped"
        assert written["http_status"] is None


@pytest.mark.issue(324)
def test_42_122_status_is_refreshed_by_rename_at_least_every_5_s(monkeypatch, tmp_path):
    import os

    first = FakeCamera(("send", MESSAGES[:1], "stay"))
    second = FakeCamera(("send", MESSAGES[1:2], "stay"))
    capture = two_cameras(monkeypatch, tmp_path, first, second)
    with_status(monkeypatch, tmp_path)
    path = tmp_path / "status/7.json"
    samples = []  # (seconds since connected, inode, updated_at, since)

    def sample():
        written = status(tmp_path, 7)
        if written and written["connected"] is True:
            if not samples:
                sample.start = time.monotonic()
            try:
                inode = os.stat(path).st_ino
            except FileNotFoundError:
                return False
            moment = time.monotonic() - sample.start
            samples.append((moment, inode, written["updated_at"], written["since"]))
        return bool(samples) and samples[-1][0] > 6.0

    asyncio.run(run_until(capture, sample, timeout_s=15.0))

    assert samples and samples[-1][0] > 6.0, "camera 7 was not connected for 6 s"
    assert len({since for *_, since in samples}) == 1  # one state all along
    updates = sorted({(utc_time(u), inode) for _, inode, u, _ in samples})
    assert len(updates) >= 2, "updated_at was not refreshed within 6 s"
    gaps = [(b[0] - a[0]).total_seconds() for a, b in zip(updates, updates[1:])]
    assert max(gaps) <= 5.5
    # the file is replaced by a rename, which gives it a new inode; writing
    # into the file in place would keep one inode (a freed one can come back)
    assert len({inode for _, inode in updates}) >= 2
    assert {p.name for p in (tmp_path / "status").iterdir()} == {"7.json", "9.json"}
