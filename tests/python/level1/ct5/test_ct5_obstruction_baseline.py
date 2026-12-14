"""#1169, FR-198/201: Camera obstruction's hourly activity baselines.
48-CT5-23 to 48-CT5-37 (test issue #1176).

Test contract, derived from #1169, FR-198 (#740), FR-201 (#743), ADR 0021
decisions 5 to 7, statistics/overcrowding.py as precedent and #1172's window
contract for #1164 (window keys camera_id, start, end, healthy, count, and
input readiness "Available" / "Data unavailable"). The developer of #1169
may revise it:

company1.statistics.camera_obstruction.ObstructionDetector(settings) is the
pure logic, without I/O. settings is the camera's saved camera_obstruction
settings (the "settings" of the data file); it uses window_seconds,
lower_percentile, n_min_baseline (N_activity), a_min (A_min) and timezone.
- process(record) -> the windows the frame closes, as #1164's windows, each
  also with hour (the local hour of start in timezone), samples, expected
  and readiness. These are taken before the window is learned: samples is
  the number of samples of the camera and hour, expected their nearest-rank
  lower percentile (the sample at rank ceil(lower_percentile * n / 100) of
  the n sorted samples), and readiness "Insufficient baseline" while samples
  < n_min_baseline, else "Low expected activity" if expected < a_min, else
  "Ready". Then every healthy window, a zero included, is learned once.
- rejected(camera_id) and gap(camera_id) as in #1164.

company1.derivation.frame_detectors.camera_obstruction is the frame adapter
(NAME "camera_obstruction", the #832 adapter contract). configuration(camera_id,
store) reads store.get(camera_id, "camera_obstruction"); no window is learned
before the first save or while saved as disabled, whether it answers None or
a configuration. Learning resumes on the same baseline after re-enabling. A
new value of baseline_reset in the saved settings (Reset baseline) clears
the camera's samples in every hour and keeps enabled. After enabling or a
reset, the first sample is the first complete healthy window that starts at
or after the first frame the adapter receives with the new settings.
baseline_copy(camera_id) -> the content of the camera's reader copy, or None
before it has a baseline: baseline_id, camera_id, feature ("activity_count"),
timezone, window_seconds, input_readiness, and per local hour 0 to 23
sample_counts, expected and readiness. export_state() holds aggregates and
the learned position only, never frames or samples with their times.

The tests drive the adapter as FrameRulesRuntime does: configuration before
each frame, reset(camera_id, "config_version") when its version changes,
process only with a configuration, and reset(camera_id, "missing_buffer")
for a reader gap. The store is a stub, since saving camera_obstruction.json
is #1170's. The frames are fictional, built from
tests/data/samples_data/ct5/obstruction_baselines.json, and the baselines
are in tests/data/expected_results/ct5/obstruction_baselines.json. Windows
and their health are #1164's; events and suppression are #1165's. Missing
production code raises MissingObstructionBaseline.
"""

import hashlib
import importlib
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct5/obstruction_baselines.json").read_text(
        encoding="utf-8"
    )
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/obstruction_baselines.json").read_text(
        encoding="utf-8"
    )
)
LOGIC = "company1.statistics.camera_obstruction"
ADAPTER = "company1.derivation.frame_detectors.camera_obstruction"
NAME = "camera_obstruction"
INSUFFICIENT = EXPECTED["readiness"]["insufficient"]

pytestmark = [
    pytest.mark.issue(1169),
]


class MissingObstructionBaseline(AssertionError):
    """The #1169 baseline of Camera obstruction is not implemented."""


def required(module, attribute):
    if importlib.util.find_spec(module) is None:
        raise MissingObstructionBaseline(f"#1169 requires {module}")
    found = importlib.import_module(module)
    if not hasattr(found, attribute):
        raise MissingObstructionBaseline(f"#1169 requires {module}.{attribute}")
    return getattr(found, attribute)


def adapter_instance():
    adapter = required(ADAPTER, "create")()
    if not hasattr(adapter, "baseline_copy"):
        raise MissingObstructionBaseline(f"#1169 requires {ADAPTER} baseline_copy")
    return adapter


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Whatever the adapter writes goes under tmp_path."""
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))


def case(name):
    return DATA["cases"][name]


def cameras(name):
    return [int(camera) for camera in case(name)["cameras"]]


def window_seconds(name):
    return case(name).get("window_seconds", DATA["settings"]["window_seconds"])


def start(name):
    return datetime.fromisoformat(case(name).get("start", DATA["origin"]))


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def is_window(entry):
    return not isinstance(entry, dict) or "count" in entry


def track_id(camera_id, window, n):
    return f"00000000-0000-4000-8000-{camera_id:04d}{window:04d}{n:04d}"


def record(camera_id, moment, tracks, line):
    """A normalised frame record (data model 02, section 12.2)."""
    raw_ref = f"{camera_id}/obstruction_baselines.jsonl:{line}"
    return {
        "record_type": "frame",
        "schema_version": 1,
        "record_id": hashlib.sha256(
            f"frame|1|{camera_id}|{raw_ref}".encode()
        ).hexdigest()[:16],
        "camera_id": camera_id,
        "frame_time": stamp(moment),
        "published_at": stamp(moment + timedelta(seconds=0.5)),
        "raw_ref": raw_ref,
        "image": dict(DATA["image"]),
        "detections": [
            {
                "object_track_id": track,
                "class_type": "Human",
                "class_score": 0.875,
                "box": dict(DATA["box"]),
            }
            for track in tracks
        ],
        "ended_track_ids": [],
    }


def timeline(name):
    """The case's (seconds, kind, camera_id, value) items in delivery order:
    by time, then a save, rejection or gap before a frame and a check after
    it, then by camera. kind is frame (a record), rejected (a rejection),
    gap, save (the changed settings) or check (its label)."""
    w = window_seconds(name)
    origin = start(name)
    keyed = []
    for camera, entries in case(name)["cameras"].items():
        camera_id = int(camera)
        index, line = 0, 0

        def add(seconds, priority, kind, value, camera_id=camera_id):
            keyed.append(
                ((seconds, priority, camera_id), (seconds, kind, camera_id, value))
            )

        def frame(seconds, tracks):
            nonlocal line
            line += 1
            moment = origin + timedelta(seconds=seconds)
            add(seconds, 1, "frame", record(camera_id, moment, tracks, line))

        for entry in entries:
            begin = index * w
            if not is_window(entry):
                if "save" in entry:
                    add(begin + w / 2, 0, "save", entry["save"])
                else:
                    add(begin, 2, "check", entry["check"])
                continue
            count, fault = (
                (entry, None)
                if isinstance(entry, int)
                else (entry["count"], entry["fault"])
            )
            tracks = [track_id(camera_id, index, n) for n in range(count)]
            if fault == "gap":
                offsets, at = [0, 2, w - 2], 2
            else:
                offsets, at = (
                    list(range(0, w, DATA["frame_every"])),
                    DATA["detections_at"],
                )
            for offset in offsets:
                frame(begin + offset, tracks if offset == at else [])
            if fault == "rejected":
                rejection = {
                    "camera_id": camera_id,
                    "raw_ref": f"{camera_id}/obstruction_baselines.jsonl:rejected",
                    "reason": "invalid_frame",
                    "detail": "fictional rejected frame",
                }
                add(begin + 5, 0, "rejected", rejection)
            elif fault == "reader_gap":
                add(begin + 5, 0, "gap", None)
            index += 1
        frame(index * w, [])
    return [item for _, item in sorted(keyed, key=lambda pair: pair[0])]


class Store:
    """The saved camera_obstruction settings per camera, as
    ConfigurationStore.get gives them, with a version."""

    def __init__(self, camera_ids, saved=True, changes=None):
        settings = {**DATA["settings"], **(changes or {})}
        self.saved = (
            {camera_id: dict(settings) for camera_id in camera_ids} if saved else {}
        )

    def save(self, camera_id, changes):
        if changes is None:
            self.saved.pop(camera_id, None)
            return
        self.saved[camera_id] = {
            **self.saved.get(camera_id, DATA["settings"]),
            **changes,
        }

    def get_versioned(self, camera_id, type):
        if type != NAME or camera_id not in self.saved:
            return None, None
        values = {"camera_id": camera_id, **self.saved[camera_id]}
        content = json.dumps(values, sort_keys=True).encode()
        version = hashlib.sha256(content).hexdigest()[:16]
        return {"version": version, **values}, version

    def get(self, camera_id, type):
        return self.get_versioned(camera_id, type)[0]


def store_of(name, changes=None):
    """The case's store: its settings with the case's window_seconds."""
    changes = {"window_seconds": window_seconds(name), **(changes or {})}
    return Store(cameras(name), not case(name).get("unsaved"), changes)


class Harness:
    """The adapter driven as FrameRulesRuntime drives it, one frame a step."""

    def __init__(self, name, changes=None):
        self.adapter = adapter_instance()
        self.cameras = cameras(name)
        self.store = store_of(name, changes)
        self.versions = {}
        self.checks = {}

    def configuration(self, camera_id):
        found = self.adapter.configuration(camera_id, self.store)
        version = None if found is None else found["version"]
        if camera_id in self.versions and self.versions[camera_id] != version:
            self.adapter.reset(camera_id, "config_version")
        self.versions[camera_id] = version
        return found

    def deliver(self, item):
        _, kind, camera_id, value = item
        if kind == "save":
            self.store.save(camera_id, value)
        elif kind == "check":
            self.checks[value] = {c: self.copy(c) for c in self.cameras}
        elif kind == "gap":
            self.adapter.reset(camera_id, "missing_buffer")
        else:
            configuration = self.configuration(camera_id)
            if configuration is None:
                return
            if kind == "rejected":
                self.adapter.rejected(camera_id, dict(value))
            else:
                self.adapter.process(json.loads(json.dumps(value)), configuration)

    def run(self, items):
        for item in items:
            self.deliver(item)
        return self

    def copy(self, camera_id):
        return json.loads(json.dumps(self.adapter.baseline_copy(camera_id)))


def per_hour(spec):
    """An expected copy's sample_counts and readiness for hours 0 to 23."""
    counts = [spec["sample_counts"].get(str(hour), 0) for hour in range(24)]
    readiness = [spec["readiness"].get(str(hour), INSUFFICIENT) for hour in range(24)]
    return counts, readiness


def check_copy(found, spec, camera_id):
    """A camera's copy against an expected copy of the expected file."""
    assert found is not None, f"camera {camera_id} has no baseline copy"
    counts, readiness = per_hour(spec)
    assert found["camera_id"] == camera_id
    assert found["feature"] == EXPECTED["feature"]
    assert found["sample_counts"] == counts
    assert found["readiness"] == readiness
    for hour, value in spec["expected"].items():
        assert found["expected"][int(hour)] == value, f"hour {hour}"
    if "input_readiness" in spec:
        assert found["input_readiness"] == spec["input_readiness"]


def detector_windows(name, settings=None):
    """[start in seconds after the case start, count, samples, readiness,
    expected] of each healthy window ObstructionDetector closes, with
    expected None while Insufficient baseline."""
    detector_class = required(LOGIC, "ObstructionDetector")
    settings = {
        **(settings or DATA["settings"]),
        "window_seconds": window_seconds(name),
    }
    detector = detector_class(settings)
    origin = start(name)
    rows = []
    for _, kind, camera_id, value in timeline(name):
        if kind == "rejected":
            detector.rejected(camera_id)
        elif kind == "gap":
            detector.gap(camera_id)
        elif kind == "frame":
            for window in detector.process(json.loads(json.dumps(value))):
                if not window["healthy"]:
                    continue
                seconds = (
                    datetime.fromisoformat(window["start"]) - origin
                ).total_seconds()
                ready = window["readiness"] != INSUFFICIENT
                rows.append(
                    [
                        seconds,
                        window["count"],
                        window["samples"],
                        window["readiness"],
                        window["expected"] if ready else None,
                    ]
                )
    return rows


@pytest.mark.parametrize("percentile, value", EXPECTED["percentile"]["rows"])
def test_48_ct5_23_nearest_rank_lower_percentile(percentile, value):
    # Samples 4, 0, 8, 1, 2: sorted [0, 1, 2, 4, 8], so 40 % gives 1.
    spec = EXPECTED["percentile"]
    settings = {**DATA["settings"], "lower_percentile": percentile}
    rows = detector_windows("percentile", settings)
    scored = next(row for row in rows if row[0] == spec["scored_window"])
    assert scored[2] == spec["samples"]
    assert scored[4] == value


def test_48_ct5_24_healthy_window_learned_once_including_zero():
    # Seven windows of five frames each: seven samples, four of them zero.
    name = "learn"
    harness = Harness(name).run(timeline(name))
    check_copy(harness.copy(1), EXPECTED["copies"][name]["1"], 1)


def test_48_ct5_25_invalid_windows_add_no_sample():
    # A stretch over 5 s, a rejected frame and a reader gap: three of seven
    # windows give no sample, although they had tracks.
    name = "invalid"
    harness = Harness(name).run(timeline(name))
    check_copy(harness.copy(1), EXPECTED["copies"][name]["1"], 1)


def test_48_ct5_26_sample_goes_to_local_hour_of_window_start():
    # W = 7 s: the window from 10:59:58 to 11:00:05 local time is hour 10.
    name = "hour"
    harness = Harness(name).run(timeline(name))
    check_copy(harness.copy(1), EXPECTED["copies"][name]["1"], 1)


def test_48_ct5_27_baseline_records_count_window_timezone_id_feature():
    name = "learn"
    found = Harness(name).run(timeline(name)).copy(1)
    assert found is not None
    assert isinstance(found["baseline_id"], str) and found["baseline_id"]
    assert found["camera_id"] == 1
    assert found["feature"] == EXPECTED["feature"]
    assert found["timezone"] == DATA["settings"]["timezone"]
    assert found["window_seconds"] == DATA["settings"]["window_seconds"]
    assert len(found["sample_counts"]) == 24
    assert (
        sum(found["sample_counts"])
        == EXPECTED["copies"][name]["1"]["sample_counts"]["9"]
    )
    assert len(found["expected"]) == 24 and len(found["readiness"]) == 24


def test_48_ct5_28_first_scored_window_is_where_n_activity_is_reached():
    # N_activity = 5: the fifth window has 4 samples before it, the sixth 5.
    assert detector_windows("threshold") == EXPECTED["windows"]["threshold"]


def test_48_ct5_29_current_zero_does_not_change_its_own_threshold():
    # Before the window at 80 s: three zeros and five ones, so 40 % gives 1.
    # Learning its zero first would give 0 and Low expected activity; that
    # shows only at the next window.
    assert detector_windows("own_zero") == EXPECTED["windows"]["own_zero"]


@pytest.mark.parametrize(
    "row", EXPECTED["readiness_rows"], ids=["ready", "low_activity", "insufficient"]
)
def test_48_ct5_30_insufficient_and_low_expected_activity_with_equality(row):
    # Five samples whose lower percentile is 1: equal to N_activity = 5 and
    # A_min = 1 is Ready.
    name = "readiness"
    hour = EXPECTED["readiness_hour"]
    found = Harness(name, row["changes"]).run(timeline(name)).copy(1)
    assert found is not None
    readiness = [INSUFFICIENT] * 24
    readiness[hour] = row["readiness"]
    assert found["readiness"] == readiness
    assert found["sample_counts"][hour] == len(case(name)["cameras"]["1"])
    if row["expected"] is not None:
        assert found["expected"][hour] == row["expected"]


def test_48_ct5_31_cameras_and_hours_are_independent():
    # Camera 1 is Ready in hour 9 and Insufficient in hour 10; camera 2 has
    # two samples and its last window has a gap.
    name = "two_cameras"
    harness = Harness(name).run(timeline(name))
    for camera, spec in EXPECTED["copies"][name].items():
        check_copy(harness.copy(int(camera)), spec, int(camera))


def test_48_ct5_32_no_learning_before_first_enabled_save():
    name = "enable"
    harness = Harness(name).run(timeline(name))
    before = harness.checks["before_save"][1]
    assert before is None or (
        sum(before["sample_counts"]) == 0
        and all(value == INSUFFICIENT for value in before["readiness"])
    )
    # Saved during the fourth window: it is not learned, the next three are.
    check_copy(
        harness.checks["enabled"][1], EXPECTED["checks"][name]["enabled"]["1"], 1
    )


def test_48_ct5_33_disable_pauses_and_re_enable_resumes_same_baseline():
    name = "enable"
    harness = Harness(name).run(timeline(name))
    for label in ("disabled", "resumed"):
        check_copy(harness.checks[label][1], EXPECTED["checks"][name][label]["1"], 1)
    ids = {
        harness.checks[label][1]["baseline_id"]
        for label in ("enabled", "disabled", "resumed")
    }
    assert len(ids) == 1


def test_48_ct5_34_reset_while_enabled_clears_camera_only():
    name = "reset_enabled"
    harness = Harness(name).run(timeline(name))
    for label, expected in EXPECTED["checks"][name].items():
        for camera, spec in expected.items():
            check_copy(harness.checks[label][int(camera)], spec, int(camera))
    assert harness.store.get(1, NAME)["enabled"] is True
    ids = {
        harness.checks[label][2]["baseline_id"] for label in EXPECTED["checks"][name]
    }
    assert len(ids) == 1


def test_48_ct5_35_reset_while_disabled_stays_zero_until_enabled():
    name = "reset_disabled"
    harness = Harness(name).run(timeline(name))
    for label, expected in EXPECTED["checks"][name].items():
        check_copy(harness.checks[label][1], expected["1"], 1)


def test_48_ct5_36_state_holds_aggregates_only():
    # No frame, track or frame time of a window before the last two learned
    # ones is kept: only counts per value and the learned position.
    name = "learn"
    items = timeline(name)
    harness = Harness(name).run(items)
    state = json.dumps(harness.adapter.export_state())
    windows = sum(1 for entry in case(name)["cameras"]["1"] if is_window(entry))
    old = [
        value
        for seconds, kind, _, value in items
        if kind == "frame" and seconds < (windows - 2) * window_seconds(name)
    ]
    assert old
    for found in old:
        assert found["frame_time"] not in state
        assert found["record_id"] not in state
        for detection in found["detections"]:
            assert detection["object_track_id"] not in state


def test_48_ct5_37_export_restore_continues_identically():
    name = "learn"
    split = case(name)["restore_after"]
    items = timeline(name)
    straight = Harness(name).run(items)

    harness = Harness(name).run([item for item in items if item[0] < split])
    state = json.loads(json.dumps(harness.adapter.export_state()))
    harness.adapter = adapter_instance()
    harness.adapter.restore_state(state)
    harness.run([item for item in items if item[0] >= split])

    assert harness.copy(1) == straight.copy(1)
    check_copy(harness.copy(1), EXPECTED["copies"][name]["1"], 1)
