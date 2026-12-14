"""Tests for the upload receiver of #710 CT1: FR-183, IF-008, SC-011, SC-012.
46-573 to 46-591 and 47-CT1-7 (expiry and clock: ADR 0020, decision 4).

Each test starts `python -m company1.ingestion.receiver` as its own process
with CAMERA_CONFIG, RAW_DIR, FRAMES_DIR, VIDEO_BUFFER_DIR, STATUS_DIR and
RECEIVER_PORT, and talks HTTP to it on 127.0.0.1. Paths, bodies and ages are in
tests/data/samples_data/ct1/receiver/receiver.json (fictional data only).

A full volume and the fsync order are observed through a test shim
(tests/python/ct1_receiver_shim/sitecustomize.py) that the receiver process
loads from PYTHONPATH; it needs Linux, so those two tests skip elsewhere.

The receiver is started inside each test, not in a fixture, so a missing
module is an expected failure of the test instead of a setup error.
"""

import base64
import http.client
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct1/receiver/receiver.json").read_text()
)
SHIM = ROOT / "tests/python/ct1_receiver_shim"
AGES = CASE["ages"]
LINES = CASE["lines"]
FILES = CASE["files"]
MARKERS = CASE["markers"]
UNKNOWN = {"error": "unknown_path"}
LINUX = sys.platform.startswith("linux")

pytestmark = pytest.mark.issue(710)


def frame_name(age_s):
    """A frame file name started age_s seconds ago by the UTC clock."""
    started = datetime.now(timezone.utc) - timedelta(seconds=age_s)
    return started.strftime("%Y%m%dT%H%M%S.%f") + "Z.jsonl"


def path_of(kind, age_s=AGES["frame_fresh_s"]):
    return CASE["paths"][kind].replace("{frame}", frame_name(age_s))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def lab_mtime(age_s=AGES["lab_mtime_s"]):
    return int(time.time() - age_s)


class Receiver:
    """The receiver as its own process; its stdout and stderr go to log."""

    def __init__(self, tmp_path, port=None, **env):
        self.root = tmp_path / "data"
        self.dirs = {
            name: self.root / name for name in ("raw", "frames", "video", "status")
        }
        for folder in self.dirs.values():
            folder.mkdir(parents=True, exist_ok=True)
        self.log = tmp_path / "receiver.log"
        self.port = port or free_port()
        self.env = {
            **os.environ,
            "CAMERA_CONFIG": ",".join(str(ROOT / path) for path in CASE["cameras"]),
            "RAW_DIR": str(self.dirs["raw"]),
            "FRAMES_DIR": str(self.dirs["frames"]),
            "VIDEO_BUFFER_DIR": str(self.dirs["video"]),
            "STATUS_DIR": str(self.dirs["status"]),
            "RECEIVER_PORT": str(self.port),
            "AXIS_USER": "fictional-user",
            "AXIS_PASSWORD": MARKERS["axis_password"],
            "PYTHONPATH": os.pathsep.join(
                filter(None, [str(SHIM), os.environ.get("PYTHONPATH")])
            ),
            **env,
        }
        if port == 8001:
            del self.env["RECEIVER_PORT"]  # the default
        self.process = None

    def start(self):
        self.output = open(self.log, "a")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "company1.ingestion.receiver"],
            cwd=ROOT,
            env=self.env,
            stdout=self.output,
            stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise AssertionError(
                    f"receiver exited with {self.process.returncode}:\n{self.log.read_text()[-2000:]}"
                )
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.5).close()
                return self
            except OSError:
                time.sleep(0.1)
        raise AssertionError(f"receiver did not listen on {self.port}")

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if self.process:
            self.output.close()

    def restart(self):
        self.stop()
        return self.start()

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            data = response.read()
        finally:
            connection.close()
        try:
            return response.status, json.loads(data)
        except ValueError:
            return response.status, data

    def size(self, path):
        return self.request("GET", f"/uplink/{path}")

    def append(self, path, offset, body, headers=None):
        return self.request(
            "PUT", f"/uplink/{path}?offset={offset}", body.encode(), headers
        )

    def whole(self, path, body, mtime=None):
        headers = {"X-Mtime": str(lab_mtime() if mtime is None else mtime)}
        return self.request("PUT", f"/uplink/{path}", body.encode(), headers)

    def stored(self, path):
        """Where an accepted path is stored: RAW_DIR, FRAMES_DIR, ... + the rest."""
        prefix, rest = path.split("/", 1)
        return self.dirs[prefix] / rest

    def files(self):
        """Every file under the four folders, with its bytes."""
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in sorted(self.root.rglob("*"))
            if path.is_file()
        }

    def log_lines(self):
        return self.log.read_text(errors="replace").splitlines()


def put_file(path, data, age_s=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    if age_s is not None:
        moment = time.time() - age_s
        os.utime(path, (moment, moment))


def wait_until(check, timeout_s):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.25)
    return check()


def send_cut_off(port, method, target, body, declared):
    """A request that declares declared bytes, sends body and closes."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
        head = (
            f"{method} {target} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            f"Content-Length: {declared}\r\nX-Mtime: {lab_mtime()}\r\n\r\n"
        )
        s.sendall(head.encode() + body.encode())
        s.shutdown(socket.SHUT_WR)
        s.settimeout(2)
        try:
            s.recv(1024)
        except OSError:
            pass


def test_46_573_receiver_listens_on_loopback_at_receiver_port(tmp_path):
    with Receiver(tmp_path) as receiver:
        assert receiver.size(CASE["paths"]["raw"]) == (200, {"size": 0})
        try:
            address = socket.gethostbyname(socket.gethostname())
        except OSError:
            address = "127.0.0.1"  # no other address to try
        if not address.startswith("127."):
            with pytest.raises(OSError):
                socket.create_connection((address, receiver.port), timeout=2).close()


def test_46_574_receiver_port_defaults_to_8001(tmp_path):
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", 8001)) == 0:
            pytest.skip("port 8001 is in use on this machine")
    with Receiver(tmp_path, port=8001) as receiver:
        assert receiver.size(CASE["paths"]["raw"]) == (200, {"size": 0})


def test_46_575_unknown_paths_answer_404_and_write_nothing(tmp_path):
    with Receiver(tmp_path) as receiver:
        for template, reason in CASE["unknown"]:
            target = template.replace("{frame}", frame_name(AGES["frame_fresh_s"]))
            assert receiver.request("GET", target) == (404, UNKNOWN), reason
            put = receiver.request(
                "PUT",
                f"{target}?offset=0",
                LINES["first"].encode(),
                {"X-Mtime": str(lab_mtime())},
            )
            assert put == (404, UNKNOWN), reason
            assert receiver.request("PUT", target, FILES["segment"].encode()) == (
                404,
                UNKNOWN,
            ), reason
        assert receiver.files() == {}
    assert not (tmp_path / "outside.jsonl").exists()


def test_46_576_the_frame_topic_under_raw_is_refused(tmp_path):
    # camera 7 captures the frame topic, but frames never enter the raw store (SC-011)
    with Receiver(tmp_path) as receiver:
        assert receiver.size(CASE["frame_topic"]) == (404, UNKNOWN)
        assert receiver.append(CASE["frame_topic"], 0, LINES["first"]) == (404, UNKNOWN)
        assert receiver.files() == {}


def test_46_577_size_is_the_stored_files_size_or_0(tmp_path):
    with Receiver(tmp_path) as receiver:
        kinds = CASE["append_kinds"] + CASE["whole_kinds"]
        paths = {kind: path_of(kind) for kind in kinds}
        for kind, path in paths.items():
            assert receiver.size(path) == (200, {"size": 0}), kind
        for kind, path in paths.items():
            put_file(receiver.stored(path), LINES["first"])
        for kind, path in paths.items():
            assert receiver.size(path) == (200, {"size": len(LINES["first"])}), kind


def test_46_578_an_append_at_the_files_size_is_stored(tmp_path):
    first, following = LINES["first"].encode(), LINES["next"].encode()
    with Receiver(tmp_path) as receiver:
        for kind in CASE["append_kinds"]:
            path = path_of(kind)
            assert receiver.append(path, 0, LINES["first"]) == (
                200,
                {"size": len(first)},
            ), kind
            assert receiver.append(path, len(first), LINES["next"]) == (
                200,
                {"size": len(first) + len(following)},
            ), kind
            assert receiver.stored(path).read_bytes() == first + following, kind


def test_46_579_a_wrong_offset_answers_409_and_writes_nothing(tmp_path):
    first = LINES["first"].encode()
    with Receiver(tmp_path) as receiver:
        for kind in CASE["append_kinds"]:
            path = path_of(kind)
            assert receiver.append(path, 0, LINES["first"])[0] == 200, kind
            for offset in (0, len(first) - 1, len(first) + 1, 10_000):
                assert receiver.append(path, offset, LINES["next"]) == (
                    409,
                    {"error": "offset_mismatch", "size": len(first)},
                ), (kind, offset)
            assert receiver.stored(path).read_bytes() == first, kind


def test_46_580_a_retry_after_a_lost_response_does_not_double(tmp_path):
    # the first 200 is lost: the sender sends again, learns the size, goes on
    first, following = LINES["first"].encode(), LINES["next"].encode()
    with Receiver(tmp_path) as receiver:
        path = path_of("raw")
        assert receiver.append(path, 0, LINES["first"])[0] == 200
        assert receiver.append(path, 0, LINES["first"]) == (
            409,
            {"error": "offset_mismatch", "size": len(first)},
        )
        status, body = receiver.size(path)
        assert (status, body) == (200, {"size": len(first)})
        assert receiver.append(path, body["size"], LINES["next"])[0] == 200
        assert receiver.stored(path).read_bytes() == first + following


def test_46_581_a_repeated_whole_file_request_is_stored_once(tmp_path):
    with Receiver(tmp_path) as receiver:
        for kind in CASE["whole_kinds"]:
            path = path_of(kind)
            body = FILES[kind if kind in FILES else "status"]
            mtime = lab_mtime()
            for _ in range(2):
                assert receiver.whole(path, body, mtime) == (
                    200,
                    {"size": len(body.encode())},
                ), kind
            assert receiver.stored(path).read_bytes() == body.encode(), kind
        folders = {
            receiver.stored(path_of(kind)).parent for kind in CASE["whole_kinds"]
        }
        names = sorted(p.name for folder in folders for p in folder.iterdir())
        assert names == sorted(
            receiver.stored(path_of(k)).name for k in CASE["whole_kinds"]
        )


def test_46_582_an_incomplete_line_answers_422_and_writes_nothing(tmp_path):
    first = LINES["first"].encode()
    with Receiver(tmp_path) as receiver:
        for kind in CASE["append_kinds"]:
            path = path_of(kind)
            assert receiver.append(path, 0, LINES["incomplete"]) == (
                422,
                {"error": "incomplete_line"},
            ), kind
            assert receiver.size(path) == (200, {"size": 0}), kind
            assert receiver.append(path, 0, LINES["first"])[0] == 200, kind
            assert receiver.append(path, len(first), LINES["incomplete"]) == (
                422,
                {"error": "incomplete_line"},
            ), kind
            assert receiver.stored(path).read_bytes() == first, kind


def test_46_583_a_restart_between_requests_keeps_the_stored_bytes(tmp_path):
    first, following = LINES["first"].encode(), LINES["next"].encode()
    raw, segment = path_of("raw"), path_of("segment")
    with Receiver(tmp_path) as receiver:
        assert receiver.append(raw, 0, LINES["first"])[0] == 200
        assert receiver.whole(segment, FILES["segment"])[0] == 200
        receiver.restart()
        assert receiver.size(raw) == (200, {"size": len(first)})
        assert receiver.append(raw, len(first), LINES["next"])[0] == 200
        assert receiver.whole(segment, FILES["segment_other"]) == (
            200,
            {"size": len(FILES["segment"].encode())},
        )
        assert receiver.stored(raw).read_bytes() == first + following
        assert receiver.stored(segment).read_bytes() == FILES["segment"].encode()


def test_46_584_a_request_cut_off_mid_body_writes_nothing(tmp_path):
    raw, index, status = path_of("raw"), path_of("index"), path_of("status")
    with Receiver(tmp_path) as receiver:
        assert receiver.append(raw, 0, LINES["first"])[0] == 200
        assert receiver.whole(index, FILES["index"])[0] == 200
        before = receiver.files()
        size = len(LINES["first"].encode())
        half = LINES["next"][: len(LINES["next"]) // 2]
        send_cut_off(
            receiver.port,
            "PUT",
            f"/uplink/{raw}?offset={size}",
            half,
            len(LINES["next"]),
        )
        send_cut_off(
            receiver.port, "PUT", f"/uplink/{index}", FILES["index_next"][:20], 200
        )
        send_cut_off(
            receiver.port, "PUT", f"/uplink/{status}", FILES["status"][:10], 200
        )
        # the receiver notices the closed connection; nothing it keeps may differ
        time.sleep(1)
        assert receiver.size(raw) == (200, {"size": size})
        assert receiver.size(status) == (200, {"size": 0})
        # a temporary file may remain, but no stored file differs
        after = receiver.files()
        assert {name: after.get(name) for name in before} == before
        assert not receiver.stored(status).exists()


def test_46_585_whole_files_are_replaced_and_an_existing_segment_is_kept(tmp_path):
    with Receiver(tmp_path) as receiver:
        for kind, first, following in [
            ("index", FILES["index"], FILES["index_next"]),
            ("status", FILES["status"], FILES["status_next"]),
            ("frames_status", FILES["status"], FILES["status_next"]),
        ]:
            path = path_of(kind)
            assert receiver.whole(path, first)[0] == 200, kind
            assert receiver.whole(path, following) == (
                200,
                {"size": len(following.encode())},
            ), kind
            assert receiver.stored(path).read_bytes() == following.encode(), kind
        segment = path_of("segment")
        assert receiver.whole(segment, FILES["segment"])[0] == 200
        assert receiver.whole(segment, FILES["segment_other"]) == (
            200,
            {"size": len(FILES["segment"].encode())},
        )
        assert receiver.stored(segment).read_bytes() == FILES["segment"].encode()


def test_46_586_a_whole_file_gets_the_lab_modification_time(tmp_path):
    with Receiver(tmp_path) as receiver:
        for kind in CASE["whole_kinds"]:
            path = path_of(kind)
            mtime = lab_mtime()
            body = FILES[kind if kind in FILES else "status"]
            assert receiver.whole(path, body, mtime)[0] == 200, kind
            assert receiver.stored(path).stat().st_mtime == pytest.approx(
                mtime, abs=0.001
            ), kind


@pytest.mark.skipif(not LINUX, reason="the test shim reads /proc/self/fd")
def test_46_587_every_200_follows_fsync_of_the_file_and_its_folder(tmp_path):
    sync_log = tmp_path / "sync.log"
    with Receiver(tmp_path, RECEIVER_TEST_SYNC_LOG=str(sync_log)) as receiver:

        def entries():
            lines = sync_log.read_text().splitlines() if sync_log.exists() else []
            return [line.split(" ") for line in lines]

        for kind in CASE["append_kinds"]:
            path = path_of(kind)
            sync_log.unlink(missing_ok=True)
            assert receiver.append(path, 0, LINES["first"])[0] == 200, kind
            target = os.path.realpath(receiver.stored(path))
            assert ["fsync", target] in entries(), kind
        for kind in CASE["whole_kinds"]:
            path = path_of(kind)
            sync_log.unlink(missing_ok=True)
            assert (
                receiver.whole(path, FILES[kind if kind in FILES else "status"])[0]
                == 200
            ), kind
            target = os.path.realpath(receiver.stored(path))
            log = entries()
            moves = [
                i
                for i, entry in enumerate(log)
                if entry[0] == "replace" and entry[2] == target
            ]
            assert moves, (kind, log)
            move = moves[-1]
            source = log[move][1]
            assert ["fsync", source] in log[:move] or ["fsync", target] in log[move:], (
                kind,
                log,
            )
            assert ["fsync", os.path.dirname(target)] in log[move:], (kind, log)


def test_46_588_old_frame_files_and_video_are_pruned_every_second(tmp_path):
    with Receiver(tmp_path) as receiver:
        # written after the start, so a prune only at startup does not pass
        time.sleep(1)
        frames = receiver.dirs["frames"] / "7"
        young_frame = frames / frame_name(AGES["frame_young_s"])
        video = receiver.dirs["video"] / "7"
        young_segment = video / "1789000000000-000002.ts"
        old_raw = receiver.stored(path_of("raw"))
        put_file(young_frame, LINES["first"], age_s=AGES["frame_expired_s"])
        put_file(young_segment, FILES["segment"], age_s=AGES["video_young_s"])
        put_file(old_raw, LINES["first"], age_s=AGES["video_expired_s"])
        # two rounds, each gone within prune_wait_s: pruning repeats every second
        for run in ("1789000000000", "1789000001000"):
            old_frame = frames / frame_name(AGES["frame_expired_s"])
            old_segment = video / f"{run}-000001.ts"
            old_index = video / f"{run}.csv"
            put_file(old_frame, LINES["first"], age_s=0)  # by its name, not its age
            put_file(old_segment, FILES["segment"], age_s=AGES["video_expired_s"])
            put_file(old_index, FILES["index"], age_s=AGES["video_expired_s"])
            gone = [old_frame, old_segment, old_index]
            assert wait_until(
                lambda: not any(p.exists() for p in gone), CASE["prune_wait_s"]
            ), (run, [p.name for p in gone if p.exists()])
        assert young_frame.exists()
        assert young_segment.exists()
        assert old_raw.exists()  # the raw store is never pruned


def test_46_589_uploads_to_expired_frame_files_and_segments_answer_422(tmp_path):
    expired = {"error": "expired"}
    with Receiver(tmp_path) as receiver:
        frames = path_of("frames", AGES["frame_expired_s"])
        assert receiver.append(frames, 0, LINES["first"]) == (422, expired)
        segment = path_of("segment")
        old = lab_mtime(AGES["video_expired_s"])
        assert receiver.whole(segment, FILES["segment"], old) == (422, expired)
        assert receiver.files() == {}
        # a young frame file and segment are still accepted
        assert (
            receiver.append(
                path_of("frames", AGES["frame_young_s"]), 0, LINES["first"]
            )[0]
            == 200
        )
        assert (
            receiver.whole(segment, FILES["segment"], lab_mtime(AGES["video_young_s"]))[
                0
            ]
            == 200
        )


@pytest.mark.skipif(not LINUX, reason="the test shim reads /proc/self/fd")
def test_46_590_a_full_volume_answers_507_and_keeps_what_was_there(tmp_path):
    full = {"error": "full"}
    receiver = Receiver(
        tmp_path,
        RECEIVER_TEST_FULL_DIR=str(tmp_path / "data"),
        RECEIVER_TEST_FULL_AFTER=str(CASE["full_after_bytes"]),
    )
    raw, frames, index = path_of("raw"), path_of("frames"), path_of("index")
    for path, data in [
        (raw, LINES["first"]),
        (frames, LINES["first"]),
        (index, FILES["index"]),
    ]:
        put_file(receiver.stored(path), data)
    before = receiver.files()
    with receiver:
        size = len(LINES["first"].encode())
        assert receiver.append(raw, size, LINES["next"]) == (507, full)
        assert receiver.append(frames, size, LINES["next"]) == (507, full)
        assert receiver.whole(index, FILES["index_next"]) == (507, full)
        assert receiver.whole(path_of("segment"), FILES["segment"]) == (507, full)
        assert receiver.whole(path_of("status"), FILES["status"]) == (507, full)
        assert receiver.files() == before
        assert receiver.size(raw) == (200, {"size": size})


def test_46_591_refused_requests_are_logged_once_without_body_or_password(tmp_path):
    secret = f"{MARKERS['body']}\n"
    proxy = base64.b64encode(f"uplink:{MARKERS['proxy_password']}".encode()).decode()
    headers = {"Authorization": f"Basic {proxy}", "X-Mtime": str(lab_mtime())}
    first = len(LINES["first"].encode())
    receiver = Receiver(tmp_path)
    raw, frames = path_of("raw"), path_of("frames")
    # stored beforehand, so only refused requests reach the receiver
    put_file(receiver.stored(raw), LINES["first"])
    with receiver:
        refused = [
            ("other/7/fictional.jsonl", 0, secret, ("404", "unknown_path")),
            (raw, first + 5, secret, ("409", "offset_mismatch")),
            (frames, 0, MARKERS["body"], ("422", "incomplete_line")),
        ]
        for path, offset, body, _ in refused:
            assert receiver.append(path, offset, body, headers)[0] >= 400, path
    lines = receiver.log_lines()
    for path, _, _, codes in refused:
        logged = [line for line in lines if path in line]
        assert len(logged) == 1, (path, logged)
        assert any(code in logged[0] for code in codes), logged[0]
    for marker in [
        MARKERS["body"],
        MARKERS["proxy_password"],
        MARKERS["axis_password"],
        proxy,
    ]:
        assert not [line for line in lines if marker in line], marker


def test_47_ct1_7_uploads_ahead_of_the_receivers_clock_answer_422_clock(tmp_path):
    clock = {"error": "clock"}
    ahead, within = CASE["clock"]["ahead_s"], CASE["clock"]["within_s"]
    with Receiver(tmp_path) as receiver:
        # a frame file is dated by its name, a whole file by X-Mtime
        refused = [path_of("frames", -ahead)]
        assert receiver.append(refused[0], 0, LINES["first"]) == (422, clock)
        for kind in CASE["whole_kinds"]:
            path = path_of(kind)
            refused.append(path)
            body = FILES[kind if kind in FILES else "status"]
            assert receiver.whole(path, body, lab_mtime(-ahead)) == (422, clock), kind
        assert receiver.files() == {}
        # up to 5 s ahead is accepted
        frames = path_of("frames", -within)
        assert receiver.append(frames, 0, LINES["first"])[0] == 200
        for kind in CASE["whole_kinds"]:
            body = FILES[kind if kind in FILES else "status"]
            assert receiver.whole(path_of(kind), body, lab_mtime(-within))[0] == 200, (
                kind
            )
    lines = receiver.log_lines()
    for path in refused:
        logged = [line for line in lines if path in line and "clock" in line]
        assert len(logged) == 1, (path, logged)
