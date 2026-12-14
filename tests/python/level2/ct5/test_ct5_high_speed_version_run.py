"""#902, FR-210: High speed configuration versions in the running detectors.

Test contract (test issue #975), derived from #902, FR-210 (#752), the
frame runtime's reset(camera_id, "config_version") on a changed version
(company1.derivation.frame_rules), the statistical run's docstring (settings
read on every poll, missing or insufficient baselines warn, rebuilt
baselines kept by id, ADR 0015), #928's baseline command, #929's run
(tests/python/level2/ct5/test_ct5_high_speed_statistical_run.py) and #930's
readiness; the developer of #902 may revise it:

- FrameRulesRuntime applies a newly saved high_speed.json on its next step
  without a restart: the changed camera's tracks of a class with changed rule
  settings restart their pending confirmation (the adapter contract is in
  tests/python/level1/ct5/test_ct5_high_speed_version_rule.py); other
  classes, other cameras and earlier lines of high_speed.rule.jsonl stay.
  Rule detection never reads baselines, so it continues while statistical
  High speed has no compatible baseline.
- The statistical run reads high_speed.json when each record arrives and uses
  a saved baseline in <BASELINE_DIR>/<camera_id>/high_speed/ only for a class
  that high_speed_compatibility (level 1 contract in
  tests/python/level1/ct5/test_ct5_high_speed_compatibility.py) reports
  compatible, with the thresholds of reuse_high_speed_baseline, and only for a
  group that #930's readiness reports active (sample count >= n_min). Otherwise
  the record is consumed without a statistical event of that class, and the
  camera is warned with its camera_id, also while a rebuild is pending.
- A reused baseline is saved by its id (save_high_speed_baseline) before its
  first event, so every event's baseline_id names a saved file; saved files are
  never replaced.
- Rebuilding is #928's baseline command over the camera's completed-track
  records with the saved configuration (shared metric, configured timezone).
  Once its compatible baseline is saved, the next run scores new records with
  it; the earlier baseline file stays.
Which of several compatible baselines is used, automatic background rebuilds
and Camera obstruction are not pinned.

Missing production code raises an explicit TDD assertion before
company1.statistics.run (fcntl) or the frame runtime is imported.
"""

import importlib
import importlib.util
import json
import runpy
import sys

import pytest
from tests.python.ct1_support import frame_camera
from tests.python.ct5_support import (
    LIVE,
    SCORING,
    SCORING_EXPECTED,
    VERSIONS,
    VERSIONS_EXPECTED,
    projected,
    raw_frame,
    scoring_record,
    training_records,
    version_configuration,
    version_scoring_configuration,
    version_timeline,
)
from tests.python.level2.ct5.test_ct5_high_speed_statistical_run import (
    StatisticalRun,
    warned,
)

MODULE = "company1.statistics.high_speed"
CAMERA = SCORING["camera_id"]
IMAGE = SCORING["image"]
PERIOD = SCORING["period"]
RUN = SCORING["run"]
CHANGES = VERSIONS["run"]


class MissingHighSpeedVersions(AssertionError):
    """The #902 functions, or the #928/#929/#930 code the run uses, are pending."""


def provided(name):
    if importlib.util.find_spec(MODULE) is None:
        raise MissingHighSpeedVersions(f"#902 requires {MODULE}.{name}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, name):
        raise MissingHighSpeedVersions(f"#902 requires {MODULE}.{name}")
    return getattr(module, name)


def required():
    for name in (
        "high_speed_compatibility",
        "reuse_high_speed_baseline",
        "high_speed_readiness",
        "score_high_speed",
    ):
        provided(name)


class VersionRun(StatisticalRun):
    """#929's run harness with #902's saved versions, training records and
    the baseline command."""

    def save_version(self, *changes):
        """Save camera 41's high_speed.json with the named changes."""
        from company1.rules.config import ConfigurationStore

        values = version_scoring_configuration(*changes)
        values = {k: v for k, v in values.items() if k not in ("version", "camera_id")}
        return ConfigurationStore().save(CAMERA, "high_speed", values)

    def append_training(self):
        """The utc training records in their storage hour files."""
        for item in training_records("utc"):
            hour = item["payload"]["start_time"][:13]
            folder = self.records / str(CAMERA) / "track_completed" / "v1"
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / f"{hour}.jsonl").open("a") as sink:
                sink.write(json.dumps(item) + "\n")

    def rebuild(self):
        """#928's baseline command for camera 41's training period."""
        argv = ["run", "baseline", "--event-type", "high_speed"]
        argv += ["--records", str(self.records), "--camera", str(CAMERA)]
        argv += ["--from", PERIOD["from"], "--to", PERIOD["to"]]
        self.monkeypatch.setattr(sys, "argv", argv)
        try:
            runpy.run_module("company1.statistics.run", run_name="__main__")
        except SystemExit as exit:
            assert not exit.code, exit.code

    def baselines(self):
        """{file name: bytes} of camera 41's saved baselines."""
        folder = self.tmp / "baselines" / str(CAMERA) / "high_speed"
        return {
            path.name: path.read_bytes()
            for path in folder.glob("*.json")
            if not path.name.endswith(".manifest.json")
        }

    def expected(self, names, baseline):
        """{track_id: event} that #929 scores with this baseline."""
        score = provided("score_high_speed")
        configuration = self.saved()
        result = {}
        for name in names:
            record = scoring_record(name)
            event = score(record, baseline, configuration, IMAGE)
            if event is not None:
                result[record["payload"]["track_id"]] = event
        return result

    def by_track(self):
        return {event["object_track_id"]: event for event in self.events()}


@pytest.fixture
def versions(tmp_path, monkeypatch, caplog):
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
    required()
    return VersionRun(tmp_path, monkeypatch, caplog)


def write_frames(tmp_path, items):
    for item in items:
        folder = tmp_path / "frames" / str(item[2])
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / LIVE["record_filename"]).open("a", encoding="utf-8") as out:
            out.write(raw_frame(item) + "\n")


def save_rule(tmp_path, camera_id, name):
    path = tmp_path / "rules/default" / str(camera_id) / "high_speed.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    saved = version_configuration(name, camera_id)
    path.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")


def ordered(events):
    return sorted(events, key=lambda event: (event[3], event[0], event[1]))


@pytest.mark.issue(902)
@pytest.mark.parametrize("name", [VERSIONS["runtime_scenario"], "active_kept"])
def test_47_ct5_148_runtime_applies_a_saved_version_on_its_next_step(
    tmp_path, monkeypatch, name
):
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    from company1.derivation.frame_rules import FrameRulesRuntime
    from company1.rules.config import ConfigurationStore

    scenario = VERSIONS["scenarios"][name]
    for camera_id, chosen in scenario["configurations"].items():
        save_rule(tmp_path, int(camera_id), chosen)
    items = version_timeline(name)
    change = next(i for i, item in enumerate(items) if item[0] == "version")
    cameras = [
        frame_camera(camera_id=int(c), host=f"mock-camera-{c}.invalid")
        for c in scenario["configurations"]
    ]
    runtime = FrameRulesRuntime(
        tmp_path / "frames", tmp_path / "derived", cameras, ConfigurationStore()
    )
    write_frames(tmp_path, items[:change])
    runtime.step()
    rule_file = tmp_path / "derived" / "micro_event" / "high_speed.rule.jsonl"
    published = rule_file.read_bytes() if rule_file.exists() else b""
    _, _, camera_id, chosen = items[change]
    save_rule(tmp_path, camera_id, chosen)
    write_frames(tmp_path, items[change + 1 :])
    runtime.step()
    assert rule_file.read_bytes().startswith(published)
    events = [json.loads(line) for line in rule_file.read_text().splitlines()]
    expected = VERSIONS_EXPECTED["live_events"][name]
    assert ordered(projected(events)) == ordered(expected)
    changed = version_configuration(chosen, camera_id)["version"]
    for event, shown in zip(events, projected(events)):
        if shown[0] == camera_id and shown[3] > items[change][1]:
            assert event["config_version"] == changed
    statistical = tmp_path / "derived" / "micro_event" / "high_speed.statistical.jsonl"
    assert not statistical.exists()


@pytest.mark.issue(902)
def test_47_ct5_149_no_statistical_event_while_the_baseline_is_incompatible(
    versions,
):
    rule = versions.path(SCORING_EXPECTED["rule_file"])
    rule.parent.mkdir(parents=True)
    rule.write_text(json.dumps(LIVE["statistical_event"] | {"detector": "rule"}) + "\n")
    before = rule.read_bytes()
    versions.save_version()
    versions.place_baseline()
    stored = versions.baselines()
    versions.save_version(CHANGES["semantic_change"])
    versions.append(*RUN["disabled_batch"])
    logs = versions.run()
    assert versions.events() == []
    assert warned(logs, CAMERA)
    assert versions.baselines() == stored
    assert rule.read_bytes() == before


@pytest.mark.issue(902)
def test_47_ct5_150_rebuilt_baseline_from_completed_tracks_is_used_after_the_change(
    versions,
):
    versions.save_version()
    versions.place_baseline()
    stored = versions.baselines()
    versions.append_training()
    versions.save_version(CHANGES["semantic_change"])
    versions.append(*RUN["disabled_batch"])
    versions.run()
    assert versions.events() == []
    versions.rebuild()
    saved = versions.baselines()
    assert {name: saved[name] for name in stored} == stored
    (new_name,) = set(saved) - set(stored)
    rebuilt = json.loads(saved[new_name])
    configuration = versions.saved()
    build = provided("build_high_speed_baseline")
    wanted = build(training_records("utc"), CAMERA, configuration, IMAGE, dict(PERIOD))
    assert rebuilt == json.loads(json.dumps(wanted))
    compatible = provided("high_speed_compatibility")(rebuilt, configuration)
    assert compatible == {"Vehicle": True, "Human": True}
    versions.append(*RUN["late_batch"])
    versions.run()
    expected = versions.expected(RUN["late_batch"], rebuilt)
    assert expected
    assert versions.by_track() == expected


@pytest.mark.issue(902)
def test_47_ct5_151_n_min_and_percentile_changes_reuse_the_saved_samples(versions):
    versions.save_version()
    versions.place_baseline()
    stored = versions.baselines()
    versions.save_version(CHANGES["insufficient"])
    versions.append(*RUN["disabled_batch"])
    logs = versions.run()
    assert versions.events() == []
    assert warned(logs, CAMERA)
    versions.save_version(CHANGES["percentile_change"])
    configuration = versions.saved()
    reused = provided("reuse_high_speed_baseline")(versions.baseline, configuration)
    versions.append(*RUN["late_batch"])
    versions.run()
    expected = versions.expected(RUN["late_batch"], reused)
    assert expected
    assert versions.by_track() == expected
    saved = versions.baselines()
    assert {name: saved[name] for name in stored} == stored
    path = f"{reused['id']}.json"
    assert json.loads(saved[path]) == json.loads(json.dumps(reused))
