"""#1165, FR-199/202/203/204/210: Camera obstruction episodes.
48-CT5-44 to 48-CT5-55 (test issue #1183).

Test contract, derived from #1165, FR-199 (#741), FR-202 (#744), FR-203
(#745), FR-204 (#746), FR-210 (#752), ADR 0022 decision 6 and the window and
baseline contracts of #1164 and #1169 (test issues #1172 and #1176). The
developer of #1165 may revise it:

company1.derivation.frame_detectors.camera_obstruction is the frame adapter
of #1164 and #1169 (create(), the #832 adapter contract, baseline_copy).
process(record, configuration) now returns the camera_obstruction events the
frame confirms. The tests drive it as FrameRulesRuntime does and as #1169's
tests do: configuration before each frame, reset(camera_id, "config_version")
when its version changes, process only with a configuration, and
reset(camera_id, "missing_buffer") for a reader gap.

- A window qualifies when it is complete and healthy, has no track, the
  camera is enabled, and the window's readiness (#1169, taken before the
  window is learned) is Ready. K (k_windows) qualifying windows in a row
  confirm one event, returned by the frame that closes the K-th. A window
  with a track, an unhealthy window or a window that is not Ready ends the
  pending streak.
- A window counts only when it starts at or after the first frame the
  adapter receives with the current enabled settings version: a new
  version, disabling or a reset clears the pending streak (FR-210).
- While an episode is active no further event is confirmed, whatever
  resets, restarts, settings versions or disabling happen. Only a complete
  healthy window with at least one track ends it, and that writes no event.
- The event (FR-204): event_type camera_obstruction, detector statistical,
  the camera_id, object_track_id, class_type, zone_id and related_track_id
  null, bounding_box 0 to 1, schema_version 1, config_version the saved
  version, event_time the start of the first qualifying window, event_id
  from company1.store.event_id with no track (#1167) and anomaly.baseline_id.
  attributes: confirmation_time (end of the K-th window), window_s (W),
  windows (K), observed_counts (one per window), expected_lower_percentile_count
  and baseline_samples (of the K-th window, before it is learned). anomaly:
  feature_name "activity_count", value (observed count), threshold (expected
  count) and baseline_id, as Overcrowding does. #1167's fixture uses the
  same attribute names.
- A W or timezone change starts a new baseline_id from empty. A percentile
  or minimum-count change keeps the baseline_id and its samples and
  recalculates readiness.
- export_state() and restore_state(state) keep pending and active episodes.

The store is a stub, since saving camera_obstruction.json is #1170's. The
frames are fictional, built from tests/data/samples_data/ct5/
obstruction_episodes.json; the events are in tests/data/expected_results/ct5/
obstruction_episodes.json. A case that expects no event first checks that
the confirm case gives its event, so a detector that confirms nothing does
not pass. Missing production code raises MissingObstructionEpisodes.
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
    (ROOT / "tests/data/samples_data/ct5/obstruction_episodes.json").read_text(
        encoding="utf-8"
    )
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/obstruction_episodes.json").read_text(
        encoding="utf-8"
    )
)
ADAPTER = "company1.derivation.frame_detectors.camera_obstruction"
NAME = "camera_obstruction"
ORIGIN = datetime.fromisoformat(DATA["origin"])
W = DATA["settings"]["window_seconds"]
HOUR = EXPECTED["hour"]
INSUFFICIENT = EXPECTED["readiness"]["insufficient"]
READY = EXPECTED["readiness"]["ready"]

pytestmark = [
    pytest.mark.issue(1165),
]


class MissingObstructionEpisodes(AssertionError):
    """The #1165 episodes of Camera obstruction are not implemented."""


def adapter_instance():
    if importlib.util.find_spec(ADAPTER) is None:
        raise MissingObstructionEpisodes(f"#1165 requires {ADAPTER}")
    module = importlib.import_module(ADAPTER)
    if not hasattr(module, "create"):
        raise MissingObstructionEpisodes(f"#1165 requires {ADAPTER}.create")
    adapter = module.create()
    for method in ("baseline_copy", "export_state", "restore_state"):
        if not hasattr(adapter, method):
            raise MissingObstructionEpisodes(f"#1165 requires {ADAPTER} {method}")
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


def stamp(seconds):
    moment = ORIGIN + timedelta(seconds=seconds)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def seconds_of(text):
    return (datetime.fromisoformat(text) - ORIGIN).total_seconds()


def expand(entries, change):
    """The entries with LEARN and repeat written out and CHANGE replaced."""
    result = []
    for entry in entries:
        if entry == "LEARN":
            entry = DATA["learn"]
        if isinstance(entry, dict) and "repeat" in entry:
            result.extend([entry["count"]] * entry["repeat"])
        elif isinstance(entry, dict) and entry.get("save") == "CHANGE":
            result.append({"save": change})
        else:
            result.append(entry)
    return result


def track_id(camera_id, window, n):
    return f"00000000-0000-4000-8000-{camera_id:04d}{window:04d}{n:04d}"


def record(camera_id, seconds, tracks, line):
    """A normalised frame record (data model 02, section 12.2)."""
    raw_ref = f"{camera_id}/obstruction_episodes.jsonl:{line}"
    return {
        "record_type": "frame",
        "schema_version": 1,
        "record_id": hashlib.sha256(
            f"frame|1|{camera_id}|{raw_ref}".encode()
        ).hexdigest()[:16],
        "camera_id": camera_id,
        "frame_time": stamp(seconds),
        "published_at": stamp(seconds + 0.5),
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


def timeline(name, change=None):
    """The case's (seconds, kind, camera_id, value) items in delivery order:
    by time, then a save, reset, rejection or gap before a frame and a check
    after it, then by camera. kind is frame (a record), rejected (a
    rejection), gap, reset (its cause), save (the changed settings) or check
    (its label)."""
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
            add(seconds, 1, "frame", record(camera_id, seconds, tracks, line))

        for entry in expand(entries, change):
            begin = index * W
            if isinstance(entry, dict) and "count" not in entry:
                if "save" in entry:
                    add(begin + 5, 0, "save", entry["save"])
                elif "reset" in entry:
                    add(begin + 5, 0, "reset", entry["reset"])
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
                offsets, at = [0, 2, W - 2], 2
            else:
                offsets, at = (
                    list(range(0, W, DATA["frame_every"])),
                    DATA["detections_at"],
                )
            for offset in offsets:
                frame(begin + offset, tracks if offset == at else [])
            if fault == "rejected":
                rejection = {
                    "camera_id": camera_id,
                    "raw_ref": f"{camera_id}/obstruction_episodes.jsonl:rejected",
                    "reason": "invalid_frame",
                    "detail": "fictional rejected frame",
                }
                add(begin + 5, 0, "rejected", rejection)
            elif fault == "reader_gap":
                add(begin + 5, 0, "gap", None)
            index += 1
        frame(index * W, [])
    return [item for _, item in sorted(keyed, key=lambda pair: pair[0])]


class Store:
    """The saved camera_obstruction settings per camera, as
    ConfigurationStore.get gives them, with a version."""

    def __init__(self, camera_ids, saved=True):
        self.saved = (
            {camera_id: dict(DATA["settings"]) for camera_id in camera_ids}
            if saved
            else {}
        )

    def save(self, camera_id, changes):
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


def store_of(name):
    return Store(cameras(name), not case(name).get("unsaved"))


class Harness:
    """The adapter driven as FrameRulesRuntime drives it, one frame a step,
    keeping each returned event with the seconds of its frame."""

    def __init__(self, name):
        self.adapter = adapter_instance()
        self.cameras = cameras(name)
        self.store = store_of(name)
        self.versions = {}
        self.checks = {}
        self.events = []

    def configuration(self, camera_id):
        found = self.adapter.configuration(camera_id, self.store)
        version = None if found is None else found["version"]
        if camera_id in self.versions and self.versions[camera_id] != version:
            self.adapter.reset(camera_id, "config_version")
        self.versions[camera_id] = version
        return found

    def deliver(self, item):
        seconds, kind, camera_id, value = item
        if kind == "save":
            self.store.save(camera_id, value)
        elif kind == "check":
            self.checks[value] = {c: self.copy(c) for c in self.cameras}
        elif kind == "gap":
            self.adapter.reset(camera_id, "missing_buffer")
        elif kind == "reset":
            self.adapter.reset(camera_id, value)
        else:
            configuration = self.configuration(camera_id)
            if configuration is None:
                return
            if kind == "rejected":
                self.adapter.rejected(camera_id, dict(value))
                return
            found = self.adapter.process(json.loads(json.dumps(value)), configuration)
            for event in found or []:
                self.events.append((seconds, json.loads(json.dumps(event))))

    def run(self, items):
        for item in items:
            self.deliver(item)
        return self

    def restart(self):
        """A new adapter restored from the exported state, through JSON."""
        state = json.loads(json.dumps(self.adapter.export_state()))
        self.adapter = adapter_instance()
        self.adapter.restore_state(state)

    def copy(self, camera_id):
        return json.loads(json.dumps(self.adapter.baseline_copy(camera_id)))

    def found(self):
        """[returned at, event_time, confirmation_time] in seconds."""
        return [
            [
                seconds,
                seconds_of(event["event_time"]),
                seconds_of(event["attributes"]["confirmation_time"]),
            ]
            for seconds, event in self.events
        ]

    def event_ids(self):
        return [event["event_id"] for _, event in self.events]


def run(name, change=None):
    return Harness(name).run(timeline(name, change))


def control():
    """The confirm case gives its event, so that a detector that confirms
    nothing cannot pass a case that expects none."""
    harness = run("confirm")
    assert harness.found() == EXPECTED["events"]["confirm"]
    return harness


def check_events(name, harness):
    expected = EXPECTED["events"][name]
    if not expected:
        control()
    assert harness.found() == expected


def test_48_ct5_44_third_qualifying_zero_window_confirms_one_event():
    # Ready hour, K = 3: windows from 300 s, 310 s and 320 s have no track.
    # The frame at 330 s closes the third and returns the event.
    check_events("confirm", run("confirm"))


@pytest.mark.parametrize(
    "name",
    [
        "break_track",
        "break_gap",
        "break_rejected",
        "break_reader_gap",
        "break_insufficient",
        "break_low_expected",
    ],
)
def test_48_ct5_45_activity_unhealthy_window_or_lost_readiness_breaks_streak(name):
    # Two zeros, a breaker, then zeros: the count starts again after it.
    check_events(name, run(name))


@pytest.mark.parametrize("name", ["unsaved", "disabled"])
def test_48_ct5_46_no_event_when_unsaved_or_disabled(name):
    check_events(name, run(name))


def test_48_ct5_47_event_has_fr204_shape():
    # The event_id needs #1167's nullable object_track_id in event_id.
    from company1.store.event_id import event_id

    harness = run("confirm")
    [(_, event)] = harness.events
    spec = EXPECTED["event"]
    plain = {
        k: v for k, v in spec.items() if k not in ("attributes", "anomaly", "_comment")
    }
    for key, value in plain.items():
        assert event[key] == value, key
    assert event["event_time"] == stamp(EXPECTED["events"]["confirm"][0][1])
    attributes = event["attributes"]
    assert attributes["confirmation_time"] == stamp(EXPECTED["events"]["confirm"][0][2])
    for key, value in spec["attributes"].items():
        assert attributes[key] == value, key
    anomaly = event["anomaly"]
    for key, value in spec["anomaly"].items():
        assert anomaly[key] == value, key
    assert anomaly["baseline_id"] == harness.copy(1)["baseline_id"]
    assert event["config_version"] == harness.store.get(1, NAME)["version"]
    assert event["event_id"] == event_id(
        camera_id=event["camera_id"],
        object_track_id=None,
        event_type=event["event_type"],
        detector=event["detector"],
        event_time=event["event_time"],
        schema_version=event["schema_version"],
        config_version=event["config_version"],
        baseline_id=anomaly["baseline_id"],
    )
    # The same frames give the same event, ID included.
    assert run("confirm").events == harness.events


def test_48_ct5_48_active_episode_suppresses_further_zero_windows():
    # Thirteen Ready zero windows in a row give one event.
    check_events("suppress", run("suppress"))


def test_48_ct5_49_only_healthy_window_with_track_rearms():
    # After the event, three unhealthy windows with tracks and three zeros
    # keep the episode; the healthy window with a track at 390 s ends it
    # without an event, and the zeros from 400 s confirm a second episode.
    harness = run("rearm")
    check_events("rearm", harness)
    first, second = harness.event_ids()
    assert first != second
    assert harness.events[0][1] == run("confirm").events[0][1]


@pytest.mark.parametrize("name", ["reset_config_version", "reset_missing_buffer"])
def test_48_ct5_50_reset_during_active_episode_gives_no_duplicate(name):
    check_events(name, run(name))


@pytest.mark.parametrize("name", ["disable_pending", "disable_active"])
def test_48_ct5_51_disable_clears_pending_keeps_active_episode(name):
    # disable_pending: two zeros, disabled, enabled again; the event needs
    # three new windows from 350 s. disable_active: disabled and enabled
    # during the episode, without activity: no second event.
    check_events(name, run(name))


def test_48_ct5_52_restart_at_every_point_gives_same_events():
    # A restart before any frame from 300 s: mid-streak, during either
    # episode, at the re-arming window and between them.
    name = "rearm"
    items = timeline(name)
    straight = run(name)
    check_events(name, straight)
    for split in range(len(items)):
        if items[split][0] < DATA["learn"]["repeat"] * W:
            continue
        harness = Harness(name).run(items[:split])
        harness.restart()
        harness.run(items[split:])
        assert harness.events == straight.events, items[split][:2]


@pytest.mark.parametrize("name", ["version_pending", "version_active"])
def test_48_ct5_53_new_version_clears_pending_keeps_episode_and_history(name):
    # version_pending: a percentile change saved during the third zero
    # window; the event needs three windows from 330 s. version_active: the
    # same change during the episode gives no new event and keeps the event
    # as it was published.
    harness = run(name)
    check_events(name, harness)
    if name == "version_active":
        assert harness.events[0][1] == run("confirm").events[0][1]


@pytest.mark.parametrize("change", list(DATA["baseline_changes"]))
def test_48_ct5_54_window_or_timezone_change_starts_new_empty_baseline(change):
    name = "new_baseline"
    harness = run(name, DATA["baseline_changes"][change])
    before, after = harness.checks["before"][1], harness.checks["after"][1]
    assert before["sample_counts"][HOUR] == EXPECTED["before"]["samples"]
    assert before["readiness"][HOUR] == EXPECTED["before"]["readiness"]
    assert after["baseline_id"] != before["baseline_id"]
    assert sum(after["sample_counts"]) < DATA["settings"]["n_min_baseline"]
    assert after["readiness"] == [INSUFFICIENT] * 24
    check_events(name, harness)


@pytest.mark.parametrize("change", list(DATA["reuse_changes"]))
def test_48_ct5_55_percentile_or_minimum_change_reuses_samples(change):
    name = "reuse"
    harness = run(name, DATA["reuse_changes"][change])
    before, after = harness.checks["before"][1], harness.checks["after"][1]
    spec = EXPECTED["reuse_before"]
    assert before["sample_counts"][HOUR] == spec["samples"]
    assert before["expected"][HOUR] == spec["expected"]
    assert before["readiness"][HOUR] == spec["readiness"]
    assert after["baseline_id"] == before["baseline_id"]
    assert after["sample_counts"][HOUR] >= spec["samples"]
    assert sum(after["sample_counts"]) == after["sample_counts"][HOUR]
    expected = EXPECTED["reuse_after"][change]
    assert after["readiness"][HOUR] == expected["readiness"]
    if expected["expected"] is not None:
        assert after["expected"][HOUR] == expected["expected"]
    events = EXPECTED["reuse_events"][change]
    if not events:
        control()
    assert harness.found() == events
