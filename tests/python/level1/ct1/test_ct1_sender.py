"""Tests for the lab data sender of #724 CT1-FR183-03 (47-CT1-101 to 47-CT1-112):
FR-183, IF-008, SC-011, SC-012.

The receiver of #710 is not built yet, so most tests send to FakeReceiver. It
answers as #710 and its tests (46-573 to 46-591) define: GET gives the size,
PUT ?offset=<n> appends at the size or answers 409 with it, an append must end
with a newline, and whole files are replaced. 47-CT1-110 and 47-CT1-111 send real
HTTP to a server on 127.0.0.1. The lab files and the clock are fictional, from
tests/data/samples_data/ct1/sender/sender_unit.json.
"""

import base64
import json
import os
import subprocess
import sys
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from company1 import config
from company1.ingestion import sender

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct1/sender/sender_unit.json").read_text()
)
LINES = CASE["lines"]
HOURS = CASE["hours"]
TOPICS = CASE["topics"]
AGES = CASE["ages"]
SEGMENTS = CASE["segments"]
MARKERS = CASE["markers"]
RUN = CASE["run"]
NOW = datetime.fromisoformat(CASE["now"])
TRACKS = f"raw/mock-camera.invalid/{TOPICS['track']}"
FIRST_HOUR = f"{TRACKS}/{HOURS['first']}.jsonl"

pytestmark = pytest.mark.issue(724)


class Stop(Exception):
    """Ends sender.run in a test."""


class FakeReceiver:
    """#710's answers without HTTP, with switches for faults."""

    def __init__(self):
        self.files = {}  # upload path -> stored bytes
        self.mtimes = {}  # whole-file upload path -> its X-Mtime
        self.calls = []  # (method, path with query, body)
        self.refuse = {}  # upload path -> (status, answer) for a PUT
        self.down = 0  # requests that fail with a network error
        self.full = 0  # requests answered 507 after those
        self.lose_next_put = False

    def request(self, method, path, body=None, headers=None):
        self.calls.append((method, path, body))
        if self.down:
            self.down -= 1
            raise ConnectionRefusedError("fictional network error")
        if self.full:
            self.full -= 1
            return 507, {"error": "full"}
        upload, _, query = path.partition("?")
        stored = self.files.get(upload, b"")
        if method == "GET":
            return 200, {"size": len(stored)}
        if upload in self.refuse:
            return self.refuse[upload]
        if query:
            offset = int(query.removeprefix("offset="))
            if offset != len(stored):
                return 409, {"error": "offset_mismatch", "size": len(stored)}
            if not body.endswith(b"\n"):
                return 422, {"error": "incomplete_line"}
            self.files[upload] = stored + body
        else:
            self.files[upload] = body
            self.mtimes[upload] = int(headers["X-Mtime"])
        if self.lose_next_put:  # stored, but the answer never arrives
            self.lose_next_put = False
            raise ConnectionResetError("fictional lost response")
        return 200, {"size": len(self.files[upload])}

    def requested(self, upload):
        return [c for c in self.calls if c[1].partition("?")[0] == upload]

    def puts(self):
        return [c[1].partition("?")[0] for c in self.calls if c[0] == "PUT"]


class Lab:
    """The lab computer's folders, as capture and the video buffer write them.
    A lab file is at <root>/<upload path>, so raw/... is under RAW_DIR."""

    def __init__(self, tmp_path):
        self.root = tmp_path / "lab"
        self.settings = config.load_settings(
            {
                "RAW_DIR": str(self.root / "raw"),
                "FRAMES_DIR": str(self.root / "frames"),
                "VIDEO_BUFFER_DIR": str(self.root / "video"),
                "STATUS_DIR": str(self.root / "status"),
                "CAMERA_CONFIG": ",".join(str(ROOT / p) for p in CASE["cameras"]),
            }
        )
        self.cameras = config.load_cameras(self.settings.camera_config)

    def path(self, upload):
        return self.root / upload

    def write(self, upload, text, age_s=None, mode="a"):
        path = self.path(upload)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, mode, encoding="utf-8", newline="") as f:
            f.write(text)
        if age_s is not None:
            moment = NOW.timestamp() - age_s
            os.utime(path, (moment, moment))

    def sender(self, client, log=None):
        return sender.Sender(
            client,
            self.settings,
            self.cameras,
            CASE["raw_since"],
            now=NOW.timestamp,
            log=log or (lambda line: None),
        )

    def files(self):
        """Every lab file with its bytes and modification time."""
        return {
            str(p.relative_to(self.root)): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in sorted(self.root.rglob("*"))
            if p.is_file()
        }


def frame(age_s):
    """The upload path of camera 7's frame file started age_s before NOW."""
    started = NOW - timedelta(seconds=age_s)
    return f"frames/7/{started.strftime('%Y%m%dT%H%M%S.%f')}Z.jsonl"


def drain(s, passes=50):
    """Send passes until one sends nothing."""
    for _ in range(passes):
        if not s.send_pass():
            return
    raise AssertionError(f"still sending after {passes} passes")


def serve(answers):
    """A server on 127.0.0.1 that records requests. It answers (method, kind),
    the kind being the first part after /uplink/, from answers, else 200."""
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.answer(b"")

        def do_PUT(self):
            self.answer(self.rfile.read(int(self.headers["Content-Length"])))

        def answer(self, body):
            requests.append((self.command, self.path, dict(self.headers), body))
            kind = self.path.split("/")[2]
            status, answer = answers.get(
                (self.command, kind), (200, {"size": len(body)})
            )
            data = json.dumps(answer).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, requests


def test_47_ct1_101_a_half_written_last_line_waits_for_its_end(tmp_path):
    lab, receiver = Lab(tmp_path), FakeReceiver()
    lab.write(FIRST_HOUR, LINES["first"] + LINES["unfinished"])
    s = lab.sender(receiver)

    drain(s)
    assert receiver.files[FIRST_HOUR] == LINES["first"].encode()

    lab.write(FIRST_HOUR, LINES["rest"])
    drain(s)
    assert receiver.files[FIRST_HOUR] == lab.path(FIRST_HOUR).read_bytes()


def test_47_ct1_102_a_restart_resumes_at_the_receivers_size_and_leaves_the_lab_unchanged(
    tmp_path,
):
    lab, receiver = Lab(tmp_path), FakeReceiver()
    lab.write(FIRST_HOUR, LINES["first"])
    lab.write(frame(AGES["fresh_s"]), LINES["first"])
    lab.write("status/7.json", LINES["status"], mode="w")
    drain(lab.sender(receiver))
    lab.write(FIRST_HOUR, LINES["next"])

    before = lab.files()
    restarted = lab.sender(receiver)
    drain(restarted)
    assert lab.files() == before

    lab.write(FIRST_HOUR, LINES["third"])
    drain(restarted)
    sent = LINES["first"] + LINES["next"] + LINES["third"]
    assert receiver.files[FIRST_HOUR] == sent.encode()
    gets = [c for c in receiver.requested(FIRST_HOUR) if c[0] == "GET"]
    assert len(gets) == 2  # once per start, none per pass


def test_47_ct1_103_a_lost_response_is_resolved_by_the_receivers_size(tmp_path):
    lab, receiver = Lab(tmp_path), FakeReceiver()
    lab.write(FIRST_HOUR, LINES["first"])
    s = lab.sender(receiver)
    receiver.lose_next_put = True
    with pytest.raises(ConnectionResetError):
        s.send_pass()

    lab.write(FIRST_HOUR, LINES["next"])
    drain(s)
    sent = LINES["first"] + LINES["next"]
    assert receiver.files[FIRST_HOUR] == sent.encode()


def test_47_ct1_104_after_another_writer_it_continues_from_the_answered_size(
    tmp_path,
):
    lab, receiver = Lab(tmp_path), FakeReceiver()
    lab.write(FIRST_HOUR, LINES["first"])
    s = lab.sender(receiver)
    drain(s)

    lab.write(FIRST_HOUR, LINES["next"])
    receiver.files[FIRST_HOUR] += LINES["next"].encode()  # an older sender
    lab.write(FIRST_HOUR, LINES["third"])
    drain(s)
    assert receiver.files[FIRST_HOUR] == lab.path(FIRST_HOUR).read_bytes()


def test_47_ct1_105_an_append_over_8_mb_is_split_at_line_ends(tmp_path):
    lab, receiver = Lab(tmp_path), FakeReceiver()
    line = json.dumps({"fictional": "x" * 1000}) + "\n"
    lab.write(FIRST_HOUR, line * 9000)  # about 9 MB
    drain(lab.sender(receiver))

    bodies = [c[2] for c in receiver.requested(FIRST_HOUR) if c[0] == "PUT"]
    assert len(bodies) == 2
    assert all(len(b) <= 8 * 1024 * 1024 and b.endswith(b"\n") for b in bodies)
    assert receiver.files[FIRST_HOUR] == lab.path(FIRST_HOUR).read_bytes()


def test_47_ct1_106_listed_segments_go_before_their_index_with_the_lab_mtime(
    tmp_path,
):
    lab, receiver = Lab(tmp_path), FakeReceiver()
    first, second, unlisted = (f"video/7/{RUN}-{n:06d}.ts" for n in (1, 2, 3))
    index = f"video/7/{RUN}.csv"
    lab.write(first, SEGMENTS["first"], age_s=3)
    lab.write(second, SEGMENTS["second"], age_s=2)
    lab.write(unlisted, SEGMENTS["unlisted"], age_s=1)
    listed = f"{RUN}-000001.ts,1.000000,2.000000\n{RUN}-000002.ts,2.000000,3.000000\n"
    lab.write(index, listed + f"{RUN}-000003.ts,3.000000,4.0", age_s=1)
    drain(lab.sender(receiver))

    assert receiver.puts() == [first, second, index]
    assert receiver.files[index] == listed.encode()
    assert receiver.files[first] == SEGMENTS["first"].encode()
    assert receiver.mtimes[first] == int(NOW.timestamp()) - 3


def test_47_ct1_107_expired_frames_and_video_are_not_sent_and_a_refusal_is_logged_once(
    tmp_path,
):
    lab, receiver, log = Lab(tmp_path), FakeReceiver(), []
    expired, expiring, fresh = (
        frame(AGES[age]) for age in ("expired_s", "expiring_s", "fresh_s")
    )
    for upload in (expired, expiring, fresh):
        lab.write(upload, LINES["first"])
    old = f"video/7/{RUN}-000001.ts"
    lab.write(old, SEGMENTS["first"], age_s=AGES["expired_s"])
    lab.write(f"video/7/{RUN}.csv", f"{RUN}-000001.ts,1.000000,2.000000\n", age_s=1)
    receiver.refuse[expiring] = (422, {"error": "expired"})  # aged in an outage
    s = lab.sender(receiver, log.append)
    drain(s)
    drain(s)

    assert receiver.requested(expired) == []
    assert receiver.requested(old) == []
    assert receiver.files[fresh] == LINES["first"].encode()
    assert [c[0] for c in receiver.requested(expiring)] == ["GET", "PUT"]
    refusals = [line for line in log if expiring in line]
    assert len(refusals) == 1
    assert "422" in refusals[0] and "expired" in refusals[0]


def test_47_ct1_108_missed_raw_goes_in_file_order_from_the_start_hour(tmp_path):
    lab, receiver = Lab(tmp_path), FakeReceiver()
    before, first, second = (
        f"{TRACKS}/{HOURS[hour]}.jsonl" for hour in ("before", "first", "second")
    )
    for upload in (before, first, second):
        lab.write(upload, LINES["first"] + LINES["next"])
    host = "raw/mock-camera.invalid"
    not_captured = f"{host}/{TOPICS['not_captured']}/{HOURS['first']}.jsonl"
    frame_topic = f"{host}/{TOPICS['frame']}/{HOURS['first']}.jsonl"
    other = f"raw/mock-camera-2.invalid/_other/{HOURS['first']}.jsonl"
    for upload in (not_captured, frame_topic, other):
        lab.write(upload, LINES["first"])
    drain(lab.sender(receiver))

    assert [p for p in receiver.puts() if p in (first, second)] == [first, second]
    assert receiver.files[second] == lab.path(second).read_bytes()
    assert receiver.files[other] == LINES["first"].encode()
    for never in (before, not_captured, frame_topic):
        assert receiver.requested(never) == []


def test_47_ct1_109_full_and_network_errors_back_off_to_30_s_and_keep_running(
    tmp_path,
):
    lab, receiver, pauses = Lab(tmp_path), FakeReceiver(), []
    lab.write(FIRST_HOUR, LINES["first"])
    receiver.down, receiver.full = 3, 4

    def sleep(seconds):
        pauses.append(seconds)
        if len(pauses) == 9:
            raise Stop

    with pytest.raises(Stop):
        sender.run(lab.sender(receiver), sleep=sleep, log=lambda line: None)
    assert pauses[:7] == [1, 2, 4, 8, 16, 30, 30]
    assert pauses[7] < 1  # back to the short pause between passes
    assert receiver.files[FIRST_HOUR] == LINES["first"].encode()


def test_47_ct1_110_the_client_sends_http_with_the_upload_password():
    server, requests = serve({})
    fresh = frame(AGES["fresh_s"])
    try:
        url = f"http://127.0.0.1:{server.server_port}/uplink/"
        client = sender.Client(url, "fictional-user", MARKERS["password"])
        assert client.request("GET", FIRST_HOUR) == (200, {"size": 0})
        body = LINES["first"].encode()
        assert client.request("PUT", f"{fresh}?offset=0", body) == (
            200,
            {"size": len(body)},
        )
        client.request("PUT", "status/7.json", b"{}\n", {"X-Mtime": "1789000000"})
    finally:
        server.shutdown()
        server.server_close()

    assert [(r[0], r[1]) for r in requests] == [
        ("GET", f"/uplink/{FIRST_HOUR}"),
        ("PUT", f"/uplink/{fresh}?offset=0"),
        ("PUT", "/uplink/status/7.json"),
    ]
    token = base64.b64encode(f"fictional-user:{MARKERS['password']}".encode())
    assert all(r[2]["Authorization"] == f"Basic {token.decode()}" for r in requests)
    assert requests[1][3] == LINES["first"].encode()
    assert requests[2][2]["X-Mtime"] == "1789000000"
    with pytest.raises(ValueError):  # no password in clear text off this computer
        sender.Client("http://uplink.invalid/uplink/", "u", MARKERS["password"])


def test_47_ct1_111_the_log_names_path_and_code_but_never_password_or_body(
    tmp_path,
):
    lab, log = Lab(tmp_path), []
    lab.write(FIRST_HOUR, json.dumps({"fictional": MARKERS["body"]}) + "\n")
    lab.write("status/7.json", json.dumps({"note": MARKERS["body"]}) + "\n", mode="w")
    server, _ = serve(
        {
            ("PUT", "raw"): (422, {"error": "expired"}),
            ("PUT", "status"): (507, {"error": "full"}),
        }
    )

    def stop(seconds):
        raise Stop

    try:
        url = f"http://127.0.0.1:{server.server_port}/uplink/"
        client = sender.Client(url, "fictional-user", MARKERS["password"])
        with pytest.raises(Stop):
            sender.run(lab.sender(client, log.append), sleep=stop, log=log.append)
    finally:
        server.shutdown()
        server.server_close()

    text = "\n".join(log)
    assert MARKERS["password"] not in text
    assert MARKERS["body"] not in text
    assert any(FIRST_HOUR in line and "422" in line for line in log)
    assert any("status/7.json" in line and "507" in line for line in log)


def test_47_ct1_112_it_does_not_start_without_its_variables(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("UPLINK_")}
    env["CAMERA_CONFIG"] = ",".join(str(ROOT / p) for p in CASE["cameras"])

    def start(**uplink):
        return subprocess.run(
            [sys.executable, "-m", "company1.ingestion.sender"],
            cwd=tmp_path,
            env={**env, **uplink},
            capture_output=True,
            text=True,
            timeout=30,
        )

    missing = start()
    assert missing.returncode != 0
    assert "UPLINK_RAW_SINCE" in missing.stderr and ".env.example" in missing.stderr

    bad_hour = start(
        UPLINK_URL="https://uplink.invalid/uplink/",
        UPLINK_USER="fictional-user",
        UPLINK_PASSWORD=MARKERS["password"],
        UPLINK_RAW_SINCE="yesterday",
    )
    assert bad_hour.returncode != 0
    assert "UPLINK_RAW_SINCE" in bad_hour.stderr
    assert MARKERS["password"] not in bad_hour.stderr + bad_hour.stdout
