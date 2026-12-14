"""Camera clock: set it to this computer's, and measure what is left.

Events are timed by the camera and video segments by this computer (ADR 0008),
so a difference between the two clocks shifts every clip (NFR-003 allows 1 s).
The camera's NTP is off, so capture calls sync_camera_time for every camera
on every start.

    python -m company1.video.clock      # measure every camera, changes nothing

Not measured: the camera's video delay. Segments are timed when video arrives,
which is after the camera saw the scene. Check it once by filming a clock.

Needs AXIS_USER, AXIS_PASSWORD and CAMERA_CONFIG, like capture.
"""

import asyncio
import math
import os
import time
from datetime import datetime, timezone

from company1 import config

LIMIT_S = 0.5  # half of NFR-003's budget, leaving the rest for video delay
SYNC_TOLERANCE_S = 0.1
SYNC_TRIES = 3


def camera_time(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def next_second(now):
    """The next whole second and how long until it. The camera takes whole
    seconds only, so the time is sent as that second begins here."""
    target = math.floor(now) + 1
    return target, target - now


async def time_api(session, camera, method, **params):
    from company1.ingestion.capture import auth

    request = {"apiVersion": "1.0", "method": method, "params": params}
    async with session.post(
        f"https://{camera.host}/axis-cgi/time.cgi",
        json=request,
        auth=auth(),
        ssl=False,
    ) as response:
        if response.status != 200:  # a 401 has an empty body, so not JSON
            text = await response.text()
            raise RuntimeError(f"time.cgi {method} said {response.status}: {text}")
        body = await response.json(content_type=None)
    if "error" in body:
        raise RuntimeError(f"time.cgi {method} said {response.status}: {body}")
    return body.get("data", {})


async def camera_offset(session, camera):
    """This computer's clock minus the camera's. The camera reports whole
    seconds, so this waits for its second to tick over; the tick lies between
    two requests, which bounds the error by about a round trip (~70 ms)."""

    async def ask():
        sent = time.time()
        data = await time_api(session, camera, "getAll")  # no getDateTime here
        return camera_time(data["dateTime"]), sent, time.time()

    before = await ask()
    while True:
        after = await ask()
        if after[0] != before[0]:
            return (before[1] + after[2]) / 2 - after[0]
        before = after


async def sync_camera_time(session, camera):
    """Set the camera's clock to this computer's. The camera applies a new time
    about 0.7 s after it is sent, so each try measures what is left and sends
    the next one that much earlier. Returns the offset left."""
    lead = 0.0
    for _ in range(SYNC_TRIES):
        target, wait = next_second(time.time() + lead)
        await asyncio.sleep(wait)
        stamp = datetime.fromtimestamp(target, timezone.utc)
        await time_api(
            session, camera, "setDateTime", dateTime=f"{stamp:%Y-%m-%dT%H:%M:%SZ}"
        )
        left = await camera_offset(session, camera)
        if abs(left) <= SYNC_TOLERANCE_S:
            break
        lead += left
    return left


async def measure():
    """Each listed camera's offset, by camera_id."""
    import aiohttp

    settings = config.load_settings(os.environ)
    if not settings.axis_user:
        raise SystemExit(config.NO_CREDENTIALS)
    async with aiohttp.ClientSession() as session:
        return {
            camera.camera_id: await camera_offset(session, camera)
            for camera in config.load_cameras(settings.camera_config)
        }


def main():
    differences = asyncio.run(measure())
    for camera_id, difference in differences.items():
        side = "ahead of" if difference >= 0 else "behind"
        print(f"camera {camera_id}: this computer is {abs(difference):.3f}s {side} it")
    if any(abs(difference) > LIMIT_S for difference in differences.values()):
        print(f"over {LIMIT_S}s: clips will be shifted; restart capture to set it")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
