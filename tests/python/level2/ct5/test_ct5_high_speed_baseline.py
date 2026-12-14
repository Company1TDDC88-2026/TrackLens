"""#928, FR-187/185: the statistical High speed baseline from completed tracks.

Test contract (test issue #956), derived from #928, FR-187 (#729), FR-185
(#727), #916, #917, ADR 0021 decision 3, data model 02 sections 2.6 and 3,
and the proximity baseline command (#590); the developer of #928 may revise it:

company1.statistics.high_speed provides
- build_high_speed_baseline(records, camera_id, configuration, image,
  data_period): camera_id's baseline from track_completed records (data
  model 02, section 3). configuration is the camera's high_speed.json (#917):
  per class t_speed and percentile, per camera timezone. image is the camera
  config's {"width", "height"} (data model 01, section 5). data_period is
  {"from", "to"}, the storage hours [from, to). Each record of the camera,
  once per record_id, gives at most one sample: #916's track_sample(record,
  image, t_speed of its retained class, timezone). Records of other cameras,
  other classes and tracks without a full valid T_speed window give none.
  Returns {id, camera_id, data_period, speed_unit (SPEED_UNIT),
  metric_version (METRIC_VERSION), timezone, classes: {Vehicle, Human: {
  t_speed, percentile, sample_counts, speeds, thresholds}}}, where the three
  lists have 24 entries, one per local hour of the winning window's start;
  speeds are sorted; a threshold is the nearest-rank percentile
  sorted(speeds)[ceil(percentile * n / 100) - 1], null without samples. The
  id hashes everything else, so the same records and settings give the same
  id and bytes in any order. Enable switches and rule settings are not read.
- save_high_speed_baseline(baseline, baseline_dir): writes
  <baseline_dir>/<camera_id>/high_speed/<id>.json, never replaces a saved
  file, and returns its path.

python -m company1.statistics.run baseline --event-type high_speed --records
<dir> --camera <id> --from <hour> --to <hour> builds and saves it from the
camera's sealed track_completed hours, with high_speed.json from RULES_DIR or
the defaults, never statistics.json, and the camera's image from
CAMERA_CONFIG. Next to it <id>.manifest.json holds camera_id, hours,
record_ids, parameters {metric_version, timezone, t_speed: {class},
percentile: {class}} and baseline_sha256, as the proximity manifest.
Readiness (n_min, #930), rebuild (#902) and scoring (#929) are not tested.

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import hashlib
import importlib
import importlib.util
import json
import runpy
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct5/high_speed_baseline.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_baseline.json").read_text()
)
DEFAULTS = json.loads(
    (ROOT / "tests/data/expected_results/ct5/high_speed_defaults.json").read_text()
)
MODULE = "company1.statistics.high_speed"
CALCULATION = "company1.derivation.high_speed"
CAMERA = DATA["camera_id"]
IMAGE = DATA["image"]
CONFIGURATION = DATA["configuration"]
PERIOD = DATA["data_period"]


class MissingHighSpeedBaseline(AssertionError):
    """The #928 production callable, or #916's it uses, is not implemented."""


def provided(module_name, name):
    if importlib.util.find_spec(module_name) is None:
        raise MissingHighSpeedBaseline(f"#928 requires {module_name}.{name}")
    module = importlib.import_module(module_name)
    if not hasattr(module, name):
        raise MissingHighSpeedBaseline(f"#928 requires {module_name}.{name}")
    return getattr(module, name)


def api(name):
    return provided(MODULE, name)


def calculation(name):
    return provided(CALCULATION, name)


def record_id(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def box(cx):
    half = DATA["half_size"]
    return {
        "left": cx - half,
        "top": 0.5 - half,
        "right": cx + half,
        "bottom": 0.5 + half,
    }


def position(x):
    """A point's position in image widths, its distance from x_origin being
    in box heights (#1246)."""
    origin = DATA["x_origin"]
    return origin + (x - origin) * DATA["box_height"]


def track(key, points, class_type, start, camera_id=CAMERA):
    """A fictional track_completed record (data model 02, section 3); a null
    position is an observation with a NaN box.left."""
    begin = datetime.fromisoformat(start)
    path = []
    for offset, cx in points:
        t = (begin + timedelta(seconds=offset)).isoformat()
        if cx is None:
            path.append({"t": t, "box": box(0.5) | {"left": float("nan")}})
        else:
            path.append({"t": t, "box": box(position(cx))})
    track_id = f"5a0d1e2f-0000-4000-8000-{record_id(key)[:12]}"
    classes = []
    if class_type is not None:
        classes = [{"type": class_type, "score": 0.9, "attributes": {}}]
    duration = (datetime.fromisoformat(path[-1]["t"]) - begin).total_seconds()
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": record_id(f"track_completed|1|{camera_id}|{track_id}"),
        "camera_id": camera_id,
        "published_at": path[-1]["t"],
        "source_topic": "com.axis.scene.object_track.v1",
        "payload": {
            "track_id": track_id,
            "start_time": path[0]["t"],
            "end_time": path[-1]["t"],
            "duration_s": duration,
            "class_type": class_type,
            "class_score": None if class_type is None else 0.9,
            "classes": classes,
            "path": path,
            "frame_track_ids": [],
        },
    }


def record(key):
    spec = DATA["tracks"][key]
    camera = DATA["other_camera_id"] if spec.get("camera") == "other" else CAMERA
    return track(key, spec["points"], spec["class"], spec["start"], camera)


def records(name):
    return [record(key) for key in DATA["sets"][name]]


def with_change(configuration, change):
    changed = copy.deepcopy(configuration)
    if "class" in change:
        changed[change["class"]][change["field"]] = change["value"]
    else:
        changed[change["field"]] = change["value"]
    return changed


def build(given, configuration=CONFIGURATION, period=PERIOD):
    before = copy.deepcopy(given)
    built = api("build_high_speed_baseline")(
        given, CAMERA, copy.deepcopy(configuration), dict(IMAGE), dict(period)
    )
    assert given == before
    return built


def groups(baseline, class_type):
    """The class's non-empty hours as {hour: speeds in 64ths}."""
    speeds = baseline["classes"][class_type]["speeds"]
    return {str(h): [s * 64 for s in v] for h, v in enumerate(speeds) if v}


def percentile_records(speeds_64ths):
    start = datetime.fromisoformat(DATA["percentile_start"])
    x = DATA["percentile_start_x"]
    result = []
    for index, k in enumerate(speeds_64ths):
        moment = (start + timedelta(minutes=index)).isoformat()
        points = [[0, x], [1, x + k / 64], [2, x + 2 * k / 64]]
        result.append(track(f"p{index}", points, "Car", moment))
    return result


@pytest.fixture
def command(tmp_path, monkeypatch, capsys):
    """Run the baseline command on fictional records files of camera 41 with
    empty BASELINE_DIR, RULES_DIR and DETECTOR_CONFIG_DIR folders."""
    folder = tmp_path / "records" / str(CAMERA) / "track_completed" / "v1"
    folder.mkdir(parents=True)
    for hour, keys in DATA["files"].items():
        lines = "".join(json.dumps(record(key)) + "\n" for key in keys)
        (folder / f"{hour}.jsonl").write_text(lines, encoding="utf-8")
    camera_file = tmp_path / "camera.json"
    camera_file.write_text(json.dumps(DATA["camera_config"]), encoding="utf-8")
    monkeypatch.setenv("CAMERA_CONFIG", str(camera_file))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))

    def run():
        api("build_high_speed_baseline")
        argv = ["run", "baseline", "--event-type", "high_speed"]
        argv += ["--records", str(tmp_path / "records"), "--camera", str(CAMERA)]
        argv += ["--from", PERIOD["from"], "--to", PERIOD["to"]]
        monkeypatch.setattr(sys, "argv", argv)
        code, message = 0, ""
        try:
            runpy.run_module("company1.statistics.run", run_name="__main__")
        except SystemExit as exit:
            if isinstance(exit.code, str):
                code, message = 1, exit.code
            else:
                code = exit.code or 0
        return code, message + capsys.readouterr().err

    return run


def save_rule(tmp_path, name, content):
    path = tmp_path / "rules/default" / str(CAMERA) / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def saved_baseline(tmp_path):
    folder = tmp_path / "baselines" / str(CAMERA) / "high_speed"
    paths = [p for p in folder.glob("*.json") if not p.name.endswith(".manifest.json")]
    assert len(paths) == 1, paths
    return paths[0], json.loads(paths[0].read_text(encoding="utf-8"))


def training_records():
    return [
        record(key)
        for hour, keys in DATA["files"].items()
        if hour < PERIOD["to"]
        for key in keys
    ]


@pytest.mark.issue(928)
def test_47_ct5_48_baseline_samples_come_from_the_shared_track_sample():
    baseline = build(records("mixed"))
    track_sample = calculation("track_sample")
    timezone = CONFIGURATION["timezone"]
    expected = {name: [[] for _ in range(24)] for name in EXPECTED["classes"]}
    for key in DATA["sets"]["mixed"]:
        class_type = EXPECTED["retained"].get(key)
        if class_type is None:
            continue
        t_speed = CONFIGURATION[class_type]["t_speed"]
        sample = track_sample(record(key), IMAGE, t_speed, timezone)
        if sample is not None:
            expected[class_type][sample["hour"]].append(sample["speed"])
    for class_type, hours in expected.items():
        speeds = baseline["classes"][class_type]["speeds"]
        assert speeds == [sorted(values) for values in hours], class_type
    assert baseline["metric_version"] == calculation("METRIC_VERSION")
    assert baseline["speed_unit"] == calculation("SPEED_UNIT")


@pytest.mark.issue(928)
def test_47_ct5_49_classes_are_kept_apart_with_their_own_t_speed():
    baseline = build(records("mixed"))
    expected = EXPECTED["groups_64ths"]["mixed"]
    for class_type in EXPECTED["classes"]:
        assert groups(baseline, class_type) == expected.get(class_type, {})


@pytest.mark.issue(928)
@pytest.mark.parametrize("timezone", ["UTC", "Europe/Stockholm"])
def test_47_ct5_50_samples_are_grouped_by_local_hour_of_the_winning_window(timezone):
    configuration = CONFIGURATION | {"timezone": timezone}
    baseline = build(records("hour_edge"), configuration)
    expected = EXPECTED["groups_64ths"]["hour_edge"][timezone]
    assert groups(baseline, "Vehicle") == expected["Vehicle"]
    assert baseline["timezone"] == timezone


@pytest.mark.issue(928)
@pytest.mark.parametrize("key", DATA["no_window"])
def test_47_ct5_51_track_without_a_full_valid_window_gives_no_sample(key):
    baseline = build([record(key)])
    for class_type in EXPECTED["classes"]:
        values = baseline["classes"][class_type]
        assert values["sample_counts"] == [0] * 24
        assert values["speeds"] == [[] for _ in range(24)]
        assert values["thresholds"] == [None] * 24


@pytest.mark.issue(928)
@pytest.mark.parametrize("percentile", ["90", "91", "95", "99", "single"])
def test_47_ct5_52_threshold_is_the_nearest_rank_percentile(percentile):
    expected = EXPECTED["thresholds_64ths"]
    if percentile == "single":
        given = percentile_records([DATA["single_speed_64ths"]])
        configuration, threshold = CONFIGURATION, expected["single"]
    else:
        given = percentile_records(DATA["percentile_speeds_64ths"])
        change = {"class": "Vehicle", "field": "percentile", "value": int(percentile)}
        configuration = with_change(CONFIGURATION, change)
        threshold = expected["percentile"][percentile]
    vehicle = build(given, configuration)["classes"]["Vehicle"]
    hour = datetime.fromisoformat(DATA["percentile_start"]).hour
    assert vehicle["thresholds"][hour] == threshold / 64
    assert vehicle["thresholds"][hour] in vehicle["speeds"][hour]
    assert vehicle["sample_counts"][hour] == len(given)
    mixed = build(records("mixed"))["classes"]
    for class_type, hours in expected["mixed"].items():
        for hour_text, value in hours.items():
            assert mixed[class_type]["thresholds"][int(hour_text)] == value / 64


@pytest.mark.issue(928)
def test_47_ct5_53_duplicate_record_gives_one_sample():
    baseline = build(records("duplicate"))
    expected = EXPECTED["groups_64ths"]["duplicate"]["Vehicle"]
    assert groups(baseline, "Vehicle") == expected


@pytest.mark.issue(928)
def test_47_ct5_54_baseline_id_is_deterministic_and_follows_sample_meaning():
    given = records("mixed")
    first = build(given)
    second = build(list(reversed(given)))
    assert first == second
    assert json.dumps(first) == json.dumps(second)
    for name, change in DATA["id_changes"].items():
        changed = build(given, with_change(CONFIGURATION, change))
        assert changed["id"] != first["id"], name


@pytest.mark.issue(928)
def test_47_ct5_55_baseline_stores_its_metadata():
    baseline = build(records("mixed"))
    assert set(baseline) == set(EXPECTED["baseline_fields"])
    assert baseline["camera_id"] == CAMERA
    assert baseline["data_period"] == PERIOD
    assert baseline["speed_unit"] == EXPECTED["speed_unit"]
    assert baseline["timezone"] == CONFIGURATION["timezone"]
    assert isinstance(baseline["metric_version"], str) and baseline["metric_version"]
    assert set(baseline["classes"]) == set(EXPECTED["classes"])
    for class_type, values in baseline["classes"].items():
        assert set(values) == set(EXPECTED["class_fields"])
        assert values["t_speed"] == CONFIGURATION[class_type]["t_speed"]
        assert values["percentile"] == CONFIGURATION[class_type]["percentile"]
        for name in ("sample_counts", "speeds", "thresholds"):
            assert len(values[name]) == 24, (class_type, name)
        counts = [len(speeds) for speeds in values["speeds"]]
        assert values["sample_counts"] == counts


@pytest.mark.issue(928)
def test_47_ct5_56_save_writes_the_baseline_under_high_speed_once(tmp_path):
    baseline = build(records("mixed"))
    sentinel = tmp_path / str(CAMERA) / "proximity" / "keep.json"
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text("{}\n", encoding="utf-8")
    save = api("save_high_speed_baseline")
    path = Path(save(baseline, tmp_path))
    expected_path = tmp_path / str(CAMERA) / "high_speed" / f"{baseline['id']}.json"
    assert path == expected_path
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored == json.loads(json.dumps(baseline))
    path.write_text("kept\n", encoding="utf-8")
    assert Path(save(baseline, tmp_path)) == path
    assert path.read_text(encoding="utf-8") == "kept\n"
    assert sentinel.read_text(encoding="utf-8") == "{}\n"


@pytest.mark.issue(928)
def test_47_ct5_57_baseline_command_builds_and_saves_the_cameras_baseline(
    command, tmp_path
):
    # a saved high_speed.json always has its version, as #917's store writes it
    saved = {"version": DATA["configuration_version"], "camera_id": CAMERA}
    save_rule(tmp_path, "high_speed", saved | CONFIGURATION)
    code, message = command()
    assert code == 0, message
    path, saved = saved_baseline(tmp_path)
    assert path.name == f"{saved['id']}.json"
    expected = build(training_records())
    assert saved == json.loads(json.dumps(expected))
    for class_type, hours in EXPECTED["groups_64ths"]["command"].items():
        assert groups(saved, class_type) == hours
    manifest = json.loads(path.with_name(f"{path.stem}.manifest.json").read_text())
    shown = EXPECTED["command"]
    assert set(manifest) == set(shown["manifest_fields"])
    assert manifest["camera_id"] == CAMERA
    assert manifest["hours"] == shown["hours"]
    ids = [record(key)["record_id"] for key in shown["record_ids_of"]]
    assert manifest["record_ids"] == ids
    assert set(manifest["parameters"]) == set(shown["parameter_fields"])
    assert manifest["parameters"]["timezone"] == CONFIGURATION["timezone"]
    assert manifest["baseline_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.issue(928)
def test_47_ct5_58_baseline_command_uses_high_speed_defaults_without_a_saved_file(
    command, tmp_path
):
    save_rule(tmp_path, "statistics", DATA["statistics_settings"])
    legacy = tmp_path / "statistics" / f"{CAMERA}.json"
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_text(json.dumps(DATA["statistics_settings"]), encoding="utf-8")
    code, message = command()
    assert code == 0, message
    _, saved = saved_baseline(tmp_path)
    settings = DEFAULTS["settings"]
    assert saved["timezone"] == settings["timezone"]["default"]
    for class_type in EXPECTED["classes"]:
        values = saved["classes"][class_type]
        assert values["t_speed"] == settings["t_speed"]["default"]
        assert values["percentile"] == settings["percentile"]["default"]
