"""Sender: upload the lab computer's camera data to the deployed system's
receiver (ADR 0020, #710). Runs on the lab computer beside capture, never on
the deployed system:

    UPLINK_URL=https://<deployed system>/uplink/ UPLINK_USER=... \\
    UPLINK_PASSWORD=... UPLINK_RAW_SINCE=2026-11-17T08 \\
        python -m company1.ingestion.sender

It follows the folders that capture and the video buffer write (CAMERA_CONFIG,
RAW_DIR, FRAMES_DIR, VIDEO_BUFFER_DIR, STATUS_DIR) and sends each file to the
same path after /uplink/:

    raw/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl      appended, from UPLINK_RAW_SINCE
    frames/<camera_id>/<name>.jsonl               appended, younger than 590 s
    video/<camera_id>/<run>-<NNNNNN>.ts           once, younger than 590 s
    video/<camera_id>/<run>.csv                   replaced, after its segments
    status/<camera_id>.json, <camera_id>.frames.json   replaced

The receiver's file size is the only cursor: the sender asks for it once per
file and then sends complete lines from there, at most 8 MB per request. A 409
gives the size to go on from, so a lost answer or a restart of either side
never loses or doubles bytes. Each pass sends at most one append per folder,
oldest file first, and one segment per camera, so a backlog of one kind never
holds up the others. Whole files carry their lab modification time in X-Mtime.

A 404 or 422 is logged with the path and skips that file (a whole file waits
for its next change). Anything else that fails, 507 and network errors
included, pauses 1, 2, 4 ... 30 s and tries again. The log never holds a
password or a file's contents. The sender only reads the lab's files, so the
lab computer runs the same with or without it.
"""

import base64
import csv
import http.client
import json
import os
import ssl
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from company1 import config
from company1.ingestion import frame_buffer

CHUNK_BYTES = 8 * 1024 * 1024  # the proxy's limit for /uplink/ (#711)
# the receiver deletes and refuses frame files and video older than this
KEEP_S = frame_buffer.KEEP_S - frame_buffer.PRUNE_INTERVAL_S
PASS_S = 0.2
PAUSE_MAX_S = 30
HOUR_FORMAT = "%Y-%m-%dT%H"
VARIABLES = ("UPLINK_URL", "UPLINK_USER", "UPLINK_PASSWORD", "UPLINK_RAW_SINCE")


class Unavailable(Exception):
    """The receiver answered with a status that a later try may change."""


class Client:
    """Requests to the receiver at url over one kept-alive connection."""

    def __init__(self, url, user, password, timeout=30):
        parts = urlsplit(url)
        if parts.scheme == "https":
            context = ssl.create_default_context()  # checks the certificate
            self.connect = lambda: http.client.HTTPSConnection(
                parts.hostname, parts.port, timeout=timeout, context=context
            )
        elif parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost"):
            self.connect = lambda: http.client.HTTPConnection(
                parts.hostname, parts.port, timeout=timeout
            )
        else:
            raise ValueError("UPLINK_URL must start with https://")
        self.base = parts.path.rstrip("/") + "/"
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.auth = f"Basic {token}"
        self.connection = None

    def request(self, method, path, body=None, headers=None):
        """(status, JSON answer or {}) for path after the url. A network error
        closes the connection and is raised; the next request reconnects."""
        if self.connection is None:
            self.connection = self.connect()
        try:
            self.connection.request(
                method,
                self.base + path,
                body=body,
                headers={"Authorization": self.auth, **(headers or {})},
            )
            response = self.connection.getresponse()
            data = response.read()
        except Exception:
            self.connection.close()
            self.connection = None
            raise
        try:
            answer = json.loads(data)
        except ValueError:  # e.g. the proxy's own error page
            answer = {}
        return response.status, answer if isinstance(answer, dict) else {}


class Sender:
    """One pass at a time over the lab's folders (see the module docstring).
    now gives UTC epoch seconds; log takes one line."""

    def __init__(self, client, settings, cameras, raw_since, now=time.time, log=print):
        self.client = client
        self.settings = settings
        self.cameras = cameras
        self.raw_since = raw_since
        self.now = now
        self.log = log
        self.sizes = {}  # appended upload path -> the receiver's size
        self.skipped = set()  # appended upload paths not sent again
        self.handled = {}  # whole upload path -> (mtime_ns, size) last handled

    def send_pass(self):
        """Send what is new once; True if anything was sent."""
        seen = set()
        busy = False
        for camera in self.cameras:
            for files in self.appended(camera):
                seen.update(upload for upload, _ in files)
                busy |= any(self.send_lines(upload, path) for upload, path in files)
            busy |= self.send_video(camera, seen)
            for name in (f"{camera.camera_id}.json", f"{camera.camera_id}.frames.json"):
                seen.add(f"status/{name}")
                path = Path(self.settings.status_dir) / name
                busy |= self.send_whole(f"status/{name}", path) is True
        # forget files that are gone, so memory stays flat
        self.sizes = {k: v for k, v in self.sizes.items() if k in seen}
        self.skipped &= seen
        self.handled = {k: v for k, v in self.handled.items() if k in seen}
        return busy

    def appended(self, camera):
        """[(upload path, lab path)] per folder of appended files, oldest first."""
        topics = [t for t in camera.capture_topics if t != frame_buffer.FRAME_TOPIC]
        for topic in topics + ["_other", "_unparseable"]:
            folder = Path(self.settings.raw_dir) / camera.host / topic
            yield [
                (f"raw/{camera.host}/{topic}/{path.name}", path)
                for path in sorted(folder.glob("*.jsonl"))
                if path.stem >= self.raw_since
            ]
        if frame_buffer.FRAME_TOPIC in camera.capture_topics:
            folder = Path(self.settings.frames_dir) / str(camera.camera_id)
            names = sorted(
                p.name
                for p in folder.glob("*.jsonl")
                if frame_buffer.FILE_NAME.fullmatch(p.name)
            )
            yield [
                (f"frames/{camera.camera_id}/{name}", folder / name)
                for name in names
                if self.now() - started(name) <= KEEP_S
            ]

    def send_lines(self, upload, path):
        """Send the next complete lines of path; True if it sent some."""
        if upload in self.skipped:
            return False
        if upload not in self.sizes:
            status, answer = self.client.request("GET", upload)
            if not self.accepted(upload, status, answer):
                self.skipped.add(upload)
                return False
            self.sizes[upload] = answer["size"]
        offset = self.sizes[upload]
        try:
            size = path.stat().st_size
            if offset > size:
                self.log(f"{upload}: the receiver has {offset} bytes, the lab {size}")
                self.skipped.add(upload)
                return False
            with open(path, "rb") as f:
                f.seek(offset)
                data = f.read(CHUNK_BYTES)
        except FileNotFoundError:  # pruned by capture meanwhile
            return False
        data = data[: data.rfind(b"\n") + 1]  # a half-written line waits
        if not data:
            return False
        status, answer = self.client.request("PUT", f"{upload}?offset={offset}", data)
        if not self.accepted(upload, status, answer):
            self.skipped.add(upload)
            return False
        self.sizes[upload] = answer["size"]  # 409 gives the size to go on from
        return True

    def send_video(self, camera, seen):
        """Send one waiting segment, and every index whose listed segments are
        all sent; True if it sent anything."""
        folder = Path(self.settings.video_buffer_dir) / str(camera.camera_id)
        busy = False
        for index in sorted(folder.glob("*.csv")):
            try:
                rows = csv.reader(complete(index).decode().splitlines())
            except FileNotFoundError:  # pruned while listing
                continue
            listed = [f"video/{camera.camera_id}/{r[0]}" for r in rows if len(r) == 3]
            seen.update(listed)
            waiting = [
                upload
                for upload in listed
                if upload not in self.handled and self.young(self.lab_path(upload))
            ]
            if waiting and not busy:
                busy = self.send_whole(waiting[0], self.lab_path(waiting[0])) is True
                waiting = waiting[1:]
            upload = f"video/{camera.camera_id}/{index.name}"
            seen.add(upload)
            if not waiting:
                busy |= self.send_whole(upload, index, lines_only=True) is True
        return busy

    def send_whole(self, upload, path, lines_only=False):
        """Send path if it changed since it was last handled. True if it was
        sent, False if refused, None if there was nothing to send."""
        try:
            stat = path.stat()
            key = (stat.st_mtime_ns, stat.st_size)
            if self.handled.get(upload) == key:
                return None
            body = complete(path) if lines_only else path.read_bytes()
        except FileNotFoundError:
            return None
        headers = {"X-Mtime": str(int(stat.st_mtime))}
        status, answer = self.client.request("PUT", upload, body, headers)
        sent = self.accepted(upload, status, answer)
        self.handled[upload] = key
        return sent

    def accepted(self, upload, status, answer):
        """True for 200 and 409. A 404 or 422 is logged and gives False; any
        other status raises Unavailable, so the whole pass is tried again."""
        if status in (200, 409):
            return True
        if status in (404, 422):
            self.log(f"{upload}: refused with {status} {answer.get('error', '')}")
            return False
        raise Unavailable(f"{status} for {upload}")

    def lab_path(self, upload):
        """The video buffer file sent as video/<camera_id>/<name>."""
        return Path(self.settings.video_buffer_dir) / upload.split("/", 1)[1]

    def young(self, path):
        try:
            return self.now() - path.stat().st_mtime <= KEEP_S
        except FileNotFoundError:
            return False


def started(name):
    """When a frame file's first frame arrived, from its name."""
    moment = datetime.strptime(name, frame_buffer.TIME_FORMAT)
    return moment.replace(tzinfo=timezone.utc).timestamp()


def complete(path):
    """The file's bytes up to its last newline."""
    data = path.read_bytes()
    return data[: data.rfind(b"\n") + 1]


def run(sender, sleep=time.sleep, log=print):
    """Send passes until stopped, pausing longer while sending fails."""
    pause = 1
    while True:
        try:
            busy = sender.send_pass()
        except (OSError, http.client.HTTPException, Unavailable) as error:
            # the type only for network errors, as capture logs them
            detail = (
                str(error) if isinstance(error, Unavailable) else type(error).__name__
            )
            log(f"upload failed: {detail}, retrying in {pause}s")
            sleep(pause)
            pause = min(pause * 2, PAUSE_MAX_S)
            continue
        pause = 1
        if not busy:
            sleep(PASS_S)


def main():
    env = os.environ.get
    missing = [name for name in VARIABLES if not env(name)]
    if missing:
        raise SystemExit(f"{', '.join(missing)} must be set, see .env.example")
    try:
        datetime.strptime(env("UPLINK_RAW_SINCE"), HOUR_FORMAT)
    except ValueError:
        raise SystemExit("UPLINK_RAW_SINCE must be an hour like 2026-11-17T08")
    try:
        client = Client(env("UPLINK_URL"), env("UPLINK_USER"), env("UPLINK_PASSWORD"))
    except ValueError as error:
        raise SystemExit(str(error))
    settings = config.load_settings(os.environ)
    cameras = config.load_cameras(settings.camera_config)
    print(f"sending raw metadata from {env('UPLINK_RAW_SINCE')} on", flush=True)
    try:
        run(Sender(client, settings, cameras, env("UPLINK_RAW_SINCE")))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
