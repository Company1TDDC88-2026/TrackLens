"""#640, FR-109, FR-111, FR-112, FR-113: Forbidden zone and manual Long dwell
on frames (test issue: Test: #640).

The runtime is the process of #640, decision 1:

    python -m company1.derivation.frame_rules --config ... --frames ... --out ... --once

Most tests run it the same way, in this process (runpy), so a restart is a
second run with the same --out. Telling a pruned frame file apart from a
restart needs one running process, so the missing-frames test also uses the
internal test contract agreed for #640, as Man down's ManDownRuntime (#553):

    company1.derivation.frame_rules.FrameRulesRuntime(frames_dir, out, cameras, store).step()

where cameras come from company1.config.load_cameras and store is the shared
ConfigurationStore. .step() reads every camera's new frames once and publishes.

The frame buffer is <FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl
with frame.v1 lines as capture stores them (ADR 0018, data model 02, 12.2),
as in tests/python/level2/ct4/test_ct4_man_down_runtime.py. The sequences are
in tests/data/samples_data/ct1/frame_rules.json and their events in
tests/data/expected_results/ct1/frame_rules.json. Each test copies
config/defaults and sets max_gap_seconds of long_dwell.json in the copy
(decision 5).

These tests replace the completed-track tests of the deleted detectors
(42-52 to 42-54, 42-62 to 42-69). The live run on a real camera is the manual
level 4 check in #640.
"""

import copy
import json
import runpy
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from company1.config import load_cameras
from company1.ingestion.normaliser import FRAME_SCHEMA_VERSION
from company1.rules.config import ConfigurationStore
from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
SAMPLES = json.loads(
    (ROOT / "tests/data/samples_data/ct1/frame_rules.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct1/frame_rules.json").read_text()
)
CAMERAS = ROOT / "tests/data/samples_data/ct1/frame_rules"
MODULE = "company1.derivation.frame_rules"
ORIGIN = datetime.fromisoformat(SAMPLES["origin"])
TRACK_NAMES = {track: name for name, track in SAMPLES["tracks"].items()}
RULES = ("forbidden_zone", "long_dwell")
EXISTING = {json.loads(line)["event_id"] for line in SAMPLES["existing_lines"].values()}

pytestmark = pytest.mark.issue(640)


def timestamp(t):
    """Seconds after the origin, written as the camera writes time."""
    return (ORIGIN + timedelta(seconds=t)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def offset(event_time):
    return round((datetime.fromisoformat(event_time) - ORIGIN).total_seconds(), 6)


def frame_line(t, detections):
    """A frame.v1 message as capture stores it. A detection is a box name
    (class Human) or {box, class}; class null sends no class."""
    data = {"channel_id": 1, "timestamp": timestamp(t)}
    if detections:
        data["detections"] = []
        for name, spec in detections.items():
            if isinstance(spec, str):
                spec = {"box": spec, "class": "Human"}
            detection = {
                "object_track_id": SAMPLES["tracks"][name],
                "bounding_box": copy.deepcopy(SAMPLES["boxes"][spec["box"]]),
            }
            if spec["class"] is not None:
                detection["class"] = {"type": spec["class"], "score": 0.9}
            data["detections"].append(detection)
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "method": "data-hub_v1:topicSample",
            "params": {
                "data": data,
                "instance": {"channel_id": 1},
                "isHistorical": False,
                "subscriptionId": "subscription0",
                "timestamp": timestamp(t + 0.25),
                "topic": "com.axis.scene.frame.v1",
            },
        }
    )


def frames_of(step):
    if "t" in step:
        return [step["t"]]
    count = round((step["to"] - step["from"]) / step.get("step", 0.5))
    return [
        round(step["from"] + i * step.get("step", 0.5), 6) for i in range(count + 1)
    ]


class FrameRules:
    """A frame buffer, rules, defaults and an output folder for one test."""

    def __init__(self, tmp_path, monkeypatch, cameras=(1, 2)):
        self.tmp = tmp_path
        self.frames = tmp_path / "frames"
        self.out = tmp_path / "derived"
        self.monkeypatch = monkeypatch
        defaults = tmp_path / "defaults"
        shutil.copytree(ROOT / "config/defaults", defaults)
        long_dwell = defaults / "long_dwell.json"
        values = json.loads(long_dwell.read_text())
        values["max_gap_seconds"] = {"default": SAMPLES["max_gap_seconds"]}
        long_dwell.write_text(json.dumps(values))
        monkeypatch.setenv("DEFAULTS_DIR", str(defaults))
        monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
        self.config = ",".join(str(CAMERAS / f"camera_{n}.json") for n in cameras)
        self.store = ConfigurationStore()
        self.versions = {}
        self.runtime = None

    def save(self, camera, name):
        rule = SAMPLES["rules"][name]
        version = self.store.save(
            int(camera), rule["type"], copy.deepcopy(rule["values"])
        )
        self.versions[version] = name
        return version

    def write(self, camera, t, detections, file=0):
        path = self.frames / str(camera) / f"20261112T0900{10 * file:02d}.000000Z.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as sink:
            sink.write(frame_line(t, detections) + "\n")

    def prune(self, camera, file):
        (
            self.frames / str(camera) / f"20261112T0900{10 * file:02d}.000000Z.jsonl"
        ).unlink()

    def run(self, mode="cli", argv=None):
        """One check: a run of the process, or a step of one runtime."""
        if mode == "runtime":
            if self.runtime is None:
                module = __import__(MODULE, fromlist=["FrameRulesRuntime"])
                self.runtime = module.FrameRulesRuntime(
                    self.frames, self.out, load_cameras(self.config), self.store
                )
            self.runtime.step()
            return
        if argv is None:
            argv = ["--config", self.config, "--frames", str(self.frames)]
            argv += ["--out", str(self.out), "--once"]
        self.monkeypatch.setattr(sys, "argv", [MODULE, *argv])
        self.monkeypatch.delitem(sys.modules, MODULE, raising=False)
        runpy.run_module(MODULE, run_name="__main__", alter_sys=True)

    def play(self, sequence, mode="cli", run=None):
        """Save the sequence's rules, write its frames and run at each run
        step and once at the end."""
        spec = SAMPLES["sequences"][sequence]
        run = run or (lambda: self.run(mode))
        for camera, names in spec["configs"].items():
            for name in names:
                self.save(camera, name)
        for step in spec["steps"]:
            if "run" in step:
                run()
            elif "save" in step:
                for camera, names in step["save"].items():
                    for name in names:
                        self.save(camera, name)
            elif "prune" in step:
                self.prune(step.get("camera", 1), step["prune"])
            else:
                for t in frames_of(step):
                    self.write(step.get("camera", 1), t, step["d"], step.get("file", 0))
        run()
        return self.summary()

    def published(self, rule):
        path = self.out / "micro_event" / f"{rule}.rule.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def summary(self):
        boxes = {json.dumps(b, sort_keys=True): n for n, b in SAMPLES["boxes"].items()}
        found = [
            {
                "rule": e["event_type"],
                "camera": e["camera_id"],
                "track": TRACK_NAMES.get(e["object_track_id"], e["object_track_id"]),
                "t": offset(e["event_time"]),
                "box": boxes.get(json.dumps(e["bounding_box"], sort_keys=True)),
                "config": self.versions.get(e["config_version"]),
                "attributes": e["attributes"],
            }
            for rule in RULES
            for e in self.published(rule)
            if e["event_id"] not in EXISTING
        ]
        return sorted(found, key=lambda e: (e["rule"], e["camera"], e["t"]))


def expected(sequence):
    events = copy.deepcopy(EXPECTED[sequence])
    for event in events:
        event["t"] = float(event["t"])
    return sorted(events, key=lambda e: (e["rule"], e["camera"], e["t"]))


@pytest.fixture
def rules(tmp_path, monkeypatch):
    return FrameRules(tmp_path, monkeypatch)


@pytest.mark.parametrize(
    "sequence",
    [
        "fz_enters_later",
        "fz_starts_inside",
        "fz_outside_only",
        "fz_centre_on_cell_edge",
        "fz_centre_in_neighbour_cell",
        "fz_centre_on_last_row_and_column",
        "fz_two_tracks",
    ],
)
def test_46_440_first_person_observation_in_a_forbidden_cell_gives_one_event(
    rules, sequence
):
    assert rules.play(sequence) == expected(sequence)


@pytest.mark.parametrize(
    "sequence",
    ["fz_before_human", "ld_before_human", "fz_human_again_after_cleared_state"],
)
def test_46_441_a_track_counts_from_its_first_human_observation(rules, sequence):
    assert rules.play(sequence) == expected(sequence)


@pytest.mark.parametrize(
    "sequence", ["ld_exactly_the_limit", "ld_past_the_limit", "ld_uneven_frames"]
)
def test_46_442_long_dwell_fires_at_the_first_observation_past_the_limit(
    rules, sequence
):
    assert rules.play(sequence) == expected(sequence)


@pytest.mark.parametrize(
    "sequence, mode",
    [
        ("ld_gap_longer_than_max_gap", "cli"),
        ("ld_gap_equal_to_max_gap", "cli"),
        ("ld_frame_time_steps_back", "cli"),
        ("ld_missing_frames", "runtime"),
        ("ld_new_version", "cli"),
    ],
)
def test_46_443_long_dwell_restarts(rules, sequence, mode):
    defaults = json.loads((ROOT / "config/defaults/long_dwell.json").read_text())
    assert "max_gap_seconds" in defaults, "config/defaults/long_dwell.json"

    assert rules.play(sequence, mode) == expected(sequence)


@pytest.mark.parametrize(
    "sequence",
    [
        "no_saved_rule",
        "fz_without_cells",
        "fz_saved_change_applies_to_next_frames",
        "ld_limit_per_camera",
        "ld_step_back_on_other_camera",
    ],
)
def test_46_444_each_camera_uses_its_saved_rules(rules, sequence):
    assert rules.play(sequence) == expected(sequence)


@pytest.mark.parametrize(
    "sequence",
    [
        "restart_after_events",
        "restart_mid_dwell",
        "restart_keeps_the_human_track",
        "fz_cleared_state_gives_no_second_event",
    ],
)
def test_46_445_restart_publishes_no_second_event(rules, sequence):
    assert rules.play(sequence) == expected(sequence)
    if sequence == "restart_after_events":  # both rules saved (decision 1)
        for rule in RULES:
            assert (rules.out / f"{rule}_state.json").is_file()


@pytest.mark.parametrize(
    "sequence", ["both_rules_on_one_track", "both_rules_after_a_long_dwell_save"]
)
def test_46_446_both_rules_fire_for_the_same_frame_track(rules, sequence):
    events = rules.play(sequence)

    assert events == expected(sequence)
    assert {e["rule"] for e in events} == set(RULES)
    assert len({(e["camera"], e["track"]) for e in events}) == 1


def test_46_447_events_have_the_common_event_fields(rules):
    folder = rules.out / "micro_event"
    folder.mkdir(parents=True)
    for rule in RULES:
        (folder / f"{rule}.rule.jsonl").write_text(
            SAMPLES["existing_lines"][rule] + "\n"
        )
    rules.play("both_rules_on_one_track")

    track = SAMPLES["tracks"]["p"]
    for event in EXPECTED["both_rules_on_one_track"]:
        rule = event["rule"]
        lines = (folder / f"{rule}.rule.jsonl").read_text().splitlines()
        assert lines[0] == SAMPLES["existing_lines"][rule], "a published line changed"
        assert len(lines) == 2
        published = json.loads(lines[1])
        version = rules.store.get(1, rule)["version"]
        event_time = timestamp(event["t"])
        assert published.pop("related_track_id", None) is None
        assert published == {
            "event_id": event_id(
                camera_id=1,
                object_track_id=track,
                event_type=rule,
                detector="rule",
                event_time=event_time,
                schema_version=FRAME_SCHEMA_VERSION,
                config_version=version,
            ),
            "camera_id": 1,
            "object_track_id": track,
            "event_type": rule,
            "event_time": event_time,
            "class_type": "Human",
            "bounding_box": SAMPLES["boxes"][event["box"]],
            "zone_id": None,
            "attributes": event["attributes"],
            "detector": "rule",
            "anomaly": None,
            "schema_version": FRAME_SCHEMA_VERSION,
            "config_version": version,
        }


@pytest.mark.parametrize("source", ["flags", "environment"])
def test_46_448_cli_flags_and_environment_and_camera_without_image(
    tmp_path, monkeypatch, source
):
    rules = FrameRules(tmp_path, monkeypatch, cameras=(1, 3))
    if source == "flags":
        run = rules.run
    else:
        monkeypatch.setenv("CAMERA_CONFIG", rules.config)
        monkeypatch.setenv("FRAMES_DIR", str(rules.frames))
        monkeypatch.setenv("DERIVED_DIR", str(rules.out))

        def run():
            rules.run(argv=["--once"])

    result = rules.play("cameras_with_and_without_image", run=run)

    assert result == expected("cameras_with_and_without_image")


def test_46_449_watcher_gives_no_forbidden_zone_or_long_dwell(tmp_path, monkeypatch):
    from company1.derivation import watch

    integration = json.loads(
        (ROOT / "tests/data/samples_data/ct2/issue-283-integration.json").read_text()
    )
    record = integration["records"][0]
    camera = record["camera_id"]
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    store = ConfigurationStore()
    configurations = integration["initial_configurations"][str(camera)]
    assert set(RULES) < set(configurations)
    for rule_type, configuration in configurations.items():
        store.save(camera, rule_type, copy.deepcopy(configuration))
    hour = (
        tmp_path
        / "records"
        / str(camera)
        / "track_completed"
        / f"v{record['schema_version']}"
        / "2026-10-06T09.jsonl"
    )
    hour.parent.mkdir(parents=True)
    hour.write_text(json.dumps(record) + "\n")
    out = tmp_path / "derived"

    watch.step(tmp_path / "records", out, camera, store, log=lambda _: None)

    def lines(name):
        path = out / "micro_event" / name
        return path.read_text().splitlines() if path.exists() else []

    wrong_way = [json.loads(line) for line in lines("wrong_direction.rule.jsonl")]
    assert [e["event_type"] for e in wrong_way] == ["wrong_direction"]
    for rule in RULES:
        assert lines(f"{rule}.rule.jsonl") == [], f"{rule} from a completed track"


def test_46_450_events_are_loaded_and_served_without_a_track_record(
    rules, conn, test_url
):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app
    from company1.store.load import step as load

    rules.play("both_rules_on_one_track")
    published = [e for rule in RULES for e in rules.published(rule)]
    assert {e["event_type"] for e in published} == set(RULES)

    load(conn, rules.out, log=lambda _: None)
    with TestClient(create_app(dsn=test_url, clips_dir=rules.tmp)) as client:
        for event in published:
            served = client.get(f"/events/{event['event_id']}")
            assert served.status_code == 200, served.text
            body = served.json()
            assert body["event_type"] == event["event_type"]
            assert body["object_track_id"] == event["object_track_id"]
            assert body["event_time"] == event["event_time"]
        feed = client.get("/events/feed").json()["events"]
        assert {e["event_id"] for e in feed} == {e["event_id"] for e in published}
