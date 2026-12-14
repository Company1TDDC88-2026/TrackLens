"""#278 snapshot behavior through the actual watcher CLI (test issue #303).

Expected event fields are independently specified in fictional fixture data.
Exact version hashes and event-id encodings are deliberately not prescribed.
The fault and I/O cases, W-T 42-37, 42-38, 42-76 and 42-77, follow the
scenarios in tests/data/simulations_data/ct2/issue-278-snapshots/.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SCENARIOS = json.loads(
    (
        DATA / "simulations_data/ct2/issue-278-snapshots/blocked-scenarios.json"
    ).read_text()
)


@pytest.fixture
def snapshot_watcher(tmp_path, monkeypatch):
    from company1.derivation.rules import evaluate_track
    from company1.rules.config import ConfigurationStore

    cases = json.loads(
        (DATA / "samples_data/ct2/issue-278-snapshots/cases.json").read_text()
    )
    expected = json.loads(
        (DATA / "expected_results/ct2/issue-278-snapshots/events.json").read_text()
    )
    for name in ("records", "derived", "rules", "raw"):
        directory = tmp_path / name
        directory.mkdir()
        monkeypatch.setenv(f"{name.upper()}_DIR", str(directory))
    camera = tmp_path / "camera.json"
    camera.write_text(json.dumps(cases["camera"]))
    monkeypatch.setenv("CAMERA_CONFIG", str(camera))
    store = ConfigurationStore()
    store.save(
        cases["rule"]["camera_id"],
        "wrong_direction",
        {k: v for k, v in cases["rule"].items() if k != "camera_id"},
    )
    # Positive control validates fictional input/rule geometry against the
    # existing real detector before a missing snapshot can count as xfail.
    for record, expected_event in zip(cases["records"], expected, strict=True):
        events = evaluate_track(record, store)
        if (
            len(events) != 1
            or {key: events[0].get(key) for key in expected_event} != expected_event
        ):
            raise RuntimeError("snapshot fixture does not produce its expected event")

    class Watcher:
        snapshot = tmp_path / "derived/micro_event/wrong_direction.rule.jsonl"
        events_dir = snapshot.parent

        def append(self, record):
            hour = record["published_at"][:13]
            path = tmp_path / f"records/1/track_completed/v1/{hour}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as sink:
                sink.write(json.dumps(record) + "\n")

        def run(self):
            environment = os.environ.copy()
            environment["PYTHONPATH"] = str(ROOT / "src/main/python")
            result = subprocess.run(
                [sys.executable, "-m", "company1.derivation.watch", "--once"],
                cwd=tmp_path,
                env=environment,
                text=True,
                capture_output=True,
                timeout=15,
                check=False,
            )
            if result.returncode:
                pytest.fail(f"watcher CLI failed: {result.stdout}\n{result.stderr}")

        def step(self):
            """One pass in this process, so a test can intercept its I/O."""
            from company1.derivation import watch

            records_dir, out = tmp_path / "records", tmp_path / "derived"
            return watch.step(
                records_dir, out, 1, ConfigurationStore(), log=lambda _: None
            )

        def observe(self):
            # Missing publication is an observable behavioral failure, not a
            # missing Python API/import; all CLI rounds still run before assert.
            if not self.snapshot.is_file():
                return None
            text = self.snapshot.read_text()
            if text and not text.endswith("\n"):
                pytest.fail("snapshot ends with an incomplete JSONL line")
            return [json.loads(line) for line in text.splitlines()]

    watcher = Watcher()
    watcher.records = cases["records"]
    watcher.expected = expected
    watcher.temporary = watcher.snapshot.with_name(f"{watcher.snapshot.name}.tmp")
    watcher.state = tmp_path / "derived/watch_state.json"
    return watcher


def tracks(rows):
    return sorted(row["object_track_id"] for row in rows)


def expected_tracks(watcher, indices):
    return sorted(watcher.expected[i]["object_track_id"] for i in indices)


def publish_old_snapshot(watcher, scenario):
    """Run the old events through the real watcher, and receive the new ones."""
    for index in scenario["old_events"]:
        watcher.append(watcher.records[index])
    watcher.step()
    for index in sorted(set(scenario["new_events"]) - set(scenario["old_events"])):
        watcher.append(watcher.records[index])


def intercept_publication(patch, watcher, note):
    """Call note(step) before each real I/O step of the snapshot, and only of
    the snapshot: the checkpoint's own files never reach note."""
    from company1.derivation import watch

    real_open, real_fsync, real_replace = open, os.fsync, os.replace

    class Temporary:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self

        def __exit__(self, *error):
            self.stream.close()

        def write(self, data):
            note("write")
            return self.stream.write(data)

        def flush(self):
            note("flush")
            self.stream.flush()

        def fileno(self):
            return self.stream.fileno()

    def opened(path, *args, **kwargs):
        stream = real_open(path, *args, **kwargs)
        return Temporary(stream) if Path(path) == watcher.temporary else stream

    def fsync(fd):
        synced = os.fstat(fd)
        if watcher.temporary.exists() and os.path.samestat(
            synced, os.stat(watcher.temporary)
        ):
            note("file fsync")
        elif os.path.samestat(synced, os.stat(watcher.events_dir)):
            note("folder fsync")
        real_fsync(fd)

    def replace(source, destination):
        if Path(destination) == watcher.snapshot:
            assert Path(source) == watcher.temporary
            note("replace")
        real_replace(source, destination)

    patch.setattr(watch, "open", opened, raising=False)
    patch.setattr(os, "fsync", fsync)
    patch.setattr(os, "replace", replace)


@pytest.mark.issue(278)
def test_42_36_publishes_complete_rule_snapshot(snapshot_watcher):
    watcher = snapshot_watcher
    observations = []
    # Each --once invocation is a new process with the same saved rule/output.
    for record in watcher.records:
        watcher.append(record)
        watcher.run()
        observations.append(watcher.observe())
    watcher.run()  # Restart without new data must retain the complete snapshot.
    observations.append(watcher.observe())
    # Redeliver the first record in the current hour, after cursor advancement.
    repeat = dict(watcher.records[0], published_at=watcher.records[-1]["published_at"])
    watcher.append(repeat)
    watcher.run()
    observations.append(watcher.observe())

    assert all(rows is not None for rows in observations), (
        "watcher did not publish wrong_direction.rule.jsonl in every round"
    )
    identities = {}
    for rows, count in zip(observations, (1, 2, 3, 3, 3), strict=True):
        assert len(rows) == count
        by_track = {row["object_track_id"]: row for row in rows}
        assert len(by_track) == count
        assert set(by_track) == {
            event["object_track_id"] for event in watcher.expected[:count]
        }
        for expected in watcher.expected[:count]:
            event = by_track[expected["object_track_id"]]
            assert {key: event[key] for key in expected} == expected
            assert event["event_id"] and event["config_version"]
            identity = (event["event_id"], event["config_version"])
            assert identities.setdefault(event["object_track_id"], identity) == identity
        assert len({row["event_id"] for row in rows}) == count


@pytest.mark.issue(278)
def test_42_39_snapshot_writer_does_not_write_hourly_files(snapshot_watcher):
    watcher = snapshot_watcher
    for record in watcher.records:
        watcher.append(record)
        watcher.run()
    hourly = sorted(
        path.name
        for path in watcher.events_dir.glob("*.jsonl")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}\.jsonl", path.name)
    )
    assert hourly == [], f"watcher created legacy hourly files: {hourly}"
    assert watcher.snapshot.is_file(), "watcher must publish the rule snapshot"


@pytest.mark.issue(278)
def test_42_37_snapshot_replacement_is_atomic(snapshot_watcher, monkeypatch):
    watcher = snapshot_watcher
    scenario = SCENARIOS["42-37"]
    publish_old_snapshot(watcher, scenario)
    real_replace = os.replace
    seen = []

    def replace(source, destination):
        if Path(destination) == watcher.snapshot:
            seen.append(watcher.observe())  # observe fails on a truncated file
            real_replace(source, destination)
            seen.append(watcher.observe())
        else:
            real_replace(source, destination)

    monkeypatch.setattr(os, "replace", replace)
    watcher.step()

    assert [tracks(rows) for rows in seen] == [
        expected_tracks(watcher, scenario["old_events"]),
        expected_tracks(watcher, scenario["new_events"]),
    ]


@pytest.mark.issue(278)
@pytest.mark.parametrize("point", ["write", "flush", "file fsync", "replace"])
def test_42_38_failed_publication_preserves_snapshot(
    snapshot_watcher, monkeypatch, point
):
    watcher = snapshot_watcher
    scenario = SCENARIOS["42-38"]
    publish_old_snapshot(watcher, scenario)
    published, state = watcher.snapshot.read_bytes(), watcher.state.read_bytes()
    hits = []

    def fail(step):
        if step == point:
            hits.append(step)
            raise OSError("injected")

    with monkeypatch.context() as patch:
        intercept_publication(patch, watcher, fail)
        with pytest.raises(OSError, match="injected"):
            watcher.step()

    assert hits == [point]
    assert watcher.snapshot.read_bytes() == published
    assert watcher.state.read_bytes() == state
    assert not watcher.temporary.exists()

    watcher.run()  # the restart publishes both events, once each
    assert tracks(watcher.observe()) == expected_tracks(watcher, scenario["new_events"])


@pytest.mark.issue(278)
def test_42_76_snapshot_publication_flushes_and_syncs_in_order(
    snapshot_watcher, monkeypatch
):
    watcher = snapshot_watcher
    publish_old_snapshot(watcher, SCENARIOS["42-76"])
    steps = []

    intercept_publication(monkeypatch, watcher, steps.append)
    watcher.step()

    assert steps == ["write", "flush", "file fsync", "replace", "folder fsync"]


@pytest.mark.issue(278)
def test_42_77_restart_after_publish_before_checkpoint_does_not_duplicate(
    snapshot_watcher, monkeypatch
):
    watcher = snapshot_watcher
    scenario = SCENARIOS["42-77"]
    publish_old_snapshot(watcher, scenario)
    state = watcher.state.read_bytes()
    real_replace = os.replace
    hits = []

    class Crash(Exception):
        pass

    def replace(source, destination):
        if Path(destination) == watcher.state:
            hits.append(destination)
            raise Crash
        real_replace(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", replace)
        with pytest.raises(Crash):
            watcher.step()

    assert hits
    assert watcher.state.read_bytes() == state
    published = watcher.observe()
    assert tracks(published) == expected_tracks(watcher, scenario["new_events"])

    watcher.run()
    watcher.append(
        dict(watcher.records[0], published_at=watcher.records[1]["published_at"])
    )
    watcher.run()
    assert watcher.observe() == published


@pytest.mark.issue(278)
def test_44_12_existing_checkpoint_resumes_without_replay(snapshot_watcher):
    # The cutover keeps watch_state.json and clears the old event files, so
    # the old tracks must not come back as new events.
    watcher = snapshot_watcher
    watcher.append(watcher.records[0])
    watcher.run()
    watcher.snapshot.unlink()
    hourly = watcher.events_dir / "2026-10-06T09.jsonl"
    hourly.write_text("{}\n")

    watcher.append(watcher.records[1])
    watcher.run()

    assert tracks(watcher.observe()) == expected_tracks(watcher, [1])
    assert hourly.read_text() == "{}\n"
