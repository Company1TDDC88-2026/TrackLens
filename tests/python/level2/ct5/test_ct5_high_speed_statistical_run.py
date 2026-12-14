"""#929, FR-188: statistical High speed in the completed-track statistical run.

    python -m company1.statistics.run run --records <records> --out <derived> --once

Test contract (test issue #965), derived from #929, FR-188 (#730), ADR 0021
decision 3, the run's docstring (FR-102 switches, consumed records, warned
missing baselines) and the proximity run tests (#592); the developer of #929
may revise it:

The run gives every new completed track to score_high_speed
(tests/python/level1/ct5/test_ct5_high_speed_scoring.py has its contract)
with the camera's high_speed.json read through ConfigurationStore when the
record arrives, the camera's saved baseline in <BASELINE_DIR>/<camera_id>/
high_speed/ (placed here with #928's build and save functions and a manifest
as #928's command writes it) and the camera's image from CAMERA_CONFIG.
HighSpeedEpisodes.statistical (#900) admits each event once per track and
config version, and events are added to
<out>/micro_event/high_speed.statistical.jsonl, keeping every earlier line
(#901's file). For a class whose statistical_enabled is false nothing is
scored; such records are consumed and not scored later, also after the
setting is switched on. A camera with statistical High speed enabled and no
baseline gets no events and a warning naming its camera_id. A restart
publishes no event twice. The run never writes high_speed.rule.jsonl, and a
rule event for the same track never suppresses a statistical one. Event order
within a run, which of several baselines is used, older state files,
--snapshot evaluation and version changes (#902) are not pinned.

Missing production code raises an explicit TDD assertion before
company1.statistics.run, which needs fcntl, is imported.
"""

import hashlib
import importlib
import importlib.util
import json
import logging
import runpy
import sys

import pytest
from tests.python.ct5_support import (
    SCORING,
    SCORING_EXPECTED,
    scoring_configuration,
    scoring_record,
    training_records,
)

MODULE = "company1.statistics.high_speed"
CAMERA = SCORING["camera_id"]
IMAGE = SCORING["image"]
RUN = SCORING["run"]


class MissingHighSpeedScoring(AssertionError):
    """The #929 scoring, or the #928 code the run uses, is pending."""


def provided(name):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingHighSpeedScoring(f"#929 requires {MODULE}.{name}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name):
        raise MissingHighSpeedScoring(f"#929 requires {MODULE}.{name}")
    return getattr(module, name)


class StatisticalRun:
    def __init__(self, tmp_path, monkeypatch, caplog):
        provided("score_high_speed")
        self.tmp = tmp_path
        self.monkeypatch = monkeypatch
        self.caplog = caplog
        self.records = tmp_path / "records"
        self.out = tmp_path / "derived"
        self.baseline = None

    def append(self, *names, filename=None):
        for name in names:
            item = scoring_record(name)
            hour = item["payload"]["start_time"][:13]
            folder = self.records / str(item["camera_id"]) / "track_completed" / "v1"
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / (filename or f"{hour}.jsonl")).open("a") as sink:
                sink.write(json.dumps(item) + "\n")

    def save(self, *changes):
        """Save camera 41's high_speed.json; returns its version."""
        from company1.rules.config import ConfigurationStore

        values = scoring_configuration(*changes)
        values = {k: v for k, v in values.items() if k not in ("version", "camera_id")}
        return ConfigurationStore().save(CAMERA, "high_speed", values)

    def saved(self):
        from company1.rules.config import ConfigurationStore

        return ConfigurationStore().get(CAMERA, "high_speed")

    def place_baseline(self):
        """Build and save camera 41's baseline and manifest, as #928 does."""
        configuration = scoring_configuration()
        training = training_records("utc")
        built = provided("build_high_speed_baseline")(
            training, CAMERA, configuration, IMAGE, dict(SCORING["period"])
        )
        path = provided("save_high_speed_baseline")(built, self.tmp / "baselines")
        manifest = {
            "camera_id": CAMERA,
            "hours": [SCORING["period"]["from"]],
            "record_ids": [record["record_id"] for record in training],
            "parameters": {
                "metric_version": built["metric_version"],
                "timezone": configuration["timezone"],
                "t_speed": {c: configuration[c]["t_speed"] for c in built["classes"]},
                "percentile": {
                    c: configuration[c]["percentile"] for c in built["classes"]
                },
            },
            "baseline_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        manifest_path = path.with_name(f"{path.stem}.manifest.json")
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        self.baseline = json.loads(path.read_text())

    def run(self, out=None):
        """One --once run. Returns its log records."""
        argv = ["run", "run", "--records", str(self.records)]
        argv += ["--out", str(out or self.out), "--once"]
        self.monkeypatch.setattr(sys, "argv", argv)
        self.caplog.clear()
        with self.caplog.at_level(logging.INFO):
            try:
                runpy.run_module("company1.statistics.run", run_name="__main__")
            except SystemExit as exit:
                assert not exit.code, exit.code
        return list(self.caplog.records)

    def path(self, name, out=None):
        return (out or self.out) / "micro_event" / name

    def events(self, out=None):
        path = self.path(SCORING_EXPECTED["statistical_file"], out)
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def track_ids(self, out=None):
        return sorted(event["object_track_id"] for event in self.events(out))


def ids_of(names):
    return sorted(scoring_record(name)["payload"]["track_id"] for name in names)


def warned(records, camera_id):
    return [
        r
        for r in records
        if r.levelno >= logging.WARNING
        and str(camera_id) in r.getMessage()
        and "high" in r.getMessage().lower()
    ]


@pytest.fixture
def statistical(tmp_path, monkeypatch, caplog):
    configs = []
    for camera_id in (CAMERA, SCORING["other_camera_id"]):
        path = tmp_path / f"camera_{camera_id}.json"
        camera = {
            "version": f"cfg-ct5-{camera_id}",
            "camera_id": camera_id,
            "host": f"mock-camera-{camera_id}.invalid",
            "channel_id": 1,
            "capture_topics": ["com.axis.scene.object_track.v1"],
            "image": IMAGE,
        }
        path.write_text(json.dumps(camera))
        configs.append(str(path))
    monkeypatch.setenv("CAMERA_CONFIG", ",".join(configs))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    return StatisticalRun(tmp_path, monkeypatch, caplog)


@pytest.mark.issue(929)
def test_47_ct5_94_run_publishes_statistical_high_speed_events_of_both_classes(
    statistical,
):
    statistical.save()
    statistical.place_baseline()
    statistical.append(*RUN["evaluation"])
    statistical.run()
    assert statistical.track_ids() == ids_of(RUN["published"])
    score = provided("score_high_speed")
    configuration = statistical.saved()
    by_track = {e["object_track_id"]: e for e in statistical.events()}
    for name in RUN["published"]:
        record = scoring_record(name)
        wanted = score(record, statistical.baseline, configuration, IMAGE)
        assert by_track[record["payload"]["track_id"]] == wanted, name
    assert not statistical.path(SCORING_EXPECTED["rule_file"]).exists()


@pytest.mark.issue(929)
def test_47_ct5_95_disabled_settings_consume_records_without_scoring(statistical):
    statistical.save("vehicle_disabled", "human_disabled")
    statistical.place_baseline()
    statistical.append(*RUN["disabled_batch"])
    statistical.run()
    assert statistical.events() == []
    version = statistical.save("human_disabled")
    statistical.run()
    assert statistical.events() == []
    statistical.append(*RUN["late_batch"])
    statistical.run()
    assert statistical.track_ids() == ids_of(["v_late"])
    assert statistical.events()[0]["config_version"] == version
    statistical.save()
    statistical.append(*RUN["later"])
    statistical.run()
    assert statistical.track_ids() == ids_of(["v_late", *RUN["later"]])


@pytest.mark.issue(929)
def test_47_ct5_96_camera_without_baseline_gets_no_events_and_is_warned(
    statistical,
):
    statistical.save()
    statistical.append(*RUN["disabled_batch"], "v_other_camera")
    logs = statistical.run()
    assert statistical.events() == []
    assert warned(logs, CAMERA)
    assert not warned(logs, SCORING["other_camera_id"])
    statistical.place_baseline()
    statistical.run()
    assert statistical.events() == []
    statistical.append("v_late")
    statistical.run()
    assert statistical.track_ids() == ids_of(["v_late"])


@pytest.mark.issue(929)
def test_47_ct5_97_each_completed_track_is_published_once_also_after_restart(
    statistical,
):
    statistical.save()
    statistical.place_baseline()
    statistical.append(*RUN["evaluation"])
    statistical.run()
    path = statistical.path(SCORING_EXPECTED["statistical_file"])
    published = path.read_bytes()
    statistical.run()
    assert path.read_bytes() == published
    statistical.append(*RUN["published"], filename=RUN["repeat_file"])
    statistical.run()
    assert statistical.track_ids() == ids_of(RUN["published"])


@pytest.mark.issue(929)
def test_47_ct5_98_rule_events_never_suppress_statistical_events(statistical):
    statistical.save()
    statistical.place_baseline()
    record = scoring_record("v_above")
    rule = {
        "event_id": "fedcba9876543210",
        "camera_id": CAMERA,
        "object_track_id": record["payload"]["track_id"],
        "event_type": "high_speed",
        "event_time": record["payload"]["start_time"],
        "class_type": "Vehicle",
        "bounding_box": record["payload"]["path"][0]["box"],
        "zone_id": None,
        "related_track_id": None,
        "attributes": {"confirmation_time": 2, "speed": 0.171875, "threshold": 0.15},
        "detector": "rule",
        "anomaly": None,
        "schema_version": 1,
        "config_version": "hs-stat-utc",
    }
    rule_path = statistical.path(SCORING_EXPECTED["rule_file"])
    rule_path.parent.mkdir(parents=True)
    rule_path.write_text(json.dumps(rule) + "\n")
    before = rule_path.read_bytes()
    statistical.append("v_above")
    statistical.run()
    assert statistical.track_ids() == ids_of(["v_above"])
    assert rule_path.read_bytes() == before
