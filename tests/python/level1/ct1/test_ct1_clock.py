"""Tests for the camera clock: #50 CT1: NFR-003 Align camera and recording
computer clocks, its credentials check from #141 CT1: Clear error when camera
credentials are missing in clock and video buffer, and the clock of every
camera from #317 CT1: FR-048 Capture every configured camera into records.

All of them are implemented, so none is marked xfail. The camera's time API is
replaced by OneAnswerSession, which answers every request with one of the
responses in mocks_data/ct1/camera, so no camera is needed. FakeClocks answers
it with this computer's time for every camera. Imports of company1 stay inside
the tests, so a missing module fails the test instead of the whole test run.
Shared CT1 test data and helpers are in tests/python/ct1_support.py.
"""

import asyncio
import json
import re
from datetime import datetime, timezone

import pytest
from tests.python.ct1_support import (
    CAMERA_CONFIG,
    DATA,
    NO_CREDENTIALS,
    SECOND_CAMERA,
    TRACK_CAMERA,
    capture_lines,
    raw_lines,
    with_credentials,
    without_credentials,
)

TIME_API_ERRORS = json.loads(
    (DATA / "mocks_data/ct1/camera/time_api_errors.json").read_text()
)


@pytest.mark.issue(50)
@pytest.mark.parametrize(
    "difference, fails", [(0.6, True), (-0.6, True), (0.5, False), (-0.2, False)]
)
def test_41_121_clock_check_fails_above_half_a_second(monkeypatch, difference, fails):
    from company1.video import clock

    async def measure():
        return {7: difference}

    monkeypatch.setattr(clock, "measure", measure)
    if fails:
        with pytest.raises(SystemExit) as stopped:
            clock.main()
        assert stopped.value.code not in (None, 0)
    else:
        clock.main()


def run_capture(monkeypatch, tmp_path, sync):
    """Run capture against a fake camera that sends one message, with sync in
    place of setting the camera clock. Returns the order of the calls."""
    from company1.ingestion import capture
    from company1.video import clock

    with_credentials(monkeypatch)
    monkeypatch.setenv("RAW_DIR", str(tmp_path / "raw"))
    monkeypatch.setenv("STATUS_DIR", str(tmp_path / "status"))
    monkeypatch.setenv("FRAMES_DIR", str(tmp_path / "frames"))
    # one connection: a camera with the frame topic holds two (#595)
    monkeypatch.setenv("CAMERA_CONFIG", str(TRACK_CAMERA))
    calls = []

    async def set_clock(session, camera):
        calls.append("set clock")
        return await sync()

    async def subscribe(session, camera, status):
        calls.append("subscribe")
        yield capture_lines()[0]
        asyncio.current_task().cancel()  # capture reconnects (#115): stop it as Ctrl-C would

    monkeypatch.setattr(clock, "sync_camera_time", set_clock)
    monkeypatch.setattr(capture, "subscribe", subscribe)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(capture.main())
    return calls


@pytest.mark.issue(50)
def test_41_122_capture_sets_camera_clock_before_subscribing(monkeypatch, tmp_path):
    async def sync():
        return 0.02

    calls = run_capture(monkeypatch, tmp_path, sync)

    assert calls == ["set clock", "subscribe"]
    assert raw_lines(tmp_path) == capture_lines()[:1]


@pytest.mark.issue(50)
def test_41_123_failed_clock_setting_warns_and_capture_goes_on(
    monkeypatch, tmp_path, capsys, caplog
):
    import aiohttp

    async def sync():
        raise aiohttp.ClientError("camera refused the time")

    calls = run_capture(monkeypatch, tmp_path, sync)

    assert calls == ["set clock", "subscribe"]
    assert raw_lines(tmp_path) == capture_lines()[:1]
    out = capsys.readouterr()
    assert "clock" in (out.out + out.err + caplog.text).lower()


class FakeResponse:
    """A camera answer with the status and body of one mocked response. The
    body is parsed for real, so one that is not JSON fails as it does live."""

    def __init__(self, status, body):
        self.status = status
        self.body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *error):
        return False

    async def text(self):
        return self.body

    async def json(self, **options):
        return json.loads(self.body)


class OneAnswerSession:
    """Stands in for aiohttp.ClientSession: every request gets the same answer."""

    def __init__(self, answer):
        self.answer = answer

    async def __aenter__(self):
        return self

    async def __aexit__(self, *error):
        return False

    def post(self, url, **options):
        return FakeResponse(**self.answer)


@pytest.mark.issue(141)
@pytest.mark.parametrize("answer", TIME_API_ERRORS.values(), ids=TIME_API_ERRORS)
def test_41_154_time_api_raises_runtime_error_naming_non_200_status(
    monkeypatch, answer
):
    from company1.config import load_camera_config
    from company1.video import clock

    with_credentials(monkeypatch)
    monkeypatch.setenv("CAMERA_CONFIG", str(CAMERA_CONFIG))
    camera = load_camera_config(CAMERA_CONFIG)

    with pytest.raises(RuntimeError) as refused:
        asyncio.run(clock.time_api(OneAnswerSession(answer), camera, "getAll"))
    assert str(answer["status"]) in str(refused.value)


@pytest.mark.issue(141)
def test_41_155_clock_exits_with_credentials_message_when_unset(monkeypatch):
    import aiohttp

    from company1.video import clock

    without_credentials(monkeypatch)
    # without a login the camera answers 401 with an empty body
    monkeypatch.setattr(
        aiohttp,
        "ClientSession",
        lambda *args, **options: OneAnswerSession(TIME_API_ERRORS["unauthorized"]),
    )

    with pytest.raises(SystemExit) as stopped:
        clock.main()
    assert stopped.value.code == NO_CREDENTIALS


class FakeClocks:
    """Stands in for aiohttp.ClientSession for the time API of every camera:
    each host answers with this computer's time, in whole seconds as the
    camera does. Holds the host of every request."""

    def __init__(self):
        self.hosts = []

    def __call__(self, *args, **options):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *error):
        return False

    def post(self, url, **options):
        from urllib.parse import urlsplit

        self.hosts.append(urlsplit(url).hostname)
        now = datetime.now(timezone.utc)
        body = {"apiVersion": "1.0", "data": {"dateTime": f"{now:%Y-%m-%dT%H:%M:%SZ}"}}
        return RoundTrip(200, json.dumps(body))


class RoundTrip(FakeResponse):
    """An answer that takes a network round trip, so the clock is not asked
    thousands of times while it waits for the camera's second to tick."""

    async def __aenter__(self):
        await asyncio.sleep(0.01)
        return self


@pytest.mark.issue(317)
def test_42_90_clock_reports_the_offset_of_every_listed_camera(monkeypatch, capsys):
    import aiohttp

    from company1.video import clock

    with_credentials(monkeypatch)
    monkeypatch.setenv("CAMERA_CONFIG", f"{CAMERA_CONFIG},{SECOND_CAMERA}")
    clocks = FakeClocks()
    monkeypatch.setattr(aiohttp, "ClientSession", clocks)

    clock.main()

    assert set(clocks.hosts) == {"mock-camera.invalid", "mock-camera-2.invalid"}
    lines = capsys.readouterr().out.splitlines()
    # one offset per camera, named by its camera_id (7 and 9)
    for camera_id in [7, 9]:
        assert any(re.search(rf"\b{camera_id}\b", line) for line in lines)
