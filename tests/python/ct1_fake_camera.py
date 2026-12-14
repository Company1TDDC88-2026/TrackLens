"""A fake Axis camera for the capture tests in level2/ct1 (reconnect and
status). Imported as tests.python.ct1_fake_camera, like tests.ci.

FakeCamera replaces aiohttp.ClientSession: every attempt fetches a token and
opens a WebSocket, and the camera's script says what each attempt gets. A
ClientTimeout given to the session is honoured like aiohttp would. Stopping
capture with Ctrl-C cancels its task, which is what run_until does.

FakeCameras holds several fake cameras and picks one by the host in each URL.
Each one also answers the time API (time.cgi) with this computer's time, or
with 401 when it denies the login, so capture can set its clock for real.

A camera given frames= holds two connections, as capture opens for a camera
whose capture_topics list the frame topic (#595, ADR 0018 decision 8): each
connection's step is taken when it subscribes, from frames= if it subscribes
to the frame topic and from the script otherwise. Its token requests always
succeed, and a connection beyond its script is never acknowledged. Messages
are served by receive() (honouring its timeout and ws_connect's
receive_timeout, as aiohttp does) and by async iteration alike.
"""

import asyncio
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

from tests.python.ct1_support import (
    HOST,
    SECOND_CAMERA,
    SECOND_HOST,
    TRACK_CAMERA,
    with_credentials,
)

ACK = '{"jsonrpc":"2.0","id":"sub","result":{}}'
FRAME_TOPIC = "com.axis.scene.frame.v1"


class FakeCamera:
    """script: one step per connection attempt, then the camera hangs.
    ("send", messages, then) sends the messages, then "close" or "stay" open;
    ("hang",) never answers the token request; ("refuse",) fails it;
    ("deny", status) answers it with that HTTP error; ("raise",) raises an
    error that is not a connection error; ("heartbeat", messages) sends the
    messages, then ends as aiohttp does when the heartbeat gets no answer;
    ("every", messages, interval_s, then) sends one message every interval_s,
    then "close" or "stay" open. deny_clock answers the time API with 401.
    frames: the script of the frame connection (see the module docstring).
    sent lists (connection, message, time.monotonic()) for every message
    sent, connection "frames" or "tracks"."""

    def __init__(self, *script, deny_clock=False, frames=None):
        self.script = list(script)
        self.frames = None if frames is None else list(frames)
        self.tokens = []
        self.urls = []
        self.subscriptions = []
        self.attempts = []
        self.deny_clock = deny_clock
        self.clock_requests = []
        self.connections = {"frames": [], "tracks": []}  # subscriptions by kind
        self.sent = []
        self.events = []  # ("token" | "subscribe:<kind>", time.monotonic())

    def session(self, *args, timeout=None, **kwargs):
        return CameraSession(lambda url: self, timeout)

    def step(self, attempt):
        if self.frames is not None:
            return None  # taken when the connection subscribes
        return self.script[attempt] if attempt < len(self.script) else ("hang",)

    def subscribed(self, request):
        """The step of a two-connection camera's connection, by its topics."""
        topics = [
            topic
            for f in request.get("params", {}).get("filters", [])
            for topic in f.get("topics", [])
        ]
        kind = "frames" if FRAME_TOPIC in topics else "tracks"
        self.connections[kind].append(topics)
        self.events.append((f"subscribe:{kind}", time.monotonic()))
        script = self.frames if kind == "frames" else self.script
        number = len(self.connections[kind]) - 1
        return kind, (script[number] if number < len(script) else ("silent",))


class FakeCameras:
    """Several fake cameras, each answering at its own host."""

    def __init__(self, by_host):
        self.by_host = by_host

    def session(self, *args, timeout=None, **kwargs):
        return CameraSession(lambda url: self.by_host[urlsplit(url).hostname], timeout)


class CameraSession:
    """Stands in for aiohttp.ClientSession: each request goes to the fake
    camera that pick gives for its URL."""

    def __init__(self, pick, timeout):
        self.pick = pick  # the camera a URL reaches
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def close(self):
        pass

    def get(self, url, **kwargs):
        timeout = kwargs.get("timeout") or self.timeout
        return FakeTokenRequest(self.pick(url), url, timeout)

    def ws_connect(self, url, **kwargs):
        return FakeWebSocket(self.pick(url), url, kwargs.get("receive_timeout"))

    def post(self, url, **kwargs):
        return FakeTimeRequest(self.pick(url), kwargs["json"]["method"])


class FakeTimeRequest:
    """The time API: this computer's time, whole seconds as the camera gives."""

    def __init__(self, camera, method):
        camera.clock_requests.append(method)
        self.status = 401 if camera.deny_clock else 200

    async def __aenter__(self):
        await asyncio.sleep(0.01)  # a network round trip
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return ""

    async def json(self, **kwargs):
        now = datetime.now(timezone.utc)
        return {"apiVersion": "1.0", "data": {"dateTime": f"{now:%Y-%m-%dT%H:%M:%SZ}"}}


class FakeTokenRequest:
    def __init__(self, camera, url, timeout):
        self.camera = camera
        self.url = url
        self.timeout = timeout

    async def __aenter__(self):
        import aiohttp

        attempt = len(self.camera.attempts)
        self.camera.attempts.append(time.monotonic())
        self.camera.events.append(("token", time.monotonic()))
        step = self.camera.step(attempt) or ("token",)
        if step[0] == "refuse":
            raise aiohttp.ClientConnectionError("connection refused by the camera")
        if step[0] == "deny":
            from yarl import URL

            info = aiohttp.RequestInfo(URL(self.url), "GET", {}, URL(self.url))
            raise aiohttp.ClientResponseError(info, (), status=step[1])
        if step[0] == "raise":
            raise RuntimeError("something unexpected in the camera connection")
        if step[0] == "hang":
            limit = None
            if self.timeout is not None:
                limit = self.timeout.total or self.timeout.connect
            try:
                await asyncio.wait_for(asyncio.sleep(3600), limit)
            except asyncio.TimeoutError:
                raise aiohttp.ServerTimeoutError("camera did not answer") from None
        self.camera.tokens.append(f"token-{attempt + 1}")
        return self

    async def __aexit__(self, *exc):
        return False

    async def text(self):
        return self.camera.tokens[-1] + "\n"


class FakeMessage:
    def __init__(self, kind, data):
        self.type = kind
        self.data = data


class FakeWebSocket:
    def __init__(self, camera, url, receive_timeout=None):
        self.camera = camera
        self.step = camera.step(len(camera.attempts) - 1)
        self.kind = "tracks"
        camera.urls.append(url)
        self.closed = False
        self.error = None
        self.close_code = None
        self.acked = False
        self.receive_timeout = receive_timeout
        self.stream = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True
        return False

    async def send_json(self, request):
        self.camera.subscriptions.append(request)
        if self.step is None:
            self.kind, self.step = self.camera.subscribed(request)

    async def receive(self, timeout=None):
        """The acknowledgement first, then the camera's messages; a timeout
        raises asyncio.TimeoutError, as aiohttp's receive does."""
        if not self.acked:
            if self.step is not None and self.step[0] == "silent":
                await asyncio.sleep(3600)  # never acknowledged
            self.acked = True
            return FakeMessage(_type("TEXT"), ACK)
        if self.stream is None:
            self.stream = self.messages()
        limit = timeout if timeout is not None else self.receive_timeout
        try:
            return await asyncio.wait_for(anext(self.stream), limit)
        except StopAsyncIteration:
            return FakeMessage(_type("CLOSED"), None)

    async def close(self):
        self.closed = True

    def exception(self):
        return self.error

    def __aiter__(self):
        return self

    async def __anext__(self):
        msg = await self.receive()
        if msg.type in (_type("CLOSE"), _type("CLOSING"), _type("CLOSED")):
            raise StopAsyncIteration
        return msg

    def sent(self, message):
        self.camera.sent.append((self.kind, message, time.monotonic()))
        return FakeMessage(_type("TEXT"), message)

    async def messages(self):
        if self.step[0] == "heartbeat":
            from aiohttp import ServerTimeoutError

            for message in self.step[1]:
                yield self.sent(message)
            # aiohttp 3.14, ClientWebSocketResponse._handle_ping_pong_exception
            self.error = ServerTimeoutError("No PONG received after 10 seconds")
            self.closed, self.close_code = True, 1006
            yield FakeMessage(_type("ERROR"), self.error)
            return
        if self.step[0] == "every":
            _, messages, interval_s, then = self.step
            for number, message in enumerate(messages):
                if number:
                    await asyncio.sleep(interval_s)
                yield self.sent(message)
        else:
            _, messages, then = self.step
            for message in messages:
                yield self.sent(message)
        if then == "stay":
            await asyncio.sleep(3600)
        self.closed, self.close_code = True, 1000
        yield FakeMessage(_type("CLOSE"), 1000)


def _type(name):
    from aiohttp import WSMsgType

    return getattr(WSMsgType, name)


def connect(monkeypatch, tmp_path, camera, real_clock=False):
    """Point capture at the fake camera (camera 7 without the frame topic), and
    its raw store, frame buffer and status files under tmp_path. Unless
    real_clock, setting the camera's clock is skipped."""
    import aiohttp

    from company1.ingestion import capture
    from company1.video import clock

    with_credentials(monkeypatch)
    monkeypatch.setenv("RAW_DIR", str(tmp_path / "raw"))
    monkeypatch.setenv("STATUS_DIR", str(tmp_path / "status"))
    monkeypatch.setenv("FRAMES_DIR", str(tmp_path / "frames"))
    monkeypatch.setenv("CAMERA_CONFIG", str(TRACK_CAMERA))

    async def set_clock(*args, **kwargs):
        return 0.0

    if not real_clock:
        monkeypatch.setattr(clock, "sync_camera_time", set_clock)
    monkeypatch.setattr(aiohttp, "ClientSession", camera.session)
    return capture


def prepare(
    monkeypatch,
    tmp_path,
    camera,
    connect_timeout_s=1.0,
    retry_delay_s=0.01,
    real_clock=False,
):
    """connect, with capture's connect timeout and retry delay set low."""
    capture = connect(monkeypatch, tmp_path, camera, real_clock)
    monkeypatch.setattr(capture, "CONNECT_TIMEOUT_S", connect_timeout_s)
    monkeypatch.setattr(capture, "RETRY_DELAY_S", retry_delay_s)
    return capture


def two_cameras(monkeypatch, tmp_path, first, second, **timing):
    """Point capture at two fake cameras: first at HOST, second at SECOND_HOST."""
    cameras = FakeCameras({HOST: first, SECOND_HOST: second})
    capture = prepare(monkeypatch, tmp_path, cameras, **timing)
    monkeypatch.setenv("CAMERA_CONFIG", f"{TRACK_CAMERA},{SECOND_CAMERA}")
    return capture


async def run_until(capture, condition, timeout_s=5.0):
    """Run capture until condition holds, then stop it as Ctrl-C would."""
    task = asyncio.create_task(capture.main())
    deadline = time.monotonic() + timeout_s
    while not condition() and not task.done() and time.monotonic() < deadline:
        await asyncio.sleep(0.01)
    task.cancel()
    try:
        await asyncio.wait_for(task, 2.0)
    except (asyncio.CancelledError, Exception):
        pass
