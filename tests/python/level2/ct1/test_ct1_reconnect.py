"""Tests for capture against a fake camera: #115 CT1: NFR-004 Reconnect
capture with a fresh token when the camera connection drops, 41-168 for
#154 CT1: Name raw-store files by arrival hour, with a host folder, and
42-87 to 42-89 for #317 CT1: FR-048 Capture every configured camera into
records. The status files of #324 are tested in test_ct1_status.py.

All of them are implemented, so none is marked xfail. The fake camera is in
tests/python/ct1_fake_camera.py. Capture writes its raw store and status files
under tmp_path in every test. The #115 tests set CONNECT_TIMEOUT_S and
RETRY_DELAY_S in company1.ingestion.capture low so they run fast. Imports of
company1 stay inside the tests, so a missing module fails the test instead of
the whole test run.
"""

import asyncio
import json
import re

import pytest
from tests.python.ct1_fake_camera import (
    FakeCamera,
    connect,
    prepare,
    run_until,
    two_cameras,
)
from tests.python.ct1_support import (
    HOST,
    INVALID,
    SECOND_HOST,
    TRACKS,
    capture_lines,
    raw_lines,
)

MESSAGES = capture_lines()


@pytest.mark.issue(115)
def test_41_135_closed_connection_gets_a_new_token_and_resubscribes(
    monkeypatch, tmp_path
):
    camera = FakeCamera(("send", MESSAGES[:2], "close"), ("send", MESSAGES[2:], "stay"))
    capture = prepare(monkeypatch, tmp_path, camera)

    asyncio.run(run_until(capture, lambda: len(camera.subscriptions) == 2))

    assert camera.tokens == ["token-1", "token-2"]
    assert "wssession=token-1" in camera.urls[0]
    assert "wssession=token-2" in camera.urls[1]
    assert [s["method"] for s in camera.subscriptions] == ["data-hub_v1:subscribe"] * 2


@pytest.mark.issue(115)
def test_41_136_unreachable_camera_times_out_logs_and_retries_after_delay(
    monkeypatch, tmp_path, capsys, caplog
):
    camera = FakeCamera(("hang",), ("send", MESSAGES[:1], "stay"))
    capture = prepare(
        monkeypatch, tmp_path, camera, connect_timeout_s=0.1, retry_delay_s=0.3
    )

    asyncio.run(run_until(capture, lambda: raw_lines(tmp_path) == MESSAGES[:1]))

    assert len(camera.attempts) == 2
    # timed out after 0.1 s, then waited the retry delay of 0.3 s
    assert camera.attempts[1] - camera.attempts[0] >= 0.35
    assert raw_lines(tmp_path) == MESSAGES[:1]
    out = capsys.readouterr()
    logged = (out.out + out.err + caplog.text).lower()
    assert any(word in logged for word in ["timeout", "timed out", "error"])


@pytest.mark.issue(115)
def test_41_137_messages_before_and_after_a_reconnect_are_all_appended(
    monkeypatch, tmp_path
):
    earlier = tmp_path / "raw" / HOST / TRACKS / "2026-10-01T09.jsonl"
    earlier.parent.mkdir(parents=True)
    earlier.write_text(MESSAGES[0] + "\n")
    before = {p: p.read_text() for p in (tmp_path / "raw").rglob("*.jsonl")}
    camera = FakeCamera(
        ("send", MESSAGES[1:3], "close"), ("send", MESSAGES[3:], "stay")
    )
    capture = prepare(monkeypatch, tmp_path, camera)

    asyncio.run(run_until(capture, lambda: len(raw_lines(tmp_path)) == 4))

    assert sorted(raw_lines(tmp_path)) == sorted(MESSAGES)
    for path, text in before.items():
        assert path.read_text().startswith(text)


@pytest.mark.issue(115)
def test_41_138_ctrl_c_stops_capture_cleanly_while_it_waits_to_retry(
    monkeypatch, tmp_path
):
    camera = FakeCamera(("refuse",))
    capture = prepare(monkeypatch, tmp_path, camera, retry_delay_s=30)
    outcome = {}

    async def scenario():
        task = asyncio.create_task(capture.main())
        while not camera.attempts and not task.done():
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.1)  # capture now waits 30 s before retrying
        task.cancel()
        try:
            await asyncio.wait_for(task, 1.0)
            outcome["result"] = "returned"
        except asyncio.CancelledError:
            outcome["result"] = "cancelled"
        except BaseException as error:
            outcome["result"] = repr(error)

    asyncio.run(scenario())

    # stops within a second, without an error and without a second attempt
    assert outcome["result"] == "cancelled"
    assert len(camera.attempts) == 1


@pytest.mark.issue(154)
def test_41_168_capture_stores_a_line_that_is_not_json_and_keeps_running(
    monkeypatch, tmp_path
):
    not_json = json.loads(INVALID.read_text())["unparseable_json"]
    camera = FakeCamera(("send", [MESSAGES[2], not_json, MESSAGES[0]], "stay"))
    capture = connect(monkeypatch, tmp_path, camera)

    asyncio.run(run_until(capture, lambda: len(raw_lines(tmp_path)) == 3))

    def stored(folder):
        files = sorted((tmp_path / "raw" / HOST / folder).glob("*.jsonl"))
        return [line for f in files for line in f.read_text().splitlines()]

    # everything is under the host capture connects to
    # the message after the bad line still arrives
    assert stored(TRACKS) == [MESSAGES[2], MESSAGES[0]]
    assert stored("_unparseable") == [not_json]


def stored(tmp_path, host):
    """Every line stored under the host's folder of the raw store."""
    files = sorted((tmp_path / "raw" / host).rglob("*.jsonl"))
    return sorted(line for f in files for line in f.read_text().splitlines())


def logged(capsys, caplog):
    out = capsys.readouterr()
    return out.out + out.err + caplog.text


def names_camera(log, camera_id, about):
    """True if a line of the log names the camera and matches about."""
    return any(
        re.search(rf"\b{camera_id}\b", line) and re.search(about, line.lower())
        for line in log.splitlines()
    )


@pytest.mark.issue(317)
def test_42_87_capture_connects_to_every_listed_camera(monkeypatch, tmp_path):
    first = FakeCamera(("send", MESSAGES[:2], "stay"))
    second = FakeCamera(("send", MESSAGES[2:], "stay"))
    capture = two_cameras(monkeypatch, tmp_path, first, second)

    asyncio.run(run_until(capture, lambda: len(raw_lines(tmp_path)) == 4))

    # one connection per camera, each with its own token
    assert len(first.subscriptions) == len(second.subscriptions) == 1
    assert all(HOST in url and SECOND_HOST not in url for url in first.urls)
    assert all(SECOND_HOST in url for url in second.urls)
    assert stored(tmp_path, HOST) == sorted(MESSAGES[:2])
    assert stored(tmp_path, SECOND_HOST) == sorted(MESSAGES[2:])


@pytest.mark.issue(317)
@pytest.mark.parametrize(
    "failure",
    [("send", MESSAGES[:1], "close"), ("deny", 401), ("raise",)],
    ids=["closed", "refused", "unexpected"],
)
def test_42_88_one_failing_camera_is_retried_while_the_other_keeps_writing(
    monkeypatch, tmp_path, capsys, caplog, failure
):
    failing = FakeCamera(failure, failure)
    # the other camera drops once too, so it writes before and after
    working = FakeCamera(
        ("send", MESSAGES[1:3], "close"), ("send", MESSAGES[3:], "stay")
    )
    capture = two_cameras(monkeypatch, tmp_path, failing, working)

    def done():
        return len(failing.attempts) >= 3 and len(stored(tmp_path, SECOND_HOST)) == 3

    asyncio.run(run_until(capture, done))

    assert len(failing.attempts) >= 3  # retried after each failure
    assert stored(tmp_path, SECOND_HOST) == sorted(MESSAGES[1:])
    assert len(working.subscriptions) == 2
    # the failure is logged with the camera_id of CAMERA_CONFIG, never the token
    log = logged(capsys, caplog)
    assert names_camera(log, 7, r"clos|error|fail|refus|retr|reconnect")
    assert "token-" not in log


@pytest.mark.issue(317)
def test_42_89_capture_sets_every_camera_clock_and_goes_on_when_one_fails(
    monkeypatch, tmp_path, capsys, caplog
):
    denied = FakeCamera(("send", MESSAGES[:2], "stay"), deny_clock=True)
    working = FakeCamera(("send", MESSAGES[2:], "stay"))
    # the clocks are set for real, against each fake camera's time API
    capture = two_cameras(monkeypatch, tmp_path, denied, working, real_clock=True)

    asyncio.run(
        run_until(capture, lambda: len(raw_lines(tmp_path)) == 4, timeout_s=15.0)
    )

    # the working camera's clock is set and measured; the other one said 401
    assert {"setDateTime", "getAll"} <= set(working.clock_requests)
    assert denied.clock_requests
    assert stored(tmp_path, HOST) == sorted(MESSAGES[:2])
    assert stored(tmp_path, SECOND_HOST) == sorted(MESSAGES[2:])
    log = logged(capsys, caplog)
    assert names_camera(log, 7, r"clock.*(not|fail|error|401)|(not|fail).*clock")
