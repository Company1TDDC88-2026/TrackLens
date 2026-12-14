"""Metadata capture: subscribe to the camera data hub and append messages
unchanged to the raw store, or the frame buffer for frame.v1.

    AXIS_USER=... AXIS_PASSWORD=... python -m company1.ingestion.capture

CAMERA_CONFIG (default config/camera_1.json) lists one or more camera config
files, separated by commas. A camera with frame.v1 in capture_topics has two
connections: one for frames and one for the other topics. A camera without it
has one connection. Each file gives the host and channel_id to subscribe to.
Frames go only to FRAMES_DIR (default data/live/frames), in ten-second files
under the camera id; other messages go to RAW_DIR (default data/real/raw).
Capture deletes expired frame files before writing at startup and every 10 s,
using their filename timestamps to enforce a fixed 600 s retention limit.
Optional: STATUS_DIR (default data/live/status). See company1.config.

On start it sets each camera's clock to this computer's, because video is
timed by this computer (ADR 0008) and the camera's NTP is off.

Capture runs until Ctrl-C. Each connection reconnects on its own: when its
connection closes, fails or the camera does not answer within
CONNECT_TIMEOUT_S, it waits RETRY_DELAY_S and subscribes again with a new
wssession token, while the other connections keep writing.

Each camera's track connection state goes to <STATUS_DIR>/<camera_id>.json, with
fixed reason codes only, for GET /health/cameras (FR-049). The format is in
docs/design/01-data-model.md section 8. The frame connection writes its own
<camera_id>.frames.json and reconnects after 5 s without a message. Both statuses
are refreshed every 2 s and set to stopped on Ctrl-C.
"""

import asyncio
import json
import os
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import aiohttp
from aiohttp import WSMsgType

from company1 import config
from company1.ingestion import frame_buffer, raw_store
from company1.video import clock

CONNECT_TIMEOUT_S = 10
RETRY_DELAY_S = 5
FRAME_TIMEOUT_S = 5
# the Query API calls a status stale after 15 s
STATUS_REFRESH_S = 2
FRAME_TOPIC = "com.axis.scene.frame.v1"


def settings():
    return config.load_settings(os.environ)


def auth():
    current = settings()
    return aiohttp.BasicAuth(current.axis_user, current.axis_password)


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class FrameTimeoutError(TimeoutError):
    """The frame connection stopped delivering messages."""


class Status:
    """One connection's state in <STATUS_DIR>/<camera_id><suffix>.json."""

    def __init__(self, folder, camera_id, suffix=""):
        self.path = Path(folder) / f"{camera_id}{suffix}.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.camera_id = camera_id
        self.state = None  # nothing is written before the first state

    def set(self, connected, reason=None, http_status=None):
        # since stays while connected stays, so a retry failing for another
        # reason keeps the time the camera stopped delivering
        same = self.state is not None and self.state["connected"] == connected
        state = {
            "camera_id": self.camera_id,
            "connected": connected,
            "since": self.state["since"] if same else utc_now(),
            "reason": reason,
            "http_status": http_status,
        }
        if state != self.state:
            self.state = state
            self.write()

    def write(self):
        if self.state is None:
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({**self.state, "updated_at": utc_now()}))
        tmp.replace(self.path)


async def refresh(statuses):
    """Rewrite every status file, so a capture that died shows as stale."""
    while True:
        await asyncio.sleep(STATUS_REFRESH_S)
        for status in statuses:
            status.write()


async def prune_frames(frames_dir):
    """Prune even when the cameras are quiet or reconnecting."""
    while True:
        await asyncio.sleep(frame_buffer.PRUNE_INTERVAL_S)
        frame_buffer.prune(frames_dir, datetime.now(timezone.utc))


def failure(error, connected):
    """The status reason and HTTP status for a connection that failed."""
    if isinstance(error, FrameTimeoutError):
        return "frame_timeout", None
    # also WSServerHandshakeError, a refused handshake
    if isinstance(error, aiohttp.ClientResponseError):
        return "refused", error.status
    # the heartbeat ends a silent connection with ServerTimeoutError; before
    # the camera answers, the same error is a connect timeout
    if connected and isinstance(error, aiohttp.ServerTimeoutError):
        return "heartbeat", None
    return "failed", None


def subscribe_request(camera):
    """The data-hub subscribe message for the camera's channel and topics."""
    return {
        "jsonrpc": "2.0",
        "id": "sub",
        "method": "data-hub_v1:subscribe",
        "params": {
            "filters": [
                {
                    "topics": camera.capture_topics,
                    "instanceFilter": [{"channel_id": camera.channel_id}],
                }
            ],
            "startFrom": {"position": "new"},
        },
    }


async def subscribe(session, camera, status):
    """Yield every data-hub message the camera config selects, as the raw JSON
    text received. Raises the connection's error if it ended with one."""
    async with session.get(
        f"https://{camera.host}/axis-cgi/wssession.cgi",
        auth=auth(),
        ssl=False,
        raise_for_status=True,
    ) as r:
        token = (await r.text()).strip()

    query = urlencode({"wssession": token, "apis": "data-hub"})
    url = f"wss://{camera.host}/vapix/ws/v1?{query}"
    # the heartbeat ends a connection that dropped without a close frame
    async with session.ws_connect(url, ssl=False, heartbeat=CONNECT_TIMEOUT_S) as ws:
        await ws.send_json(subscribe_request(camera))
        await ws.receive()
        if status is not None:
            status.set(True)

        frames = camera.capture_topics == [FRAME_TOPIC]
        while True:
            try:
                msg = await ws.receive(timeout=FRAME_TIMEOUT_S if frames else None)
            except asyncio.TimeoutError:
                if frames:
                    # Report before close waits for the camera's reply.
                    status.set(False, "frame_timeout")
                    raise FrameTimeoutError from None
                raise
            if msg.type != WSMsgType.TEXT:
                break
            yield msg.data
        if ws.exception() is not None:
            raise ws.exception()


async def follow_camera(session, current, camera, status, frame_status):
    """Set the clock once, then follow the camera's independent connections."""
    name = f"camera {camera.camera_id}"
    # a wrong camera clock only shifts clips; losing metadata is worse, so
    # capture goes on either way
    try:
        left = await clock.sync_camera_time(session, camera)
        print(f"{name}: clock set to this computer's, {left:+.3f}s off")
    except (aiohttp.ClientError, RuntimeError) as error:
        print(f"{name}: could not set the clock, clips may be shifted: {error}")
    tracks = [topic for topic in camera.capture_topics if topic != FRAME_TOPIC]
    connections = [
        follow_connection(
            session, current, replace(camera, capture_topics=tracks), status
        )
    ]
    if FRAME_TOPIC in camera.capture_topics:
        frames = replace(camera, capture_topics=[FRAME_TOPIC])
        connections.append(follow_connection(session, current, frames, frame_status))
    await asyncio.gather(*connections)


async def follow_connection(session, current, camera, status):
    """Append messages until cancelled, reconnecting only this subscription."""
    name = f"camera {camera.camera_id}"
    if camera.capture_topics == [FRAME_TOPIC]:
        name += " frames"
    while True:
        try:
            async for data in subscribe(session, camera, status):
                arrived = datetime.now(timezone.utc)
                try:
                    message = json.loads(data)
                except ValueError:
                    params = None
                else:
                    params = (
                        message.get("params") if isinstance(message, dict) else None
                    )
                if isinstance(params, dict) and params.get("topic") == FRAME_TOPIC:
                    frame_buffer.append(
                        current.frames_dir, camera.camera_id, data, arrived
                    )
                else:
                    raw_store.append(current.raw_dir, camera.host, data, arrived)
            if status is not None:
                status.set(False, "closed")
            print(f"{name}: connection closed, reconnecting in {RETRY_DELAY_S}s")
        except Exception as error:
            if status is not None:
                was_connected = bool(status.state and status.state["connected"])
                status.set(False, *failure(error, was_connected))
            # not the error text: a failed handshake's URL holds the token
            http_status = getattr(error, "status", None)
            kind = type(error).__name__
            detail = f"{kind} {http_status}" if http_status else kind
            print(f"{name}: connection error: {detail}, retrying in {RETRY_DELAY_S}s")
        await asyncio.sleep(RETRY_DELAY_S)


async def main():
    current = settings()
    if not current.axis_user:
        raise SystemExit(config.NO_CREDENTIALS)
    cameras = config.load_cameras(current.camera_config)
    frame_buffer.prune(current.frames_dir, datetime.now(timezone.utc))
    statuses = [Status(current.status_dir, camera.camera_id) for camera in cameras]
    frame_statuses = {
        camera.camera_id: Status(current.status_dir, camera.camera_id, ".frames")
        for camera in cameras
        if FRAME_TOPIC in camera.capture_topics
    }
    all_statuses = statuses + list(frame_statuses.values())
    timeout = aiohttp.ClientTimeout(connect=CONNECT_TIMEOUT_S)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            await asyncio.gather(
                refresh(all_statuses),
                prune_frames(current.frames_dir),
                *(
                    follow_camera(
                        session,
                        current,
                        camera,
                        status,
                        frame_statuses.get(camera.camera_id),
                    )
                    for camera, status in zip(cameras, statuses)
                ),
            )
        except asyncio.CancelledError:  # Ctrl-C
            for status in all_statuses:
                status.set(False, "stopped")
            raise


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
