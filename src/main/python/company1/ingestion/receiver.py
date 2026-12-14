"""Receive the lab computer's uploads (ADR 0020, #710).

    python -m company1.ingestion.receiver

Listen only on 127.0.0.1:RECEIVER_PORT (8001). The proxy keeps /uplink/ and
checks its own password (#711). CAMERA_CONFIG supplies the allowed hosts,
topics and camera ids; RAW_DIR, FRAMES_DIR, VIDEO_BUFFER_DIR and STATUS_DIR
have the same layout as on the lab computer. No camera or database is opened.

The stored size is the sender's cursor. Append requests must contain complete
lines at that offset; whole files retain X-Mtime and are replaced atomically,
except that an existing segment is kept. Files are synced before a 200.
Frames and video expire at 590 s from the lab's time, with pruning every second.
"""

import errno
import json
import math
import os
import re
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

from company1 import config
from company1.ingestion import frame_buffer
from company1.video import buffer

MAX_BYTES = 8 * 1024 * 1024
KEEP_S = 590
PRUNE_INTERVAL_S = 1
HOUR_NAME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}\.jsonl")
SEGMENT_NAME = re.compile(r"[0-9]+-[0-9]{6}\.ts")
INDEX_NAME = re.compile(r"[0-9]+\.csv")


class Refused(Exception):
    def __init__(self, status, error, *, ahead_s=None, **details):
        self.status = status
        self.answer = {"error": error, **details}
        self.ahead_s = ahead_s


def sync_directory(folder):
    fd = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def make_directory(folder):
    missing = []
    while not folder.exists():
        missing.append(folder)
        folder = folder.parent
    for folder in reversed(missing):
        folder.mkdir(exist_ok=True)
        sync_directory(folder.parent)


def write_all(file, data):
    remaining = memoryview(data)
    while remaining:
        written = file.write(remaining)
        if not written:
            raise OSError(errno.EIO, "short write")
        remaining = remaining[written:]


class Receiver:
    def __init__(self, settings, cameras, now=time.time, log=print):
        self.dirs = {
            "raw": Path(settings.raw_dir),
            "frames": Path(settings.frames_dir),
            "video": Path(settings.video_buffer_dir),
            "status": Path(settings.status_dir),
        }
        self.cameras = {camera.host: camera for camera in cameras}
        self.camera_ids = {str(camera.camera_id) for camera in cameras}
        self.now = now
        self.log = log
        self.report_frame_gaps = os.environ.get("FRAME_UPLOAD_GAPS") == "1"
        # Check offsets, commit writes and prune under the same lock. Request
        # bodies are read before taking it, so a slow upload cannot stop pruning.
        self.lock = threading.Lock()

    def target(self, raw_path):
        path = unquote(raw_path)
        if not path.startswith("/uplink/"):
            raise Refused(404, "unknown_path")
        parts = path[len("/uplink/") :].split("/")
        if any(
            part in ("", ".", "..") or "\\" in part or "\0" in part for part in parts
        ):
            raise Refused(404, "unknown_path")
        kind, *rest = parts
        started = None
        valid = False
        if kind == "raw" and len(rest) == 3:
            host, topic, name = rest
            camera = self.cameras.get(host)
            valid = (
                camera is not None
                and topic != frame_buffer.FRAME_TOPIC
                and topic in [*camera.capture_topics, "_other", "_unparseable"]
                and HOUR_NAME.fullmatch(name) is not None
            )
            if valid:
                try:
                    datetime.strptime(name, "%Y-%m-%dT%H.jsonl")
                except ValueError:
                    valid = False
        elif kind in ("frames", "video") and len(rest) == 2:
            camera_id, name = rest
            if camera_id in self.camera_ids:
                if kind == "frames" and frame_buffer.FILE_NAME.fullmatch(name):
                    try:
                        started = (
                            datetime.strptime(name, frame_buffer.TIME_FORMAT)
                            .replace(tzinfo=timezone.utc)
                            .timestamp()
                        )
                        valid = True
                    except ValueError:
                        pass
                elif kind == "video":
                    valid = bool(
                        SEGMENT_NAME.fullmatch(name) or INDEX_NAME.fullmatch(name)
                    )
        elif kind == "status" and len(rest) == 1:
            valid = any(
                rest[0] in (f"{cid}.json", f"{cid}.frames.json")
                for cid in self.camera_ids
            )
        if not valid:
            raise Refused(404, "unknown_path")
        root = self.dirs[kind].resolve()
        destination = root.joinpath(*rest)
        if not destination.resolve().is_relative_to(root):
            raise Refused(404, "unknown_path")
        return kind, destination, started

    def size(self, target):
        with self.lock:
            try:
                with open(target[1], "rb") as file:
                    os.fsync(file.fileno())
                    size = os.fstat(file.fileno()).st_size
            except FileNotFoundError:
                size = 0
            return {"size": size}

    def put(self, target, data, offset, mtime):
        kind, path, started = target
        with self.lock:
            now = self.now()
            for stamp in (started, mtime):
                if stamp is not None and stamp - now > 5:
                    if kind == "frames" and self.report_frame_gaps:
                        self.record_frame_gap(path, now)
                    raise Refused(422, "clock", ahead_s=stamp - now)
            if (started is not None and now - started > KEEP_S) or (
                kind == "video" and path.suffix == ".ts" and now - mtime > KEEP_S
            ):
                if kind == "frames" and self.report_frame_gaps:
                    self.record_frame_gap(path, now)
                raise Refused(422, "expired")
            if kind in ("raw", "frames"):
                size = path.stat().st_size if path.exists() else 0
                if offset != size:
                    raise Refused(409, "offset_mismatch", size=size)
                if not data.endswith(b"\n"):
                    if kind == "frames" and self.report_frame_gaps:
                        self.record_frame_gap(path, now)
                    raise Refused(422, "incomplete_line")
                self.append(path, data, size)
                return {"size": size + len(data)}
            if path.suffix == ".ts" and path.exists():
                with open(path, "rb") as file:
                    os.fsync(file.fileno())
                    return {"size": os.fstat(file.fileno()).st_size}
            self.replace(path, data, mtime)
            return {"size": len(data)}

    def record_frame_gap(self, path, now):
        marker = path.with_name(path.name + frame_buffer.UPLOAD_GAP_SUFFIX)
        if not marker.exists():
            self.replace(marker, b"", now)

    def append(self, path, data, size):
        make_directory(path.parent)
        existed = path.exists()
        try:
            with open(path, "a+b", buffering=0) as file:
                try:
                    write_all(file, data)
                    os.fsync(file.fileno())
                    sync_directory(path.parent)
                except OSError:
                    # Unbuffered writes let rollback remove even a short write
                    # without close() flushing those bytes into the file again.
                    file.truncate(size)
                    os.fsync(file.fileno())
                    raise
        except OSError:
            if not existed:
                path.unlink(missing_ok=True)
                sync_directory(path.parent)
            raise

    def replace(self, path, data, mtime):
        make_directory(path.parent)
        fd, name = tempfile.mkstemp(prefix=".uplink-", dir=path.parent)
        temporary = Path(name)
        previous = None
        replaced = False
        try:
            with os.fdopen(fd, "wb", buffering=0) as file:
                os.utime(temporary, (mtime, mtime))
                write_all(file, data)
                # Writing changes mtime: restore the lab time before syncing.
                os.utime(temporary, (mtime, mtime))
                os.fsync(file.fileno())
            if path.exists():
                previous = temporary.with_name(temporary.name + ".previous")
                os.link(path, previous)
            os.replace(temporary, path)
            replaced = True
            sync_directory(path.parent)
        except OSError:
            if replaced:
                if previous is None:
                    path.unlink(missing_ok=True)
                else:
                    os.replace(previous, path)
                sync_directory(path.parent)
            raise
        finally:
            # A backup link keeps the old inode available if the directory
            # fsync after replacement fails, without copying it onto a full disk.
            for pending in (temporary, previous):
                if pending is not None:
                    pending.unlink(missing_ok=True)

    def prune(self):
        with self.lock:
            now = self.now()
            frame_buffer.prune(
                self.dirs["frames"], datetime.fromtimestamp(now, timezone.utc)
            )
            buffer.prune(
                self.dirs["frames"],
                KEEP_S,
                now,
                patterns=(f"*/*.jsonl{frame_buffer.UPLOAD_GAP_SUFFIX}",),
            )
            buffer.prune(
                self.dirs["video"], KEEP_S, now, patterns=("*/*.ts", "*/*.csv")
            )

    def clean_temporary(self):
        # A killed process may leave an unpublished whole file or a backup.
        # Remove only our own names before serving any request.
        for kind in ("video", "status"):
            for path in self.dirs[kind].rglob(".uplink-*"):
                path.unlink()
                sync_directory(path.parent)

    def refuse(self, path, error):
        from starlette.responses import JSONResponse

        detail = "" if error.ahead_s is None else f" ahead_s={error.ahead_s:.6f}"
        self.log(f"{error.status} {error.answer['error']} {json.dumps(path)}{detail}")
        return JSONResponse(error.answer, status_code=error.status)


def create_app(settings, cameras, *, now=time.time, log=print):
    from fastapi import FastAPI, Request
    from starlette.concurrency import run_in_threadpool
    from starlette.exceptions import HTTPException
    from starlette.requests import ClientDisconnect

    receiver = Receiver(settings, cameras, now=now, log=log)

    @asynccontextmanager
    async def lifespan(app):
        stop = threading.Event()
        receiver.clean_temporary()
        receiver.prune()

        def pruning():
            while not stop.wait(PRUNE_INTERVAL_S):
                try:
                    receiver.prune()
                except OSError as error:
                    log(f"prune failed: {type(error).__name__}")

        worker = threading.Thread(target=pruning, daemon=True)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        reason = "unknown_path" if error.status_code == 404 else "method_not_allowed"
        return receiver.refuse(request.url.path, Refused(error.status_code, reason))

    @app.api_route("/{path:path}", methods=["GET", "PUT"])
    async def receive(request: Request):
        path = request.scope["raw_path"].decode("ascii", errors="replace")
        try:
            target = receiver.target(path)
            if request.method == "GET":
                return await run_in_threadpool(receiver.size, target)
            kind = target[0]
            offset = None
            if kind in ("raw", "frames"):
                values = request.query_params.getlist("offset")
                if len(values) != 1 or not re.fullmatch(r"[0-9]+", values[0]):
                    raise Refused(400, "invalid_request")
                offset = int(values[0])
            mtime = None
            header = request.headers.get("X-Mtime")
            if header is not None:
                try:
                    mtime = float(header)
                except ValueError:
                    raise Refused(400, "invalid_request") from None
                if not math.isfinite(mtime):
                    raise Refused(400, "invalid_request")
            elif kind not in ("raw", "frames"):
                raise Refused(400, "invalid_request")
            data = bytearray()
            async for chunk in request.stream():
                if len(data) + len(chunk) > MAX_BYTES:
                    raise Refused(413, "too_large")
                data.extend(chunk)
            return await run_in_threadpool(receiver.put, target, data, offset, mtime)
        except Refused as error:
            return receiver.refuse(path, error)
        except ClientDisconnect:
            return receiver.refuse(path, Refused(400, "incomplete_body"))
        except (ValueError, OverflowError):
            return receiver.refuse(path, Refused(400, "invalid_request"))
        except OSError as error:
            # staging's claim reports a full volume as EDQUOT (#1262)
            if error.errno in (errno.ENOSPC, errno.EDQUOT):
                return receiver.refuse(path, Refused(507, "full"))
            return receiver.refuse(path, Refused(500, "io"))

    return app


def main():
    import uvicorn

    settings = config.load_settings(os.environ)
    cameras = config.load_cameras(settings.camera_config)
    uvicorn.run(
        create_app(settings, cameras, log=lambda message: print(message, flush=True)),
        host="127.0.0.1",
        port=int(os.environ.get("RECEIVER_PORT", "8001")),
        access_log=False,
    )


if __name__ == "__main__":
    main()
