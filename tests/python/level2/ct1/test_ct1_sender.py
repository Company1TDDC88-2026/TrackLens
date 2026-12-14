"""Tests for the uplink sender of #724 CT1: FR-183, IF-008, SC-011, SC-012.
47-CT1-56 to 47-CT1-70, 47-CT1-78 and 47-CT1-79 (ADR 0020, decisions 3, 4 and 6).

Each test runs three parts on 127.0.0.1, with synthetic data only (R3, #467):
- the receiver of #710, `python -m company1.ingestion.receiver`, over plain HTTP
  as in test_ct1_receiver.py;
- an HTTPS proxy in the test in front of it, in place of staging's `/uplink/`
  location (#711). It checks the Basic password, refuses bodies over 8 MiB with
  413, records every request and can inject faults: a lost response, another
  writer, an answer of its own (404, 422, 507) or an outage;
- the sender, `python -m company1.ingestion.sender`, with CAMERA_CONFIG, RAW_DIR,
  FRAMES_DIR, VIDEO_BUFFER_DIR, STATUS_DIR, UPLINK_URL, UPLINK_USER,
  UPLINK_PASSWORD and UPLINK_RAW_SINCE (the first raw hour sent, required). The test writes its lab folders as capture, ffmpeg and the
  status files would. Lab files, ages and limits are in
  tests/data/samples_data/ct1/sender/sender.json (fictional data only).

HTTPS with certificate checks: the proxy's certificate is made in tmp_path with
the openssl command at test time and never committed. The sender trusts it
through the standard CA bundle variable SSL_CERT_FILE (and REQUESTS_CA_BUNDLE);
47-CT1-69 points them at another certificate and expects nothing to be sent.

Video older than 590 s by modification time is not sent, like frame files older
than 590 s by name (ADR 0020, decision 4; confirmed on #724, 17 November 2026).

Neither the sender (#724) nor the receiver (#710) is on main yet, so every test
is expected to fail. Both are started inside each test, not in a fixture, so a
missing module is an expected failure of the test instead of a setup error.
"""

import base64
import http.client
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[4]
SRC = ROOT / "src/main/python"
CASE = json.loads((ROOT / "tests/data/samples_data/ct1/sender/sender.json").read_text())
PATHS = CASE["paths"]
AGES = CASE["ages"]
LINES = CASE["lines"]
FILES = CASE["files"]
MARKERS = CASE["markers"]
CREDENTIALS = CASE["credentials"]
TIMING = CASE["timing"]
MAX_PAUSE_S = CASE["retry"]["max_pause_s"]
AUTH = (
    "Basic "
    + base64.b64encode(
        f"{CREDENTIALS['user']}:{CREDENTIALS['password']}".encode()
    ).decode()
)
KINDS = ("raw", "frames", "video", "status")
LOST = "lost"  # a fault: forward the request, then drop the answer

pytestmark = pytest.mark.issue(724)


def frame_name(age_s):
    """A frame file name started age_s seconds ago by the UTC clock."""
    started = datetime.now(timezone.utc) - timedelta(seconds=age_s)
    return started.strftime("%Y%m%dT%H%M%S.%f") + "Z.jsonl"


def resolve(path, age_s=AGES["frame_fresh_s"]):
    return path.replace("{frame}", frame_name(age_s))


def certificate(tmp_path, name):
    """A throwaway self-signed certificate for 127.0.0.1, made at test time."""
    openssl = shutil.which("openssl")
    if openssl is None:
        pytest.skip("needs the openssl command to make a test certificate")
    cert, key = tmp_path / f"{name}.crt", tmp_path / f"{name}.key"
    subprocess.run(
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", f"/CN={name}",
         "-addext", "subjectAltName=IP:127.0.0.1,DNS:localhost",
         "-keyout", str(key), "-out", str(cert)],
        check=True,
        capture_output=True,
    )  # fmt: skip
    return cert, key


def camera_config():
    return ",".join(str(ROOT / path) for path in CASE["cameras"])


def listed(index):
    """The segment names in a video index (ffmpeg's csv: name,start,end)."""
    return [line.split(",")[0] for line in index.decode().splitlines() if line]


class Receiver:
    """The receiver of #710 as its own process; stdout and stderr go to log."""

    def __init__(self, tmp_path):
        self.root = tmp_path / "staging"
        self.dirs = {kind: self.root / kind for kind in KINDS}
        for folder in self.dirs.values():
            folder.mkdir(parents=True, exist_ok=True)
        self.log = tmp_path / "receiver.log"
        self.port = free_port()
        self.env = {
            **os.environ,
            "CAMERA_CONFIG": camera_config(),
            "RAW_DIR": str(self.dirs["raw"]),
            "FRAMES_DIR": str(self.dirs["frames"]),
            "VIDEO_BUFFER_DIR": str(self.dirs["video"]),
            "STATUS_DIR": str(self.dirs["status"]),
            "RECEIVER_PORT": str(self.port),
            "AXIS_USER": "fictional-user",
            "AXIS_PASSWORD": MARKERS["axis_password"],
            "PYTHONUNBUFFERED": "1",
        }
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
                    f"receiver exited with {self.process.returncode}:\n"
                    f"{self.log.read_text()[-2000:]}"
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

    def append(self, path, offset, body):
        """An upload of another writer, straight to the receiver."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.request(
                "PUT", f"/uplink/{path}?offset={offset}", body=body.encode()
            )
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def stored(self, path):
        """Where an upload path is stored: RAW_DIR, FRAMES_DIR, ... + the rest."""
        return self.root / path

    def stored_bytes(self, path):
        try:
            return self.stored(path).read_bytes()
        except FileNotFoundError:
            return None

    def stored_size(self, path):
        try:
            return self.stored(path).stat().st_size
        except FileNotFoundError:
            return None

    def files(self):
        return [p for p in self.root.rglob("*") if p.is_file()]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def read_body(handler):
    if "chunked" in handler.headers.get("Transfer-Encoding", "").lower():
        parts = []
        while True:
            size = int(handler.rfile.readline().split(b";")[0].strip(), 16)
            if size == 0:
                while handler.rfile.readline() not in (b"\r\n", b"\n", b""):
                    pass
                return b"".join(parts)
            parts.append(handler.rfile.read(size))
            handler.rfile.readline()
    return handler.rfile.read(int(handler.headers.get("Content-Length") or 0))


class Proxy:
    """HTTPS in front of the receiver, in place of staging's /uplink/ (#711).

    entries records every request: at and done (monotonic times of the request
    and of its answer), method, path (after /uplink/), offset, mtime (X-Mtime),
    body, status and answer. fault(entry) may return LOST, or (status, answer)
    to answer instead of the receiver; None forwards the request. While down is
    set, connections are dropped before TLS, as in an outage.
    """

    def __init__(self, receiver_port, cert, key):
        self.receiver_port = receiver_port
        self.entries = []
        self.lock = threading.Lock()
        self.fault = None
        self.down = False
        self.tls_failures = 0
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            timeout = 30

            def do_GET(self):
                proxy.handle(self)

            do_PUT = do_POST = do_HEAD = do_DELETE = do_GET

            def log_message(self, *args):
                pass

        class Server(ThreadingHTTPServer):
            daemon_threads = True

            def finish_request(self, request, client_address):
                if proxy.down:
                    return  # the connection drops
                request.settimeout(10)
                try:
                    request = context.wrap_socket(request, server_side=True)
                except OSError:
                    with proxy.lock:
                        proxy.tls_failures += 1
                    return
                try:
                    super().finish_request(request, client_address)
                finally:
                    request.close()

        self.server = Server(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = None

    def start(self):
        self.thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.05}
        )
        self.thread.daemon = True
        self.thread.start()
        return self

    def stop(self):
        if self.thread:  # shutdown() waits forever for a server never started
            self.server.shutdown()
        self.server.server_close()

    def handle(self, handler):
        target = urlsplit(handler.path)
        query = parse_qs(target.query)
        body = read_body(handler)
        entry = {
            "at": time.monotonic(),
            "done": None,
            "method": handler.command,
            "path": target.path.removeprefix("/uplink/"),
            "offset": int(query["offset"][0]) if "offset" in query else None,
            "mtime": handler.headers.get("X-Mtime"),
            "body": body,
            "status": None,
            "answer": None,
        }
        with self.lock:
            entry["n"] = len(self.entries)
            self.entries.append(entry)
        if handler.headers.get("Authorization") != AUTH:
            return self.answer(handler, entry, 401, {"error": "unauthorized"})
        if len(body) > CASE["max_request_bytes"]:
            return self.answer(handler, entry, 413, {"error": "too_large"})
        action = self.fault(entry) if self.fault else None
        if isinstance(action, tuple):
            return self.answer(handler, entry, *action)
        status, data = self.forward(handler, body)
        if action == LOST:
            entry.update(status=LOST, forwarded=status, done=time.monotonic())
            handler.close_connection = True  # closed without an answer
            return
        self.answer(handler, entry, status, data)

    def forward(self, handler, body):
        headers = {
            name: handler.headers[name]
            for name in ("X-Mtime", "Content-Type")
            if handler.headers.get(name)
        }
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.receiver_port, timeout=30
        )
        try:
            connection.request(
                handler.command,
                handler.path,
                body=None if handler.command == "GET" else body,
                headers=headers,
            )
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def answer(self, handler, entry, status, data):
        payload = data if isinstance(data, bytes) else json.dumps(data).encode()
        try:
            entry["answer"] = json.loads(payload)
        except ValueError:
            entry["answer"] = payload
        entry.update(status=status, done=time.monotonic())
        handler.send_response(status)
        if status == 401:
            handler.send_header("WWW-Authenticate", 'Basic realm="uplink"')
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        if handler.command != "HEAD":
            handler.wfile.write(payload)

    def mark(self):
        with self.lock:
            return len(self.entries)

    def log(self, path=None, method=None, since=0):
        """Recorded requests in arrival order, without 401 challenges."""
        with self.lock:
            entries = list(self.entries[since:])
        return [
            e
            for e in entries
            if e["status"] != 401
            and (path is None or e["path"] == path)
            and (method is None or e["method"] == method)
        ]

    def stored_puts(self, path, since=0):
        return [e for e in self.log(path, "PUT", since) if e["status"] == 200]


class Sender:
    """The sender as its own process on the lab side; stdout and stderr go to log.

    The lab folders mirror the upload paths: lab_path("raw/<rest>") is under
    RAW_DIR, and so on.
    """

    def __init__(self, tmp_path, proxy_port, ca):
        self.lab = tmp_path / "lab"
        dirs = {kind: self.lab / kind for kind in KINDS}
        for folder in dirs.values():
            folder.mkdir(parents=True, exist_ok=True)
        self.cwd = tmp_path / "sender_cwd"
        self.home = tmp_path / "sender_home"
        self.cwd.mkdir()
        self.home.mkdir()
        self.log = tmp_path / "sender.log"
        self.env = {
            **os.environ,
            "CAMERA_CONFIG": camera_config(),
            "RAW_DIR": str(dirs["raw"]),
            "FRAMES_DIR": str(dirs["frames"]),
            "VIDEO_BUFFER_DIR": str(dirs["video"]),
            "STATUS_DIR": str(dirs["status"]),
            "UPLINK_URL": f"https://127.0.0.1:{proxy_port}/uplink/",
            "UPLINK_USER": CREDENTIALS["user"],
            "UPLINK_PASSWORD": CREDENTIALS["password"],
            "UPLINK_RAW_SINCE": CASE["raw_since"],
            "SSL_CERT_FILE": str(ca),
            "REQUESTS_CA_BUNDLE": str(ca),
            "AXIS_USER": "fictional-user",
            "AXIS_PASSWORD": MARKERS["axis_password"],
            "HOME": str(self.home),
            "NO_PROXY": "127.0.0.1,localhost",
            "PYTHONUNBUFFERED": "1",
            "PYTHONPATH": os.pathsep.join(
                filter(None, [str(SRC), os.environ.get("PYTHONPATH")])
            ),
        }
        for name in ("SSL_CERT_DIR", "CURL_CA_BUNDLE", "HTTPS_PROXY", "https_proxy"):
            self.env.pop(name, None)
        self.process = None

    def start(self):
        self.output = open(self.log, "a")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "company1.ingestion.sender"],
            cwd=self.cwd,
            env=self.env,
            stdout=self.output,
            stderr=subprocess.STDOUT,
        )
        time.sleep(0.5)
        self.check_running()
        return self

    def running(self):
        return self.process is not None and self.process.poll() is None

    def check_running(self):
        if not self.running():
            raise AssertionError(
                f"sender exited with {self.process.returncode}:\n"
                f"{self.log.read_text(errors='replace')[-2000:]}"
            )

    def stop(self, kill=False):
        if self.running():
            if kill:
                self.process.kill()
            else:
                self.process.terminate()
            try:
                self.process.wait(10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if self.process:
            self.output.close()

    def lab_path(self, path):
        return self.lab / path

    def lab_bytes(self, path):
        return self.lab_path(path).read_bytes()

    def append(self, path, data):
        """Append lines, as capture writes raw and frame files."""
        target = self.lab_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "ab") as f:
            f.write(data.encode())

    def put(self, path, data, age_s=None):
        """Write a file in place, as ffmpeg writes a segment."""
        target = self.lab_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.encode())
        if age_s is not None:
            moment = time.time() - age_s
            os.utime(target, (moment, moment))

    def replace(self, path, data, age_s=0):
        """Replace a whole file through a temporary file, as capture and ffmpeg do."""
        target = self.lab_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(data.encode())
        moment = time.time() - age_s
        os.utime(tmp, (moment, moment))
        os.replace(tmp, target)

    def lab_files(self):
        return {
            str(p.relative_to(self.lab)): p.read_bytes()
            for p in sorted(self.lab.rglob("*"))
            if p.is_file()
        }

    def log_lines(self):
        return self.log.read_text(errors="replace").splitlines()


@contextmanager
def uplink(tmp_path, trusted=True):
    """The receiver, the HTTPS proxy in front of it and a sender, not started."""
    cert, key = certificate(tmp_path, "proxy")
    ca = cert if trusted else certificate(tmp_path, "other")[0]
    receiver = Receiver(tmp_path)
    proxy = Proxy(receiver.port, cert, key)
    sender = Sender(tmp_path, proxy.port, ca)
    try:
        receiver.start()
        proxy.start()
        yield receiver, proxy, sender
    finally:
        sender.stop()
        proxy.stop()
        receiver.stop()


def wait_for(check, timeout_s, sender, step=0.05):
    """Poll check until it holds or timeout_s passes; the sender must keep running."""
    deadline = time.monotonic() + timeout_s
    while True:
        sender.check_running()
        if check():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(step)


def all_stored(receiver, sender, paths):
    return lambda: all(receiver.stored_bytes(p) == sender.lab_bytes(p) for p in paths)


def test_47_ct1_56_only_the_receivers_paths_are_sent_and_stored_unchanged(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        appends = [
            PATHS["raw"],
            PATHS["raw_other"],
            PATHS["raw_unparseable"],
            PATHS["raw_9"],
            resolve(PATHS["frames"]),
        ]
        for path in appends:
            sender.append(path, LINES["first"])
        sender.put(PATHS["segment"], FILES["segment"])
        sender.replace(PATHS["index"], FILES["index"])
        sender.replace(PATHS["status"], FILES["status"])
        sender.replace(PATHS["frames_status"], FILES["status"])
        sender.replace(PATHS["status_9"], FILES["status_9"])
        sent = appends + [
            PATHS[kind] for kind in ("segment", "index", "status", "frames_status")
        ]
        sent.append(PATHS["status_9"])
        not_sent = {resolve(path): reason for path, reason in CASE["not_sent"]}
        for path in not_sent:
            sender.put(path, LINES["first"])
        sender.start()
        assert wait_for(all_stored(receiver, sender, sent), 10, sender), [
            p for p in sent if receiver.stored_bytes(p) != sender.lab_bytes(p)
        ]
        time.sleep(2)  # later passes send nothing else
        requested = {entry["path"] for entry in proxy.log()}
        for path, reason in not_sent.items():
            assert path not in requested, reason
        assert requested <= set(sent), requested - set(sent)
        # every request passed the proxy's password and was accepted
        assert {entry["status"] for entry in proxy.log()} == {200}
        stored = sorted(str(p.relative_to(receiver.root)) for p in receiver.files())
        assert stored == sorted(sent)


def test_47_ct1_57_the_receivers_size_is_the_only_cursor(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw = PATHS["raw"]
        appends = [raw, PATHS["raw_other"], resolve(PATHS["frames"])]
        for path in appends:
            sender.append(path, LINES["first"] + LINES["next"])
        before = sender.lab_files()
        sender.start()
        assert wait_for(all_stored(receiver, sender, appends), 10, sender)
        time.sleep(1)
        sender.stop()
        for path in appends:
            requests = proxy.log(path)
            # the size is asked once, then lines are sent from there
            assert requests[0]["method"] == "GET", path
            assert [e["method"] for e in requests].count("GET") == 1, path
            assert requests[1]["offset"] == 0, path
        # no cursor file of its own: the lab folders, cwd and HOME are unchanged
        assert sender.lab_files() == before
        assert list(sender.cwd.iterdir()) == []
        assert list(sender.home.iterdir()) == []
        # staging lost the raw file: the restarted sender sends it again from 0
        receiver.stored(raw).unlink()
        mark = proxy.mark()
        sender.start()
        assert wait_for(all_stored(receiver, sender, appends), 10, sender)
        puts = proxy.log(raw, "PUT", since=mark)
        assert puts[0]["offset"] == 0
        assert receiver.stored_bytes(raw) == sender.lab_bytes(raw)
        sender.stop()
        assert sender.lab_files() == before


def test_47_ct1_58_a_restart_of_the_sender_mid_file_resumes_at_the_stored_size(
    tmp_path,
):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw = PATHS["raw"]
        first = LINES["first"].encode()
        sender.append(raw, LINES["first"] + LINES["partial"])
        sender.start()
        assert wait_for(lambda: receiver.stored_bytes(raw) == first, 10, sender)
        sender.stop(kill=True)  # mid-file, and mid-line at the lab
        sender.append(raw, LINES["rest"] + LINES["more"])
        mark = proxy.mark()
        sender.start()
        assert wait_for(all_stored(receiver, sender, [raw]), 10, sender)
        requests = proxy.log(raw, since=mark)
        assert requests[0]["method"] == "GET"
        assert requests[0]["answer"] == {"size": len(first)}
        puts = [e for e in requests if e["method"] == "PUT"]
        assert puts[0]["offset"] == len(first)
        assert [e["status"] for e in puts] == [200] * len(puts)
        assert receiver.stored_bytes(raw) == sender.lab_bytes(raw)


def test_47_ct1_59_a_retry_after_a_lost_response_does_not_double(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw = PATHS["raw"]
        lost = []

        def fault(entry):
            if entry["method"] == "PUT" and entry["path"] == raw and not lost:
                lost.append(entry)
                return LOST

        proxy.fault = fault
        sender.append(raw, LINES["first"] + LINES["next"])
        sender.start()
        assert wait_for(all_stored(receiver, sender, [raw]), 15, sender), (
            receiver.stored_bytes(raw)
        )
        # the receiver stored the first request; only its answer was lost
        assert [entry["forwarded"] for entry in lost] == [200]
        time.sleep(1)
        assert receiver.stored_bytes(raw) == sender.lab_bytes(raw)
        # and the sender goes on with new lines
        sender.append(raw, LINES["more"])
        assert wait_for(all_stored(receiver, sender, [raw]), 5, sender)


def test_47_ct1_60_a_409_after_another_writer_continues_from_its_size(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw = PATHS["raw"]
        first = len(LINES["first"].encode())
        other = []

        def fault(entry):
            if entry["method"] == "PUT" and entry["path"] == raw and not other:
                # another writer, such as an earlier sender, stored the first line
                other.append(receiver.append(raw, 0, LINES["first"]))

        proxy.fault = fault
        sender.append(raw, LINES["first"] + LINES["next"])
        sender.start()
        assert wait_for(all_stored(receiver, sender, [raw]), 10, sender), (
            receiver.stored_bytes(raw)
        )
        assert other == [(200, {"size": first})]
        requests = proxy.log(raw)
        conflict = next(i for i, e in enumerate(requests) if e["status"] == 409)
        assert requests[conflict]["answer"] == {
            "error": "offset_mismatch",
            "size": first,
        }
        after = requests[conflict + 1]
        assert (after["method"], after["offset"], after["status"]) == (
            "PUT",
            first,
            200,
        )
        assert after["body"] == LINES["next"].encode()


def test_47_ct1_61_a_half_written_last_line_waits_for_the_next_pass(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        first = LINES["first"].encode()
        paths = [PATHS["raw"], resolve(PATHS["frames"])]
        for path in paths:
            sender.append(path, LINES["first"] + LINES["partial"])
        sender.start()
        assert wait_for(
            lambda: all(receiver.stored_bytes(p) == first for p in paths), 10, sender
        )
        time.sleep(2)  # later passes still wait for the end of the line
        for path in paths:
            assert receiver.stored_bytes(path) == first, path
        puts = proxy.log(method="PUT")
        assert all(e["body"].endswith(b"\n") for e in puts)
        assert not [e for e in proxy.log() if e["status"] == 422]
        for path in paths:
            sender.append(path, LINES["rest"])
        assert wait_for(all_stored(receiver, sender, paths), 5, sender)


def test_47_ct1_62_an_append_over_8_mb_is_split_at_line_ends(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw = PATHS["raw"]
        lines, total = [], 0
        while total <= CASE["big"]["total_bytes"]:
            pad = "x" * CASE["big"]["pad_bytes"]
            lines.append(json.dumps({"fictional": len(lines), "pad": pad}) + "\n")
            total += len(lines[-1])
        sender.append(raw, "".join(lines))
        lab = sender.lab_bytes(raw)
        assert len(lab) > CASE["max_request_bytes"]
        sender.start()
        assert wait_for(lambda: receiver.stored_size(raw) == len(lab), 60, sender), (
            receiver.stored_size(raw)
        )
        assert receiver.stored_bytes(raw) == lab
        puts = proxy.log(raw, "PUT")
        assert not [e for e in puts if e["status"] == 413]
        stored = proxy.stored_puts(raw)
        assert len(stored) >= 2
        offset = 0
        for entry in stored:
            assert entry["offset"] == offset
            assert len(entry["body"]) <= CASE["max_request_bytes"]
            assert entry["body"].endswith(b"\n")
            offset += len(entry["body"])
        assert offset == len(lab)


def test_47_ct1_63_a_segment_is_sent_once_after_the_index_lists_it_and_before_it(
    tmp_path,
):
    with uplink(tmp_path) as (receiver, proxy, sender):
        first, second, index = (
            PATHS["segment"],
            PATHS["segment_next"],
            PATHS["index"],
        )
        sender.put(first, FILES["segment"])
        sender.put(second, FILES["segment_next_partial"])  # ffmpeg still writes it
        sender.replace(index, FILES["index"])
        sender.start()
        assert wait_for(all_stored(receiver, sender, [first, index]), 10, sender)
        time.sleep(2)
        assert not proxy.log(second, "PUT"), "a segment not in the index was sent"
        # ffmpeg finishes the segment, then lists it
        sender.append(second, FILES["segment_next_rest"])
        sender.replace(index, FILES["index_next"])
        assert wait_for(all_stored(receiver, sender, [second, index]), 10, sender)
        time.sleep(2)  # later passes do not send a segment again
        for segment in (first, second):
            puts = proxy.log(segment, "PUT")
            assert [e["status"] for e in puts] == [200], segment
            assert puts[0]["body"] == sender.lab_bytes(segment), segment
        indexes = proxy.stored_puts(index)
        assert [e["body"] for e in indexes][-1] == FILES["index_next"].encode()
        for entry in indexes:
            for name in listed(entry["body"]):
                segment = proxy.stored_puts(f"video/7/{name}")
                assert segment, name
                assert segment[0]["done"] <= entry["at"], name


def test_47_ct1_64_whole_files_carry_x_mtime_and_are_sent_again_when_changed(
    tmp_path,
):
    with uplink(tmp_path) as (receiver, proxy, sender):
        age = AGES["lab_mtime_s"]
        sender.put(PATHS["segment"], FILES["segment"], age_s=age)
        sender.replace(PATHS["index"], FILES["index"], age_s=age)
        sender.replace(PATHS["status"], FILES["status"], age_s=age)
        sender.replace(PATHS["frames_status"], FILES["status"], age_s=age)
        whole = [PATHS[k] for k in ("segment", "index", "status", "frames_status")]

        def check_mtimes(path):
            lab_mtime = sender.lab_path(path).stat().st_mtime
            puts = proxy.stored_puts(path)
            assert puts, path
            assert puts[-1]["mtime"] is not None, path
            assert float(puts[-1]["mtime"]) == pytest.approx(lab_mtime, abs=1), path
            stored = receiver.stored(path).stat().st_mtime
            assert stored == pytest.approx(lab_mtime, abs=1), path

        sender.start()
        assert wait_for(all_stored(receiver, sender, whole), 10, sender)
        for path in whole:
            check_mtimes(path)
        # capture rewrites both status files: each is sent again with its mtime
        changed = [PATHS["status"], PATHS["frames_status"]]
        for path in changed:
            sender.replace(path, FILES["status_next"], age_s=AGES["lab_mtime_next_s"])
        assert wait_for(all_stored(receiver, sender, changed), 5, sender)
        for path in changed:
            check_mtimes(path)


def test_47_ct1_65_expired_frame_files_and_segments_are_skipped_after_an_outage(
    tmp_path,
):
    with uplink(tmp_path) as (receiver, proxy, sender):
        old_frame = resolve(PATHS["frames"], AGES["expired_s"])
        young_frame = resolve(PATHS["frames"], AGES["frame_fresh_s"])
        refused_frame = resolve(PATHS["frames"], AGES["frame_fresh_2_s"])
        old_segment, young_segment = PATHS["segment"], PATHS["segment_next"]
        for path in (old_frame, young_frame, refused_frame):
            sender.append(path, LINES["first"])
        sender.put(old_segment, FILES["segment"], age_s=AGES["expired_s"])
        sender.put(young_segment, FILES["segment"], age_s=AGES["video_young_s"])
        sender.replace(PATHS["index"], FILES["index_next"])
        # expired on staging although young here (e.g. staging's clock is ahead)
        proxy.fault = lambda entry: (
            (422, {"error": "expired"})
            if entry["method"] == "PUT" and entry["path"] == refused_frame
            else None
        )
        proxy.down = True
        sender.start()
        time.sleep(CASE["outage_s"])
        proxy.down = False
        young = [young_frame, young_segment]
        assert wait_for(all_stored(receiver, sender, young), MAX_PAUSE_S + 5, sender)
        time.sleep(3)  # later passes do not try again
        assert receiver.stored_bytes(old_frame) is None
        assert receiver.stored_bytes(old_segment) is None
        assert len(proxy.log(refused_frame, "PUT")) == 1
        tried = {path: len(proxy.log(path, "PUT")) for path in (old_frame, old_segment)}
        assert all(count <= 1 for count in tried.values()), tried
        assert sender.running()
        sender.stop()
        lines = sender.log_lines()

        def refusals(path):
            return [line for line in lines if path in line and "expired" in line]

        assert len(refusals(refused_frame)) == 1, lines[-20:]
        for path, count in tried.items():
            # skipped here, or sent and refused as expired: logged at most once
            found = len(refusals(path))
            assert count <= found <= 1, (path, lines[-20:])


def test_47_ct1_66_the_missed_raw_is_sent_in_file_order_after_an_outage(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        hours = CASE["raw_hours"]
        for path in hours:
            sender.append(path, LINES["first"] + LINES["next"])
        proxy.down = True
        sender.start()
        time.sleep(CASE["outage_s"])
        proxy.down = False
        up = time.monotonic()
        assert wait_for(all_stored(receiver, sender, hours), MAX_PAUSE_S + 10, sender)
        # the next try comes within the longest pause
        assert proxy.log()[0]["at"] - up <= MAX_PAUSE_S + 1
        order = {}
        for entry in proxy.log(method="PUT"):
            if entry["status"] == 200 and entry["path"] in hours:
                folder = entry["path"].rsplit("/", 1)[0]
                order.setdefault(folder, []).append(entry["path"])
        assert len(order) == 2
        for folder, names in order.items():
            assert names == sorted(names), folder


def test_47_ct1_67_a_507_is_retried_with_a_growing_pause_of_at_most_30_s(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw = PATHS["raw"]
        full = CASE["retry"]["full_answers"]
        answered = []

        def fault(entry):
            if entry["method"] == "PUT" and entry["path"] == raw:
                if len(answered) < full:
                    answered.append(entry)
                    return (507, {"error": "full"})

        proxy.fault = fault
        sender.append(raw, LINES["first"])
        sender.start()
        limit = full * (MAX_PAUSE_S + 1) + 10
        assert wait_for(all_stored(receiver, sender, [raw]), limit, sender)
        puts = proxy.log(raw, "PUT")
        assert [e["status"] for e in puts] == [507] * full + [200]
        times = [e["at"] for e in puts]
        pauses = [b - a for a, b in zip(times, times[1:])]
        assert all(pause <= MAX_PAUSE_S + 1 for pause in pauses), pauses
        assert pauses[-1] > pauses[0], pauses  # growing
        assert all(b >= a - 0.25 for a, b in zip(pauses, pauses[1:])), pauses
        assert sender.running()


def test_47_ct1_68_404_and_422_are_logged_with_code_and_path_not_body_or_password(
    tmp_path,
):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw = PATHS["raw"]
        answers = {
            PATHS["raw_other"]: (
                404,
                {"error": "unknown_path", "detail": MARKERS["answer"]},
            ),
            PATHS["raw_unparseable"]: (
                422,
                {"error": "incomplete_line", "detail": MARKERS["answer"]},
            ),
        }
        proxy.fault = lambda entry: (
            answers.get(entry["path"]) if entry["method"] == "PUT" else None
        )
        line = json.dumps({"fictional": MARKERS["body"]}) + "\n"
        for path in [raw, *answers]:
            sender.append(path, line)
        sender.start()

        def done():
            refused = all(
                any(e["status"] == code for e in proxy.log(path))
                for path, (code, _) in answers.items()
            )
            return refused and receiver.stored_bytes(raw) == line.encode()

        assert wait_for(done, 10, sender)
        time.sleep(1)
        assert sender.running()
        sender.stop()
        lines = sender.log_lines()
        for path, (code, _) in answers.items():
            assert [ln for ln in lines if path in ln and str(code) in ln], (
                path,
                lines[-20:],
            )
        for marker in [
            MARKERS["body"],
            MARKERS["answer"],
            MARKERS["axis_password"],
            CREDENTIALS["password"],
            AUTH.split(" ", 1)[1],
        ]:
            assert not [ln for ln in lines if marker in ln], marker


def test_47_ct1_69_an_untrusted_certificate_is_refused(tmp_path):
    with uplink(tmp_path, trusted=False) as (receiver, proxy, sender):
        sender.append(PATHS["raw"], LINES["first"])
        sender.start()
        assert wait_for(lambda: proxy.tls_failures > 0, 10, sender)
        time.sleep(2)
        assert proxy.log() == []  # no request, so no password, was sent
        assert receiver.files() == []
        assert sender.running()
        sender.stop()
        lines = sender.log_lines()
        assert not [ln for ln in lines if CREDENTIALS["password"] in ln]


def test_47_ct1_70_new_lines_arrive_within_1_s_and_video_within_3_s(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        raw, index = PATHS["raw"], PATHS["index"]
        frames = resolve(PATHS["frames"], 0)
        sender.append(raw, LINES["first"])
        sender.append(frames, LINES["first"])
        sender.put(PATHS["segment"], FILES["segment"])
        sender.replace(index, FILES["index"])
        sender.start()
        connected = [raw, frames, PATHS["segment"], index]
        assert wait_for(all_stored(receiver, sender, connected), 10, sender)

        def arrives(paths, limit_s):
            started = time.monotonic()
            check = all_stored(receiver, sender, paths)
            # FR-183's limit plus a margin for a slow CI runner
            limit_s += TIMING["margin_s"]
            assert wait_for(check, limit_s, sender, step=0.01), (
                paths,
                time.monotonic() - started,
            )

        for n in range(2):
            sender.append(raw, json.dumps({"fictional": 10 + n}) + "\n")
            arrives([raw], TIMING["raw_s"])
        # a line in the current frame file, then a new file as capture starts one
        for path in (frames, resolve(PATHS["frames"], 0)):
            sender.append(path, json.dumps({"fictional": 20}) + "\n")
            arrives([path], TIMING["frames_s"])
        # ffmpeg finishes a segment and lists it
        sender.put(PATHS["segment_next"], FILES["segment"])
        sender.replace(index, FILES["index_next"])
        arrives([PATHS["segment_next"], index], TIMING["video_s"])


def test_47_ct1_78_raw_hours_before_uplink_raw_since_are_never_sent(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        sent, before = CASE["raw_hours"], CASE["raw_before"]
        for path in before + sent:
            sender.append(path, LINES["first"])
        sender.start()
        assert wait_for(all_stored(receiver, sender, sent), 10, sender)
        time.sleep(CASE["outage_s"])  # time for any later pass
        requested = {entry["path"] for entry in proxy.log()}
        assert not requested & set(before), sorted(requested & set(before))
        for path in before:
            assert receiver.stored_bytes(path) is None, path


def test_47_ct1_79_without_uplink_raw_since_the_sender_exits_at_start(tmp_path):
    with uplink(tmp_path) as (receiver, proxy, sender):
        sender.append(PATHS["raw"], LINES["first"])
        del sender.env["UPLINK_RAW_SINCE"]
        with pytest.raises(AssertionError, match="sender exited"):
            sender.start()
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                sender.check_running()
                time.sleep(0.1)
        assert sender.process.returncode != 0
        log = "\n".join(sender.log_lines())
        assert "UPLINK_RAW_SINCE" in log, log  # not any other early exit
        assert proxy.log() == []
        assert receiver.stored_bytes(PATHS["raw"]) is None
