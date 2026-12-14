"""Video buffer: record every listed camera's RTSP stream into one-second
segments and keep the last few minutes, so the clip service can cut event_time
-5 s to +5 s (FR-006). Runs next to capture as its own process, on a machine
that can reach the cameras. Each camera is recorded by its own ffmpeg into
<VIDEO_BUFFER_DIR>/<camera_id>/ (AD-19).

    python -m company1.video.buffer

ffmpeg copies the camera's H.264 as is, no re-encoding, so the CPU cost is
close to zero. The stream is requested with a keyframe every second, because a
copied stream can only be cut at keyframes.

If ffmpeg exits (camera reboot, network drop), stops producing segments or
recording raises an error, it is restarted with backoff and logged with the
camera_id; the other cameras keep recording. Segments older than VIDEO_KEEP_S
are deleted from each camera's folder.

The cameras' hosts come from CAMERA_CONFIG and AXIS_USER, AXIS_PASSWORD
and VIDEO_BUFFER_DIR from the environment, shared with capture (see
company1.config). Video only: VIDEO_STREAM_PARAMS, VIDEO_SEGMENT_S,
VIDEO_KEEP_S. VIDEO_SOURCE replaces every camera's URL entirely, for testing
with any other stream ffmpeg can read.
"""

import argparse
import math
import os
import signal
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import quote

from company1 import config

# H.264 because browsers play it; one keyframe per second at 15 fps
STREAM_PARAMS = "videocodec=h264&fps=15&videokeyframeinterval=15"


def camera_url(host, user, password, params=STREAM_PARAMS):
    auth = f"{quote(user, safe='')}:{quote(password, safe='')}@" if user else ""
    return f"rtsp://{auth}{host}/axis-media/media.amp?{params}"


def redact(url):
    """The URL without its password, for logs."""
    if "@" not in url:
        return url
    scheme, rest = url.split("://", 1)
    return f"{scheme}://***@{rest.split('@', 1)[1]}"


def command(source, buffer_dir, run, segment_s, keep):
    args = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-nostdin"]
    if source.startswith("rtsp://"):
        # tcp so packets are not lost on Wi-Fi; give up on a silent socket (µs)
        args += ["-rtsp_transport", "tcp", "-timeout", "5000000"]
    return args + [
        # stamp video with this computer's clock as it arrives, and keep those
        # stamps through to the index
        "-use_wallclock_as_timestamps", "1",
        "-i", source,
        "-map", "0:v",
        "-c", "copy",
        "-copyts",
        "-f", "segment",
        "-segment_time", str(segment_s),
        "-segment_list", str(buffer_dir / f"{run}.csv"),
        "-segment_list_type", "csv",
        "-segment_list_size", str(keep),
        str(buffer_dir / f"{run}-%06d.ts"),
    ]  # fmt: skip


def prune(buffer_dir, keep_s, now, *, patterns=("*.ts", "*.csv"), age=None):
    """Delete matching files older than keep_s; default to modification time."""
    removed = 0
    for path in [path for pattern in patterns for path in buffer_dir.glob(pattern)]:
        try:
            expired = (
                path.stat().st_mtime < now - keep_s
                if age is None
                else age(path) > keep_s
            )
            if expired:
                path.unlink()
                removed += 1
        except FileNotFoundError:
            pass
    return removed


def run(source, buffer_dir, segment_s=1.0, keep_s=600.0, stop=None, log=print,
        backoff_max=30.0):  # fmt: skip
    """Keep ffmpeg recording until stop is set."""
    stop = stop or threading.Event()
    buffer_dir = Path(buffer_dir)
    keep = math.ceil(keep_s / segment_s) + 5
    stall_s = 3 * segment_s + 10
    backoff = 1.0
    while not stop.is_set():
        run_id = str(int(time.time() * 1000))
        index = buffer_dir / f"{run_id}.csv"
        log(f"recording {redact(source)} into {buffer_dir} as run {run_id}")
        started = time.monotonic()
        try:
            buffer_dir.mkdir(parents=True, exist_ok=True)
            proc = subprocess.Popen(
                command(source, buffer_dir, run_id, segment_s, keep)
            )
            try:
                while proc.poll() is None and not stop.wait(segment_s):
                    prune(buffer_dir, keep_s, time.time())
                    if index.exists():  # time since ffmpeg last finished a segment
                        quiet_s = time.time() - index.stat().st_mtime
                    else:  # still connecting
                        quiet_s = time.monotonic() - started
                    if quiet_s > stall_s:
                        log(f"no new segment for {stall_s:.0f}s, restarting ffmpeg")
                        break
            finally:
                if proc.poll() is None:
                    proc.terminate()  # lets ffmpeg finish the segment it is writing
                    try:
                        proc.wait(5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
            stopped = f"ffmpeg stopped (exit {proc.returncode})"
        except Exception as error:  # one camera's error never stops the others
            stopped = f"recording failed ({error!r})"
        if stop.is_set():
            break
        if time.monotonic() - started > 60:
            backoff = 1.0  # it ran for a while, so this is a fresh failure
        log(f"{stopped}, retrying in {backoff:.0f}s")
        stop.wait(backoff)
        backoff = min(backoff * 2, backoff_max)


def main():
    env = os.environ.get
    settings = config.load_settings(os.environ)
    parser = argparse.ArgumentParser(description="Rolling video buffer")
    parser.add_argument("--out", default=settings.video_buffer_dir)
    parser.add_argument(
        "--segment", type=float, default=float(env("VIDEO_SEGMENT_S", "1"))
    )
    parser.add_argument("--keep", type=float, default=float(env("VIDEO_KEEP_S", "600")))
    args = parser.parse_args()

    if not env("VIDEO_SOURCE") and not settings.axis_user:
        raise SystemExit(config.NO_CREDENTIALS)
    stop = threading.Event()
    recorders = []
    for camera in config.load_cameras(settings.camera_config):
        source = env("VIDEO_SOURCE") or camera_url(
            camera.host,
            settings.axis_user,
            settings.axis_password,
            env("VIDEO_STREAM_PARAMS", STREAM_PARAMS),
        )

        def log(message, camera_id=camera.camera_id):
            print(f"camera {camera_id}: {message}", flush=True)

        out = Path(args.out) / str(camera.camera_id)
        recorders.append(
            threading.Thread(
                target=run, args=(source, out, args.segment, args.keep, stop, log)
            )
        )
    signal.signal(signal.SIGTERM, lambda *_: stop.set())  # container shutdown
    try:
        for recorder in recorders:
            recorder.start()
        for recorder in recorders:
            recorder.join()
    except KeyboardInterrupt:
        stop.set()  # the recorders stop their ffmpeg and end


if __name__ == "__main__":
    main()
