"""#971 / #889: producer -> real loader/PostgreSQL/API/feed -> Chromium UI.

Uses the existing replay project's browser configuration and the same service
launch/wait pattern as tests.ci.deploy. Temporary ports/directories keep this
scenario independent from the hallway replay. No global services are replaced.
"""

import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from tests.python.ct4_gathering_delivery_support import deliver
from tests.python.ct4_gathering_event_support import produce

ROOT = Path(__file__).resolve().parents[4]
pytestmark = [
    pytest.mark.issue(889),
]


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def ready(url):
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            return response.status == 200
    except OSError:
        return False


def wait_for(predicate, processes, logs, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if any(process.poll() is not None for process in processes):
            raise RuntimeError(
                "Gathering integration service exited: "
                + "\n".join(p.read_text() for p in logs)
            )
        if predicate():
            return
        time.sleep(0.1)
    raise RuntimeError(
        "Gathering integration setup timed out: "
        + "\n".join(p.read_text() for p in logs)
    )


def test_47_ct4_155_real_delivery_reaches_ui(conn, test_url, tmp_path):
    event = produce("frame")
    api_port, ui_port = port(), port()
    api_url, ui_url = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{ui_port}"
    expected, handshake = tmp_path / "expected.json", tmp_path / "browser-ready"
    expected.write_text(json.dumps(event))
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src/main/python"),
        "DATABASE_URL": test_url,
        "CORS_ORIGINS": ui_url,
        "VITE_API_URL": api_url,
        "RULES_DIR": str(tmp_path / "rules"),
        "BASELINE_DIR": str(tmp_path / "baselines"),
        "DETECTOR_CONFIG_DIR": str(tmp_path / "statistics"),
        "STATUS_DIR": str(tmp_path / "status"),
        "VIDEO_BUFFER_DIR": str(tmp_path / "video"),
        "CAMERA_CONFIG": str(ROOT / "tests/data/samples_data/ct1/frames/camera.json"),
        "TRACKLENS_UI_URL": ui_url,
        "TRACKLENS_GATHERING_READY": str(handshake),
        "TRACKLENS_GATHERING_EXPECTED": str(expected),
        "PLAYWRIGHT_JSON_OUTPUT_FILE": str(tmp_path / "browser.json"),
        "PLAYWRIGHT_JUNIT_OUTPUT_FILE": str(tmp_path / "browser.xml"),
    }
    commands = [
        [
            sys.executable,
            "-m",
            "uvicorn",
            "company1.api.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(api_port),
        ],
        [
            "npm",
            "exec",
            "--prefix",
            "src/frontend",
            "--",
            "vite",
            "--host",
            "127.0.0.1",
            "--port",
            str(ui_port),
            "--strictPort",
            "src/frontend",
        ],
    ]
    processes, handles, paths = [], [], []
    try:
        for index, command in enumerate(commands):
            path = tmp_path / f"service-{index}.log"
            handle = path.open("w")
            paths.append(path)
            handles.append(handle)
            processes.append(
                subprocess.Popen(
                    command,
                    cwd=ROOT,
                    env=env,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            )
        wait_for(lambda: ready(api_url + "/health") and ready(ui_url), processes, paths)
        browser_log = tmp_path / "browser.log"
        with browser_log.open("w") as handle:
            browser = subprocess.Popen(
                [
                    "npm",
                    "exec",
                    "--",
                    "playwright",
                    "test",
                    "--project=replay",
                    "level3/gathering-delivery.spec.js",
                    "--workers=1",
                ],
                cwd=ROOT / "tests/frontend",
                env=env,
                stdout=handle,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            processes.append(browser)
            paths.append(browser_log)
            wait_for(handshake.exists, processes, paths)
            delivered = deliver(conn, tmp_path / "derived", "frame")
            assert delivered == event
            try:
                code = browser.wait(timeout=60)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError("Gathering browser setup/run timed out") from error
        output = browser_log.read_text()
        if "HARNESS:" in output or "Test timeout" in output:
            raise RuntimeError(output)
        assert code == 0, output
    finally:
        for process in reversed(processes):
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
        for handle in handles:
            handle.close()
