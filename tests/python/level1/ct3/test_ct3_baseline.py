"""Tests for #96 CT3: FR-016 Build and store a per-camera direction baseline.

Written before development: each test is marked xfail until company1.detector
has build_baseline, save_baseline and load_baseline. When a test passes, strict
xfail fails the job; then delete its marker. Imports of company1 stay inside
the tests, so a missing module fails the test instead of the whole test run.

build_baseline takes a dataset of track_completed records
(docs/design/02-data-model-statistics.md, section 3) and the detector config
from detector_settings (#93, #525). A baseline is stored as a file (section 8.3).
Only scored tracks count: Human tracks of the camera that moved at least d_min
(#94, #95). Whether bin i starts at or is centred on i * 360 / K is not decided,
so every heading in the data (10, 100, 190 and 290 degrees) falls in the same
bin either way. Baselines per hour or class, the baseline id (FR-018) and the
size check (FR-017) are not tested here.

Tests for #177 CT3: FR-016 Build a baseline from completed record files.

Written before development: each test is marked xfail until
python -m company1.derivation.statistical baseline exists. The command is run
in-process with runpy, so a missing module fails the test. The records are the
fictional storage hours in tests/data/simulations_data/ct3 (see its README),
copied to tmp_path. --from and --to are storage hours YYYY-MM-DDTHH, selected
as [from, to). The companion manifest is <out stem>.manifest.json next to
--out, and its config_version is the fingerprint defined in #176. These
conventions are listed in test issue #179. Detecting from the baseline (#178)
is not tested here.
"""

import hashlib
import json
import runpy
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CT3 = ROOT / "tests/data/samples_data/ct3"
SIMULATION = ROOT / "tests/data/simulations_data/ct3/records"
EXPECTED = ROOT / "tests/data/expected_results/ct3/baseline-cli.json"


def dataset(name):
    lines = (CT3 / "datasets" / name).read_text().splitlines()
    return [json.loads(line) for line in lines]


def config(name="baseline.json"):
    from tests.python.ct3_support import detector_settings

    return detector_settings(CT3 / "config" / name)


@pytest.mark.issue(96)
def test_41_67_scored_tracks_are_counted_per_direction_bin():
    from company1.statistics.direction import build_baseline

    # 3 tracks at 10 degrees, 2 at 100, 1 at 190 and 1 at 290, K = 8
    baseline = build_baseline(
        dataset("baseline-scored.jsonl"), 1, "baseline-scored", config()
    )

    assert baseline.counts == [3, 0, 2, 0, 1, 0, 1, 0]
    assert baseline.n == 7


@pytest.mark.issue(96)
def test_41_68_tracks_that_are_not_scored_are_not_counted():
    from company1.statistics.direction import build_baseline

    # the same 7 tracks, mixed with a track below d_min, a single-point track,
    # a Head track, a track with no class and a track from camera 2
    baseline = build_baseline(
        dataset("baseline-mixed.jsonl"), 1, "baseline-mixed", config()
    )

    assert baseline.counts == [3, 0, 2, 0, 1, 0, 1, 0]
    assert baseline.n == 7


@pytest.mark.issue(96)
def test_41_69_baseline_records_camera_k_n_build_time_and_dataset():
    from company1.statistics.direction import build_baseline

    before = datetime.now(timezone.utc)
    baseline = build_baseline(
        dataset("baseline-scored.jsonl"), 1, "baseline-scored", config()
    )
    after = datetime.now(timezone.utc)

    assert baseline.camera_id == 1
    assert baseline.dataset_id == "baseline-scored"
    assert baseline.k == 8
    assert baseline.n == 7
    assert baseline.built_at.utcoffset() == timedelta(0)
    assert before <= baseline.built_at <= after


@pytest.mark.issue(96)
def test_41_70_number_of_bins_comes_from_config():
    from company1.statistics.direction import build_baseline

    baseline = build_baseline(
        dataset("baseline-scored.jsonl"),
        1,
        "baseline-scored",
        config("baseline-k4.json"),
    )

    assert baseline.k == 4
    assert baseline.counts == [3, 2, 1, 1]


@pytest.mark.issue(96)
def test_41_71_same_dataset_gives_same_counts():
    from company1.statistics.direction import build_baseline

    first = build_baseline(
        dataset("baseline-mixed.jsonl"), 1, "baseline-mixed", config()
    )
    second = build_baseline(
        dataset("baseline-mixed.jsonl"), 1, "baseline-mixed", config()
    )

    assert second.counts == first.counts
    assert second.n == first.n


@pytest.mark.issue(96)
def test_41_72_stored_baseline_loads_back_unchanged(tmp_path):
    from company1.statistics.direction import (
        build_baseline,
        load_baseline,
        save_baseline,
    )

    baseline = build_baseline(
        dataset("baseline-scored.jsonl"), 1, "baseline-scored", config()
    )
    save_baseline(baseline, tmp_path / "baseline.json")
    loaded = load_baseline(tmp_path / "baseline.json")

    assert loaded.camera_id == baseline.camera_id
    assert loaded.dataset_id == baseline.dataset_id
    assert loaded.k == baseline.k
    assert loaded.n == baseline.n
    assert loaded.counts == baseline.counts
    assert loaded.built_at == baseline.built_at


def expected():
    return json.loads(EXPECTED.read_text())


def manifest_of(out):
    out = Path(out)
    return json.loads(out.with_name(f"{out.stem}.manifest.json").read_text())


@pytest.fixture
def baseline_command(tmp_path, monkeypatch, capsys):
    """Run python -m company1.derivation.statistical baseline on a copy of the
    simulation records. Options default to camera 1, training hours [08, 11)
    and the K = 8 config; a value of None leaves the option out. Returns the
    exit code and the error text."""
    records = tmp_path / "records"
    shutil.copytree(SIMULATION, records)

    def run(**changes):
        options = {
            "--records": str(records),
            "--camera": "1",
            "--from": "2026-10-01T08",
            "--to": "2026-10-01T11",
            "--dataset": "ct3-simulation",
            "--config": str(CT3 / "config" / "baseline.json"),
            "--out": str(tmp_path / "baseline.json"),
        }
        options.update({f"--{name}": value for name, value in changes.items()})
        argv = ["statistical", "baseline"]
        for name, value in options.items():
            if value is not None:
                argv += [name, value]
        monkeypatch.setattr(sys, "argv", argv)
        code, message = 0, ""
        try:
            runpy.run_module("company1.derivation.statistical", run_name="__main__")
        except SystemExit as exit:
            if isinstance(exit.code, str):
                code, message = 1, exit.code
            else:
                code = exit.code or 0
        return code, message + capsys.readouterr().err

    return run


@pytest.fixture
def camera_1_settings(saved_settings, tmp_path):
    """Camera 1 saved with the k, alpha, d_min and n_min of baseline.json
    (statistics/1.json holds them). Since #525 the command reads the saved
    settings, so these tests pass config=None. save(name) saves camera 1 with
    the values of another detector config file."""
    saved_settings(1, CT3 / "config/statistics/1.json")

    def save(name):
        direction = json.loads((CT3 / "config" / name).read_text())
        values = json.loads((CT3 / "config/statistics/1.json").read_text())
        path = tmp_path / name
        path.write_text(json.dumps(values | direction, indent=2) + "\n")
        saved_settings(1, path)

    return save


def assert_nothing_written(tmp_path):
    assert not (tmp_path / "baseline.json").exists()
    assert not (tmp_path / "baseline.manifest.json").exists()


@pytest.mark.issue(177)
@pytest.mark.parametrize(
    "option", ["records", "camera", "from", "to", "dataset", "out"]
)
def test_41_225_every_baseline_argument_is_required(baseline_command, tmp_path, option):
    code, _ = baseline_command(**{option: None}, config=None)

    assert code != 0
    assert_nothing_written(tmp_path)


@pytest.mark.issue(177)
def test_41_226_baseline_counts_eligible_tracks_of_selected_hours(
    baseline_command, tmp_path, camera_1_settings
):
    from company1.statistics.direction import load_baseline

    training = expected()["training"]

    code, message = baseline_command(config=None)
    baseline = load_baseline(tmp_path / "baseline.json")

    assert code == 0, message
    assert baseline.camera_id == 1
    assert baseline.dataset_id == "ct3-simulation"
    assert baseline.schema_version == 1
    assert baseline.k == 8
    assert baseline.n == training["n"]
    assert baseline.counts == training["counts"]


@pytest.mark.issue(177)
def test_41_227_hours_are_selected_by_storage_file_not_track_time(
    baseline_command, tmp_path, camera_1_settings
):
    data = expected()
    in_hour_08, in_hour_10 = data["training"]["track_time_in_previous_hour_record_ids"]

    # hour 08's file holds a track that ran in hour 07; hour 10's file holds
    # a track that ran in hour 09, which is selected here
    code, message = baseline_command(**{"to": "2026-10-01T10"}, config=None)
    record_ids = manifest_of(tmp_path / "baseline.json")["record_ids"]

    assert code == 0, message
    assert sorted(record_ids) == sorted(data["first_hours"]["record_ids"])
    assert in_hour_08 in record_ids
    assert in_hour_10 not in record_ids


@pytest.mark.issue(177)
def test_41_228_quiet_hour_counts_as_zero_and_is_listed(
    baseline_command, tmp_path, camera_1_settings
):
    training = expected()["training"]

    # hour 09 has no file, but hour 10's file seals it
    code, message = baseline_command(config=None)
    manifest = manifest_of(tmp_path / "baseline.json")

    assert code == 0, message
    assert manifest["hours"] == training["hours"]


@pytest.mark.issue(177)
def test_41_229_each_unsealed_hour_is_rejected_by_name(
    baseline_command, tmp_path, camera_1_settings
):
    # hour 11 is sealed; 12 is the latest file and 13 has none yet
    code, message = baseline_command(
        **{"from": "2026-10-01T11", "to": "2026-10-01T14"}, config=None
    )

    assert code != 0
    assert "2026-10-01T12" in message
    assert "2026-10-01T13" in message
    assert_nothing_written(tmp_path)


@pytest.mark.issue(177)
@pytest.mark.parametrize(
    "camera",
    [
        pytest.param("2", id="no-camera-folder"),
        pytest.param("3", id="no-track-completed-v1-folder"),
    ],
)
def test_41_230_missing_camera_or_schema_folder_is_rejected(
    baseline_command, tmp_path, camera_1_settings, camera
):
    code, _ = baseline_command(camera=camera, config=None)

    assert code != 0
    assert_nothing_written(tmp_path)


@pytest.mark.issue(177)
def test_41_231_selection_without_files_is_rejected(
    baseline_command, tmp_path, camera_1_settings
):
    # only the quiet, sealed hour 09
    code, _ = baseline_command(
        **{"from": "2026-10-01T09", "to": "2026-10-01T10"}, config=None
    )

    assert code != 0
    assert_nothing_written(tmp_path)


@pytest.mark.issue(177)
def test_41_232_duplicate_record_is_counted_and_listed_once(
    baseline_command, tmp_path, camera_1_settings
):
    from company1.statistics.direction import load_baseline

    training = expected()["training"]

    # hour 10's file repeats a record from hour 08
    code, message = baseline_command(config=None)
    record_ids = manifest_of(tmp_path / "baseline.json")["record_ids"]

    assert code == 0, message
    assert record_ids.count(training["duplicate_record_id"]) == 1
    assert len(record_ids) == len(set(record_ids))
    assert load_baseline(tmp_path / "baseline.json").n == training["n"]


@pytest.mark.issue(177)
def test_41_233_ineligible_training_records_are_listed_not_counted(
    baseline_command, tmp_path, camera_1_settings
):
    from company1.statistics.direction import load_baseline

    training = expected()["training"]

    # a Head track, a track below d_min and a single-point track in hour 10
    code, message = baseline_command(config=None)
    record_ids = manifest_of(tmp_path / "baseline.json")["record_ids"]

    assert code == 0, message
    assert set(training["ineligible_record_ids"]) <= set(record_ids)
    assert sorted(record_ids) == sorted(training["record_ids"])
    assert load_baseline(tmp_path / "baseline.json").n == training["n"]


@pytest.mark.issue(177)
def test_41_234_manifest_has_checksum_and_config_fingerprint(
    baseline_command, tmp_path, camera_1_settings
):
    config = json.loads((CT3 / "config" / "baseline.json").read_text())
    canonical = json.dumps(
        {name: config[name] for name in ("k", "alpha", "d_min", "n_min")},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    code, message = baseline_command(config=None)
    manifest = manifest_of(tmp_path / "baseline.json")
    baseline_bytes = (tmp_path / "baseline.json").read_bytes()

    assert code == 0, message
    assert manifest["camera_id"] == 1
    assert manifest["schema_version"] == 1
    assert manifest["dataset_id"] == "ct3-simulation"
    assert manifest["baseline_sha256"] == hashlib.sha256(baseline_bytes).hexdigest()
    assert (
        manifest["config_version"]
        == hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    )


@pytest.mark.issue(177)
def test_41_235_rebuild_gives_same_baseline_id(
    baseline_command, tmp_path, camera_1_settings
):
    from company1.statistics.direction import load_baseline

    first_code, _ = baseline_command(out=str(tmp_path / "first.json"), config=None)
    second_code, _ = baseline_command(out=str(tmp_path / "second.json"), config=None)
    camera_1_settings("baseline-k4.json")
    other_code, _ = baseline_command(out=str(tmp_path / "other.json"), config=None)
    first = load_baseline(tmp_path / "first.json")
    second = load_baseline(tmp_path / "second.json")
    first_manifest = manifest_of(tmp_path / "first.json")
    second_manifest = manifest_of(tmp_path / "second.json")
    other_manifest = manifest_of(tmp_path / "other.json")

    assert (first_code, second_code, other_code) == (0, 0, 0)
    assert second.id == first.id
    assert second.counts == first.counts
    assert second_manifest["config_version"] == first_manifest["config_version"]
    assert second_manifest["record_ids"] == first_manifest["record_ids"]
    assert other_manifest["config_version"] != first_manifest["config_version"]


@pytest.mark.issue(200)
def test_45_21_right_to_left_demo_data_is_reproducible(tmp_path):
    demo = ROOT / "tests/data/simulations_data/ct3/right-to-left-demo"
    generate = runpy.run_path(str(demo / "generate.py"))["generate"]
    first, second = tmp_path / "first", tmp_path / "second"
    generate(first)
    generate(second)
    generated = sorted(path.relative_to(first) for path in first.rglob("*.json*"))

    assert len(generated) == 3
    for relative in generated:
        assert (first / relative).read_bytes() == (second / relative).read_bytes()
        assert (first / relative).read_bytes() == (demo / relative).read_bytes()


@pytest.mark.issue(200)
def test_45_22_demo_flags_left_to_right_only_and_keeps_training_out(
    baseline_command, saved_settings, tmp_path, monkeypatch
):
    from tests.python.ct3_support import detector_settings

    from company1.statistics.direction import load_baseline

    demo = ROOT / "tests/data/simulations_data/ct3/right-to-left-demo"
    expected = json.loads(
        (ROOT / "tests/data/expected_results/ct3/right-to-left-demo.json").read_text()
    )
    folder = demo / "records/1/track_completed/v1"
    training = [
        json.loads(line)
        for line in (folder / expected["training_file"]).read_text().splitlines()
    ]
    evaluation = [
        json.loads(line)
        for line in (folder / expected["evaluation_file"]).read_text().splitlines()
    ]
    training_ids = {record["record_id"] for record in training}
    assert len(training) == len(training_ids) == expected["n"]
    assert training_ids.isdisjoint(record["record_id"] for record in evaluation)
    for record in training + evaluation:
        assert record["camera_id"] == expected["camera_id"]
        assert record["schema_version"] == 1
        assert record["payload"]["class_type"] == "Human"
        for point in record["payload"]["path"]:
            box = point["box"]
            assert 0 <= box["left"] < box["right"] <= 1
            assert 0 <= box["top"] < box["bottom"] <= 1

    baseline_dir = tmp_path / "baselines"
    (baseline_dir / "1").mkdir(parents=True)
    out = baseline_dir / "1/direction.json"
    settings = demo / "settings/1.json"
    saved_settings(1, settings)
    code, message = baseline_command(
        records=str(demo / "records"),
        config=None,
        out=str(out),
        dataset=expected["dataset_id"],
        **{"from": expected["from"], "to": expected["to"]},
    )
    assert code == 0, message
    baseline = load_baseline(out)
    config = detector_settings(settings)
    assert baseline.n == expected["n"] >= config.n_min
    assert baseline.counts == expected["counts"]
    assert baseline.k == expected["k"]
    assert config.n_min == expected["n_min"]
    assert config.alpha == expected["alpha"]
    assert set(manifest_of(out)["record_ids"]) == training_ids
    assert manifest_of(out)["hours"] == [expected["from"]]

    monkeypatch.setenv("CAMERA_CONFIG", str(ROOT / "config/camera_1.json"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(demo / "settings"))
    monkeypatch.setenv("BASELINE_DIR", str(baseline_dir))
    argv = [
        "statistical",
        "run",
        "--records",
        str(demo / "records"),
        "--out",
        str(tmp_path / "derived"),
        "--once",
    ]
    monkeypatch.setattr(sys, "argv", argv)
    runpy.run_module("company1.derivation.statistical", run_name="__main__")
    snapshot = tmp_path / "derived/micro_event/wrong_direction.statistical.jsonl"
    original = snapshot.read_bytes()
    events = [json.loads(line) for line in original.splitlines()]
    assert len(events) == 1
    event = events[0]
    assert event["object_track_id"] == expected["left_to_right"]["track_id"]
    assert event["detector"] == "statistical"
    assert event["anomaly"]["score"] == expected["left_to_right"]["probability"]
    assert event["anomaly"]["value"] == expected["left_to_right"]["heading"]
    runpy.run_module("company1.derivation.statistical", run_name="__main__")
    assert snapshot.read_bytes() == original


# #525 CT3-CLEANUP-02 (test issue #564), Cleanup Tasks Tests 15-17. The
# baseline command reads the camera's saved statistics settings, as the run
# does, for both event types, and --config is removed. The settings are saved
# in <DETECTOR_CONFIG_DIR>/<camera_id>.json, which the configuration store
# keeps reading after #524; RULES_DIR points to an empty folder. Camera 2's
# records are the run simulation's (tests/data/simulations_data/ct3/run).

RUN_RECORDS = ROOT / "tests/data/simulations_data/ct3/run/records/2"
K12 = CT3 / "config/statistics-k12-dmin02.json"


def statistics_defaults():
    """The defaults file before and after #523 renames it."""
    for path in (
        ROOT / "config/defaults/statistics.json",
        ROOT / "config/detector_defaults.json",
    ):
        if path.is_file():
            settings = json.loads(path.read_text())["settings"]
            return {name: value["default"] for name, value in settings.items()}
    raise AssertionError("no statistics defaults file")


@pytest.fixture
def saved_settings(tmp_path, monkeypatch):
    """An empty DETECTOR_CONFIG_DIR and RULES_DIR; save(camera, path) saves a
    camera's settings file."""
    folder = tmp_path / "statistics"
    folder.mkdir()
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(folder))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))

    def save(camera, path):
        shutil.copyfile(path, folder / f"{camera}.json")

    return save


@pytest.mark.issue(525)
def test_46_58_direction_baseline_uses_the_cameras_saved_k_and_d_min(
    baseline_command, saved_settings, tmp_path
):
    saved_settings(1, K12)

    code, message = baseline_command(config=None)

    assert code == 0, message
    built = json.loads((tmp_path / "baseline.json").read_text())
    assert built["k"] == 12
    assert len(built["counts"]) == 12
    assert manifest_of(tmp_path / "baseline.json")["parameters"] == {
        "k": 12,
        "d_min": 0.2,
    }


@pytest.mark.issue(525)
@pytest.mark.parametrize("event_type", [None, "long_dwell"], ids=["direction", "dwell"])
def test_46_59_camera_without_saved_settings_builds_with_the_defaults(
    baseline_command, saved_settings, tmp_path, event_type
):
    shutil.copytree(RUN_RECORDS, tmp_path / "records/2")
    defaults = statistics_defaults()

    code, message = baseline_command(
        camera="2",
        **{"from": "2026-10-01T08", "to": "2026-10-01T09"},
        config=None,
        **({"event-type": event_type} if event_type else {}),
    )

    assert code == 0, message
    built = json.loads((tmp_path / "baseline.json").read_text())
    parameters = manifest_of(tmp_path / "baseline.json")["parameters"]
    if event_type is None:
        assert built["k"] == defaults["k"] == 8
        assert parameters == {"k": defaults["k"], "d_min": defaults["d_min"]}
    else:
        assert built["timezone"] == defaults["timezone"] == "Europe/Stockholm"
        assert parameters == {"timezone": defaults["timezone"]}


@pytest.mark.issue(525)
def test_46_60_baseline_command_with_config_stops_and_writes_nothing(
    baseline_command, saved_settings, tmp_path
):
    saved_settings(1, K12)

    code, message = baseline_command()

    assert code != 0
    assert "--config" in message, message
    assert_nothing_written(tmp_path)
