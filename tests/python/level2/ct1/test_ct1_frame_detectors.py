"""#832 CT1: frame detectors register through their own modules (ADR 0021,
decisions 4 and 7, and the runtime contract of 2026-11-16, point 3).
47-CT1-8 to 47-CT1-20.

The adapter contract is the one proposed on #832 for the tests:

    company1/derivation/frame_detectors/<module>.py, found without a list
    (modules whose names start with "_" are not detectors), each with
        NAME, EVENT_FILES (owned files in <out>/micro_event/), create()
    and the detector from create() with
        configuration(camera_id, store) -> dict with "version" | None
        process(frame, configuration) -> list of events
        rejected(camera_id, rejection)
        reset(camera_id, cause), cause "config_version", "backwards_time"
            or "missing_buffer", called before the frame that causes it
        export_state() -> dict, restore_state(state)

The runtime is #640's FrameRulesRuntime(frames_dir, out, cameras, store)
.step(), run in this process; a restart is a new runtime with the same out.
The synthetic adapters are in tests/python/ct1_frame_adapters/. Each test
copies the ones it needs into its own folder, adds that folder to the
package's __path__ and reads the adapters' calls from FRAME_ADAPTER_TEST_LOG.
Frames are synthetic (R3), from tests/data/samples_data/ct1/frame_detectors.json.
"""

import copy
import importlib
import json
import logging
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from company1.config import load_cameras
from company1.ingestion.frame_buffer import read_frames
from company1.rules.config import ConfigurationStore

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct1/frame_detectors.json").read_text()
)
DATA = ROOT / "tests/data/samples_data/ct1/frame_detectors"
ADAPTERS = ROOT / "tests/python/ct1_frame_adapters"
PACKAGE = "company1.derivation.frame_detectors"
RUNTIME = "company1.derivation.frame_rules"
ORIGIN = datetime.fromisoformat(CASE["origin"])
FOLDER = "ct1_adapters"

pytestmark = [
    pytest.mark.issue(832),
]


def timestamp(t):
    return (ORIGIN + timedelta(seconds=t)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def frame_line(spec):
    """A frame.v1 message as capture stores it."""
    data = {"channel_id": 1, "timestamp": timestamp(spec["t"])}
    if spec.get("d") is not None:
        data["detections"] = []
        for track, class_type, box in spec["d"]:
            detection = {
                "object_track_id": CASE["tracks"][track],
                "bounding_box": copy.deepcopy(CASE["boxes"][box]),
            }
            if class_type is not None:
                detection["class"] = {"type": class_type, "score": 0.9}
            data["detections"].append(detection)
    if spec.get("ended"):
        data["track_events"] = [
            {"type": "TrackEnded", "object_track_id": CASE["tracks"][track]}
            for track in spec["ended"]
        ]
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "method": "data-hub_v1:topicSample",
            "params": {
                "data": data,
                "instance": {"channel_id": 1},
                "isHistorical": False,
                "subscriptionId": "subscription0",
                "timestamp": timestamp(spec["t"] + 0.25),
                "topic": "com.axis.scene.frame.v1",
            },
        }
    )


def file_name(index):
    return f"20261117T0900{10 * index:02d}.000000Z.jsonl"


class Detectors:
    """A frame buffer, synthetic adapters and an output folder for one test."""

    def __init__(self, tmp_path, monkeypatch, adapters, cameras=(1, 2)):
        package = importlib.import_module(PACKAGE)
        self.tmp = tmp_path
        self.frames = tmp_path / "frames"
        self.out = tmp_path / "derived"
        folder = tmp_path / FOLDER
        folder.mkdir(parents=True)
        for name in ("_ct1_recorder", *adapters):
            shutil.copy(ADAPTERS / f"{name}.py", folder)
        for key in list(sys.modules):
            if key.startswith(f"{PACKAGE}.") and "ct1_" in key:
                monkeypatch.delitem(sys.modules, key)
        # imported again, so discovery at import time also sees this folder
        monkeypatch.delitem(sys.modules, RUNTIME, raising=False)
        base = [path for path in package.__path__ if not path.endswith(FOLDER)]
        monkeypatch.setattr(package, "__path__", [*base, str(folder)])
        importlib.invalidate_caches()
        defaults = tmp_path / "defaults"
        shutil.copytree(ROOT / "config/defaults", defaults)
        shutil.copytree(DATA / "defaults", defaults, dirs_exist_ok=True)
        self.log = tmp_path / "adapter_calls.jsonl"
        self.config_file = tmp_path / "adapter_config.json"
        monkeypatch.setenv("DEFAULTS_DIR", str(defaults))
        monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
        monkeypatch.setenv("FRAME_ADAPTER_TEST_LOG", str(self.log))
        monkeypatch.setenv("FRAME_ADAPTER_TEST_CONFIG", str(self.config_file))
        self.cameras = load_cameras(
            ",".join(str(ROOT / CASE["cameras"][n - 1]) for n in cameras)
        )
        self.store = ConfigurationStore()
        self.runtime = None

    def write(self, camera, sequence, file=0):
        path = self.frames / str(camera) / file_name(file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as sink:
            for spec in CASE["sequences"][sequence]:
                sink.write(frame_line(spec) + "\n")

    def write_line(self, camera, line, file=0):
        path = self.frames / str(camera) / file_name(file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as sink:
            sink.write(line + "\n")

    def configure(self, configs):
        self.config_file.write_text(json.dumps(configs))

    def start(self):
        """A new runtime: the process starts, or restarts with the same out."""
        module = importlib.import_module(RUNTIME)
        self.runtime = module.FrameRulesRuntime(
            self.frames, self.out, self.cameras, self.store
        )
        return self.runtime

    def step(self):
        if self.runtime is None:
            self.start()
        self.runtime.step()

    def calls(self, adapter, call=None, camera=None):
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [
            entry
            for entry in map(json.loads, lines)
            if entry["adapter"] == adapter
            and (call is None or entry["call"] == call)
            and (camera is None or entry.get("camera_id") == camera)
        ]

    def frames_of(self, adapter, camera):
        return [c["frame"] for c in self.calls(adapter, "process", camera)]

    def buffer(self, camera, kind="frame"):
        """What read_frames gives for the camera's whole buffer, as JSON."""
        camera = next(c for c in self.cameras if c.camera_id == camera)
        items = [i for k, i, _ in read_frames(self.frames, camera) if k == kind]
        return json.loads(json.dumps(items))


def errors_naming(caplog, text):
    return [
        r
        for r in caplog.records
        if r.levelno >= logging.ERROR
        and (
            text in r.getMessage()
            or text in (r.exc_text or "")
            or (r.exc_info is not None and text in str(r.exc_info[1]))
        )
    ]


@pytest.fixture
def caplog_warnings(caplog):
    caplog.set_level(logging.WARNING)
    return caplog


def test_47_ct1_8_adapters_in_the_package_are_found_without_a_list(
    tmp_path, monkeypatch
):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha", "ct1_test_beta"])
    detectors.write(1, "mixed")
    detectors.write(2, "more")

    detectors.step()

    for adapter in ("ct1_test_alpha", "ct1_test_beta"):
        assert len(detectors.calls(adapter, "create")) == 1, adapter
        for camera in (1, 2):
            assert detectors.frames_of(adapter, camera) == detectors.buffer(camera), (
                adapter,
                camera,
            )


def test_47_ct1_9_a_duplicate_name_is_refused_and_the_first_one_runs(
    tmp_path, monkeypatch, caplog_warnings
):
    detectors = Detectors(
        tmp_path, monkeypatch, ["ct1_test_alpha", "ct1_test_dup_name"]
    )
    detectors.write(1, "mixed")

    detectors.step()

    assert detectors.frames_of("ct1_test_alpha", 1) == detectors.buffer(1)
    assert detectors.calls("ct1_test_dup_name", "process") == []
    assert errors_naming(caplog_warnings, "ct1_test_alpha"), "no error names it"


@pytest.mark.parametrize(
    "adapter, taken",
    [
        ("ct1_test_dup_file", "ct1_test_alpha.rule.jsonl"),
        ("ct1_test_takes_fz", "forbidden_zone.rule.jsonl"),
        ("ct1_test_takes_ld", "long_dwell.rule.jsonl"),
    ],
)
def test_47_ct1_10_a_taken_event_file_is_refused(
    tmp_path, monkeypatch, caplog_warnings, adapter, taken
):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha", adapter])
    detectors.write(1, "mixed")

    detectors.step()

    assert detectors.frames_of("ct1_test_alpha", 1) == detectors.buffer(1)
    assert detectors.calls(adapter, "process") == []
    assert errors_naming(caplog_warnings, taken), "no error names the file"


def test_47_ct1_11_an_import_or_create_failure_disables_only_that_adapter(
    tmp_path, monkeypatch, caplog_warnings
):
    detectors = Detectors(
        tmp_path,
        monkeypatch,
        ["ct1_test_alpha", "ct1_test_broken_create", "ct1_test_broken_import"],
    )
    detectors.write(1, "mixed")
    detectors.write(2, "more")

    detectors.step()

    for camera in (1, 2):
        assert detectors.frames_of("ct1_test_alpha", camera) == detectors.buffer(camera)
    for broken in ("ct1_test_broken_create", "ct1_test_broken_import"):
        assert errors_naming(caplog_warnings, broken), broken


def test_47_ct1_12_a_restore_failure_disables_only_that_adapter(
    tmp_path, monkeypatch, caplog_warnings
):
    detectors = Detectors(
        tmp_path, monkeypatch, ["ct1_test_alpha", "ct1_test_broken_restore"]
    )
    detectors.write(1, "mixed")
    detectors.step()
    processed = len(detectors.calls("ct1_test_broken_restore", "process"))
    assert processed == len(detectors.buffer(1))

    detectors.write(1, "more", file=1)
    detectors.start()  # a restart
    detectors.step()

    restores = detectors.calls("ct1_test_broken_restore", "restore")
    assert [r["state"] for r in restores] == [{"frames": processed}]
    assert len(detectors.calls("ct1_test_broken_restore", "process")) == processed
    assert errors_naming(caplog_warnings, "ct1_test_broken_restore")
    seen = [f["raw_ref"] for f in detectors.frames_of("ct1_test_alpha", 1)]
    for frame in detectors.buffer(1)[-len(CASE["sequences"]["more"]) :]:
        assert frame["raw_ref"] in seen, "alpha stopped after the restart"


def test_47_ct1_13_a_processing_error_stops_no_other_camera_or_adapter(
    tmp_path, monkeypatch
):
    detectors = Detectors(
        tmp_path, monkeypatch, ["ct1_test_alpha", "ct1_test_broken_process"]
    )
    for camera in (1, 2):
        detectors.write(camera, "mixed")
    detectors.step()
    for camera in (1, 2):
        detectors.write(camera, "more", file=1)
    detectors.step()

    for camera in (1, 2):
        assert detectors.frames_of("ct1_test_alpha", camera) == detectors.buffer(
            camera
        ), camera
    assert detectors.frames_of("ct1_test_broken_process", 2) == detectors.buffer(2)


def test_47_ct1_14_complete_frames_arrive_unchanged_in_capture_order(
    tmp_path, monkeypatch
):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha"])
    detectors.write(1, "mixed")
    detectors.step()
    detectors.write(1, "more")  # appended to the same file
    detectors.write(1, "more", file=1)
    detectors.step()

    frames = detectors.frames_of("ct1_test_alpha", 1)
    assert frames == detectors.buffer(1)  # each once, in file and line order
    classes = {d["class_type"] for f in frames for d in f["detections"]}
    assert {"Human", "Car", None} <= classes, "the dispatcher filtered classes"
    assert any(f["detections"] == [] for f in frames), "the empty frame is missing"
    assert any(f["ended_track_ids"] for f in frames), "ended_track_ids is missing"
    assert [c["version"] for c in detectors.calls("ct1_test_alpha", "process")] == [
        "v1"
    ] * len(frames)


def test_47_ct1_15_a_defaults_only_adapter_runs_without_a_saved_rule(
    tmp_path, monkeypatch
):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_defaults"])
    detectors.write(1, "mixed")
    detectors.write(2, "more")

    detectors.step()

    for camera in (1, 2):
        assert detectors.frames_of("ct1_test_defaults", camera) == detectors.buffer(
            camera
        ), camera
    assert not (tmp_path / "rules").exists() or not any(
        (tmp_path / "rules").rglob("*.json")
    ), "a rule was saved"


def test_47_ct1_16_a_new_configuration_version_resets_the_camera(tmp_path, monkeypatch):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha"])
    detectors.configure({"ct1_test_alpha": {"1": {"version": "v1"}}})
    for camera in (1, 2):
        detectors.write(camera, "mixed")
    detectors.step()
    detectors.configure({"ct1_test_alpha": {"1": {"version": "v2"}}})
    for camera in (1, 2):
        detectors.write(camera, "more", file=1)
    detectors.step()

    sequence = [
        c["version"] if c["call"] == "process" else c["cause"]
        for c in detectors.calls("ct1_test_alpha", camera=1)
        if c["call"] in ("process", "reset")
    ]
    last_v1 = len(sequence) - 1 - sequence[::-1].index("v1")
    first_v2 = sequence.index("v2")
    assert "config_version" in sequence[last_v1:first_v2], sequence
    camera_2 = detectors.calls("ct1_test_alpha", camera=2)
    first = next(i for i, c in enumerate(camera_2) if c["call"] == "process")
    assert not [
        c
        for c in camera_2[first:]
        if c["call"] == "reset" and c["cause"] == "config_version"
    ], "camera 2 was reset, though its version did not change"


def test_47_ct1_17_a_step_back_in_frame_time_resets_and_delivers_the_frame(
    tmp_path, monkeypatch
):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha"], cameras=(1,))
    detectors.write(1, "step_back")

    detectors.step()

    order = []
    for call in detectors.calls("ct1_test_alpha", camera=1):
        if call["call"] == "process":
            t = datetime.fromisoformat(call["frame"]["frame_time"]) - ORIGIN
            order.append(["process", round(t.total_seconds(), 6)])
        elif call["call"] == "reset" and call["cause"] == "backwards_time":
            order.append(["reset", "backwards_time"])
    assert order == CASE["step_back_order"]


def test_47_ct1_18_missing_frames_reset_without_invented_frames(tmp_path, monkeypatch):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha"], cameras=(1,))
    detectors.write(1, "mixed")
    detectors.step()
    before = detectors.frames_of("ct1_test_alpha", 1)
    (detectors.frames / "1" / file_name(0)).unlink()  # pruned before it was read on
    detectors.write(1, "more", file=1)

    detectors.step()

    calls = [
        c
        for c in detectors.calls("ct1_test_alpha", camera=1)
        if c["call"] == "process" or c.get("cause") == "missing_buffer"
    ]
    after = calls[len(before) :]
    assert [c["call"] for c in after] == ["reset"] + ["process"] * len(
        CASE["sequences"]["more"]
    )
    assert [c["frame"] for c in after[1:]] == detectors.buffer(1)


def test_47_ct1_19_rejected_lines_reach_the_adapter(tmp_path, monkeypatch):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha"], cameras=(1,))
    first, second = CASE["sequences"]["more"]
    detectors.write_line(1, frame_line(first))
    detectors.write_line(1, CASE["unparseable"])
    detectors.write_line(1, frame_line(second))

    detectors.step()

    calls = [
        c
        for c in detectors.calls("ct1_test_alpha", camera=1)
        if c["call"] in ("process", "rejected")
    ]
    assert [c["call"] for c in calls] == ["process", "rejected", "process"]
    assert [c["frame"] for c in (calls[0], calls[2])] == detectors.buffer(1)
    assert [calls[1]["rejection"]] == detectors.buffer(1, kind="rejection")
    assert calls[1]["rejection"]["reason"] == CASE["unparseable_reason"]


def test_47_ct1_20_legacy_forbidden_zone_and_long_dwell_states_load_unchanged(
    tmp_path, monkeypatch
):
    def run(folder, adapters):
        detectors = Detectors(folder, monkeypatch, adapters, cameras=(1,))
        version = detectors.store.save(
            1, CASE["legacy_rule"]["type"], copy.deepcopy(CASE["legacy_rule"]["values"])
        )
        detectors.out.mkdir(parents=True)
        for rule in ("forbidden_zone", "long_dwell"):
            legacy = (DATA / "legacy" / f"{rule}_state.json").read_text()
            path = detectors.out / f"{rule}_state.json"
            path.write_text(legacy.replace("VERSION", version))
        events = detectors.out / "micro_event"
        events.mkdir()
        (events / "forbidden_zone.rule.jsonl").write_text(
            CASE["legacy_existing_line"] + "\n"
        )
        detectors.write(1, "legacy")
        detectors.step()
        return detectors

    plain = run(tmp_path / "plain", [])
    with_adapters = run(tmp_path / "adapters", ["ct1_test_alpha", "ct1_test_beta"])

    assert with_adapters.frames_of("ct1_test_alpha", 1) == with_adapters.buffer(1)
    lines = (
        with_adapters.out / "micro_event" / "forbidden_zone.rule.jsonl"
    ).read_text()
    published = lines.splitlines()
    assert published[0] == CASE["legacy_existing_line"]
    assert [json.loads(line)["event_time"] for line in published[1:]] == [
        timestamp(CASE["legacy_event_t"])
    ], "the legacy cursor was not used"
    for name in (
        "micro_event/forbidden_zone.rule.jsonl",
        "forbidden_zone_state.json",
        "long_dwell_state.json",
    ):
        assert (with_adapters.out / name).read_bytes() == (
            plain.out / name
        ).read_bytes(), name
    for rule in ("forbidden_zone", "long_dwell"):
        state = json.loads((with_adapters.out / f"{rule}_state.json").read_text())
        assert set(state) == {"cameras"}, rule
        for entry in state["cameras"]:
            assert set(entry) == {"camera_id", "cursor", "since", "version"}, rule


def test_discovery_orders_modules_across_package_paths(tmp_path, monkeypatch):
    detectors = Detectors(
        tmp_path, monkeypatch, ["ct1_test_alpha", "ct1_test_beta", "ct1_test_dup_name"]
    )
    extra = tmp_path / "extra_adapters"
    extra.mkdir()
    shutil.move(tmp_path / FOLDER / "ct1_test_alpha.py", extra)
    package = importlib.import_module(PACKAGE)
    monkeypatch.setattr(package, "__path__", [*package.__path__, str(extra)])
    detectors.write(1, "mixed")

    detectors.step()

    assert detectors.frames_of("ct1_test_alpha", 1) == detectors.buffer(1)
    assert detectors.calls("ct1_test_dup_name", "process") == []
    created = [
        entry["adapter"]
        for entry in map(json.loads, detectors.log.read_text().splitlines())
        if entry["call"] == "create"
    ]
    assert created == ["ct1_test_alpha", "ct1_test_beta"]


@pytest.mark.parametrize("declaration", ["NAME", "EVENT_FILES"])
def test_adapter_file_paths_stay_under_output_directory(
    tmp_path, monkeypatch, caplog_warnings, declaration
):
    detectors = Detectors(tmp_path, monkeypatch, ["ct1_test_alpha", "ct1_test_beta"])
    adapter = importlib.import_module(f"{PACKAGE}.ct1_test_alpha")
    value = "../outside" if declaration == "NAME" else ("../outside.rule.jsonl",)
    monkeypatch.setattr(adapter, declaration, value)
    detectors.write(1, "mixed")

    detectors.step()

    assert detectors.calls("ct1_test_alpha", "create") == []
    assert detectors.frames_of("ct1_test_beta", 1) == detectors.buffer(1)
    assert errors_naming(caplog_warnings, "outside")
