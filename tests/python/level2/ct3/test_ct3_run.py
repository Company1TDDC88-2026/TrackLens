"""Tests for #178 CT3-FR004-02 Run the statistical detector from completed
record files.

Written before development: each test is marked xfail until
python -m company1.derivation.statistical run exists. The baseline comes from
the #177 baseline command, so these tests also need #177. --once runs are made
in-process with runpy; a running follower is a subprocess. Imports of company1
stay inside the tests, so a missing module fails the test instead of the whole
test run.

The records are a copy of the fictional storage hours in
tests/data/simulations_data/ct3 (see its README), with the camera 2 records
and extra records of run/. The baseline is built from training hours [08, 11),
so hour 11 is evaluation and hour 12, the latest file, is where new records
arrive. The run reads every hour file of the camera, sealed or not, and skips
the record ids in the baseline's manifest (<baseline stem>.manifest.json, #179).

The snapshot is <out>/micro_event/wrong_direction.statistical.jsonl, one event
per line, replaced through wrong_direction.statistical.jsonl.tmp in the same
folder (docs/design/01-data-model.md, 9.4). event_id is computed from the
string of 9.3, because CT1's shared helper (#158) is not released. A rejected
run exits nonzero and leaves the old snapshot bytes. Field details are tested
by #176 (test issue #180). These conventions are listed in test issue #182.
The database, API and UI round-trip (#158) and the CT2 watcher (#172) are not
tested here.
"""

import builtins
import contextlib
import hashlib
import io
import json
import os
import re
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct3/config"
SIMULATION = ROOT / "tests/data/simulations_data/ct3/records"
RUN = ROOT / "tests/data/simulations_data/ct3/run"
EXPECTED = ROOT / "tests/data/expected_results/ct3/statistical-run.json"
SNAPSHOT = "micro_event/wrong_direction.statistical.jsonl"
TRACKS = "1/track_completed/v1"
CLIP_FIELDS = {"clip", "clip_status", "clip_path", "clip_start_time"}


def expected():
    return json.loads(EXPECTED.read_text())


def fingerprint(name):
    return direction_version(json.loads((CONFIG / name).read_text()))


def direction_version(values):
    canonical = json.dumps(
        {key: values[key] for key in ("k", "alpha", "d_min", "n_min")},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def manifest_path(baseline):
    return baseline.with_name(f"{baseline.stem}.manifest.json")


def snapshot(out):
    return [json.loads(line) for line in (out / SNAPSHOT).read_text().splitlines()]


def track_ids(out):
    return [event["object_track_id"] for event in snapshot(out)]


def append(path, text):
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


@pytest.fixture
def records(tmp_path):
    """A copy of the simulation records, with camera 2 from run/."""
    path = tmp_path / "records"
    shutil.copytree(SIMULATION, path)
    shutil.copytree(RUN / "records/2", path / "2")
    return path


@pytest.fixture
def statistical(monkeypatch, capsys, caplog):
    """Run python -m company1.derivation.statistical with these arguments
    in-process. Returns the exit code and the error text. An OSError that
    escapes counts as exit code 1, as it would for the command."""

    def run(*argv):
        monkeypatch.setattr(sys, "argv", ["statistical", *map(str, argv)])
        caplog.clear()
        code, message = 0, ""
        try:
            runpy.run_module("company1.derivation.statistical", run_name="__main__")
        except SystemExit as exit:
            if isinstance(exit.code, str):
                code, message = 1, exit.code
            else:
                code = exit.code or 0
        except OSError as error:
            code, message = 1, str(error)
        return code, message + capsys.readouterr().err + caplog.text

    return run


@pytest.fixture
def baseline(statistical, records, tmp_path):
    """Build a baseline with the #177 command and return its path."""

    def build(
        name="baseline.json",
        start="2026-10-01T08",
        end="2026-10-01T11",
        camera=1,
        config="baseline.json",
    ):
        out = (
            tmp_path / "baselines" / str(camera) / "direction.json"
            if name == "baseline.json"
            else tmp_path / name
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        with build_settings(camera, CONFIG / config):
            code, message = statistical(
                "baseline",
                "--records", records,
                "--camera", camera,
                "--from", start,
                "--to", end,
                "--dataset", "ct3-run",
                "--out", out,
            )  # fmt: skip
        assert code == 0, message
        return out

    return build


@pytest.fixture(autouse=True)
def detector_config_dir(tmp_path, monkeypatch):
    """The run reads <DETECTOR_CONFIG_DIR>/<camera>.json (#291, ADR 0014) and
    keeps its settings and baseline history in <BASELINE_DIR>/<camera>/
    (#348, ADR 0015)."""
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv(
        "CAMERA_CONFIG", str(ROOT / "tests/data/samples_data/ct3/cameras/camera_1.json")
    )


def save_settings(tmp_path, camera, config):
    """Save the camera's statistics settings with the k, alpha, d_min and
    n_min of a detector config file."""
    direction = json.loads(Path(config).read_text())
    settings = json.loads((CONFIG / "statistics/1.json").read_text()) | {
        key: direction[key] for key in ("k", "alpha", "d_min", "n_min")
    }
    path = tmp_path / "statistics" / f"{camera}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n")


@contextlib.contextmanager
def build_settings(camera, config):
    """Since #525 the baseline command reads the camera's saved settings. Save
    the settings of config, which the build used to get with --config, in a
    folder of their own while a baseline is built, so the settings the run
    reads stay as they are. A detector config file holds only k, alpha, d_min
    and n_min; its other settings are those of statistics/1.json."""
    values = json.loads((CONFIG / "statistics/1.json").read_text())
    values |= json.loads(Path(config).read_text())
    before = {
        name: os.environ.get(name) for name in ("DETECTOR_CONFIG_DIR", "RULES_DIR")
    }
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / f"{camera}.json").write_text(
            json.dumps(values, indent=2) + "\n"
        )
        os.environ["DETECTOR_CONFIG_DIR"] = folder
        os.environ["RULES_DIR"] = str(Path(folder) / "rules")
        try:
            yield
        finally:
            for name, value in before.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


def run_options(records, tmp_path, /, **changes):
    """Run with the selected camera through CAMERA_CONFIG. Install a supplied
    baseline in its current location; config=None preserves saved settings."""
    config = changes.pop("config", CONFIG / "baseline.json")
    camera = changes.pop("camera", 1)
    current = tmp_path / "baselines" / str(camera) / "direction.json"
    supplied = Path(changes.pop("baseline", current))
    if supplied != current and supplied.is_file():
        current.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(supplied, current)
        if manifest_path(supplied).is_file():
            shutil.copyfile(manifest_path(supplied), manifest_path(current))
        else:
            manifest_path(current).unlink(missing_ok=True)
    os.environ["CAMERA_CONFIG"] = str(CAMERAS / f"camera_{camera}.json")
    if config is not None:
        save_settings(tmp_path, camera, config)
    options = {"--records": records, "--out": tmp_path / "derived"}
    options.update({f"--{name}": value for name, value in changes.items()})
    argv = []
    for name, value in options.items():
        if value is not None:
            argv += [name, str(value)]
    return argv


@pytest.fixture
def run_once(statistical, records, tmp_path):
    def run(**changes):
        return statistical("run", *run_options(records, tmp_path, **changes), "--once")

    return run


def follower(records, tmp_path, /, **changes):
    command = [sys.executable, "-m", "company1.derivation.statistical", "run"]
    return subprocess.Popen(command + run_options(records, tmp_path, **changes))


def wait_for(process, condition, timeout_s):
    """Poll until condition() is true while the process runs."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline and process.poll() is None:
        try:
            if condition():
                return True
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        time.sleep(0.01)
    return False


def stop(process):
    process.terminate()
    process.wait(5)


def rewrite_baseline(path, **changes):
    """Change fields of a stored baseline and keep its manifest checksum."""
    data = json.loads(path.read_text()) | changes
    path.write_text(json.dumps(data, indent=2) + "\n")
    manifest = json.loads(manifest_path(path).read_text())
    manifest["baseline_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path(path).write_text(json.dumps(manifest))
    return manifest


def add_late_arrival(records):
    """Append the late arrival to hour 12, the latest file."""
    append(
        records / TRACKS / "2026-10-01T12.jsonl",
        (RUN / "late-arrival.jsonl").read_text(),
    )


def record_line(records, hour_file, track_id):
    for line in (records / TRACKS / hour_file).read_text().splitlines():
        if json.loads(line)["payload"]["track_id"] == track_id:
            return line + "\n"
    raise AssertionError(f"{track_id} is not in {hour_file}")


@pytest.mark.issue(178)
@pytest.mark.parametrize("option", ["records", "out"])
def test_41_254_every_run_argument_is_required(baseline, run_once, tmp_path, option):
    baseline()

    code, message = run_once(**{option: None})

    assert code != 0
    assert f"--{option}" in message
    assert not (tmp_path / "derived" / SNAPSHOT).exists()


@pytest.mark.issue(178)
def test_41_255_run_publishes_flagged_evaluation_tracks_with_producer_fields(
    baseline, run_once, tmp_path
):
    from company1.statistics.direction import load_baseline

    evaluation = expected()["evaluation"]
    path = baseline()

    # hour 11 holds three tracks at about 10 degrees and one at 100, an empty bin
    code, message = run_once()
    events = snapshot(tmp_path / "derived")

    assert code == 0, message
    assert [event["object_track_id"] for event in events] == evaluation["track_ids"]
    event = events[0]
    assert str(uuid.UUID(event["object_track_id"])) == event["object_track_id"]
    assert event["event_type"] == "wrong_direction"
    assert event["detector"] == "statistical"
    assert event["camera_id"] == 1
    assert event["zone_id"] is None
    assert event["event_time"] == evaluation["event_time"]
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z", event["event_time"])
    assert event["schema_version"] == 1
    assert event["config_version"] == fingerprint("baseline.json")
    assert event["anomaly"]["baseline_id"] == load_baseline(path).id
    assert event["anomaly"]["baseline_sample_count"] == evaluation["n"]
    assert event["anomaly"]["bin_count_in_baseline"] == 0
    assert not CLIP_FIELDS & event.keys()


@pytest.mark.issue(178)
def test_41_256_event_id_follows_the_agreed_identity(baseline, run_once, tmp_path):
    baseline()

    code, message = run_once()
    events = snapshot(tmp_path / "derived")

    assert code == 0, message
    assert events
    for event in events:
        text = "|".join(
            [
                "micro_event",
                str(event["camera_id"]),
                event["object_track_id"],
                event["event_type"],
                event["detector"],
                event["zone_id"] or "",
                event["event_time"],
                str(event["schema_version"]),
                event["config_version"],
                event["anomaly"]["baseline_id"],
            ]
        )
        assert (
            event["event_id"] == hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        )


@pytest.mark.issue(178)
def test_41_257_training_records_are_never_detected(
    baseline, run_once, records, tmp_path
):
    training = expected()["training_with_hour_11"]
    baseline(start=training["from"], end=training["to"])
    add_late_arrival(records)

    # track 063 is in the training hours now, and is alone in its bin (1 / 60)
    code, message = run_once()

    assert code == 0, message
    assert track_ids(tmp_path / "derived") == training["track_ids_with_late_arrival"]


@pytest.mark.issue(178)
def test_41_258_late_arrival_follows_arrival_order_not_event_time(
    baseline, run_once, records, tmp_path
):
    data = expected()
    baseline()
    # ended at 10:50, published at 12:10, after track 063 (11:20)
    add_late_arrival(records)

    code, message = run_once()
    events = snapshot(tmp_path / "derived")

    assert code == 0, message
    assert [event["object_track_id"] for event in events] == [
        *data["evaluation"]["track_ids"],
        data["late_arrival_track_id"],
    ]
    assert events[1]["event_time"] < events[0]["event_time"]


@pytest.mark.issue(178)
def test_41_259_duplicate_record_gives_one_event(baseline, run_once, records, tmp_path):
    flagged = expected()["evaluation"]["track_ids"]
    baseline()
    repeat = record_line(records, "2026-10-01T11.jsonl", flagged[0])
    append(records / TRACKS / "2026-10-01T12.jsonl", repeat)

    code, message = run_once()

    assert code == 0, message
    assert track_ids(tmp_path / "derived") == flagged


@pytest.mark.issue(178)
def test_41_260_incomplete_last_line_is_left_for_later(
    baseline, run_once, records, tmp_path
):
    data = expected()
    baseline()
    hour_12 = records / TRACKS / "2026-10-01T12.jsonl"
    append(hour_12, (RUN / "new-record.jsonl").read_text().rstrip("\n"))

    first_code, first_message = run_once()
    first = track_ids(tmp_path / "derived")
    append(hour_12, "\n")
    second_code, second_message = run_once()

    assert first_code == 0, first_message
    assert first == data["evaluation"]["track_ids"]
    assert second_code == 0, second_message
    assert track_ids(tmp_path / "derived") == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
    ]


def break_checksum(path):
    append(path, " ")


def break_camera(path):
    manifest = rewrite_baseline(path, camera_id=2)
    manifest["camera_id"] = 2
    manifest_path(path).write_text(json.dumps(manifest))


def break_schema_version(path):
    manifest = rewrite_baseline(path, schema_version=2)
    manifest["schema_version"] = 2
    manifest_path(path).write_text(json.dumps(manifest))


def break_bin_count(path):
    # a K = 4 baseline with the same tracks, against the K = 8 config
    rewrite_baseline(path, k=4, counts=[36, 0, 20, 0])


def remove_manifest(path):
    manifest_path(path).unlink()


@pytest.mark.issue(178)
def test_41_262_insufficient_baseline_publishes_empty_snapshot_with_warning(
    baseline, run_once, tmp_path
):
    insufficient = expected()["insufficient"]
    # hour 08 alone: 30 tracks, below n_min 50
    baseline(start=insufficient["from"], end=insufficient["to"])

    code, message = run_once()

    assert code == 0, message
    assert (tmp_path / "derived" / SNAPSHOT).read_bytes() == b""
    assert "insufficient" in message


@pytest.mark.issue(178)
def test_41_264_second_writer_for_an_output_file_is_refused(
    baseline, run_once, records, tmp_path
):
    data = expected()
    camera_2 = data["camera_2"]
    baseline()
    baseline_2 = baseline(
        "baseline-2.json", camera_2["from"], camera_2["to"], camera=2,
        config=camera_2["config"],
    )  # fmt: skip
    out = tmp_path / "derived"

    first = follower(records, tmp_path)
    try:
        assert wait_for(
            first, lambda: track_ids(out) == data["evaluation"]["track_ids"], 10
        )
        before = (out / SNAPSHOT).read_bytes()
        same_camera, _ = run_once()
        other_camera, _ = run_once(
            camera=2, config=CONFIG / camera_2["config"], baseline=baseline_2
        )
        assert first.poll() is None  # still following
    finally:
        stop(first)

    assert same_camera != 0
    assert other_camera != 0
    assert (out / SNAPSHOT).read_bytes() == before


@pytest.mark.issue(178)
def test_41_266_restart_rebuilds_identical_snapshot(
    baseline, run_once, records, tmp_path
):
    data = expected()
    baseline()
    final = tmp_path / "derived" / SNAPSHOT

    first_code, first_message = run_once()
    first = final.read_bytes()
    second_code, _ = run_once()
    second = final.read_bytes()
    rebuilt_code, _ = run_once()
    rebuilt = final.read_bytes()
    add_late_arrival(records)
    grown_code, _ = run_once()

    assert (first_code, second_code, rebuilt_code, grown_code) == (0, 0, 0, 0), (
        first_message
    )
    assert first
    assert second == first
    assert rebuilt == first
    events = snapshot(tmp_path / "derived")
    assert [event["object_track_id"] for event in events] == [
        *data["evaluation"]["track_ids"],
        data["late_arrival_track_id"],
    ]
    assert events[0] == json.loads(first.decode("utf-8").splitlines()[0])


def fsync_kind(fd):
    """('dir' or 'file', device, inode) of an open file descriptor."""
    info = os.fstat(fd)
    kind = "dir" if stat.S_ISDIR(info.st_mode) else "file"
    return kind, info.st_dev, info.st_ino


@pytest.mark.issue(178)
def test_41_267_snapshot_is_replaced_atomically(
    baseline, run_once, monkeypatch, tmp_path
):
    baseline()
    calls = []
    real_fsync, real_replace, real_rename = os.fsync, os.replace, os.rename

    def fsync(fd):
        calls.append(("fsync", *fsync_kind(fd)))
        return real_fsync(fd)

    def replace(real):
        def move(source, target, *args, **kwargs):
            calls.append(("replace", Path(source), Path(target)))
            return real(source, target, *args, **kwargs)

        return move

    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(os, "replace", replace(real_replace))
    monkeypatch.setattr(os, "rename", replace(real_rename))
    code, message = run_once()
    monkeypatch.undo()

    final = tmp_path / "derived" / SNAPSHOT
    folder = final.parent
    temporary = folder / "wrong_direction.statistical.jsonl.tmp"
    assert code == 0, message
    moves = [call for call in calls if call[0] == "replace" and call[2] == final]
    assert moves == [("replace", temporary, final)]
    at = calls.index(moves[0])
    final_info, folder_info = final.stat(), folder.stat()
    assert ("fsync", "file", final_info.st_dev, final_info.st_ino) in calls[:at]
    assert ("fsync", "dir", folder_info.st_dev, folder_info.st_ino) in calls[at:]
    assert not temporary.exists()


# The failures below hit the event file's own steps only, so a run that first
# saves other files, such as #348's history, still reaches them (test issue
# #377).


def is_path(path, target):
    return Path(os.fsdecode(path)).resolve() == Path(target).resolve()


def is_open_file(fd, path):
    if not path.exists():
        return False
    info = path.stat()
    return fsync_kind(fd) == ("file", info.st_dev, info.st_ino)


def fail_file_fsync(monkeypatch, out):
    """Fail the sync of wrong_direction.statistical.jsonl.tmp."""
    real_fsync = os.fsync
    temporary = out / f"{SNAPSHOT}.tmp"

    def fsync(fd):
        if is_open_file(fd, temporary):
            raise OSError("injected file sync failure")
        return real_fsync(fd)

    monkeypatch.setattr(os, "fsync", fsync)


def fail_replace(monkeypatch, out):
    """Fail the rename onto wrong_direction.statistical.jsonl."""

    def failing(real):
        def move(source, target, *args, **kwargs):
            if is_path(target, out / SNAPSHOT):
                raise OSError("injected replace failure")
            return real(source, target, *args, **kwargs)

        return move

    monkeypatch.setattr(os, "replace", failing(os.replace))
    monkeypatch.setattr(os, "rename", failing(os.rename))


@pytest.mark.issue(178)
@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(fail_file_fsync, id="file-sync"),
        pytest.param(fail_replace, id="replace"),
    ],
)
def test_41_268_failure_before_replacement_keeps_old_bytes(
    baseline, run_once, records, monkeypatch, tmp_path, failure
):
    baseline()
    code, message = run_once()
    assert code == 0, message
    before = (tmp_path / "derived" / SNAPSHOT).read_bytes()
    add_late_arrival(records)

    with monkeypatch.context() as patch:
        failure(patch, tmp_path / "derived")
        code, _ = run_once()

    assert code != 0
    assert (tmp_path / "derived" / SNAPSHOT).read_bytes() == before


@pytest.mark.issue(178)
def test_41_269_sync_failure_after_replacement_reports_uncertain_durability(
    baseline, run_once, records, monkeypatch, tmp_path
):
    data = expected()
    baseline()
    add_late_arrival(records)
    final = tmp_path / "derived" / SNAPSHOT
    replaced = []
    real_fsync = os.fsync

    def fsync(fd):
        # the folder sync that follows the replace of the event file
        if replaced and fsync_kind(fd)[0] == "dir":
            raise OSError("injected folder sync failure")
        return real_fsync(fd)

    def noting(real):
        def move(source, target, *args, **kwargs):
            result = real(source, target, *args, **kwargs)
            if is_path(target, final):
                replaced.append(target)
            return result

        return move

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", fsync)
        patch.setattr(os, "replace", noting(os.replace))
        patch.setattr(os, "rename", noting(os.rename))
        code, message = run_once()

    assert code != 0
    assert "durab" in message.lower()
    # the new snapshot is in place; only its durability is uncertain
    assert track_ids(tmp_path / "derived") == [
        *data["evaluation"]["track_ids"],
        data["late_arrival_track_id"],
    ]


# #291 CT3-FR096-01 Camera statistics settings store (test issue #301).
# 42-22 checks that the run reads
# the camera's saved settings, <DETECTOR_CONFIG_DIR>/<camera>.json (ADR 0014),
# instead of --config. The baseline command keeps --config. statistics/1.json
# holds the direction values of baseline.json, so the built baseline matches it;
# statistics/2.json has another k and would be rejected if it were read.
# Agreed change when #291 is implemented: run_options() drops --config and sets
# DETECTOR_CONFIG_DIR, and 41-254 no longer lists config.

STATISTICS = CONFIG / "statistics"
VERSIONS = ROOT / "tests/data/expected_results/ct3/statistics-versions.json"


@pytest.mark.issue(291)
def test_42_22_run_starts_with_the_cameras_saved_settings(
    baseline, statistical, records, monkeypatch, tmp_path
):
    evaluation = expected()["evaluation"]
    direction_version = json.loads(VERSIONS.read_text())["files"]["1.json"][
        "direction_version"
    ]
    baseline()
    shutil.copytree(STATISTICS, tmp_path / "statistics")
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))

    code, message = statistical(
        "run", *run_options(records, tmp_path, config=None), "--once"
    )

    assert code == 0, message
    events = snapshot(tmp_path / "derived")
    assert [event["object_track_id"] for event in events] == evaluation["track_ids"]
    assert {event["config_version"] for event in events} == {direction_version}


# #322 CT3: FR-048 Run the statistical detectors for every configured camera
# (test issue #367). 42-216 to 42-224 now run normally; 42-226 still needs
# Long dwell (#297). One run scores every camera in CAMERA_CONFIG (AD-19; ADR 0015,
# update of 2026-10-14; data model 02, section 2.8). The run then takes
# --records, --out and --once, and no --camera or --baseline. Each camera's
# settings are <DETECTOR_CONFIG_DIR>/<camera_id>.json, or the defaults, and its
# current baseline is the one in <BASELINE_DIR>/<camera_id>/. A baseline is put
# there with the #177 command, as an operator builds one by hand:
# --out <BASELINE_DIR>/<camera_id>/direction.json, with the manifest beside it.
# Where the run keeps its cursor and its history of settings and baselines is
# #348's, so these tests check what the run publishes and logs, not those files.
# Camera 1 flags track 063 with baseline.json over [08, 11); camera 2 flags
# track 209 with detection-nmin7.json over [08, 09) (run/ in the simulation
# README). The order of the two cameras' events within one publish is not
# fixed. #322 removes 41-263 and 42-23, and moves the #178 run fixture
# to CAMERA_CONFIG and BASELINE_DIR (test report).
# 41-261 and 41-265 (test issue #380) moved here from #178, whose run stops on
# a broken baseline and reads its baseline once: with #322 a camera without a
# usable baseline gets no events and an ERROR log naming it, the run goes on,
# and a baseline put in place by hand applies from the next record read. They
# use the #293 and #348 helpers below. Decided by the tester on 2026-10-19,
# awaiting the architect's or CT3's confirmation (#380): a replacement that
# fails its checks leaves the camera without a usable baseline until a usable
# one is put in place; the run does not fall back to the previous one
# (41-265[unusable]). follow_cameras(log=...) sets the log format of the
# follower, since a subprocess's log records are not in caplog.

CAMERAS = ROOT / "tests/data/samples_data/ct3/cameras"
ONE_CAMERA = ROOT / "tests/data/expected_results/ct3/statistical-run-one-camera.jsonl"
DWELL = ROOT / "tests/data/simulations_data/ct3/dwell"
DEFAULTS = ROOT / "config/defaults/statistics.json"


def cameras():
    return expected()["cameras"]


def camera_tracks(records, camera):
    return records / str(camera) / "track_completed/v1"


@pytest.fixture
def listed(monkeypatch, tmp_path):
    """Set CAMERA_CONFIG to these cameras and BASELINE_DIR to tmp_path."""
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))

    def configure(*ids):
        value = ",".join(str(CAMERAS / f"camera_{n}.json") for n in ids)
        monkeypatch.setenv("CAMERA_CONFIG", value)

    configure(1, 2)
    return configure


@pytest.fixture
def place_baseline(statistical, records, tmp_path):
    """Build a camera's direction baseline into <BASELINE_DIR>/<camera>/ with
    the #177 command, from its range and config in cameras(). event_type
    long_dwell builds the dwell baseline instead (#297)."""

    def build(
        camera,
        config=None,
        name="direction.json",
        source=None,
        event_type=None,
        **hours,
    ):
        data = cameras()[str(camera)] if source is None else {}
        out = tmp_path / "baselines" / str(camera) / name
        out.parent.mkdir(parents=True, exist_ok=True)
        with build_settings(camera, CONFIG / (config or data["config"])):
            code, message = statistical(
                "baseline",
                "--records", source or records,
                "--camera", camera,
                "--from", hours.get("start", data.get("from")),
                "--to", hours.get("end", data.get("to")),
                "--dataset", "ct3-run",
                "--out", out,
                *(("--event-type", event_type) if event_type else ()),
            )  # fmt: skip
        assert code == 0, message
        return out

    return build


@pytest.fixture
def run_cameras(statistical, records, tmp_path):
    """python -m company1.derivation.statistical run --records --out --once."""

    def run(*extra, out=None, source=None):
        return statistical(
            "run",
            "--records", source or records,
            "--out", out or tmp_path / "derived",
            "--once",
            *extra,
        )  # fmt: skip

    return run


def save_camera_settings(tmp_path, camera):
    save_settings(tmp_path, camera, CONFIG / cameras()[str(camera)]["config"])


FOLLOW_LOGGED = """
import logging, runpy, sys
logging.basicConfig(format="%(levelname)s %(message)s")
sys.argv[0] = "statistical"
runpy.run_module("company1.derivation.statistical", run_name="__main__")
"""


def follow_cameras(records, tmp_path, log=None):
    """A running follower. With log, its log records go to that file as
    '<LEVEL> <message>' lines, whatever handlers the run sets up itself."""
    options = ["run", "--records", str(records), "--out", str(tmp_path / "derived")]
    if log is None:
        command = [sys.executable, "-m", "company1.derivation.statistical"]
        return subprocess.Popen(command + options)
    with open(log, "w", encoding="utf-8") as stderr:
        return subprocess.Popen(
            [sys.executable, "-c", FOLLOW_LOGGED, *options], stderr=stderr
        )


def events_by_camera(out, name=SNAPSHOT):
    found = {}
    for line in (out / name).read_text().splitlines():
        event = json.loads(line)
        found.setdefault(event["camera_id"], []).append(event)
    return found


def track_ids_by_camera(out, name=SNAPSHOT):
    return {
        camera: [event["object_track_id"] for event in events]
        for camera, events in events_by_camera(out, name).items()
    }


def names_camera(message, camera):
    return re.search(rf"camera(?:_id)?\W{{0,3}}{camera}\b", message) is not None


def logged(caplog, level, camera):
    """The messages at this level that name the camera."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelname == level and names_camera(record.getMessage(), camera)
    ]


def logged_in(log, level, camera):
    """The lines of a follow_cameras log at this level that name the camera."""
    return [
        line
        for line in Path(log).read_text(encoding="utf-8").splitlines()
        if line.startswith(f"{level} ") and names_camera(line, camera)
    ]


def default_settings():
    settings = json.loads(DEFAULTS.read_text())["settings"]
    return {name: value["default"] for name, value in settings.items()}


def holds(value, wanted):
    """True when value, or any object inside it, has every item of wanted."""
    if isinstance(value, dict):
        if wanted.items() <= value.items():
            return True
        return any(holds(item, wanted) for item in value.values())
    if isinstance(value, list):
        return any(holds(item, wanted) for item in value)
    return False


def stored_json(folder):
    """Every JSON value in the files under folder, one per file or line."""
    values = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for chunk in [text, *text.splitlines()]:
            try:
                values.append(json.loads(chunk))
            except json.JSONDecodeError:
                pass
    return values


@pytest.mark.issue(322)
def test_42_216_every_listed_camera_is_scored_with_its_own_settings_and_baseline(
    listed, place_baseline, run_cameras, tmp_path
):
    from company1.statistics.direction import load_baseline

    data = cameras()
    built = {camera: load_baseline(place_baseline(camera)) for camera in (1, 2)}
    for camera in (1, 2):
        save_camera_settings(tmp_path, camera)

    code, message = run_cameras()

    assert code == 0, message
    out = tmp_path / "derived"
    assert track_ids_by_camera(out) == {
        camera: data[str(camera)]["track_ids"] for camera in (1, 2)
    }
    for camera, events in events_by_camera(out).items():
        for event in events:
            assert event["config_version"] == fingerprint(data[str(camera)]["config"])
            assert event["anomaly"]["baseline_id"] == built[camera].id
            assert event["anomaly"]["baseline_sample_count"] == built[camera].n
    # one snapshot per event type, not one per camera
    assert not list((out / "micro_event").glob("*camera*.jsonl"))


@pytest.mark.issue(322)
def test_42_217_run_takes_no_camera_or_baseline_option(
    listed, place_baseline, run_cameras, tmp_path
):
    path = place_baseline(1)
    place_baseline(2)
    for camera in (1, 2):
        save_camera_settings(tmp_path, camera)

    # the #178 options, which today's run requires
    code, message = run_cameras("--camera", "1", "--baseline", str(path))

    assert code != 0
    assert "--camera" in message
    assert "--baseline" in message
    assert not (tmp_path / "derived" / SNAPSHOT).exists()


@pytest.mark.issue(322)
def test_42_218_camera_without_settings_file_is_scored_with_defaults(
    listed, place_baseline, run_cameras, tmp_path
):
    listed(1)
    # a baseline that fits the defaults' direction values; no 1.json is saved
    place_baseline(1, config="defaults-direction.json")
    (tmp_path / "statistics").mkdir()

    code, message = run_cameras()

    assert code == 0, message
    events = events_by_camera(tmp_path / "derived")[1]
    assert [event["object_track_id"] for event in events] == cameras()["1"]["track_ids"]
    assert {event["config_version"] for event in events} == {
        fingerprint("defaults-direction.json")
    }
    # the defaults are stored as the camera's first settings version (ADR 0015,
    # decision 2), and the settings file is left for the first PUT
    assert any(
        holds(value, default_settings())
        for value in stored_json(tmp_path / "baselines" / "1")
    )
    assert not (tmp_path / "statistics" / "1.json").exists()


def no_baseline(place_baseline):
    pass


def baseline_too_small(place_baseline):
    # camera 2 has 8 training tracks, below n_min 50 of baseline.json
    place_baseline(2, config=cameras()["2"]["insufficient_config"])


def baseline_checksum_fails(place_baseline):
    break_checksum(place_baseline(2))


def baseline_without_manifest(place_baseline):
    remove_manifest(place_baseline(2))


def baseline_of_another_camera(place_baseline):
    # camera 1's baseline and manifest in camera 2's folder
    place_baseline(1, name="../2/direction.json")


@pytest.mark.issue(322)
@pytest.mark.parametrize(
    "setup, level",
    [
        pytest.param(no_baseline, "WARNING", id="no-baseline"),
        pytest.param(baseline_too_small, "WARNING", id="too-small"),
        pytest.param(baseline_checksum_fails, "ERROR", id="checksum"),
        pytest.param(baseline_without_manifest, "ERROR", id="no-manifest"),
        pytest.param(baseline_of_another_camera, "ERROR", id="camera"),
    ],
)
def test_42_219_camera_without_usable_baseline_gets_no_events_and_others_are_scored(
    listed, place_baseline, run_cameras, caplog, tmp_path, setup, level
):
    place_baseline(1)
    save_camera_settings(tmp_path, 1)
    # settings that fit the baseline, so only the broken check fails
    fits_baseline_json = (baseline_too_small, baseline_of_another_camera)
    config = (
        "baseline.json" if setup in fits_baseline_json else cameras()["2"]["config"]
    )
    save_settings(tmp_path, 2, CONFIG / config)
    setup(place_baseline)

    code, message = run_cameras()

    assert code == 0, message
    assert track_ids_by_camera(tmp_path / "derived") == {1: cameras()["1"]["track_ids"]}
    assert logged(caplog, level, 2), caplog.text
    assert not logged(caplog, "ERROR", 1), caplog.text


@pytest.mark.issue(322)
def test_42_220_tracks_read_without_a_baseline_are_not_scored_later(
    listed, place_baseline, run_cameras, tmp_path
):
    place_baseline(1)
    for camera in (1, 2):
        save_camera_settings(tmp_path, camera)
    code, message = run_cameras()
    assert code == 0, message
    before = (tmp_path / "derived" / SNAPSHOT).read_bytes()

    # camera 2 gets its baseline after the run has read track 209
    place_baseline(2)
    code, message = run_cameras()

    assert code == 0, message
    assert track_ids_by_camera(tmp_path / "derived") == {1: cameras()["1"]["track_ids"]}
    assert (tmp_path / "derived" / SNAPSHOT).read_bytes() == before


@pytest.mark.issue(322)
def test_42_221_hand_built_baseline_applies_from_the_next_record_and_replays_the_same(
    listed, place_baseline, run_cameras, records, tmp_path
):
    data = cameras()
    place_baseline(1)
    for camera in (1, 2):
        save_camera_settings(tmp_path, camera)
    code, message = run_cameras()
    assert code == 0, message

    place_baseline(2)
    # the latest camera 2 file, so the new record is read after the baseline
    append(
        camera_tracks(records, 2) / "2026-10-01T09.jsonl",
        (RUN / "new-record-camera-2.jsonl").read_text(),
    )
    code, message = run_cameras()
    assert code == 0, message
    live = (tmp_path / "derived" / SNAPSHOT).read_bytes()
    # a replay into an empty output folder, with the same BASELINE_DIR
    code, message = run_cameras(out=tmp_path / "replay")

    assert code == 0, message
    assert track_ids_by_camera(tmp_path / "derived") == {
        1: data["1"]["track_ids"],
        2: [data["2"]["new_record_track_id"]],
    }
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


@pytest.mark.issue(322)
def test_42_222_each_camera_keeps_its_own_cursor_and_every_publish_holds_all_cameras(
    listed, place_baseline, records, tmp_path
):
    data = cameras()
    for camera in (1, 2):
        place_baseline(camera)
        save_camera_settings(tmp_path, camera)
    out = tmp_path / "derived"
    both = {camera: data[str(camera)]["track_ids"] for camera in (1, 2)}
    publishes = []

    def published(wanted):
        ids = track_ids_by_camera(out)
        publishes.append(ids)
        return ids == wanted

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(running, lambda: published(both), 10)
        first = (out / SNAPSHOT).read_bytes()
        append(
            camera_tracks(records, 2) / "2026-10-01T09.jsonl",
            (RUN / "new-record-camera-2.jsonl").read_text(),
        )
        after_2 = both | {2: [*both[2], data["2"]["new_record_track_id"]]}
        assert wait_for(running, lambda: published(after_2), 2.0)
        second = (out / SNAPSHOT).read_bytes()
        append(
            camera_tracks(records, 1) / "2026-10-01T12.jsonl",
            (RUN / "new-record.jsonl").read_text(),
        )
        after_1 = after_2 | {1: [*both[1], data["1"]["new_record_track_id"]]}
        assert wait_for(running, lambda: published(after_1), 2.0)
        assert running.poll() is None  # still following
    finally:
        stop(running)

    # no publish withdraws a camera's events, and earlier lines keep their bytes
    assert all(set(ids) == {1, 2} for ids in publishes if ids), publishes
    final = (out / SNAPSHOT).read_bytes()
    assert second.startswith(first)
    assert final.startswith(second)


@pytest.mark.issue(322)
def test_42_223_folder_is_not_bound_to_a_camera_and_one_run_per_folder(
    listed, place_baseline, run_cameras, records, tmp_path
):
    data = cameras()
    for camera in (1, 2):
        place_baseline(camera)
        save_camera_settings(tmp_path, camera)
    out = tmp_path / "derived"
    # a folder used by one camera before is used for both
    listed(1)
    code, message = run_cameras()
    assert code == 0, message
    listed(1, 2)

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(running, lambda: set(track_ids_by_camera(out)) == {1, 2}, 10)
        before = (out / SNAPSHOT).read_bytes()
        second, _ = run_cameras()
        assert running.poll() is None  # still following
    finally:
        stop(running)

    assert second != 0
    assert (out / SNAPSHOT).read_bytes() == before
    assert track_ids_by_camera(out) == {
        camera: data[str(camera)]["track_ids"] for camera in (1, 2)
    }
    assert not (
        out / "micro_event" / "wrong_direction.statistical.camera.json"
    ).exists()


@pytest.mark.issue(322)
def test_42_224_one_listed_camera_publishes_the_same_bytes_as_before(
    listed, place_baseline, run_cameras, tmp_path
):
    listed(1)
    place_baseline(1)
    save_camera_settings(tmp_path, 1)

    code, message = run_cameras()

    assert code == 0, message
    # the bytes of the #178 run for camera 1 on main before #322
    assert (tmp_path / "derived" / SNAPSHOT).read_bytes() == ONE_CAMERA.read_bytes()


@pytest.mark.issue(322)
def test_42_257_multicamera_replay_preserves_publication_order(
    listed, place_baseline, run_cameras, records, tmp_path
):
    for camera in (1, 2):
        place_baseline(camera)
        save_camera_settings(tmp_path, camera)
    for camera, sample in (
        (None, None),
        (2, "new-record-camera-2.jsonl"),
        (1, "new-record.jsonl"),
    ):
        if camera is not None:
            append(
                camera_tracks(records, camera) / LATEST_HOUR[camera],
                (RUN / sample).read_text(),
            )
        code, message = run_cameras()
        assert code == 0, message
    live = (tmp_path / "derived" / SNAPSHOT).read_bytes()
    listed(2, 1)
    code, message = run_cameras(out=tmp_path / "replay")
    assert code == 0, message
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


@pytest.mark.issue(322)
def test_42_258_hand_built_baseline_is_seen_without_restart(
    listed, place_baseline, run_cameras, records, tmp_path
):
    place_baseline(1)
    for camera in (1, 2):
        save_camera_settings(tmp_path, camera)
    out = tmp_path / "derived"
    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(running, lambda: set(events_by_camera(out)) == {1}, 10)
        place_baseline(2)
        append(
            camera_tracks(records, 2) / LATEST_HOUR[2],
            (RUN / "new-record-camera-2.jsonl").read_text(),
        )
        assert wait_for(running, lambda: set(events_by_camera(out)) == {1, 2}, 2)
        assert track_ids_by_camera(out)[2] == [cameras()["2"]["new_record_track_id"]]
    finally:
        stop(running)
    code, message = run_cameras(out=tmp_path / "replay")
    assert code == 0, message
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == (
        out / SNAPSHOT
    ).read_bytes()


@pytest.mark.issue(322)
def test_42_259_legacy_cursor_migrates_before_adding_a_second_camera(
    listed, place_baseline, run_cameras, tmp_path
):
    for camera in (1, 2):
        place_baseline(camera)
        save_camera_settings(tmp_path, camera)
    listed(1)
    code, message = run_cameras()
    assert code == 0, message
    out = tmp_path / "derived"
    before = (out / SNAPSHOT).read_bytes()
    state = out / "micro_event/wrong_direction.statistical.state.json"
    state.write_text(json.dumps(json.loads(state.read_text())["cameras"]["1"]))
    binding = state.with_name("wrong_direction.statistical.camera.json")
    binding.write_text(json.dumps({"camera_id": snapshot(out)[0]["camera_id"]}))
    listed(1, 2)
    code, message = run_cameras()
    assert code == 0, message
    assert (out / SNAPSHOT).read_bytes().startswith(before)
    assert track_ids_by_camera(out) == {
        camera: cameras()[str(camera)]["track_ids"] for camera in (1, 2)
    }
    assert set(json.loads(state.read_text())["cameras"]) == {"1", "2"}
    assert not binding.exists()
    code, message = run_cameras(out=tmp_path / "replay")
    assert code == 0, message
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == (
        out / SNAPSHOT
    ).read_bytes()


@pytest.mark.issue(322)
def test_43_1_replay_matches_after_failed_publish_and_camera_reconfiguration(
    listed, place_baseline, run_cameras, records, tmp_path, monkeypatch
):
    for camera in (1, 2):
        place_baseline(camera)
        save_camera_settings(tmp_path, camera)
    code, message = run_cameras()
    assert code == 0, message
    out = tmp_path / "derived"
    before = (out / SNAPSHOT).read_bytes()
    state = side_files(out)
    for camera, sample in ((1, "new-record.jsonl"), (2, "new-record-camera-2.jsonl")):
        append(
            camera_tracks(records, camera) / LATEST_HOUR[camera],
            (RUN / sample).read_text(),
        )
    real_replace = os.replace

    def failed_publish(source, target, *args, **kwargs):
        if Path(target) == out / SNAPSHOT:
            raise OSError("simulated snapshot replacement failure")
        return real_replace(source, target, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", failed_publish)
        code, message = run_cameras()
        assert code != 0, message
    assert (out / SNAPSHOT).read_bytes() == before
    assert side_files(out) == state
    listed(2)
    code, message = run_cameras()
    assert code == 0, message
    intermediate = (out / SNAPSHOT).read_bytes()
    assert intermediate.startswith(before)
    listed(2, 1)
    code, message = run_cameras()
    assert code == 0, message
    live = (out / SNAPSHOT).read_bytes()
    assert live.startswith(intermediate)
    assert [event["camera_id"] for event in snapshot(out)] == [1, 2, 2, 1]
    code, message = run_cameras(out=tmp_path / "replay")
    assert code == 0, message
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


@pytest.mark.issue(322)
@pytest.mark.parametrize(
    "changes",
    [
        pytest.param(changes, id=name)
        for name, changes in json.loads(
            (CONFIG / "invalid-baseline-counts.json").read_text()
        ).items()
    ],
)
def test_43_2_invalid_baseline_counts_are_isolated(
    listed, place_baseline, run_cameras, records, tmp_path, caplog, changes
):
    for camera in (1, 2):
        path = place_baseline(camera)
        save_camera_settings(tmp_path, camera)
        if camera == 1:
            rewrite_baseline(path, **changes)
    code, message = run_cameras()
    assert code == 0, message
    assert logged(caplog, "ERROR", 1), caplog.text
    out = tmp_path / "derived"
    assert track_ids_by_camera(out) == {2: cameras()["2"]["track_ids"]}
    before = (out / SNAPSHOT).read_bytes()
    place_baseline(1)
    add_record(records, 1, "new-record.jsonl")
    code, message = run_cameras()
    assert code == 0, message
    assert track_ids_by_camera(out) == {
        1: [cameras()["1"]["new_record_track_id"]],
        2: cameras()["2"]["track_ids"],
    }
    live = (out / SNAPSHOT).read_bytes()
    assert live.startswith(before)
    code, message = run_cameras(out=tmp_path / "replay")
    assert code == 0, message
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


@pytest.mark.issue(322)
def test_42_226_long_dwell_snapshot_holds_every_listed_camera(
    listed, place_baseline, run_cameras, tmp_path
):
    """Also needs #297. Cameras 1 and 3 of the Long dwell data each flag one
    probe (dwell README). The dwell baseline is put in place through the
    statistical baseline command with --event-type long_dwell (#297)."""
    dwell = cameras()["long_dwell"]
    source = tmp_path / "dwell"
    shutil.copytree(DWELL / "records", source)
    listed(1, 3)
    for camera, probe in dwell["probes"].items():
        for line in (DWELL / "probes" / probe).read_text().splitlines():
            hour_file = json.loads(line)["published_at"][:13] + ".jsonl"
            append(camera_tracks(source, camera) / hour_file, line + "\n")
        place_baseline(
            int(camera),
            config=dwell["settings"],
            name="track_duration_s.hourly.json",
            source=source,
            event_type="long_dwell",
            start=dwell["from"],
            end=dwell["to"],
        )
        settings = tmp_path / "statistics" / f"{camera}.json"
        settings.parent.mkdir(exist_ok=True)
        shutil.copyfile(CONFIG / dwell["settings"], settings)

    code, message = run_cameras(source=source)

    assert code == 0, message
    name = "micro_event/long_dwell.statistical.jsonl"
    assert track_ids_by_camera(tmp_path / "derived", name) == {
        int(camera): [track] for camera, track in dwell["track_ids"].items()
    }


@pytest.mark.issue(322)
@pytest.mark.parametrize(
    "breaking, config",
    [
        # checksum, no-manifest and camera overlap 42-219 and 42-220, which test
        # them for camera 2 beside a scored camera 1; kept here for the late
        # arrival and the baseline put back
        pytest.param(break_checksum, "baseline.json", id="baseline-checksum"),
        # d_min, which the baseline check compares (ADR 0014, decision 5)
        pytest.param(None, "detection-dmin25.json", id="config"),
        pytest.param(break_camera, "baseline.json", id="baseline-camera"),
        pytest.param(break_schema_version, "baseline.json", id="schema-version"),
        pytest.param(break_bin_count, "baseline.json", id="bin-count"),
        pytest.param(remove_manifest, "baseline.json", id="no-manifest"),
    ],
)
def test_41_261_unusable_baseline_gives_no_events_and_the_run_goes_on(
    listed, place_baseline, run_cameras, records, caplog, tmp_path, breaking, config
):
    data = expected()
    path = one_camera(listed, place_baseline, tmp_path)
    out = tmp_path / "derived"
    code, message = run_cameras()
    assert code == 0, message
    before = (out / SNAPSHOT).read_bytes()
    # 070 is flagged with a usable baseline
    add_late_arrival(records)

    if breaking:
        breaking(path)
    save_settings(tmp_path, 1, CONFIG / config)
    code, message = run_cameras()

    assert code == 0, message
    assert logged(caplog, "ERROR", 1), caplog.text
    assert data["late_arrival_track_id"] not in track_ids(out)
    assert (out / SNAPSHOT).read_bytes() == before

    # a usable baseline again: 071 is scored, 070 was read without one
    place_baseline(1)
    save_camera_settings(tmp_path, 1)
    add_record(records, 1, "new-record.jsonl")
    code, message = run_cameras()

    assert code == 0, message
    assert track_ids(out) == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
    ]
    assert (out / SNAPSHOT).read_bytes().startswith(before)


@pytest.mark.issue(322)
@pytest.mark.parametrize("replacement", ["valid", "unusable"])
def test_41_265_replacement_baseline_applies_from_the_next_record_while_following(
    listed, place_baseline, baseline, records, tmp_path, replacement
):
    from company1.statistics.direction import load_baseline

    data = expected()
    flagged = data["evaluation"]["track_ids"]
    path = one_camera(listed, place_baseline, tmp_path)
    original = load_baseline(path).id
    out = tmp_path / "derived"
    log = tmp_path / "run.log"
    hour_12 = camera_tracks(records, 1) / LATEST_HOUR[1]
    new_record = (RUN / "new-record.jsonl").read_text()

    running = follow_cameras(records, tmp_path, log=log)
    try:
        assert wait_for(running, lambda: track_ids(out) == flagged, 10)
        before = (out / SNAPSHOT).read_bytes()
        if replacement == "valid":
            # built by hand over the current one; hour 11 in training
            place_baseline(1, **LATER_BASELINE)
        else:
            # a k = 4 baseline, against the k = 8 settings
            other = baseline("other.json", config="baseline-k4.json")
            shutil.copyfile(other, path)
            shutil.copyfile(manifest_path(other), manifest_path(path))
        time.sleep(OBSERVE_S)
        append(hour_12, new_record.rstrip("\n"))
        # a half-written line waits; one poll step is short, 1 s is a margin
        assert not wait_for(running, lambda: track_ids(out) != flagged, 1.0)
        append(hour_12, "\n")
        if replacement == "valid":
            assert wait_for(running, lambda: len(track_ids(out)) == 2, 2.0)
        else:
            assert wait_for(running, lambda: logged_in(log, "ERROR", 1), 2.0), (
                log.read_text()
            )
            assert not wait_for(running, lambda: track_ids(out) != flagged, 1.0)
        assert running.poll() is None  # still following
    finally:
        stop(running)

    assert (out / SNAPSHOT).read_bytes().startswith(before)
    if replacement == "valid":
        current = load_baseline(path).id
        events = snapshot(out)
        assert current != original
        assert [event["object_track_id"] for event in events] == [
            *flagged,
            data["new_record_track_id"],
        ]
        assert events[1]["anomaly"]["baseline_id"] == current
        assert events[1]["config_version"] == fingerprint("baseline.json")
    else:
        assert (out / SNAPSHOT).read_bytes() == before


# #293 CT3-FR094-01 Apply statistics settings without restart (test issue
# #370). Written before development: 42-227 to 42-233 are xfail until the
# running run observes a saved settings file on each poll and applies it from
# the first record it reads after that (FR-094, #243; ADR 0014, decisions 5
# and 6; ADR 0015, decisions 2 and 3; data model 02, section 2.9). They use the
# run options of #322, so they also need #322. A save replaces
# <DETECTOR_CONFIG_DIR>/<camera_id>.json in one step, as the settings store
# does. The run polls every 0.1 s; after a save the tests wait OBSERVE_S before
# they append the next record. A change of k or d_min rebuilds the direction
# baseline. Assumed until CT3 and the architect confirm it (test issue #370):
# for a baseline built by hand, the rebuild uses the hours and record ids of
# the current baseline's manifest with the new settings and writes a new
# baseline and manifest under <BASELINE_DIR>/<camera_id>/, keeping the earlier
# one. gated_run.py holds a rebuild by waiting in company1.statistics.direction's
# build_baseline until the test opens the gate. Records 071 (new-record.jsonl)
# and 070 (late-arrival.jsonl) are flagged with every setting used here.
# The run's own history (#348) also stores baselines and manifests under
# <BASELINE_DIR>/<camera_id>/ from its first record, so the manifests are not
# counted (test issue #381). A rebuild is the stored manifest with the new
# direction version, which only the rebuild writes; no rebuild means the
# manifests stay as they were after the first publish. Every rebuild, after a
# change of d_min too, gives a new baseline id (ADR 0015, decision 3; decided
# by the tester on 2026-10-19, #381). Today's id does not hash d_min.

CHANGES = CONFIG / "statistics-changes.json"
GATED_RUN = Path(__file__).with_name("gated_run.py")
OBSERVE_S = 1.0
LATEST_HOUR = {1: "2026-10-01T12.jsonl", 2: "2026-10-01T09.jsonl"}


def changes():
    return json.loads(CHANGES.read_text())


def settings_file(tmp_path, camera):
    return tmp_path / "statistics" / f"{camera}.json"


def saved_version(tmp_path, camera):
    return direction_version(json.loads(settings_file(tmp_path, camera).read_text()))


def save_change(tmp_path, camera, change):
    """Save the camera's settings with one change of statistics-changes.json,
    replacing the file in one step. Returns the new direction version."""
    path = settings_file(tmp_path, camera)
    settings = json.loads(path.read_text()) | changes()["changes"][change]
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(json.dumps(settings, indent=2) + "\n")
    os.replace(tmp, path)
    return direction_version(settings)


def add_record(records, camera, name):
    append(
        camera_tracks(records, camera) / LATEST_HOUR[camera], (RUN / name).read_text()
    )


def one_camera(listed, place_baseline, tmp_path):
    """Camera 1 alone, with its baseline over [08, 11) and baseline.json's
    values. Returns the baseline path."""
    listed(1)
    path = place_baseline(1)
    save_camera_settings(tmp_path, 1)
    return path


def manifests(tmp_path, camera=1):
    return sorted((tmp_path / "baselines" / str(camera)).rglob("*.manifest.json"))


def stored_baselines(tmp_path, camera=1):
    """Every stored baseline of the camera, by id."""
    from company1.statistics.direction import load_baseline

    found = {}
    for path in manifests(tmp_path, camera):
        built = load_baseline(path.with_name(path.name.replace(".manifest", "")))
        found[built.id] = (built, json.loads(path.read_text()))
    return found


def rebuilt(tmp_path, version, camera=1):
    """The stored baselines whose manifest has this direction version, by id."""
    from company1.statistics.direction import load_baseline

    found = {}
    for path in manifests(tmp_path, camera):
        manifest = json.loads(path.read_text())
        if manifest["config_version"] == version:
            built = load_baseline(path.with_name(path.name.replace(".manifest", "")))
            found[built.id] = (built, manifest)
    return found


@pytest.fixture
def rebuild_gate(monkeypatch, tmp_path):
    """The gate file of gated_run.py, closed until the test touches it."""
    gate = tmp_path / "rebuild.gate"
    monkeypatch.setenv("CT3_REBUILD_GATE", str(gate))
    return gate


def rebuild_calls(gate):
    calls = Path(f"{gate}.calls")
    if not calls.is_file():
        return []
    return [json.loads(line) for line in calls.read_text().splitlines()]


def follow_gated(records, tmp_path):
    command = [sys.executable, str(GATED_RUN), "run"]
    return subprocess.Popen(
        command + ["--records", str(records), "--out", str(tmp_path / "derived")]
    )


@pytest.mark.issue(293)
def test_42_227_saved_settings_apply_from_the_next_record_without_restart(
    listed, place_baseline, records, tmp_path
):
    data = cameras()["1"]
    one_camera(listed, place_baseline, tmp_path)
    old = saved_version(tmp_path, 1)
    out = tmp_path / "derived"

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(running, lambda: track_ids(out) == data["track_ids"], 10)
        new = save_change(tmp_path, 1, "alpha")
        time.sleep(OBSERVE_S)
        add_record(records, 1, "new-record.jsonl")
        assert wait_for(running, lambda: len(track_ids(out)) == 2, 2.0)
        assert running.poll() is None  # the same process, never restarted
    finally:
        stop(running)

    events = snapshot(out)
    assert [event["object_track_id"] for event in events] == [
        *data["track_ids"],
        data["new_record_track_id"],
    ]
    assert [event["config_version"] for event in events] == [old, new]


@pytest.mark.issue(293)
def test_42_228_late_record_uses_the_settings_at_reading_and_earlier_lines_are_not_rescored(
    listed, place_baseline, records, tmp_path
):
    data = expected()
    one_camera(listed, place_baseline, tmp_path)
    old = saved_version(tmp_path, 1)
    out = tmp_path / "derived"

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(
            running, lambda: track_ids(out) == data["evaluation"]["track_ids"], 10
        )
        before = (out / SNAPSHOT).read_bytes()
        new = save_change(tmp_path, 1, "alpha")
        time.sleep(OBSERVE_S)
        # ended at 10:50 by the camera's clock, before the save, and read after it
        add_late_arrival(records)
        assert wait_for(running, lambda: len(track_ids(out)) == 2, 2.0)
    finally:
        stop(running)

    events = snapshot(out)
    assert events[1]["object_track_id"] == data["late_arrival_track_id"]
    assert [event["config_version"] for event in events] == [old, new]
    # the line published before the save keeps its bytes
    assert (out / SNAPSHOT).read_bytes().startswith(before)


@pytest.mark.issue(293)
@pytest.mark.parametrize(
    "change",
    [
        "alpha",
        "dwell_percentile",
    ],
)
def test_42_229_change_without_k_or_d_min_keeps_the_direction_baseline(
    listed, place_baseline, rebuild_gate, records, tmp_path, change
):
    data = cameras()["1"]
    one_camera(listed, place_baseline, tmp_path)
    old = saved_version(tmp_path, 1)
    rebuild_gate.touch()  # open: a rebuild would only be logged
    out = tmp_path / "derived"

    running = follow_gated(records, tmp_path)
    try:
        assert wait_for(running, lambda: track_ids(out) == data["track_ids"], 10)
        before = manifests(tmp_path)  # with the run's history (#348)
        new = save_change(tmp_path, 1, change)
        time.sleep(OBSERVE_S)
        add_record(records, 1, "new-record.jsonl")
        assert wait_for(running, lambda: len(track_ids(out)) == 2, 2.0)
    finally:
        stop(running)

    first, second = snapshot(out)
    assert second["anomaly"]["baseline_id"] == first["anomaly"]["baseline_id"]
    # alpha is in the direction version; dwell_percentile only in Long dwell's
    assert second["config_version"] == (new if change == "alpha" else old)
    assert rebuild_calls(rebuild_gate) == []
    assert manifests(tmp_path) == before


@pytest.mark.issue(293)
@pytest.mark.parametrize("change", changes()["rebuild"])
def test_42_230_rebuild_after_k_or_d_min_does_not_hold_up_scoring(
    listed, place_baseline, rebuild_gate, records, tmp_path, change
):
    data = expected()
    one_camera(listed, place_baseline, tmp_path)
    old = saved_version(tmp_path, 1)
    out = tmp_path / "derived"

    running = follow_gated(records, tmp_path)
    try:
        assert wait_for(
            running, lambda: track_ids(out) == data["evaluation"]["track_ids"], 10
        )
        first = snapshot(out)[0]
        save_change(tmp_path, 1, change)
        time.sleep(OBSERVE_S)
        add_late_arrival(records)
        # the gate stays closed: the rebuild has not finished
        assert wait_for(running, lambda: len(track_ids(out)) == 2, 2.0)
        assert wait_for(running, lambda: rebuild_calls(rebuild_gate), 5.0)
        assert running.poll() is None
    finally:
        stop(running)

    second = snapshot(out)[1]
    assert second["object_track_id"] == data["late_arrival_track_id"]
    assert second["config_version"] == old
    assert second["anomaly"]["baseline_id"] == first["anomaly"]["baseline_id"]
    wanted = {"camera_id": 1, "k": 8, "d_min": 0.1} | changes()["changes"][change]
    assert rebuild_calls(rebuild_gate) == [wanted]


@pytest.mark.issue(293)
@pytest.mark.parametrize("change", changes()["rebuild"])
def test_42_231_new_settings_and_baseline_apply_after_the_rebuild_finishes(
    listed, place_baseline, rebuild_gate, records, tmp_path, change
):
    data = expected()
    path = one_camera(listed, place_baseline, tmp_path)
    original = path.read_bytes()
    hours = json.loads(manifest_path(path).read_text())["hours"]
    old = saved_version(tmp_path, 1)
    out = tmp_path / "derived"

    running = follow_gated(records, tmp_path)
    try:
        assert wait_for(
            running, lambda: track_ids(out) == data["evaluation"]["track_ids"], 10
        )
        new = save_change(tmp_path, 1, change)
        time.sleep(OBSERVE_S)
        add_late_arrival(records)
        assert wait_for(running, lambda: len(track_ids(out)) == 2, 2.0)
        assert wait_for(running, lambda: rebuild_calls(rebuild_gate), 5.0)
        rebuild_gate.touch()
        assert wait_for(running, lambda: rebuilt(tmp_path, new), 10)
        time.sleep(OBSERVE_S)  # the run's poll, not the rebuild
        add_record(records, 1, "new-record.jsonl")
        assert wait_for(running, lambda: len(track_ids(out)) == 3, 2.0)
    finally:
        stop(running)

    events = snapshot(out)
    assert [event["config_version"] for event in events] == [old, old, new]
    [(built, manifest)] = rebuilt(tmp_path, new).values()
    assert events[2]["anomaly"]["baseline_id"] == built.id
    assert manifest["hours"] == hours
    assert built.k == json.loads(settings_file(tmp_path, 1).read_text())["k"]
    assert built.id != events[0]["anomaly"]["baseline_id"]
    # the earlier baseline is kept as it was
    assert path.read_bytes() == original


@pytest.mark.issue(293)
def test_42_232_a_save_for_one_camera_leaves_the_other_cameras_settings(
    listed, place_baseline, records, tmp_path
):
    data = cameras()
    for camera in (1, 2):
        place_baseline(camera)
        save_camera_settings(tmp_path, camera)
    old = {camera: saved_version(tmp_path, camera) for camera in (1, 2)}
    out = tmp_path / "derived"
    both = {camera: data[str(camera)]["track_ids"] for camera in (1, 2)}

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(running, lambda: track_ids_by_camera(out) == both, 10)
        new_2 = save_change(tmp_path, 2, "alpha")
        time.sleep(OBSERVE_S)
        add_record(records, 1, "new-record.jsonl")
        add_record(records, 2, "new-record-camera-2.jsonl")
        assert wait_for(
            running,
            lambda: [len(ids) for ids in track_ids_by_camera(out).values()] == [2, 2],
            2.0,
        )
    finally:
        stop(running)

    found = events_by_camera(out)
    assert [event["config_version"] for event in found[1]] == [old[1], old[1]]
    assert [event["config_version"] for event in found[2]] == [old[2], new_2]


@pytest.mark.issue(293)
@pytest.mark.parametrize("change", ["alpha", "k"])
def test_42_233_replay_changes_settings_at_the_same_records(
    listed, place_baseline, run_cameras, records, tmp_path, change
):
    data = cameras()["1"]
    one_camera(listed, place_baseline, tmp_path)
    out = tmp_path / "derived"

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(running, lambda: track_ids(out) == data["track_ids"], 10)
        new = save_change(tmp_path, 1, change)
        if change in changes()["rebuild"]:
            assert wait_for(running, lambda: rebuilt(tmp_path, new), 10)
        time.sleep(OBSERVE_S)
        add_record(records, 1, "new-record.jsonl")
        assert wait_for(running, lambda: len(track_ids(out)) == 2, 2.0)
    finally:
        stop(running)
    live = (out / SNAPSHOT).read_bytes()

    # into an empty output folder, with the same BASELINE_DIR; the saved file
    # now holds only the new settings
    code, message = run_cameras(out=tmp_path / "replay")

    assert code == 0, message
    assert len({event["config_version"] for event in snapshot(out)}) == 2
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


# #348 CT3-FR076-01 Keep published statistical events (test issue #375).
# Written before development: the run keeps every line it has published,
# continues from a saved cursor, and stores each settings version and baseline
# it uses by id under <BASELINE_DIR>/<camera_id>/ with the position of the
# first record it was applied to (FR-076, #299; ADR 0015, decisions 1, 2, 3
# and 7 and its update of 2026-10-14; ADR 0014, decisions 5 and 6; data model
# 02, sections 2.8 and 2.9). #348 comes before #322, so these tests use the
# CAMERA_CONFIG and BASELINE_DIR set by the autouse
# fixture; the #322 fixture change moves them with the other #178 tests, and
# then builds the baseline fixture into <BASELINE_DIR>/1/direction.json. 42-235,
# 42-241 and 42-243 hold for today's run too, which rebuilds on each start, so
# they are not xfail; the others are. 42-240 also needs #297 and uses the #322
# options, as 42-226 does. Changes are made while the run is stopped; #293
# tests them while it runs. Runs pass config=None, so a change saved while
# stopped stays. A baseline is put in place by building it again over
# baseline.json with the #177 command. Neither the cursor nor the history has a
# fixed format. The cursor is a file next to the output whose name does not end
# in .jsonl, so an older cursor is every such file under the output folder
# except the lock, saved and put back. The history is checked loosely (the
# settings values or the baseline id, with the records file name and line
# count) and through replays into an empty output folder. Records 070 and 071
# are flagged with every setting and baseline used here. Agreed changes:
# 41-261[config] is a d_min mismatch, which #293 drops when a change of d_min
# leads to a rebuild; the first commit of #348 removes the stale-line step of
# 41-266, since published lines stay. 42-255 (test issue #377) fails every
# write under BASELINE_DIR: a history that cannot be saved stops the run before
# the event file or the cursor changes, so no event is published with a
# settings version that a replay could not find (ADR 0015, decision 2).

LATER_BASELINE = {"end": "2026-10-01T12"}  # hour 11 in training: 063 too
SMALL_BASELINE = {"end": "2026-10-01T10"}  # hour 08 alone: 30 tracks, below n_min


def leaves(value, kind):
    """Every key and value of this exact type in value, at any depth."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from leaves(key, kind)
            yield from leaves(item, kind)
    elif isinstance(value, list):
        for item in value:
            yield from leaves(item, kind)
    elif type(value) is kind:
        yield value


def objects(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from objects(item)
    elif isinstance(value, list):
        for item in value:
            yield from objects(item)


def positions(tmp_path, hour_file, lines, camera=1):
    """The stored objects that name a records file and a line count, the
    position of a first record (ADR 0015, decision 2). The record is line
    lines + 1 of the file; ADR 0009 does not fix whether the count includes
    it, so both are accepted."""
    stem = Path(hour_file).stem
    return [
        found
        for value in stored_json(tmp_path / "baselines" / str(camera))
        for found in objects(value)
        if any(stem in text for text in leaves(found, str))
        and {lines, lines + 1} & set(leaves(found, int))
    ]


def lines_in(records, camera=1):
    return len(
        (camera_tracks(records, camera) / LATEST_HOUR[camera]).read_text().splitlines()
    )


def direction_values(tmp_path, camera=1):
    settings = json.loads(settings_file(tmp_path, camera).read_text())
    return {key: settings[key] for key in ("k", "alpha", "d_min", "n_min")}


def side_files(out):
    """Every file under out that is not an event file or the lock."""
    return {
        path: path.read_bytes()
        for path in out.rglob("*")
        if path.is_file() and path.suffix not in (".jsonl", ".lock")
    }


def camera_1(baseline, tmp_path, **hours):
    """Camera 1's baseline over [08, 11), or these hours, and its settings
    with baseline.json's values. Returns the baseline path."""
    path = baseline(**hours)
    save_settings(tmp_path, 1, CONFIG / "baseline.json")
    return path


@pytest.mark.issue(348)
def test_42_235_restart_with_new_records_adds_only_their_events_after_the_published_lines(
    baseline, run_once, records, tmp_path
):
    data = expected()
    camera_1(baseline, tmp_path)
    final = tmp_path / "derived" / SNAPSHOT
    published = []

    for add in (
        lambda: None,
        lambda: add_record(records, 1, "new-record.jsonl"),
        lambda: add_late_arrival(records),
    ):
        add()
        code, message = run_once(config=None)
        assert code == 0, message
        published.append(final.read_bytes())

    assert all(b.startswith(a) for a, b in zip(published, published[1:]))
    assert track_ids(tmp_path / "derived") == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
        data["late_arrival_track_id"],
    ]


@pytest.mark.issue(348)
def test_42_236_alpha_changed_while_stopped_applies_after_the_cursor(
    baseline, run_once, records, tmp_path
):
    data = expected()
    camera_1(baseline, tmp_path)
    old_values = direction_values(tmp_path)
    old = saved_version(tmp_path, 1)
    out = tmp_path / "derived"
    code, message = run_once(config=None)
    assert code == 0, message
    before = (out / SNAPSHOT).read_bytes()
    first = snapshot(out)[0]

    new = save_change(tmp_path, 1, "alpha")
    lines = lines_in(records)
    add_record(records, 1, "new-record.jsonl")
    code, message = run_once(config=None)
    assert code == 0, message
    live = (out / SNAPSHOT).read_bytes()
    replay_code, replay_message = run_once(config=None, out=tmp_path / "replay")

    events = snapshot(out)
    assert live.startswith(before)
    assert events[0] == first
    assert [event["object_track_id"] for event in events] == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
    ]
    assert [event["config_version"] for event in events] == [old, new]
    # both versions are stored, the new one with its first record
    stored = stored_json(tmp_path / "baselines" / "1")
    assert any(holds(value, old_values) for value in stored)
    new_values = direction_values(tmp_path)
    assert any(
        holds(found, new_values) for found in positions(tmp_path, LATEST_HOUR[1], lines)
    )
    assert replay_code == 0, replay_message
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


@pytest.mark.issue(348)
def test_42_237_baseline_put_in_place_while_stopped_applies_after_the_cursor(
    baseline, run_once, records, tmp_path
):
    from company1.statistics.direction import load_baseline

    data = expected()
    path = camera_1(baseline, tmp_path)
    previous = load_baseline(path).id
    out = tmp_path / "derived"
    code, message = run_once(config=None)
    assert code == 0, message
    before = (out / SNAPSHOT).read_bytes()

    baseline(**LATER_BASELINE)
    current = load_baseline(path).id
    lines = lines_in(records)
    add_record(records, 1, "new-record.jsonl")
    code, message = run_once(config=None)
    assert code == 0, message

    events = snapshot(out)
    assert current != previous
    assert (out / SNAPSHOT).read_bytes().startswith(before)
    assert [event["object_track_id"] for event in events] == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
    ]
    assert [event["anomaly"]["baseline_id"] for event in events] == [
        previous,
        current,
    ]
    # the previous baseline is still stored, the new one with its first record
    assert {previous, current} <= stored_baselines(tmp_path).keys()
    assert any(
        current in text
        for found in positions(tmp_path, LATEST_HOUR[1], lines)
        for text in leaves(found, str)
    )


def n_min_above_the_baseline(baseline, tmp_path):
    baseline()
    save_change(tmp_path, 1, "n_min")


def n_min_restored(baseline, tmp_path):
    save_settings(tmp_path, 1, CONFIG / "baseline.json")


def small_baseline(baseline, tmp_path):
    baseline(**SMALL_BASELINE)


def full_baseline(baseline, tmp_path):
    baseline()


@pytest.mark.issue(348)
@pytest.mark.parametrize(
    "before, change",
    [
        pytest.param(n_min_above_the_baseline, n_min_restored, id="settings"),
        pytest.param(small_baseline, full_baseline, id="baseline"),
    ],
)
def test_42_238_no_record_before_the_cursor_is_scored_again(
    baseline, run_once, records, tmp_path, before, change
):
    data = expected()
    save_settings(tmp_path, 1, CONFIG / "baseline.json")
    # the first run cannot flag track 063: the baseline holds fewer than n_min
    before(baseline, tmp_path)
    code, message = run_once(config=None)
    assert code == 0, message
    assert track_ids(tmp_path / "derived") == []

    # now 063 would be flagged, but it was read before the cursor
    change(baseline, tmp_path)
    add_record(records, 1, "new-record.jsonl")
    code, message = run_once(config=None)

    assert code == 0, message
    assert track_ids(tmp_path / "derived") == [data["new_record_track_id"]]


@pytest.mark.issue(348)
def test_42_239_replay_writes_the_same_wrong_direction_bytes_from_the_stored_history(
    baseline, run_once, records, tmp_path
):
    data = expected()
    camera_1(baseline, tmp_path)
    out = tmp_path / "derived"
    code, message = run_once(config=None)
    assert code == 0, message
    for change, add in (
        (lambda: save_change(tmp_path, 1, "alpha"), "new-record.jsonl"),
        (lambda: baseline(**LATER_BASELINE), "late-arrival.jsonl"),
    ):
        change()
        add_record(records, 1, add)
        code, message = run_once(config=None)
        assert code == 0, message
    live = (out / SNAPSHOT).read_bytes()

    # into an empty output folder, with the same BASELINE_DIR; the saved
    # settings and baseline.json now hold only the latest ones
    code, message = run_once(config=None, out=tmp_path / "replay")

    assert code == 0, message
    events = snapshot(out)
    assert [event["object_track_id"] for event in events] == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
        data["late_arrival_track_id"],
    ]
    assert len({event["config_version"] for event in events}) == 2
    assert len({event["anomaly"]["baseline_id"] for event in events}) == 2
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


@pytest.mark.issue(348)
@pytest.mark.xfail(reason="#348 not implemented yet")
def test_42_240_replay_writes_the_same_long_dwell_bytes_from_the_stored_history(
    listed, place_baseline, run_cameras, tmp_path
):
    """Also needs #297, and #322 for its options, as 42-226. Probe t1 (97.5 s) is flagged at dwell_percentile 0.95,
    probe t3 (95 s, rank 0.945) only at 0.9 (dwell README). The dwell baseline
    is put in place as in 42-226."""
    dwell = cameras()["long_dwell"]
    source = tmp_path / "dwell"
    shutil.copytree(DWELL / "records", source)
    listed(1)
    place_baseline(
        1,
        config=dwell["settings"],
        name="track_duration_s.hourly.json",
        source=source,
        event_type="long_dwell",
        start=dwell["from"],
        end=dwell["to"],
    )
    settings_file(tmp_path, 1).parent.mkdir(exist_ok=True)
    shutil.copyfile(CONFIG / dwell["settings"], settings_file(tmp_path, 1))
    name = "micro_event/long_dwell.statistical.jsonl"

    def add_probe(probe):
        for line in (DWELL / "probes" / probe).read_text().splitlines():
            hour_file = json.loads(line)["published_at"][:13] + ".jsonl"
            append(camera_tracks(source, 1) / hour_file, line + "\n")

    add_probe("t1-97_5s-1411.jsonl")
    code, message = run_cameras(source=source)
    assert code == 0, message
    save_change(tmp_path, 1, "dwell_percentile")
    add_probe("t3-95s-1411.jsonl")
    code, message = run_cameras(source=source)
    assert code == 0, message
    live = (tmp_path / "derived" / name).read_bytes()

    code, message = run_cameras(source=source, out=tmp_path / "replay")

    assert code == 0, message
    events = [json.loads(line) for line in live.decode("utf-8").splitlines()]
    assert events[0]["object_track_id"] == dwell["track_ids"]["1"]
    assert len({event["config_version"] for event in events}) == len(events) == 2
    assert (tmp_path / "replay" / name).read_bytes() == live


@pytest.mark.issue(348)
def test_42_241_restart_from_an_older_cursor_leaves_each_event_id_once(
    baseline, run_once, records, tmp_path
):
    data = expected()
    camera_1(baseline, tmp_path)
    out = tmp_path / "derived"
    code, message = run_once(config=None)
    assert code == 0, message
    older = side_files(out)
    assert older  # the cursor is next to the output
    add_record(records, 1, "new-record.jsonl")
    code, message = run_once(config=None)
    assert code == 0, message
    before = (out / SNAPSHOT).read_bytes()

    # the cursor of the first run, with the file of the second
    for path in side_files(out).keys() - older.keys():
        path.unlink()
    for path, content in older.items():
        path.write_bytes(content)
    add_late_arrival(records)
    code, message = run_once(config=None)

    assert code == 0, message
    events = snapshot(out)
    assert [event["object_track_id"] for event in events] == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
        data["late_arrival_track_id"],
    ]
    assert len({event["event_id"] for event in events}) == len(events)
    assert (out / SNAPSHOT).read_bytes().startswith(before)


@pytest.mark.issue(348)
def test_42_242_no_publish_has_fewer_lines_than_the_one_before(
    baseline, records, tmp_path
):
    data = expected()
    camera_1(baseline, tmp_path)
    out = tmp_path / "derived"
    counts = []

    def published(wanted):
        counts.append(len(track_ids(out)))
        return counts[-1] == wanted

    running = follower(records, tmp_path, config=None)
    try:
        assert wait_for(running, lambda: published(1), 10)
        add_record(records, 1, "new-record.jsonl")
        assert wait_for(running, lambda: published(2), 2.0)
    finally:
        stop(running)
    # 063 is a training track of this baseline, so a rebuild would drop it
    baseline(**LATER_BASELINE)
    running = follower(records, tmp_path, config=None)
    try:
        # watch the start-up publish before anything new arrives
        assert not wait_for(running, lambda: published(3), OBSERVE_S)
        add_late_arrival(records)
        assert wait_for(running, lambda: published(3), 2.0)
    finally:
        stop(running)

    assert counts == sorted(counts), counts
    assert track_ids(out) == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
        data["late_arrival_track_id"],
    ]


@pytest.mark.issue(348)
def test_42_243_one_camera_without_changes_keeps_events_ids_and_files(
    baseline, run_once, records, tmp_path
):
    camera_1(baseline, tmp_path)
    out = tmp_path / "derived"
    published = []
    for add in (
        lambda: None,
        lambda: None,
        lambda: add_record(records, 1, "new-record.jsonl"),
    ):
        add()
        code, message = run_once(config=None)
        assert code == 0, message
        published.append((out / SNAPSHOT).read_bytes())

    # the bytes of the #178 run for camera 1 on main before #348
    assert published[:2] == [ONE_CAMERA.read_bytes()] * 2
    assert published[2].startswith(ONE_CAMERA.read_bytes())
    first, second = snapshot(out)
    assert second["config_version"] == first["config_version"]
    assert second["anomaly"]["baseline_id"] == first["anomaly"]["baseline_id"]
    # the loader reads only the event files; the cursor is not one of them
    names = [path.relative_to(out).as_posix() for path in out.rglob("*.jsonl")]
    assert all(re.fullmatch(r"micro_event/\w+\.statistical\.jsonl", n) for n in names)


def fail_writes_under(monkeypatch, folder):
    """Fail every write, create and rename of a file under folder, whatever
    the file's name or format. Works as root, where a read-only folder does
    not. Returns the paths whose writes failed."""
    real_open, real_os_open = builtins.open, os.open
    blocked = []

    def inside(path):
        try:
            return Path(os.fsdecode(path)).resolve().is_relative_to(folder.resolve())
        except TypeError:  # an open file descriptor
            return False

    def failure(path):
        blocked.append(Path(os.fsdecode(path)))
        return OSError(f"injected write failure under {folder}")

    def open_file(file, mode="r", *args, **kwargs):
        if inside(file) and set(mode) & set("wax+"):
            raise failure(file)
        return real_open(file, mode, *args, **kwargs)

    def open_fd(path, flags, *args, **kwargs):
        writing = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND
        if inside(path) and flags & writing:
            raise failure(path)
        return real_os_open(path, flags, *args, **kwargs)

    def failing(real):
        def move(source, target, *args, **kwargs):
            if inside(target):
                raise failure(target)
            return real(source, target, *args, **kwargs)

        return move

    monkeypatch.setattr(builtins, "open", open_file)
    monkeypatch.setattr(io, "open", open_file)
    monkeypatch.setattr(os, "open", open_fd)
    monkeypatch.setattr(os, "replace", failing(os.replace))
    monkeypatch.setattr(os, "rename", failing(os.rename))
    return blocked


@pytest.mark.issue(348)
def test_42_255_failed_history_save_leaves_event_file_and_cursor_unchanged(
    baseline, run_once, records, monkeypatch, tmp_path
):
    data = expected()
    camera_1(baseline, tmp_path)
    out = tmp_path / "derived"
    code, message = run_once(config=None)
    assert code == 0, message
    before, cursor = (out / SNAPSHOT).read_bytes(), side_files(out)
    first = snapshot(out)[0]

    # a new settings version to store, and a record to score with it
    new = save_change(tmp_path, 1, "alpha")
    add_record(records, 1, "new-record.jsonl")
    with monkeypatch.context() as patch:
        blocked = fail_writes_under(patch, tmp_path / "baselines")
        failed, _ = run_once(config=None)

    # the run tried to store the new version, and stopped when it could not
    assert blocked
    assert failed != 0
    assert (out / SNAPSHOT).read_bytes() == before
    assert side_files(out) == cursor

    # without the failure the run stores the version and goes on from the cursor
    code, message = run_once(config=None)

    assert code == 0, message
    events = snapshot(out)
    assert (out / SNAPSHOT).read_bytes().startswith(before)
    assert events[0] == first
    assert [event["object_track_id"] for event in events] == [
        *data["evaluation"]["track_ids"],
        data["new_record_track_id"],
    ]
    assert events[1]["config_version"] == new


@pytest.mark.issue(348)
@pytest.mark.parametrize("change", ["alpha", "n_min"])
def test_42_256_older_manifest_uses_original_settings_history(
    baseline, run_once, records, tmp_path, change
):
    path = camera_1(baseline, tmp_path)
    manifest_file = manifest_path(path)
    manifest = json.loads(manifest_file.read_text())
    # Manifests built before #348 have only the original config fingerprint.
    del manifest["parameters"]
    manifest_file.write_text(json.dumps(manifest))
    code, message = run_once(config=None)
    assert code == 0, message
    out = tmp_path / "derived"
    before = (out / SNAPSHOT).read_bytes()
    archived = {
        file: file.read_bytes()
        for file in (tmp_path / "baselines/1/direction").glob("*.json")
    }

    save_change(tmp_path, 1, change)
    add_record(records, 1, "new-record.jsonl")
    code, message = run_once(config=None)

    assert code == 0, message
    live = (out / SNAPSHOT).read_bytes()
    assert live.startswith(before)
    # n_min 60 exceeds the 56-track baseline; alpha still flags the new track.
    assert len(snapshot(out)) == (2 if change == "alpha" else 1)
    assert all(file.read_bytes() == data for file, data in archived.items())
    code, message = run_once(config=None, out=tmp_path / "replay")
    assert code == 0, message
    assert (tmp_path / "replay" / SNAPSHOT).read_bytes() == live


# #297 CT3-FR053-01 Statistical Long dwell (test issue #376). Written before
# development: 42-250 to 42-254 are xfail until the #177 command builds a dwell
# baseline and the run publishes <out>/micro_event/long_dwell.statistical.jsonl
# beside wrong_direction.statistical.jsonl (data model 01, section 9.4; data
# model 02, section 2.9; ADR 0014, decision 3; ADR 0015). The dwell baseline is
# built with --event-type long_dwell, whose --config is a camera's statistics
# settings file, and its manifest is <out stem>.manifest.json with the keys of
# the direction manifest. It lives in
# <BASELINE_DIR>/<camera_id>/track_duration_s.hourly.json (ADR 0015, update of
# 2026-10-14; AD-19). #297 comes before #322, so the run keeps the #178 options
# for the direction baseline and reads the dwell baseline from that path; the
# #322 fixture change moves these tests with the other #178 tests. The Long
# dwell data and expected results are those of the level 1 tests in
# test_ct3_dwell_data.py; hash values, skip reason names and log text are not
# fixed. 41-267 to 41-269 have no dwell baseline and check only
# wrong_direction: a run that also publishes long_dwell must still have
# replaced wrong_direction when it reports a folder sync failure (41-269).

LONG_DWELL = "micro_event/long_dwell.statistical.jsonl"
DWELL_BASELINE = "track_duration_s.hourly.json"
DWELL_EXPECTED = ROOT / "tests/data/expected_results/ct3/long-dwell.json"
CAMERA_1_PROBES = (
    "t1-97_5s-1411.jsonl",
    "t2-50s-1411.jsonl",
    "t3-95s-1411.jsonl",
    "t4-0310.jsonl",
    "t8-600s.jsonl",
    "t9-skipped.jsonl",
)
AI_MODULES = {
    "cv2",
    "jax",
    "keras",
    "lightgbm",
    "onnxruntime",
    "sklearn",
    "tensorflow",
    "torch",
    "transformers",
    "ultralytics",
    "xgboost",
}
LOADED_MODULES = """
import json, runpy, sys
for argv in json.loads(sys.argv[1]):
    sys.argv = ["statistical", *argv]
    runpy.run_module("company1.derivation.statistical", run_name="__main__")
print(json.dumps(sorted({name.partition(".")[0] for name in sys.modules})))
"""


def long_dwell():
    return json.loads(DWELL_EXPECTED.read_text())


def add_probe(source, probe):
    """Append a probe to its camera's records, each line to the file of its
    published_at hour."""
    for line in (DWELL / "probes" / probe).read_text().splitlines():
        record = json.loads(line)
        hour_file = record["published_at"][:13] + ".jsonl"
        append(camera_tracks(source, record["camera_id"]) / hour_file, line + "\n")


def build_dwell(place_baseline, source, camera=1):
    """Build the camera's dwell baseline over the Long dwell hours with the
    #177 command into <BASELINE_DIR>/<camera>/track_duration_s.hourly.json."""
    dwell = cameras()["long_dwell"]
    return place_baseline(
        camera,
        config=dwell["settings"],
        name=DWELL_BASELINE,
        source=source,
        event_type="long_dwell",
        start=dwell["from"],
        end=dwell["to"],
    )


def dwell_camera(place_baseline, tmp_path, *probes):
    """Camera 1 of the Long dwell data with these probes, its direction and
    dwell baselines over the same hours and the fixture settings saved.
    Returns the records and the direction baseline."""
    dwell = cameras()["long_dwell"]
    source = tmp_path / "dwell"
    shutil.copytree(DWELL / "records", source)
    for probe in probes:
        add_probe(source, probe)
    direction = place_baseline(
        1,
        config=dwell["settings"],
        source=source,
        start=dwell["from"],
        end=dwell["to"],
    )
    build_dwell(place_baseline, source)
    settings_file(tmp_path, 1).parent.mkdir(exist_ok=True)
    shutil.copyfile(CONFIG / dwell["settings"], settings_file(tmp_path, 1))
    return source, direction


def published_dwell(out):
    return [json.loads(line) for line in (out / LONG_DWELL).read_text().splitlines()]


def arrival_order(records, camera=1):
    return [
        json.loads(line)["payload"]["track_id"]
        for path in sorted(camera_tracks(records, camera).glob("*.jsonl"))
        for line in path.read_text().splitlines()
    ]


@pytest.mark.issue(297)
def test_42_250_baseline_command_writes_the_dwell_baseline_with_a_manifest(
    place_baseline, tmp_path
):
    from datetime import datetime, timedelta

    dwell = cameras()["long_dwell"]
    source = tmp_path / "dwell"
    shutil.copytree(DWELL / "records", source)
    # a later hour's file seals the last baseline hour (ADR 0009)
    add_probe(source, CAMERA_1_PROBES[0])

    path = build_dwell(place_baseline, source)

    first, last = (datetime.strptime(dwell[k], "%Y-%m-%dT%H") for k in ("from", "to"))
    hours = [
        (first + timedelta(hours=n)).strftime("%Y-%m-%dT%H")
        for n in range((last - first) // timedelta(hours=1))
    ]
    manifest = json.loads(manifest_path(path).read_text())
    assert manifest["baseline_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert manifest["camera_id"] == 1
    assert manifest["hours"] == hours
    assert manifest["record_ids"] == [
        json.loads(line)["record_id"]
        for hour in hours
        if (camera_tracks(source, 1) / f"{hour}.jsonl").is_file()
        for line in (camera_tracks(source, 1) / f"{hour}.jsonl")
        .read_text()
        .splitlines()
    ]
    assert holds(json.loads(path.read_text()), {"camera_id": 1})


@pytest.mark.issue(297)
def test_42_251_run_publishes_long_dwell_beside_wrong_direction_with_the_dwell_config_version(
    place_baseline, run_once, tmp_path
):
    from company1.statistics.settings import (
        config_version,
        dwell_config_version,
        load_statistics_settings,
    )
    from company1.store.event_id import event_id

    data = long_dwell()
    source, direction = dwell_camera(place_baseline, tmp_path, *CAMERA_1_PROBES)
    out = tmp_path / "derived"

    code, message = run_once(config=None, records=source, baseline=direction)

    assert code == 0, message
    assert (out / SNAPSHOT).is_file()
    events = published_dwell(out)
    flagged = {
        probe["track_id"]
        for probe in data["probes_expected"]
        if probe["camera_id"] == 1 and probe["event"]
    }
    assert [event["object_track_id"] for event in events] == [
        track for track in arrival_order(source) if track in flagged
    ]
    settings = load_statistics_settings(settings_file(tmp_path, 1))
    baseline_strings = set(
        leaves(json.loads((tmp_path / "baselines/1" / DWELL_BASELINE).read_text()), str)
    )
    for event in events:
        assert event["config_version"] == dwell_config_version(settings)
        assert event["config_version"] != config_version(settings)
        assert event["anomaly"]["baseline_id"] in baseline_strings
        assert event["event_id"] == event_id(
            camera_id=event["camera_id"],
            object_track_id=event["object_track_id"],
            event_type="long_dwell",
            detector="statistical",
            zone_id=None,
            event_time=event["event_time"],
            schema_version=event["schema_version"],
            config_version=event["config_version"],
            baseline_id=event["anomaly"]["baseline_id"],
        )
    brief = data["event_brief_test_1"]
    (event,) = [e for e in events if e["object_track_id"] == brief["object_track_id"]]
    hashes = ("event_id", "config_version", "baseline_id")
    assert {key: value for key, value in event.items() if key not in hashes} | {
        "anomaly": {
            key: value for key, value in event["anomaly"].items() if key not in hashes
        }
    } == brief


@pytest.mark.issue(297)
def test_42_252_same_records_and_settings_give_byte_identical_baseline_and_events(
    place_baseline, run_once, tmp_path
):
    source, direction = dwell_camera(place_baseline, tmp_path, *CAMERA_1_PROBES)
    path = tmp_path / "baselines/1" / DWELL_BASELINE
    built = path.read_bytes(), manifest_path(path).read_bytes()

    # the build time is record time (FR-053), so a second build is the same
    build_dwell(place_baseline, source)
    rebuilt = path.read_bytes(), manifest_path(path).read_bytes()
    published = []
    for out in ("derived", "again"):
        code, message = run_once(
            config=None, records=source, baseline=direction, out=tmp_path / out
        )
        assert code == 0, message
        published.append((tmp_path / out / LONG_DWELL).read_bytes())

    assert rebuilt == built
    assert published[0]
    assert published[1] == published[0]


@pytest.mark.issue(297)
@pytest.mark.parametrize(
    "change", ["dwell_percentile", "dwell_neighbour_hours", "timezone"]
)
def test_42_253_dwell_setting_never_changes_direction_event_ids(
    baseline, place_baseline, run_once, tmp_path, change
):
    data = cameras()["1"]
    baseline()
    place_baseline(
        1,
        config="statistics/1.json",
        name=DWELL_BASELINE,
        event_type="long_dwell",
        start=data["from"],
        end=data["to"],
    )
    save_settings(tmp_path, 1, CONFIG / "baseline.json")
    code, message = run_once(config=None)
    assert code == 0, message

    save_change(tmp_path, 1, change)
    code, message = run_once(config=None, out=tmp_path / "changed")

    assert code == 0, message
    # the bytes of the #178 run for camera 1, before and after the change
    for out in ("derived", "changed"):
        assert (tmp_path / out / SNAPSHOT).read_bytes() == ONE_CAMERA.read_bytes()


@pytest.mark.issue(297)
def test_42_254_dwell_build_and_run_load_no_ai_model(records, tmp_path):
    dwell = cameras()["long_dwell"]
    source = tmp_path / "dwell"
    shutil.copytree(DWELL / "records", source)
    add_probe(source, CAMERA_1_PROBES[0])
    folder = tmp_path / "baselines/1"
    folder.mkdir(parents=True)
    settings_file(tmp_path, 1).parent.mkdir()
    shutil.copyfile(CONFIG / dwell["settings"], settings_file(tmp_path, 1))
    build = [
        "baseline",
        "--records", source,
        "--camera", 1,
        "--from", dwell["from"],
        "--to", dwell["to"],
        "--dataset", "ct3-run",
    ]  # fmt: skip
    commands = [
        [*build, "--out", folder / "direction.json"],
        [*build, "--out", folder / DWELL_BASELINE, "--event-type", "long_dwell"],
        [
            "run",
            *run_options(
                source, tmp_path, config=None, baseline=folder / "direction.json"
            ),
            "--once",
        ],
    ]

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            LOADED_MODULES,
            json.dumps([[str(arg) for arg in command] for command in commands]),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "derived" / LONG_DWELL).is_file()
    loaded = set(json.loads(result.stdout.splitlines()[-1]))
    assert not loaded & AI_MODULES


# #349 CT3-FR102-01 Detector switches per camera (test issue #393).
# Written before development: 45-2 to 45-8 are xfail until the run
# reads direction_enabled and dwell_enabled from the camera's settings file and
# adds no events of a detector that is off, while the other one keeps scoring
# (FR-102, #251; ADR 0014, decisions 1 and 6; ADR 0015, decision 1; data model
# 02, section 2.9). A switch applies like any other setting: 45-4 and 45-5
# switch while the run follows, so they also need #293; the other tests switch
# while the run is stopped (#348). Camera 1 has its direction baseline and a
# Long dwell baseline over [08, 11), and long stay 072 in hour 12, so each
# detector flags one track at start: 063 and 072. Tracks 070 and 071 are
# flagged by direction only, long stays 072 to 074 by Long dwell only (45-1
# checks the data). A reference run with both detectors on is made from a copy
# of BASELINE_DIR, so the run under test starts without its history. A
# detector that is off loads and checks no baseline, so a broken one logs no
# error either (45-7[broken]; a decision of #349 beyond its acceptance
# criterion, to be confirmed by CT3).

DETECTOR_FILES = {"direction": SNAPSHOT, "dwell": LONG_DWELL}
OTHER = {"direction": "dwell", "dwell": "direction"}
# records flagged by each detector, appended in this order
FLAGGED = {
    "direction": ("new-record.jsonl", "late-arrival.jsonl"),
    "dwell": ("long-stay-073.jsonl", "long-stay-074.jsonl"),
}


def switches():
    return expected()["detector_switches"]


def flagged_track(name):
    data = expected()
    tracks = switches()["long_stays"] | {
        "new-record.jsonl": data["new_record_track_id"],
        "late-arrival.jsonl": data["late_arrival_track_id"],
    }
    return tracks[name]


def initial_tracks():
    """The track each detector flags at start."""
    return {
        "direction": expected()["evaluation"]["track_ids"],
        "dwell": [flagged_track("long-stay-072.jsonl")],
    }


def build_switches_dwell(place_baseline, end=None):
    data = switches()
    return place_baseline(
        1,
        config=data["settings"],
        name=DWELL_BASELINE,
        event_type="long_dwell",
        start=data["dwell_from"],
        end=end or data["dwell_to"],
    )


def switches_camera(place_baseline, records, tmp_path):
    """Camera 1 with both baselines over [08, 11), baseline.json's direction
    values with both detectors on, and long stay 072 in hour 12. Returns the
    direction and the dwell baseline paths."""
    direction = place_baseline(1)
    save_camera_settings(tmp_path, 1)
    dwell = build_switches_dwell(place_baseline)
    add_record(records, 1, "long-stay-072.jsonl")
    return {"direction": direction, "dwell": dwell}


def switch(tmp_path, camera, **detectors):
    """Save the camera's settings with these switches, such as direction=False,
    replacing the file in one step."""
    path = settings_file(tmp_path, camera)
    settings = json.loads(path.read_text()) | {
        f"{name}_enabled": value for name, value in detectors.items()
    }
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(json.dumps(settings, indent=2) + "\n")
    os.replace(tmp, path)


def published(out, detector):
    """The events a detector has published, none before its file exists."""
    path = out / DETECTOR_FILES[detector]
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def published_tracks(out, detector):
    return [event["object_track_id"] for event in published(out, detector)]


def reference_run(run_cameras, monkeypatch, tmp_path):
    """Publish with the current settings into <tmp_path>/reference, from a copy
    of BASELINE_DIR, so the run under test has no history of it. Returns the
    output folder."""
    copy = tmp_path / "reference-baselines"
    shutil.copytree(tmp_path / "baselines", copy)
    monkeypatch.setenv("BASELINE_DIR", str(copy))
    code, message = run_cameras(out=tmp_path / "reference")
    assert code == 0, message
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    return tmp_path / "reference"


@pytest.mark.issue(349)
def test_45_1_long_stays_are_flagged_by_dwell_and_direction_tracks_by_direction(
    listed, place_baseline, run_cameras, records, tmp_path
):
    listed(1)
    switches_camera(place_baseline, records, tmp_path)
    for name in (*FLAGGED["direction"], *FLAGGED["dwell"]):
        add_record(records, 1, name)

    code, message = run_cameras()

    assert code == 0, message
    out = tmp_path / "derived"
    for detector, tracks in initial_tracks().items():
        assert published_tracks(out, detector) == [
            *tracks,
            *map(flagged_track, FLAGGED[detector]),
        ]


@pytest.mark.issue(349)
@pytest.mark.parametrize("off", ["direction", "dwell"])
def test_45_2_a_detector_switched_off_adds_no_events_and_the_other_keeps_scoring(
    listed, place_baseline, run_cameras, records, monkeypatch, tmp_path, off
):
    listed(1)
    switches_camera(place_baseline, records, tmp_path)
    for detector in FLAGGED:
        add_record(records, 1, FLAGGED[detector][0])
    reference = reference_run(run_cameras, monkeypatch, tmp_path)
    switch(tmp_path, 1, **{off: False})

    code, message = run_cameras()

    assert code == 0, message
    out, on = tmp_path / "derived", OTHER[off]
    assert published(reference, off)  # with the switch on, it flags tracks
    assert published(out, off) == []
    assert published(reference, on)
    assert (out / DETECTOR_FILES[on]).read_bytes() == (
        reference / DETECTOR_FILES[on]
    ).read_bytes()


@pytest.mark.issue(349)
def test_45_3_both_switched_off_add_no_events_and_the_cursor_moves_on(
    listed, place_baseline, run_cameras, records, tmp_path
):
    listed(1)
    switches_camera(place_baseline, records, tmp_path)
    for detector in FLAGGED:
        add_record(records, 1, FLAGGED[detector][0])
    switch(tmp_path, 1, direction=False, dwell=False)
    out = tmp_path / "derived"

    code, message = run_cameras()

    assert code == 0, message
    assert published(out, "direction") == []
    assert published(out, "dwell") == []

    # switched on while stopped: only the records after the cursor are scored
    switch(tmp_path, 1, direction=True, dwell=True)
    for detector in FLAGGED:
        add_record(records, 1, FLAGGED[detector][1])
    code, message = run_cameras()

    assert code == 0, message
    for detector in FLAGGED:
        assert published_tracks(out, detector) == [flagged_track(FLAGGED[detector][1])]


@pytest.mark.issue(349)
@pytest.mark.parametrize("off", ["direction", "dwell"])
def test_45_4_switch_saved_while_running_applies_from_the_next_record(
    listed, place_baseline, records, tmp_path, off
):
    listed(1)
    switches_camera(place_baseline, records, tmp_path)
    initial = initial_tracks()
    out, on = tmp_path / "derived", OTHER[off]

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(
            running,
            lambda: all(published_tracks(out, d) == initial[d] for d in initial),
            10,
        )
        before = (out / DETECTOR_FILES[off]).read_bytes()
        switch(tmp_path, 1, **{off: False})
        time.sleep(OBSERVE_S)
        add_record(records, 1, FLAGGED[off][0])
        # read after the record above, so that one has been read too
        add_record(records, 1, FLAGGED[on][0])
        assert wait_for(running, lambda: len(published(out, on)) == 2, 2.0)
        # read in a later step, so every file of the step before is published
        add_record(records, 1, FLAGGED[on][1])
        assert wait_for(running, lambda: len(published(out, on)) == 3, 2.0)
        assert running.poll() is None  # the same process, never restarted
    finally:
        stop(running)

    assert published_tracks(out, on) == [
        *initial[on],
        *map(flagged_track, FLAGGED[on]),
    ]
    # nothing added, and the line published before the save keeps its bytes
    assert (out / DETECTOR_FILES[off]).read_bytes() == before


@pytest.mark.issue(349)
@pytest.mark.parametrize("off", ["direction", "dwell"])
def test_45_5_track_read_while_off_gets_no_event_after_switching_on(
    listed, place_baseline, records, tmp_path, off
):
    listed(1)
    switches_camera(place_baseline, records, tmp_path)
    initial = initial_tracks()
    out, on = tmp_path / "derived", OTHER[off]

    running = follow_cameras(records, tmp_path)
    try:
        assert wait_for(
            running,
            lambda: all(published_tracks(out, d) == initial[d] for d in initial),
            10,
        )
        switch(tmp_path, 1, **{off: False})
        time.sleep(OBSERVE_S)
        add_record(records, 1, FLAGGED[off][0])
        add_record(records, 1, FLAGGED[on][0])
        assert wait_for(running, lambda: len(published(out, on)) == 2, 2.0)
        switch(tmp_path, 1, **{off: True})
        time.sleep(OBSERVE_S)
        add_record(records, 1, FLAGGED[off][1])
        assert wait_for(running, lambda: len(published(out, off)) == 2, 2.0)
    finally:
        stop(running)

    assert published_tracks(out, off) == [
        *initial[off],
        flagged_track(FLAGGED[off][1]),
    ]


@pytest.mark.issue(349)
@pytest.mark.parametrize("detector", ["direction", "dwell"])
def test_45_6_switching_off_and_on_keeps_the_config_version(
    listed, place_baseline, run_cameras, records, tmp_path, detector
):
    from company1.statistics.settings import (
        dwell_config_version,
        load_statistics_settings,
    )

    listed(1)
    switches_camera(place_baseline, records, tmp_path)
    out = tmp_path / "derived"
    code, message = run_cameras()
    assert code == 0, message

    switch(tmp_path, 1, **{detector: False})
    add_record(records, 1, FLAGGED[detector][0])
    code, message = run_cameras()
    assert code == 0, message
    switch(tmp_path, 1, **{detector: True})
    add_record(records, 1, FLAGGED[detector][1])
    code, message = run_cameras()

    assert code == 0, message
    events = published(out, detector)
    assert [event["object_track_id"] for event in events] == [
        *initial_tracks()[detector],
        flagged_track(FLAGGED[detector][1]),
    ]
    # the switches are in neither version (FR-090)
    settings = settings_file(tmp_path, 1)
    version = (
        saved_version(tmp_path, 1)
        if detector == "direction"
        else dwell_config_version(load_statistics_settings(settings))
    )
    assert [event["config_version"] for event in events] == [version, version]


def remove_baseline(paths, off, place_baseline):
    paths[off].unlink()
    manifest_path(paths[off]).unlink()


def insufficient_baseline(paths, off, place_baseline):
    # hour 08 alone: 30 tracks, below n_min 50
    if off == "direction":
        place_baseline(1, **SMALL_BASELINE)
    else:
        build_switches_dwell(place_baseline, end=switches()["dwell_insufficient_to"])


def broken_baseline(paths, off, place_baseline):
    break_checksum(paths[off])


@pytest.mark.issue(349)
@pytest.mark.parametrize("off", ["direction", "dwell"])
@pytest.mark.parametrize(
    "breaking",
    [
        pytest.param(remove_baseline, id="missing"),
        pytest.param(insufficient_baseline, id="insufficient"),
        pytest.param(broken_baseline, id="broken"),
    ],
)
def test_45_7_a_detector_switched_off_needs_no_baseline_and_logs_no_warning(
    listed,
    place_baseline,
    run_cameras,
    records,
    monkeypatch,
    caplog,
    tmp_path,
    off,
    breaking,
):
    listed(1)
    paths = switches_camera(place_baseline, records, tmp_path)
    reference = reference_run(run_cameras, monkeypatch, tmp_path)
    switch(tmp_path, 1, **{off: False})
    breaking(paths, off, place_baseline)

    code, message = run_cameras()

    assert code == 0, message
    out, on = tmp_path / "derived", OTHER[off]
    assert published(out, off) == []
    assert published(reference, on)
    assert (out / DETECTOR_FILES[on]).read_bytes() == (
        reference / DETECTOR_FILES[on]
    ).read_bytes()
    assert not logged(caplog, "WARNING", 1), caplog.text
    assert not logged(caplog, "ERROR", 1), caplog.text


@pytest.mark.issue(349)
def test_45_8_a_switch_for_one_camera_leaves_the_other_cameras_events(
    listed, place_baseline, run_cameras, records, monkeypatch, tmp_path
):
    listed(1, 2)
    switches_camera(place_baseline, records, tmp_path)
    place_baseline(2)
    save_camera_settings(tmp_path, 2)
    add_record(records, 2, "new-record-camera-2.jsonl")
    reference = reference_run(run_cameras, monkeypatch, tmp_path)
    switch(tmp_path, 1, direction=False)

    code, message = run_cameras()

    assert code == 0, message
    out = tmp_path / "derived"

    def camera_2_lines(folder):
        return [
            line
            for line in (folder / SNAPSHOT).read_text().splitlines()
            if json.loads(line)["camera_id"] == 2
        ]

    assert len(camera_2_lines(reference)) == 2
    assert camera_2_lines(out) == camera_2_lines(reference)
    assert 1 not in events_by_camera(out)
    assert published_tracks(out, "dwell") == initial_tracks()["dwell"]


# #418 CT3-FR053-02 Reproducible Long dwell demo baseline (test issue #419).
# Written before development: 45-37 to 45-42 are xfail until #418 delivers
# tests/data/simulations_data/ct3/long-dwell-demo/ (generate.py with
# generate(output), records/, live/ and settings/1.json) to the spec in
# expected_results/ct3/long-dwell-demo.json; 45-33 to 45-36 check the data
# itself. The demo is installed in the issue's isolated layout under tmp_path:
# BASELINE_DIR is data/demo-long-dwell/baselines and the run writes to
# data/demo-long-dwell/derived. Settings are saved through the API's
# ConfigurationStore.save with type statistics. The baseline ID is never fixed
# in advance: events must carry the ID of the baseline the test builds. A live stay is
# appended to the latest evaluation file, as a new track from the camera.

DEMO_EXPECTED = ROOT / "tests/data/expected_results/ct3/long-dwell-demo.json"
DIRECTION_DEMO = ROOT / "tests/data/simulations_data/ct3/right-to-left-demo"


def demo():
    return json.loads(DEMO_EXPECTED.read_text())


def demo_hours():
    """The storage hours of the training range [from, to)."""
    from datetime import datetime, timedelta

    training = demo()["training"]
    first, last = (
        datetime.strptime(training[key], "%Y-%m-%dT%H") for key in ("from", "to")
    )
    return [
        (first + timedelta(hours=n)).strftime("%Y-%m-%dT%H")
        for n in range((last - first) // timedelta(hours=1))
    ]


def demo_probe_records():
    """The record of each probe of the spec by name, found by start time."""
    from datetime import datetime

    data, found = demo(), {}
    for probe in data["probes"]:
        start = datetime.fromisoformat(probe["local_start"])
        lines = (ROOT / data["fixture"] / probe["file"]).read_text().splitlines()
        (found[probe["name"]],) = [
            record
            for record in map(json.loads, lines)
            if datetime.fromisoformat(record["payload"]["start_time"]) == start
        ]
    return found


def demo_track(name):
    return demo_probe_records()[name]["payload"]["track_id"]


def demo_flagged():
    """The evaluation probes flagged at the demo threshold, in arrival order."""
    data = demo()
    threshold = str(data["settings"]["dwell_percentile"])
    return [
        probe
        for probe in data["probes"]
        if probe["file"].startswith("records/") and probe["event"][threshold]
    ]


def build_demo(statistical, records, out):
    """Build the demo's dwell baseline with the #297 command."""
    data = demo()
    out.parent.mkdir(parents=True, exist_ok=True)
    with build_settings(data["camera_id"], ROOT / data["settings_file"]):
        code, message = statistical(
            "baseline",
            "--records", records,
            "--camera", data["camera_id"],
            "--from", data["training"]["from"],
            "--to", data["training"]["to"],
            "--dataset", data["dataset_id"],
            "--out", out,
            "--event-type", "long_dwell",
        )  # fmt: skip
    assert code == 0, message
    return out


def install_demo(statistical, monkeypatch, tmp_path):
    """A copy of the demo records, the demo settings saved for camera 1 and
    the dwell baseline built into <tmp_path>/data/demo-long-dwell/baselines/1/.
    Returns the records and the baseline path."""
    data = demo()
    records = tmp_path / "records"
    shutil.copytree(ROOT / data["fixture"] / "records", records)
    settings_file(tmp_path, 1).parent.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / data["settings_file"], settings_file(tmp_path, 1))
    baseline = tmp_path / data["paths"]["baseline"]
    monkeypatch.setenv("BASELINE_DIR", str(baseline.parents[1]))
    return records, build_demo(statistical, records, baseline)


def run_demo(statistical, records, out):
    return statistical("run", "--records", records, "--out", out, "--once")


def follow_demo(records, out):
    command = [sys.executable, "-m", "company1.derivation.statistical", "run"]
    return subprocess.Popen(command + ["--records", str(records), "--out", str(out)])


def add_demo_stay(records, name):
    """Append a live stay of the spec to the latest evaluation file."""
    data = demo()
    (probe,) = [probe for probe in data["probes"] if probe["name"] == name]
    append(
        camera_tracks(records, data["camera_id"]) / data["latest_file"],
        (ROOT / data["fixture"] / probe["file"]).read_text(),
    )


def save_demo(**changes):
    """Save camera 1's settings with these changes, as the API does."""
    from company1.rules.config import ConfigurationStore

    store = ConfigurationStore()
    return store.save(1, "statistics", store.get(1, "statistics") | changes)


def stay_text(value):
    """A number of seconds as a reason writes it: 10 s or 10.0 s, 3.5 s."""
    text = f"{float(value):g}"
    zeros = "" if "." in text else r"(\.0+)?"
    return re.compile(rf"(?<![\d.]){re.escape(text)}{zeros} s\b")


@pytest.mark.issue(418)
def test_45_37_demo_baseline_and_manifest_hold_the_2400_training_stays(
    statistical, monkeypatch, tmp_path
):
    data, training = demo(), demo()["training"]
    records, path = install_demo(statistical, monkeypatch, tmp_path)
    folder = camera_tracks(records, data["camera_id"])
    training_ids = [
        json.loads(line)["record_id"]
        for hour in demo_hours()
        for line in (folder / f"{hour}.jsonl").read_text().splitlines()
    ]

    baseline = json.loads(path.read_text())
    manifest = json.loads(manifest_path(path).read_text())

    assert path == tmp_path / data["paths"]["baseline"]
    assert manifest_path(path) == tmp_path / data["paths"]["manifest"]
    assert manifest["baseline_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert (manifest["camera_id"], manifest["dataset_id"]) == (1, data["dataset_id"])
    assert manifest["hours"] == demo_hours()
    assert sorted(manifest["record_ids"]) == sorted(training_ids)
    assert len(set(manifest["record_ids"])) == training["n"]
    assert manifest["parameters"]["timezone"] == data["timezone"]
    assert (baseline["camera_id"], baseline["dataset_id"]) == (1, data["dataset_id"])
    assert baseline["timezone"] == data["timezone"]
    assert baseline["n"] == training["n"]
    assert baseline["counts"] == [training["per_local_hour"]] * 24
    assert re.fullmatch(r"[0-9a-f]{16}", baseline["id"])


@pytest.mark.issue(418)
def test_45_38_demo_run_flags_only_the_10_s_stays_and_explains_them(
    statistical, monkeypatch, tmp_path
):
    data = demo()
    records, path = install_demo(statistical, monkeypatch, tmp_path)
    out = tmp_path / data["paths"]["derived"]
    probes = demo_probe_records()
    flagged = demo_flagged()

    code, message = run_demo(statistical, records, out)

    assert code == 0, message
    events = published(out, "dwell")
    # the 10 s stays only, never the 3.5 s and 5.85 s ones or a training stay
    assert [event["object_track_id"] for event in events] == [
        demo_track(probe["name"]) for probe in flagged
    ]
    assert published(out, "direction") == []
    baseline_id = json.loads(path.read_text())["id"]
    for event, probe in zip(events, flagged):
        record, anomaly = probes[probe["name"]], event["anomaly"]
        assert event["camera_id"] == data["camera_id"]
        assert (event["event_type"], event["detector"]) == ("long_dwell", "statistical")
        assert event["event_time"] == record["payload"]["end_time"]
        assert event["attributes"]["duration_s"] == probe["duration_s"]
        assert anomaly["value"] == probe["duration_s"]
        assert anomaly["percentile_rank"] == pytest.approx(probe["percentile_rank"])
        assert anomaly["threshold"] == data["settings"]["dwell_percentile"]
        assert anomaly["baseline_id"] == baseline_id
        assert anomaly["baseline_sample_count"] == data["pooled_sample_count"]
        assert anomaly["hours_pooled"] == probe["hours_pooled"]
        assert anomaly["typical_duration_s"] == pytest.approx(
            data["typical_duration_s"]
        )
        assert anomaly["fallback_applied"] is data["fallback_applied"]
        reason = anomaly["reason"]
        first, last = probe["hours_pooled"][0], probe["hours_pooled"][-1]
        assert stay_text(probe["duration_s"]).search(reason), reason
        # the typical stay is shown to one decimal, as for #297
        assert stay_text(round(data["typical_duration_s"], 1)).search(reason), reason
        assert f"{first:02d}:00" in reason, reason
        assert f"{(last + 1) % 24:02d}:00" in reason, reason


@pytest.mark.issue(418)
def test_45_39_demo_rerun_and_rebuild_give_the_same_bytes(
    statistical, monkeypatch, tmp_path
):
    data = demo()
    records, path = install_demo(statistical, monkeypatch, tmp_path)
    out = tmp_path / data["paths"]["derived"]
    code, message = run_demo(statistical, records, out)
    assert code == 0, message
    first = (out / LONG_DWELL).read_bytes()

    code, message = run_demo(statistical, records, out)

    assert code == 0, message
    assert (out / LONG_DWELL).read_bytes() == first
    assert len(first.splitlines()) == len(demo_flagged())
    # regenerated and built in a second clean folder
    clean = tmp_path / "clean"
    generate = runpy.run_path(str(ROOT / data["fixture"] / "generate.py"))["generate"]
    generate(clean / "fixture")
    rebuilt = build_demo(
        statistical, clean / "fixture/records", clean / data["paths"]["baseline"]
    )
    assert rebuilt.read_bytes() == path.read_bytes()
    assert manifest_path(rebuilt).read_bytes() == manifest_path(path).read_bytes()


@pytest.mark.issue(418)
def test_45_40_lower_demo_threshold_flags_only_a_later_5_85_s_stay(
    statistical, monkeypatch, tmp_path
):
    data = demo()
    records, path = install_demo(statistical, monkeypatch, tmp_path)
    out = tmp_path / data["paths"]["derived"]
    initial = [demo_track(probe["name"]) for probe in demo_flagged()]
    built = path.read_bytes()

    running = follow_demo(records, out)
    try:
        assert wait_for(running, lambda: published_tracks(out, "dwell") == initial, 10)
        before = (out / LONG_DWELL).read_bytes()
        save_demo(dwell_percentile=data["live_threshold"])
        time.sleep(OBSERVE_S)
        add_demo_stay(records, "live-5_85s")
        assert wait_for(running, lambda: len(published(out, "dwell")) == 3, 2.0)
        assert running.poll() is None  # the same process, never restarted
    finally:
        stop(running)

    events = published(out, "dwell")
    assert [event["object_track_id"] for event in events] == [
        *initial,
        demo_track("live-5_85s"),
    ]
    # the 5.85 s stays read before the save stay unflagged
    for name in ("day-5_85s", "midnight-5_85s"):
        assert demo_track(name) not in published_tracks(out, "dwell")
    assert (out / LONG_DWELL).read_bytes().startswith(before)
    anomaly = events[-1]["anomaly"]
    assert anomaly["value"] == 5.85
    assert anomaly["percentile_rank"] == pytest.approx(0.975)
    assert anomaly["threshold"] == data["live_threshold"]
    assert {event["anomaly"]["baseline_id"] for event in events} == {
        json.loads(built)["id"]
    }
    assert path.read_bytes() == built


@pytest.mark.issue(418)
def test_45_41_demo_stay_read_while_dwell_is_off_stays_unflagged(
    statistical, monkeypatch, tmp_path
):
    data = demo()
    records, _ = install_demo(statistical, monkeypatch, tmp_path)
    out = tmp_path / data["paths"]["derived"]
    initial = [demo_track(probe["name"]) for probe in demo_flagged()]

    running = follow_demo(records, out)
    try:
        assert wait_for(running, lambda: published_tracks(out, "dwell") == initial, 10)
        save_demo(dwell_enabled=False)
        time.sleep(OBSERVE_S)
        add_demo_stay(records, "live-10s-while-off")
        # read while off: the run polls every 0.1 s
        time.sleep(OBSERVE_S)
        save_demo(dwell_enabled=True)
        time.sleep(OBSERVE_S)
        add_demo_stay(records, "live-10s-after-on")
        assert wait_for(running, lambda: len(published(out, "dwell")) == 3, 2.0)
        assert running.poll() is None
    finally:
        stop(running)

    assert published_tracks(out, "dwell") == [
        *initial,
        demo_track("live-10s-after-on"),
    ]


@pytest.mark.issue(418)
def test_45_42_combined_demo_keeps_the_direction_baseline_and_config_version(
    statistical, monkeypatch, tmp_path
):
    from company1.rules.config import ConfigurationStore
    from company1.statistics.settings import (
        config_version,
        load_statistics_settings,
    )

    data = demo()
    direction = json.loads((ROOT / data["direction_demo"]).read_text())
    folder = (tmp_path / data["paths"]["baseline"]).parent
    folder.mkdir(parents=True)
    monkeypatch.setenv("BASELINE_DIR", str(folder.parent))
    direction_records = tmp_path / "direction-records"
    shutil.copytree(DIRECTION_DEMO / "records", direction_records)
    with build_settings(1, DIRECTION_DEMO / "settings/1.json"):
        code, message = statistical(
            "baseline",
            "--records", direction_records,
            "--camera", 1,
            "--from", direction["from"],
            "--to", direction["to"],
            "--dataset", direction["dataset_id"],
            "--out", folder / "direction.json",
        )  # fmt: skip
    assert code == 0, message
    pair = [folder / "direction.json", manifest_path(folder / "direction.json")]
    installed = [path.read_bytes() for path in pair]

    # the dwell pair is installed beside the direction pair
    dwell_records = tmp_path / "records"
    shutil.copytree(ROOT / data["fixture"] / "records", dwell_records)
    build_demo(statistical, dwell_records, folder / DWELL_BASELINE)

    assert [path.read_bytes() for path in pair] == installed
    # one settings file for both: #200's with dwell on is the demo's with
    # direction on, learning off
    direction_settings = json.loads((DIRECTION_DEMO / "settings/1.json").read_text())
    combined = direction_settings | {"dwell_enabled": True}
    assert combined == data["settings"] | {"direction_enabled": True}
    assert combined["learning_enabled"] is False

    store, versions, snapshots = ConfigurationStore(), [], []
    for name, settings in (("dwell-off", direction_settings), ("dwell-on", combined)):
        # each run keeps its own history, as after a fresh install
        history = tmp_path / f"baselines-{name}"
        shutil.copytree(folder.parent, history)
        monkeypatch.setenv("BASELINE_DIR", str(history))
        store.save(1, "statistics", settings)
        versions.append(
            config_version(load_statistics_settings(store.path(1, "statistics")))
        )
        code, message = run_demo(statistical, direction_records, tmp_path / name)
        assert code == 0, message
        snapshots.append((tmp_path / name / SNAPSHOT).read_bytes())
        events = published(tmp_path / name, "direction")
        assert [event["object_track_id"] for event in events] == [
            direction["left_to_right"]["track_id"]
        ]
        assert {event["config_version"] for event in events} == {versions[-1]}

    assert versions[0] == versions[1]
    assert snapshots[0] == snapshots[1]
    assert [path.read_bytes() for path in pair] == installed


# #421 CT3-FR053-03 Camera 2 direction and Long dwell demo baselines (test
# issue #423). Written before development: 45-46 to 45-50 are xfail until both
# demo fixtures hold camera 2's records, live stays and settings at the paths
# of expected_results/ct3/camera-2-demos.json (45-44 and 45-45 check the data
# itself). Each camera's pairs are built with the #177/#297 command from its
# own demo records into <BASELINE_DIR>/<camera>/, and the run lists
# config/camera_1.json and config/camera_2.json. The combined run reads only
# the evaluation files: the run leaves out the training records of each
# detector's own baseline only, so the direction training tracks would
# otherwise be Long dwell events. A probe is found in each camera's files by
# the start time of camera 1's record, since track ids may repeat between the
# cameras. Baseline ids are never fixed in advance.

TWO_CAMERAS = ROOT / "tests/data/expected_results/ct3/camera-2-demos.json"


def two_cameras():
    return json.loads(TWO_CAMERAS.read_text())


def demo_of(name):
    """The fixture folder and spec of a demo of camera-2-demos.json."""
    data = two_cameras()["demos"][name]
    return ROOT / data["fixture"], json.loads((ROOT / data["spec"]).read_text())


def lines_of(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def camera_path(relative, camera):
    """A camera 1 records or live file of a demo, at the camera's own path."""
    paths = two_cameras()["paths"]
    for kind in ("records", "live"):
        if Path(relative).parent == Path(paths["1"][kind]):
            return Path(paths[str(camera)][kind]) / Path(relative).name
    raise ValueError(relative)


def camera_records(records, camera):
    """The camera's track folder in a records folder."""
    paths = two_cameras()["paths"][str(camera)]
    return records / Path(paths["records"]).relative_to("records")


def demo_probe(probe, camera):
    """The file and record of a '<demo>:<name>' probe in the camera's files."""
    name, key = probe.split(":")
    fixture, spec = demo_of(name)
    if name == "direction":
        file = Path(two_cameras()["paths"]["1"]["records"]) / spec["evaluation_file"]
        (first,) = [
            record
            for record in lines_of(fixture / file)
            if record["payload"]["track_id"] == spec[key]["track_id"]
        ]
    else:
        from datetime import datetime

        (want,) = [probe for probe in spec["probes"] if probe["name"] == key]
        file = Path(want["file"])
        start = datetime.fromisoformat(want["local_start"])
        (first,) = [
            record
            for record in lines_of(fixture / file)
            if datetime.fromisoformat(record["payload"]["start_time"]) == start
        ]
    own = camera_path(file, camera)
    (record,) = [
        record
        for record in lines_of(fixture / own)
        if record["payload"]["start_time"] == first["payload"]["start_time"]
    ]
    return fixture / own, record


def probe_track(probe, camera):
    return demo_probe(probe, camera)[1]["payload"]["track_id"]


def list_demo_cameras(monkeypatch):
    configs = two_cameras()["camera_config"]
    monkeypatch.setenv("CAMERA_CONFIG", ",".join(str(ROOT / c) for c in configs))


def build_demo_pair(statistical, name, camera, tmp_path):
    """Build a camera's pair of a demo from the demo's records into
    <tmp_path>/baselines/<camera>/, the BASELINE_DIR, with the camera's demo
    settings. Returns the baseline path."""
    data = two_cameras()
    demo_data = data["demos"][name]
    fixture, spec = demo_of(name)
    period = spec if name == "direction" else spec["training"]
    out = tmp_path / "baselines" / str(camera) / demo_data["baseline"]
    out.parent.mkdir(parents=True, exist_ok=True)
    dwell = ["--event-type", "long_dwell"] if name == "dwell" else []
    with build_settings(camera, fixture / data["paths"][str(camera)]["settings"]):
        code, message = statistical(
            "baseline",
            "--records", fixture / "records",
            "--camera", camera,
            "--from", period["from"],
            "--to", period["to"],
            "--dataset", demo_data["dataset_ids"][str(camera)],
            "--out", out,
            *dwell,
        )  # fmt: skip
    assert code == 0, message
    return out


def install_combined(statistical, monkeypatch, tmp_path):
    """Both pairs for each camera, both detectors switched on in each camera's
    saved settings, and a records folder holding only the evaluation files of
    both demos. Returns the records folder and the baseline ids by
    (camera, demo)."""
    from company1.rules.config import ConfigurationStore

    data, store = two_cameras(), ConfigurationStore()
    list_demo_cameras(monkeypatch)
    records, ids = tmp_path / "records", {}
    for camera in data["cameras"]:
        paths = data["paths"][str(camera)]
        folder = camera_records(records, camera)
        folder.mkdir(parents=True)
        for name in data["demos"]:
            fixture, _ = demo_of(name)
            path = build_demo_pair(statistical, name, camera, tmp_path)
            ids[camera, name] = json.loads(path.read_text())["id"]
            for file in data["combined"]["evaluation_files"]:
                if (fixture / paths["records"] / file).is_file():
                    shutil.copyfile(fixture / paths["records"] / file, folder / file)
        assert sorted(p.name for p in folder.iterdir()) == sorted(
            data["combined"]["evaluation_files"]
        )
        direction_fixture, _ = demo_of("direction")
        settings = json.loads((direction_fixture / paths["settings"]).read_text())
        store.save(camera, "statistics", settings | {"dwell_enabled": True})
    return records, ids


@pytest.mark.issue(421)
def test_45_46_each_camera_builds_and_validates_its_own_demo_pairs(
    statistical, tmp_path
):
    from company1.statistics.baseline import (
        checked_baseline,
        checked_dwell_baseline,
        checked_manifest,
    )
    from company1.statistics.settings import load_statistics_settings

    data = two_cameras()
    built_ids = []
    for camera in data["cameras"]:
        paths = data["paths"][str(camera)]
        for name, check in (
            ("direction", checked_baseline),
            ("dwell", checked_dwell_baseline),
        ):
            fixture, spec = demo_of(name)
            training_files = (
                [spec["training_file"]]
                if name == "direction"
                else [f"{hour}.jsonl" for hour in demo_hours()]
            )
            training_ids = {
                record["record_id"]
                for file in training_files
                for record in lines_of(fixture / paths["records"] / file)
            }
            path = build_demo_pair(statistical, name, camera, tmp_path)
            config = load_statistics_settings(fixture / paths["settings"])

            built, training = check(path, camera, config)
            manifest = checked_manifest(path)
            saved = json.loads(path.read_text())

            dataset = data["demos"][name]["dataset_ids"][str(camera)]
            assert path.parent == tmp_path / "baselines" / str(camera)
            assert (saved["camera_id"], saved["dataset_id"]) == (camera, dataset)
            assert (manifest["camera_id"], manifest["dataset_id"]) == (camera, dataset)
            assert training == set(manifest["record_ids"]) == training_ids
            if name == "direction":
                assert len(training) == built.n == spec["n"] >= config.n_min
                assert (built.k, built.counts) == (spec["k"], spec["counts"])
                assert config.n_min == spec["n_min"]
                assert manifest["hours"] == [spec["from"]]
            else:
                per_hour = spec["training"]["per_local_hour"]
                assert len(training) == built.n == spec["training"]["n"]
                assert built.counts == [per_hour] * 24
                assert built.timezone == spec["timezone"] == config.timezone
                assert manifest["parameters"]["timezone"] == spec["timezone"]
                assert manifest["hours"] == demo_hours()
            built_ids.append(built.id)

    assert len(set(built_ids)) == len(built_ids) == 4


@pytest.mark.issue(421)
@pytest.mark.parametrize("name", ["direction", "dwell"])
def test_45_47_camera_1_demo_pair_is_rejected_for_camera_2(name, statistical, tmp_path):
    from company1.statistics.baseline import checked_baseline, checked_dwell_baseline
    from company1.statistics.settings import load_statistics_settings

    fixture, _ = demo_of(name)
    path = build_demo_pair(statistical, name, 1, tmp_path)
    config = load_statistics_settings(fixture / two_cameras()["paths"]["2"]["settings"])
    check = checked_baseline if name == "direction" else checked_dwell_baseline

    check(path, 1, config)
    with pytest.raises(SystemExit, match=r"does not fit this run: camera$"):
        check(path, 2, config)


@pytest.mark.issue(421)
@pytest.mark.parametrize("name", ["direction", "dwell"])
def test_45_48_isolated_demo_flags_the_same_probes_for_both_cameras(
    name, statistical, monkeypatch, tmp_path
):
    data = two_cameras()
    demo_data = data["demos"][name]
    fixture, spec = demo_of(name)
    list_demo_cameras(monkeypatch)
    ids = {}
    for camera in data["cameras"]:
        ids[camera] = json.loads(
            build_demo_pair(statistical, name, camera, tmp_path).read_text()
        )["id"]
        settings_file(tmp_path, camera).parent.mkdir(exist_ok=True)
        shutil.copyfile(
            fixture / data["paths"][str(camera)]["settings"],
            settings_file(tmp_path, camera),
        )
    out = tmp_path / "derived"

    code, message = run_demo(statistical, fixture / "records", out)

    assert code == 0, message
    assert published(out, OTHER[demo_data["detector"]]) == []
    events = published(out, demo_data["detector"])
    assert sorted({event["camera_id"] for event in events}) == data["cameras"]
    for camera in data["cameras"]:
        found = [event for event in events if event["camera_id"] == camera]
        assert [event["object_track_id"] for event in found] == [
            probe_track(probe, camera) for probe in demo_data["isolated_events"]
        ], camera
        for event in found:
            anomaly = event["anomaly"]
            assert event["event_type"] == demo_data["event_type"]
            assert event["detector"] == "statistical"
            assert anomaly["baseline_id"] == ids[camera]
            if name == "direction":
                assert anomaly["score"] == spec["left_to_right"]["probability"]
                assert anomaly["value"] == spec["left_to_right"]["heading"]
            else:
                assert anomaly["value"] == event["attributes"]["duration_s"] == 10.0
                assert anomaly["percentile_rank"] == pytest.approx(1.0)
                assert anomaly["baseline_sample_count"] == spec["pooled_sample_count"]
                assert anomaly["threshold"] == spec["settings"]["dwell_percentile"]


@pytest.mark.issue(421)
def test_45_49_combined_demo_scores_both_cameras_with_their_own_baselines(
    statistical, monkeypatch, tmp_path
):
    data = two_cameras()
    combined = data["combined"]
    records, ids = install_combined(statistical, monkeypatch, tmp_path)
    out = tmp_path / "derived"

    code, message = run_demo(statistical, records, out)

    assert code == 0, message
    files = [out / DETECTOR_FILES[name] for name in ("direction", "dwell")]
    first = [path.read_bytes() for path in files]
    expected_events = {
        "direction": combined["wrong_direction"],
        "dwell": combined["long_dwell"],
    }
    for camera in data["cameras"]:
        for name, wanted in expected_events.items():
            found = [e for e in published(out, name) if e["camera_id"] == camera]
            assert [event["object_track_id"] for event in found] == [
                probe_track(want["probe"], camera) for want in wanted
            ], (camera, name)
            for event, want in zip(found, wanted):
                anomaly = event["anomaly"]
                assert event["event_type"] == data["demos"][name]["event_type"]
                assert anomaly["baseline_id"] == ids[camera, name]
                if name == "direction":
                    assert anomaly["score"] == want["probability"]
                else:
                    assert anomaly["value"] == want["duration_s"]
                    assert anomaly["percentile_rank"] == pytest.approx(
                        want["percentile_rank"]
                    )
                    assert (
                        anomaly["baseline_sample_count"]
                        == (combined["pooled_sample_count"])
                    )
                    assert anomaly["threshold"] == combined["dwell_percentile"]
    events = published(out, "direction") + published(out, "dwell")
    per_camera = len(combined["wrong_direction"]) + len(combined["long_dwell"])
    assert len({event["event_id"] for event in events}) == len(events)
    assert len(events) == per_camera * len(data["cameras"])

    # a repeat run publishes the same bytes and no duplicate
    code, message = run_demo(statistical, records, out)

    assert code == 0, message
    assert [path.read_bytes() for path in files] == first


@pytest.mark.issue(421)
def test_45_50_lower_camera_2_threshold_flags_only_its_new_5_85_s_stay(
    statistical, monkeypatch, tmp_path
):
    from company1.rules.config import ConfigurationStore

    data = two_cameras()
    change = data["combined"]["change"]
    records, ids = install_combined(statistical, monkeypatch, tmp_path)
    out = tmp_path / "derived"
    code, message = run_demo(statistical, records, out)
    assert code == 0, message
    direction_before = (out / SNAPSHOT).read_bytes()
    dwell_before = (out / LONG_DWELL).read_bytes()
    store = ConfigurationStore()
    camera_1_settings = store.path(1, "statistics").read_bytes()
    camera = change["camera"]
    store.save(
        camera,
        "statistics",
        store.get(camera, "statistics")
        | {"dwell_percentile": change["dwell_percentile"]},
    )
    # the same new stay arrives at both cameras
    for each in data["cameras"]:
        live, _ = demo_probe(change["probe"], each)
        latest = camera_records(records, each) / data["combined"]["latest_file"]
        append(latest, live.read_text())

    code, message = run_demo(statistical, records, out)

    assert code == 0, message
    dwell_after = (out / LONG_DWELL).read_bytes()
    assert dwell_after.startswith(dwell_before)
    new = [json.loads(line) for line in dwell_after[len(dwell_before) :].splitlines()]
    assert [(event["camera_id"], event["object_track_id"]) for event in new] == [
        (camera, probe_track(change["probe"], camera))
    ]
    anomaly = new[0]["anomaly"]
    assert anomaly["value"] == 5.85
    assert anomaly["percentile_rank"] == pytest.approx(change["percentile_rank"])
    assert anomaly["threshold"] == change["dwell_percentile"]
    assert anomaly["baseline_id"] == ids[camera, "dwell"]
    assert (out / SNAPSHOT).read_bytes() == direction_before
    assert store.path(1, "statistics").read_bytes() == camera_1_settings


# #201 Run the statistical detector in the deployed app pod. The pod's run
# starts before any records arrive, as on staging. A camera's missing baseline
# is logged at start, not only at its first new record, and a detector that is
# switched off still logs nothing (FR-102).


@pytest.mark.issue(201)
def test_46_1_run_without_records_logs_a_missing_baseline_at_start(
    listed, run_cameras, caplog, tmp_path
):
    listed(1)
    save_camera_settings(tmp_path, 1)
    switch(tmp_path, 1, dwell=False)
    empty = tmp_path / "no-records"
    empty.mkdir()

    code, message = run_cameras(source=empty)

    assert code == 0, message
    direction = tmp_path / "baselines/1/direction.json"
    assert logged(caplog, "WARNING", 1) == [f"camera_id 1: no baseline: {direction}"]
    assert not logged(caplog, "ERROR", 1), caplog.text


# #524 CT3-FR096-03 Statistics on the configuration store (test issue #559).
# The run reads a camera's settings through the configuration store:
# <RULES_DIR>/default/<camera_id>/statistics.json, and the old
# <DETECTOR_CONFIG_DIR>/<camera_id>.json only while statistics.json is missing
# (Cleanup Tasks Tests 7 and 11). As in 42-22, statistics/1.json holds the
# direction values of baseline.json, and statistics/2.json has another k, so
# its baseline check fails if the old file is read instead.


@pytest.mark.issue(524)
def test_46_52_run_scores_with_statistics_json_in_the_cameras_folder(
    baseline, statistical, records, monkeypatch, tmp_path
):
    evaluation = expected()["evaluation"]
    direction_version = json.loads(VERSIONS.read_text())["files"]["1.json"][
        "direction_version"
    ]
    baseline()
    camera_folder = tmp_path / "rules/default/1"
    camera_folder.mkdir(parents=True)
    shutil.copyfile(STATISTICS / "1.json", camera_folder / "statistics.json")
    (tmp_path / "statistics").mkdir(exist_ok=True)
    shutil.copyfile(STATISTICS / "2.json", tmp_path / "statistics/1.json")
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))

    code, message = statistical(
        "run", *run_options(records, tmp_path, config=None), "--once"
    )

    assert code == 0, message
    events = snapshot(tmp_path / "derived")
    assert [event["object_track_id"] for event in events] == evaluation["track_ids"]
    assert {event["config_version"] for event in events} == {direction_version}


# #1091 QAT-FR348-01 Link Long dwell to frame tracks (test issue #1119). The
# statistical Long dwell event carries the completed track's frame-track IDs in
# attributes.frame_track_ids, so the store can link rule and statistical
# detections (FR-348, US-043). The linked probe is the brief's t1 with two
# frame-track IDs (frame-track-links README). The order of the IDs is not
# fixed, nor what a track without frame tracks publishes. 48-CT1-22 already
# passes: adding the IDs must not change the event's identity.

LINKED = ROOT / "tests/data/simulations_data/ct3/frame-track-links"
LINKED_PROBE = LINKED / "long-dwell-t1-linked.jsonl"


def linked_dwell_event(place_baseline, run_once, tmp_path, folder, probe):
    """The one published Long dwell event of camera 1 with this probe."""
    base = tmp_path / folder
    base.mkdir()
    source = base / "dwell"
    shutil.copytree(DWELL / "records", source)
    for line in probe.read_text().splitlines():
        record = json.loads(line)
        hour_file = record["published_at"][:13] + ".jsonl"
        append(camera_tracks(source, record["camera_id"]) / hour_file, line + "\n")
    dwell = cameras()["long_dwell"]
    direction = place_baseline(
        1,
        config=dwell["settings"],
        source=source,
        start=dwell["from"],
        end=dwell["to"],
    )
    build_dwell(place_baseline, source)
    settings_file(tmp_path, 1).parent.mkdir(exist_ok=True)
    shutil.copyfile(CONFIG / dwell["settings"], settings_file(tmp_path, 1))

    code, message = run_once(
        config=None, records=source, baseline=direction, out=base / "derived"
    )

    assert code == 0, message
    (event,) = published_dwell(base / "derived")
    return event


@pytest.mark.issue(1091)
def test_48_ct1_21_long_dwell_publishes_both_frame_track_ids(
    place_baseline, run_once, tmp_path
):
    (record,) = [json.loads(line) for line in LINKED_PROBE.read_text().splitlines()]
    frame_track_ids = record["payload"]["frame_track_ids"]
    assert len(set(frame_track_ids)) == 2

    event = linked_dwell_event(
        place_baseline, run_once, tmp_path, "linked", LINKED_PROBE
    )

    assert event["object_track_id"] == record["payload"]["track_id"]
    published = event["attributes"]["frame_track_ids"]
    assert sorted(published) == sorted(frame_track_ids)


@pytest.mark.issue(1091)
def test_48_ct1_22_frame_track_ids_keep_the_long_dwell_event_id(
    place_baseline, run_once, tmp_path
):
    from company1.store.event_id import event_id

    plain = linked_dwell_event(
        place_baseline,
        run_once,
        tmp_path,
        "plain",
        DWELL / "probes" / CAMERA_1_PROBES[0],
    )
    linked = linked_dwell_event(
        place_baseline, run_once, tmp_path, "linked", LINKED_PROBE
    )

    assert linked["event_id"] == plain["event_id"]
    assert linked["event_id"] == event_id(
        camera_id=1,
        object_track_id=long_dwell()["event_brief_test_1"]["object_track_id"],
        event_type="long_dwell",
        detector="statistical",
        zone_id=None,
        event_time=long_dwell()["event_brief_test_1"]["event_time"],
        schema_version=1,
        config_version=plain["config_version"],
        baseline_id=plain["anomaly"]["baseline_id"],
    )
    for event in (plain, linked):
        event["attributes"].pop("frame_track_ids", None)
    assert linked == plain


@pytest.mark.issue(1244)
def test_large_snapshot_publish_does_not_copy_the_history_into_ram(tmp_path):
    import tracemalloc
    from types import SimpleNamespace

    from company1.statistics.run import EventFile

    data = runpy.run_path(
        str(ROOT / "tests/data/simulations_data/ct3/memory/generate.py")
    )
    spec = data["SPEC"]
    path = tmp_path / "wrong_direction.statistical.jsonl"
    data["write_events"](path, max(spec["history_sizes"]))
    original = hashlib.sha256(path.read_bytes()).hexdigest()
    histories = {str(n): SimpleNamespace(data={}, dirty=False) for n in (1, 2)}
    events = EventFile(path, "event_order", histories)

    tracemalloc.start()
    try:
        events.publish([])
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert hashlib.sha256(path.read_bytes()).hexdigest() == original
    assert peak < spec["publish_extra_peak_bytes"]


@pytest.mark.issue(1244)
def test_old_baseline_contexts_are_collectible_and_can_be_reloaded(
    baseline, records, tmp_path
):
    import gc
    import weakref
    from dataclasses import replace

    from company1.ingestion.records import read_records
    from company1.statistics.baseline import saved_settings
    from company1.statistics.run import RunHistory

    baseline()
    save_settings(tmp_path, 1, CONFIG / "baseline.json")
    data = runpy.run_path(
        str(ROOT / "tests/data/simulations_data/ct3/memory/generate.py")
    )
    history = RunHistory(1, saved_settings(1))
    positions = [position for _, position in read_records(records, 1, 1)]
    references = []
    first = None
    for index, position in enumerate(positions[: data["SPEC"]["context_changes"]]):
        spec = data["SPEC"]
        history.apply(
            replace(
                history.config, alpha=spec["alpha_start"] + index * spec["alpha_step"]
            )
        )
        selected = history.context(position)
        references.append(weakref.ref(selected[0]))
        if first is None:
            first = (position, selected[0].id, selected[1])
        del selected
    history.save()
    gc.collect()

    assert sum(reference() is not None for reference in references) == 1
    selected = history.context(first[0])
    assert (selected[0].id, selected[1]) == first[1:]


@pytest.mark.issue(1244)
@pytest.mark.parametrize("damage", ["remove", "modify"])
def test_streamed_publication_refuses_a_lost_or_changed_prefix(tmp_path, damage):
    from types import SimpleNamespace

    from company1.statistics.run import EventFile

    fixture = runpy.run_path(
        str(ROOT / "tests/data/simulations_data/ct3/memory/generate.py")
    )
    path = tmp_path / "wrong_direction.statistical.jsonl"
    fixture["write_events"](path, min(fixture["SPEC"]["history_sizes"]))
    histories = {str(n): SimpleNamespace(data={}, dirty=False) for n in (1, 2)}
    events = EventFile(path, "event_order", histories)
    if damage == "remove":
        path.unlink()
        before = None
    else:
        with path.open("a") as output:
            output.write(fixture["SPEC"]["invalid_tail"])
        before = path.read_bytes()

    with pytest.raises(SystemExit):
        events.publish([])

    assert (path.read_bytes() if path.exists() else None) == before
    assert not path.with_name(path.name + ".tmp").exists()


@pytest.mark.issue(1244)
@pytest.mark.parametrize("legacy", [False, True])
def test_seen_record_ids_keep_only_the_last_two_files(
    baseline, run_once, records, tmp_path, legacy
):
    from company1.ingestion.records import read_records

    camera_1(baseline, tmp_path)
    code, message = run_once(config=None)
    assert code == 0, message
    state_path = tmp_path / "derived/micro_event/wrong_direction.statistical.state.json"
    state = json.loads(state_path.read_text())
    entry = state["cameras"]["1"]
    cursor = entry["cursor"]
    items = list(read_records(records, 1, 1))
    if legacy:
        entry["seen"] = list(dict.fromkeys(record["record_id"] for record, _ in items))
        state_path.write_text(json.dumps(state))
        before = (tmp_path / "derived" / SNAPSHOT).read_bytes()
        code, message = run_once(config=None)
        assert code == 0, message
        assert (tmp_path / "derived" / SNAPSHOT).read_bytes() == before
        entry = json.loads(state_path.read_text())["cameras"]["1"]

    last_two = sorted({position[0] for _, position in items})[-2:]
    assert entry["cursor"] == cursor
    assert isinstance(entry["seen"], dict)
    assert sorted(entry["seen"]) == last_two
    assert {name: set(ids) for name, ids in entry["seen"].items()} == {
        name: {record["record_id"] for record, position in items if position[0] == name}
        for name in last_two
    }
    unchanged = state_path.stat().st_mtime_ns
    code, message = run_once(config=None)
    assert code == 0, message
    assert state_path.stat().st_mtime_ns == unchanged


@pytest.mark.issue(1244)
def test_repeat_after_restart_and_settings_change_is_not_scored_again(
    baseline, run_once, records, tmp_path
):
    camera_1(baseline, tmp_path)
    code, message = run_once(config=None)
    assert code == 0, message
    before = (tmp_path / "derived" / SNAPSHOT).read_bytes()
    flagged = expected()["evaluation"]["track_ids"][0]
    repeat = record_line(records, "2026-10-01T11.jsonl", flagged)
    append(records / TRACKS / "2026-10-01T12.jsonl", repeat)
    save_change(tmp_path, 1, "alpha")

    code, message = run_once(config=None)

    assert code == 0, message
    assert (tmp_path / "derived" / SNAPSHOT).read_bytes() == before
