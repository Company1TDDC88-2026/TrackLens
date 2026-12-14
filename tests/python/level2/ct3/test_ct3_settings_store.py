"""Tests for #291 CT3-FR096-01 Camera statistics settings store: saves that are
killed part-way (test issue #301; US-015 brief, acceptance test 9).

Written before development: each test is marked xfail until company1.detector
has ConfigurationStore. Each trial saves in a child process and kills it
with SIGKILL. 42-20 kills the child at a controlled point: inside os.fsync of
the temporary file, after it is written and before it replaces the saved
file. 42-21 kills a child that saves two settings in turn, after a delay that
differs per trial, while this process reads the file. A reader must always
see the complete old or new file (FR-093, NFR-015). Imports of company1 stay
inside the tests, so a missing module fails the test instead of the whole run.
"""

import json
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
STATISTICS = ROOT / "tests/data/samples_data/ct3/config/statistics"
TRIALS = 20

# stops in os.fsync once the temporary file is written, after touching marker
STOP_IN_FSYNC = """
import json, os, sys, time
from pathlib import Path
from company1.rules.config import ConfigurationStore

fsync = os.fsync

def stop(fd):
    fsync(fd)
    Path(sys.argv[1]).touch()
    time.sleep(60)

os.fsync = stop
ConfigurationStore().save(1, "statistics", json.loads(sys.argv[2]))
"""

# saves the two settings in turn until killed
SAVE_IN_TURN = """
import json, sys
from pathlib import Path
from company1.rules.config import ConfigurationStore

store = ConfigurationStore()
pair = json.loads(sys.argv[2])
Path(sys.argv[1]).touch()
while True:
    for settings in pair:
        store.save(1, "statistics", settings)
"""


def settings(**changes):
    """Camera 1's settings, without the key removed in #525, which the store
    drops (the fixture still holds it, see 46-61)."""
    values = json.loads((STATISTICS / "1.json").read_text()) | changes
    values.pop("learning_settling_minutes", None)
    return values


def child(script, *argv):
    return subprocess.Popen([sys.executable, "-c", script, *map(str, argv)])


def wait_for(path, process, timeout_s=10):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline and process.poll() is None:
        if path.exists():
            return True
        time.sleep(0.005)
    return path.exists()


def kill(process):
    process.send_signal(signal.SIGKILL)
    process.wait(5)


@pytest.fixture
def statistics_dir(tmp_path, monkeypatch):
    folder = tmp_path / "statistics"
    folder.mkdir()
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(folder))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    return folder


@pytest.mark.issue(291)
def test_42_20_save_killed_before_replace_keeps_old_file_20_trials(
    statistics_dir, tmp_path
):
    from company1.rules.config import ConfigurationStore

    store = ConfigurationStore()
    store.save(1, "statistics", settings())
    saved = store.path(1, "statistics").read_bytes()

    for trial in range(TRIALS):
        marker = tmp_path / f"in-fsync-{trial}"
        new = settings(
            dwell_percentile=0.9 + trial / 1000, learning_window_days=trial % 7 + 1
        )
        process = child(STOP_IN_FSYNC, marker, json.dumps(new))
        try:
            assert wait_for(marker, process), f"trial {trial}: save never synced"
        finally:
            kill(process)

        assert store.path(1, "statistics").read_bytes() == saved, f"trial {trial}"
        assert store.get(1, "statistics") == settings()

    # the store still saves after the interrupted attempts
    store.save(1, "statistics", settings(dwell_percentile=0.99))
    assert store.get(1, "statistics") == settings(dwell_percentile=0.99)


@pytest.mark.issue(291)
def test_42_21_reader_sees_complete_old_or_new_file_while_saves_are_killed(
    statistics_dir, tmp_path
):
    from company1.rules.config import ConfigurationStore

    store = ConfigurationStore()
    pair = [settings(), settings(alpha=0.02, dwell_percentile=0.99)]
    complete = set()
    for each in pair:
        store.save(1, "statistics", each)
        complete.add(store.path(1, "statistics").read_bytes())
    assert len(complete) == 2

    for trial in range(TRIALS):
        marker = tmp_path / f"saving-{trial}"
        process = child(SAVE_IN_TURN, marker, json.dumps(pair))
        try:
            assert wait_for(marker, process), f"trial {trial}: child did not start"
            deadline = time.monotonic() + 0.02 + trial * 0.005
            reads = 0
            while time.monotonic() < deadline:
                assert store.path(1, "statistics").read_bytes() in complete, (
                    f"trial {trial}"
                )
                reads += 1
            assert process.poll() is None, f"trial {trial}: child stopped saving"
        finally:
            kill(process)

        assert reads > 0
        assert store.path(1, "statistics").read_bytes() in complete, (
            f"trial {trial} after kill"
        )
