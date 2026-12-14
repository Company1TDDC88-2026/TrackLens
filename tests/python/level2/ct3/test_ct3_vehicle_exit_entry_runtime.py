"""#868 / FR-273: real discovery, frame reader, event files and checkpoints.

US-035 cases 1–23 use the fictional fixtures of #862–#867. No detector is
substituted and no adapter method is patched. A restart constructs a fresh
FrameRulesRuntime against the same files, as specified by #832/#834.
Only a missing runtime/vehicle integration contract is an expected failure;
bad fixtures, imports, output container types and fault injection are errors.

Since #1110 (FR-363) the rule runs only on cameras with a saved file whose
enabled is true. VehicleRuntime writes that file directly for every camera of
the case unless told otherwise, so the #868 tests hold before and after #1110.
48-CT1-9..11 test the switch itself.
"""

import copy
import hashlib
import json
import logging
import os
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.derivation.frame_rules import FrameRulesRuntime
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore
from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct3"
MANIFEST = json.loads((SAMPLES / "vehicle-exit-entry-868/scenarios.json").read_text())
RULE = "vehicle_exit_entry"
FILES = ("vehicle_exit.rule.jsonl", "vehicle_entry.rule.jsonl")
BUFFER_NAME = "20261118T090000.000000Z.jsonl"
NEXT_BUFFER_NAME = "20261118T090010.000000Z.jsonl"


class VehicleRuntimeMismatch(AssertionError):
    """The real vehicle adapter's runtime contract or behavior is missing."""


pytestmark = pytest.mark.issue(868)


def require(condition, message):
    if not condition:
        raise VehicleRuntimeMismatch(message)


def scenario(issue, name, phase="full"):
    """Validate input and independent expected projections before discovery."""
    folder = SAMPLES / f"vehicle-exit-entry-{issue}"
    indexed = json.loads(
        (folder / ("cases.json" if issue == 863 else "scenarios.json")).read_text()
    )
    spec = indexed["cases" if issue == 863 else "scenarios"][name]
    rows = [
        json.loads(line)
        for line in (folder / spec.get("frames", "frames.jsonl"))
        .read_text()
        .splitlines()
    ]
    if issue == 863:
        rows = [{"message": row} for row in rows]
    else:
        rows = [
            row
            for row in rows
            if row["scenario"] == name and row.get("phase", "full") == phase
        ]
        count = spec["phases"][phase] if "phases" in spec else spec["frame_count"]
        assert len(rows) == count, (issue, name, phase)
    assert rows, (issue, name, phase)
    cameras, frames = {}, []
    for number, row in enumerate(rows, start=1):
        camera_id = row.get("camera_id", 1)
        config = folder / f"camera_{camera_id}.json"
        if not config.exists():
            config = folder / spec.get("camera", "camera.json")
        camera = replace(load_camera_config(config), camera_id=camera_id)
        cameras[camera_id] = camera
        kind, frame = normalise_frame(
            json.dumps(row["message"]), camera, f"{camera_id}/{BUFFER_NAME}:{number}"
        )
        assert kind == "frame", (name, phase, number, frame)
        frames.append(frame)
    expected = json.loads(
        (
            DATA / f"expected_results/ct3/vehicle-exit-entry-{issue}/events.json"
        ).read_text()
    )[name]
    if issue == 862:
        assert len(expected) == len(rows), name
        expected = [event for batch in expected for event in batch]
    elif isinstance(expected, dict):
        expected = expected[phase]
    assert isinstance(expected, list), (name, expected)
    return {
        "rows": rows,
        "frames": frames,
        "cameras": cameras,
        "expected": expected,
        "overrides": spec.get("configuration_overrides", spec.get("configuration", {})),
    }


def compare(actual, expected):
    require(len(actual) == len(expected), f"expected {expected!r}, got {actual!r}")

    # Different cameras and output files have independent publication order.
    def key(event):
        return (
            event["event_type"],
            event["object_track_id"],
            event.get("camera_id", 1),
        )

    for event, wanted in zip(
        sorted(actual, key=key), sorted(expected, key=key), strict=True
    ):
        require(
            wanted.keys() <= event.keys(),
            f"missing fields: {wanted.keys() - event.keys()}",
        )
        projected = {
            field: event.get(field) for field in wanted if field != "attributes"
        }
        plain = {
            field: value for field, value in wanted.items() if field != "attributes"
        }
        require(projected == plain, f"expected {plain!r}, got {projected!r}")
        for field, value in wanted.get("attributes", {}).items():
            actual_value = event.get("attributes", {}).get(field)
            wanted_value = (
                pytest.approx(value, abs=1e-6) if field == "distance" else value
            )
            require(
                actual_value == wanted_value,
                f"attribute {field}: {actual_value!r} != {value!r}",
            )


class VehicleRuntime:
    """enabled: the camera ids given a saved enabled file, all by default."""

    def __init__(self, folder, monkeypatch, case, enabled=None):
        self.folder, self.monkeypatch = folder, monkeypatch
        self.frames, self.out = folder / "frames", folder / "derived"
        self.defaults, self.rules = folder / "defaults", folder / "rules"
        shutil.copytree(ROOT / "config/defaults", self.defaults)
        self.default_file = self.defaults / f"{RULE}.json"
        defaults = json.loads(self.default_file.read_text())
        for name, value in case["overrides"].items():
            defaults[name]["default"] = copy.deepcopy(value)
        self.default_file.write_text(json.dumps(defaults))
        self.cameras = list(case["cameras"].values())
        self.runtime = None
        self.paths = {}
        for camera_id in case["cameras"] if enabled is None else enabled:
            self.enable(camera_id)

    def rule_file(self, camera_id):
        return self.rules / "default" / str(camera_id) / f"{RULE}.json"

    def enable(self, camera_id, enabled=True):
        """Write the camera's saved file (#1110) as ConfigurationStore does."""
        rule = {"camera_id": camera_id, "enabled": enabled}
        content = json.dumps(rule, sort_keys=True).encode()
        version = hashlib.sha256(content).hexdigest()[:16]
        path = self.rule_file(camera_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"version": version, **rule}, indent=2) + "\n")

    def activate(self):
        self.monkeypatch.setenv("DEFAULTS_DIR", str(self.defaults))
        self.monkeypatch.setenv("RULES_DIR", str(self.rules))

    def start(self):
        self.activate()
        self.runtime = FrameRulesRuntime(
            self.frames, self.out, self.cameras, ConfigurationStore()
        )
        require(
            RULE in self.runtime.adapters,
            "#868: real vehicle_exit_entry adapter was not discovered/enabled",
        )
        return self.runtime

    def write(self, rows):
        for row in rows:
            camera_id = row.get("camera_id", 1)
            path = self.paths.setdefault(
                camera_id, self.frames / str(camera_id) / BUFFER_NAME
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as sink:
                sink.write(json.dumps(row["message"]) + "\n")

    def step(self):
        self.activate()
        if self.runtime is None:
            self.start()
        returned = self.runtime.step()
        assert isinstance(returned, dict), returned
        assert isinstance(returned[RULE], list), returned
        return returned[RULE]

    def run(self, rows):
        decided = []
        for row in rows:
            self.write([row])
            decided.extend(self.step())
        return decided

    def published(self):
        events = []
        for filename in FILES:
            path = self.out / "micro_event" / filename
            if path.exists():
                rows = [json.loads(line) for line in path.read_text().splitlines()]
                assert all(isinstance(row, dict) for row in rows), rows
                require(
                    all(
                        f"{row.get('event_type')}.{row.get('detector')}.jsonl"
                        == filename
                        for row in rows
                    ),
                    filename,
                )
                events.extend(rows)
        return events

    def checkpoint(self):
        path = self.out / "frame_detectors" / f"{RULE}.json"
        require(path.exists(), "#868: no committed vehicle checkpoint")
        return json.loads(path.read_text())


def checked_run(folder, monkeypatch, case):
    runtime = VehicleRuntime(folder, monkeypatch, case)
    decided = runtime.run(case["rows"])
    compare(decided, case["expected"])
    published = runtime.published()
    compare(published, case["expected"])
    require(
        sorted(published, key=lambda e: e["event_id"])
        == sorted(decided, key=lambda e: e["event_id"]),
        "dispatcher changed adapter events during publication",
    )
    return runtime


@pytest.mark.parametrize(
    "spec",
    MANIFEST["cases"],
    ids=lambda spec: f"case-{spec['case']:02}-{spec['scenario']}",
)
def test_47_ct3_114_synthetic_cases_through_dispatcher(tmp_path, monkeypatch, spec):
    names = [spec["scenario"]]
    if spec["positive_control"]:
        names.append(spec["positive_control"])
    prepared = [scenario(spec["issue"], name) for name in names]
    if not prepared[0]["expected"]:
        assert len(prepared) == 2 and prepared[1]["expected"], spec
    for index, case in enumerate(prepared):
        checked_run(tmp_path / str(index), monkeypatch, case)


def timing_case(spec):
    """#1178 moves the late entry to the first car observation after 1 s."""
    if spec["scenario"] != "case-18-new-car-after-40-seconds":
        return spec
    return pytest.param(
        spec,
        marks=pytest.mark.issue(1178),
    )


@pytest.mark.parametrize(
    "spec",
    [timing_case(spec) for spec in MANIFEST["timing"]],
    ids=lambda spec: spec["scenario"],
)
def test_47_ct3_115_events_are_written_on_the_completing_frame(
    tmp_path, monkeypatch, spec
):
    case = scenario(spec["issue"], spec["scenario"])
    assert case["expected"] and spec["frame"] < len(case["rows"])
    runtime = VehicleRuntime(tmp_path, monkeypatch, case)
    for index, row in enumerate(case["rows"]):
        runtime.write([row])
        runtime.step()
        compare(runtime.published(), case["expected"] if index >= spec["frame"] else [])
    before = runtime.published()
    runtime.step()
    require(runtime.published() == before, "idle step repeated a published event")


def test_47_ct3_116_defaults_run_with_a_saved_enabled_camera_rule(
    tmp_path, monkeypatch
):
    case = scenario(864, "case-01-exit-first-observation")
    runtime = checked_run(tmp_path, monkeypatch, case)
    saved = [path for path in runtime.rules.rglob("*") if path.is_file()]
    assert saved == [runtime.rule_file(1)], "only the enabled file is saved"
    assert runtime.runtime.store.dir == runtime.rules / "default"


@pytest.mark.parametrize(
    "invalid", MANIFEST["invalid_defaults"], ids=lambda spec: spec["kind"]
)
def test_47_ct3_117_invalid_defaults_disable_the_adapter_and_log(
    tmp_path, monkeypatch, caplog, invalid
):
    case = scenario(864, "case-01-exit-first-observation")
    runtime = VehicleRuntime(tmp_path / "invalid", monkeypatch, case)
    if invalid["kind"] == "missing":
        runtime.default_file.unlink()
    else:
        defaults = json.loads(runtime.default_file.read_text())
        # FR-280: remembered frames must never exceed the 600 s buffer.
        defaults[invalid["field"]]["default"] = invalid["value"]
        runtime.default_file.write_text(json.dumps(defaults))
    with caplog.at_level(logging.ERROR):
        runtime.run(case["rows"])
    compare(runtime.published(), [])
    logs = [
        r.getMessage() for r in caplog.records if r.name.endswith("vehicle_exit_entry")
    ]
    require(bool(logs), "invalid vehicle defaults were not logged by the adapter")
    if invalid["kind"] == "value":
        require(
            any(
                invalid["field"] in line and str(invalid["value"]) in line
                for line in logs
            ),
            str(logs),
        )
    checked_run(tmp_path / "control", monkeypatch, case)


@pytest.mark.parametrize("name", ["payload-exit", "payload-entry"])
def test_47_ct3_118_published_events_keep_fields_and_identity(
    tmp_path, monkeypatch, name
):
    case = scenario(865, name)
    # These are the full D1–D3 payloads, with version/id derived independently.
    defaults = json.loads((ROOT / "config/defaults" / f"{RULE}.json").read_text())
    version = hashlib.sha256(json.dumps(defaults, sort_keys=True).encode()).hexdigest()[
        :16
    ]
    for wanted in case["expected"]:
        source = [
            frame
            for frame in case["frames"]
            if frame["frame_time"] == wanted["event_time"]
        ]
        assert len(source) == 1, wanted
        wanted["schema_version"] = source[0]["schema_version"]
        wanted["config_version"] = version
        wanted["event_id"] = event_id(
            **{
                key: wanted[key]
                for key in (
                    "camera_id",
                    "object_track_id",
                    "related_track_id",
                    "event_type",
                    "detector",
                    "zone_id",
                    "event_time",
                    "schema_version",
                    "config_version",
                )
            }
        )
    checked_run(tmp_path, monkeypatch, case)


def history_case(tmp_path, monkeypatch, name, cause=None, restart=False):
    phases = ("before", "repeat", "new-person", "other-camera")
    cases = {phase: scenario(866, name, phase) for phase in phases}
    assert cases["before"]["expected"] and cases["new-person"]["expected"]
    assert not cases["repeat"]["expected"]
    setup = copy.deepcopy(cases["before"])
    setup["cameras"].update(cases["other-camera"]["cameras"])
    runtime = checked_run(tmp_path, monkeypatch, setup)
    expected = list(cases["before"]["expected"])
    if restart:
        runtime.start()
        require(runtime.step() == [], "restart read an already committed frame")
    if cause == "config_version":
        defaults = json.loads(runtime.default_file.read_text())
        override = MANIFEST["reset_override"]
        defaults[override["field"]]["default"] = override["value"]
        runtime.default_file.write_text(json.dumps(defaults))
    elif cause == "missing_buffer":
        for camera_id, path in runtime.paths.items():
            path.unlink()
            runtime.paths[camera_id] = path.with_name(NEXT_BUFFER_NAME)
    # backwards_time is carried by the fixture, not a direct reset() call.
    for phase in phases[1:]:
        decided = runtime.run(cases[phase]["rows"])
        compare(decided, cases[phase]["expected"])
        expected.extend(cases[phase]["expected"])
        compare(runtime.published(), expected)
    return runtime


@pytest.mark.parametrize("cause", MANIFEST["resets"])
def test_47_ct3_119_runtime_resets_keep_emitted_history(
    tmp_path, monkeypatch, caplog, cause
):
    with caplog.at_level(logging.INFO):
        history_case(tmp_path, monkeypatch, f"reset-both-{cause}", cause=cause)
    require(
        any(
            RULE in r.getMessage() and f"camera 1 reset {cause}" in r.getMessage()
            for r in caplog.records
        ),
        f"runtime did not issue {cause} reset",
    )


@pytest.mark.parametrize(
    "spec",
    [timing_case(spec) for spec in MANIFEST["timing"] if "restart_after" in spec],
    ids=lambda spec: spec["scenario"],
)
def test_47_ct3_120_restart_restores_active_person_and_stopped_car(
    tmp_path, monkeypatch, spec
):
    case = scenario(spec["issue"], spec["scenario"])
    split = spec["restart_after"]
    assert 0 < split <= spec["frame"] < len(case["rows"])
    control = checked_run(tmp_path / "control", monkeypatch, case)
    recovering = VehicleRuntime(tmp_path / "restart", monkeypatch, case)
    recovering.run(case["rows"][:split])
    compare(recovering.published(), [])
    checkpoint = recovering.checkpoint()
    require(bool(checkpoint["state"]), "active vehicle/person state was not exported")
    old_adapter = recovering.runtime.adapters[RULE]
    recovering.start()
    require(
        recovering.runtime.adapters[RULE] is not old_adapter,
        "restart reused the previous detector",
    )
    require(
        recovering.checkpoint() == checkpoint,
        "startup changed the committed checkpoint",
    )
    require(recovering.step() == [], "restart replayed committed prefix frames")
    for index, row in enumerate(case["rows"][split:], start=split):
        recovering.write([row])
        recovering.step()
        compare(
            recovering.published(), case["expected"] if index >= spec["frame"] else []
        )
    require(
        recovering.published() == control.published(),
        "restored events differ from uninterrupted events",
    )
    recovering.start()
    recovering.step()
    require(
        recovering.published() == control.published(),
        "second restart repeated an event",
    )


def test_47_ct3_121_restart_preserves_both_emitted_histories(tmp_path, monkeypatch):
    history_case(tmp_path, monkeypatch, "restart-both-checkpoint", restart=True)


class ProcessStopped(BaseException):
    """Simulate termination outside the runtime's normal error handler."""


@pytest.mark.parametrize("when", MANIFEST["publication_faults"])
def test_47_ct3_122_pending_events_survive_interrupted_publication(
    tmp_path, monkeypatch, when
):
    case = scenario(866, "restart-both-checkpoint", "before")
    control = checked_run(tmp_path / "control", monkeypatch, case)
    recovering = VehicleRuntime(tmp_path / "restart", monkeypatch, case)
    recovering.start()
    recovering.write(case["rows"])
    real_replace = os.replace
    fired = False

    def interrupt(source, target):
        nonlocal fired
        selected = (
            Path(target).parent == recovering.out / "micro_event"
            and Path(target).name in FILES
        )
        if selected and not fired:
            fired = True
            if when == "after":
                real_replace(source, target)
            raise ProcessStopped()
        return real_replace(source, target)

    with monkeypatch.context() as fault:
        fault.setattr(os, "replace", interrupt)
        with pytest.raises(ProcessStopped):
            recovering.step()
    assert fired, "the injection must interrupt a real event-file replacement"
    require(
        recovering.checkpoint()["pending"] == control.published()
        or sorted(recovering.checkpoint()["pending"], key=lambda e: e["event_id"])
        == sorted(control.published(), key=lambda e: e["event_id"]),
        "checkpoint lost or changed the decided events",
    )
    recovering.start()
    recovering.step()
    require(
        recovering.published() == control.published(),
        "pending publication lost/changed/repeated an event",
    )
    require(
        recovering.checkpoint()["pending"] == [],
        "pending publication was not acknowledged",
    )
    recovering.start()
    recovering.step()
    require(
        recovering.published() == control.published(), "retry repeated a pending event"
    )


def camera_positions(runtime):
    """The committed vehicle checkpoint's camera entries by camera id."""
    return {entry["camera_id"]: entry for entry in runtime.checkpoint()["cameras"]}


@pytest.mark.issue(1110)
def test_48_ct1_9_camera_without_a_saved_file_writes_no_event(tmp_path, monkeypatch):
    case = scenario(864, "case-01-exit-first-observation")
    assert case["expected"], "the frames give events when the camera is enabled"
    checked_run(tmp_path / "control", monkeypatch, case)
    runtime = VehicleRuntime(tmp_path / "unsaved", monkeypatch, case, enabled=())

    decided = runtime.run(case["rows"])

    assert decided == []
    for filename in FILES:
        path = runtime.out / "micro_event" / filename
        assert not path.exists() or path.read_text() == "", filename
    assert not runtime.rules.exists()


@pytest.mark.issue(1110)
def test_48_ct1_10_enabling_camera_1_leaves_camera_2_disabled(tmp_path, monkeypatch):
    case = scenario(864, "case-01-exit-first-observation")
    assert case["expected"]
    both = copy.deepcopy(case)
    both["cameras"][2] = replace(case["cameras"][1], camera_id=2)
    both["rows"] = case["rows"] + [{**row, "camera_id": 2} for row in case["rows"]]
    runtime = VehicleRuntime(tmp_path, monkeypatch, both, enabled=(1,))

    decided = runtime.run(both["rows"])

    compare(decided, case["expected"])
    published = runtime.published()
    compare(published, case["expected"])
    assert {event["camera_id"] for event in published} == {1}
    assert camera_positions(runtime)[2]["version"] is None


@pytest.mark.issue(1110)
def test_48_ct1_11_frames_received_while_off_give_no_event_after_on(
    tmp_path, monkeypatch
):
    case = scenario(864, "case-01-exit-first-observation")
    assert case["expected"]
    runtime = VehicleRuntime(tmp_path, monkeypatch, case)
    runtime.enable(1, enabled=False)

    off = runtime.run(case["rows"])
    runtime.enable(1)
    on = runtime.step()

    assert off == [] and on == []
    assert runtime.published() == []
    assert camera_positions(runtime)[1]["version"] is not None, "the rule is on again"
