"""#834 CT1: frame detectors restore their committed state and pending events
(ADR 0021, decision 7, and the runtime contract of 2026-11-16, points 1 and
6). 47-CT1-36, 47-CT1-37, 47-CT1-39 to 47-CT1-47 and 47-CT1-49 to
47-CT1-50. 47-CT1-38 belongs to #832 in test_ct1_frame_detector_restart.py;
47-CT1-48 belongs to #833 in test_ct1_detector_event_files.py.

The adapter contract is the one proposed on #832 (test_ct1_frame_detectors.py,
whose harness these tests reuse). The checkpoint contract is the one proposed
on #834 for these tests:

- A restart is a new FrameRulesRuntime with the same out (DERIVED_DIR).
- Commit. For each detector and camera, a step processes the frames after
  the committed cursor, then commits in one synced atomic replacement
  (temporary file, fsync, os.replace) of a file under out: the detector's
  export_state(), its cursor and configuration version for the camera, and
  the exact events the step decided (pending events).
- Publish, then acknowledge. The pending events then go to the adapter's
  EVENT_FILES in out/micro_event/ (the whole file replaced through
  os.replace, dropping event ids already there), and a second replacement
  of the checkpoint acknowledges them. A step that decided nothing needs no
  acknowledgement.
- Start. With a committed checkpoint, restore_state() gets exactly the
  exported state, the pending events are published unchanged before any new
  frame is processed, and reading resumes after the committed cursor, never
  again from the last reset. A configuration version changed since the
  commit resets the camera before its first new frame.
- Failure. After an exception in a step (from the adapter, os.replace or
  publication), step() returns, the committed checkpoint stays, and the
  detector goes back to its committed state (e.g. restore_state of it)
  before the camera is retried in a later step. Only committed events are
  published.
- Reset. For config_version, backwards_time and missing_buffer the runtime
  calls reset(camera_id, cause) and changes nothing else in the exported
  state; pending events stay.
- Authority. Only the checkpoint under out is restored from. Nothing under
  BASELINE_DIR is read back.
- Logs. A record per detector and camera at each start (the message holds
  NAME, "camera <id>" and "start") and at each reset (NAME, "camera <id>"
  and the cause).
- Restore failure. An ERROR log; the detector stays disabled until a later
  start, its checkpoint and event files stay as they are, the other
  detectors run.
- Forbidden zone and Long dwell keep <out>/<rule>_state.json and their
  replay from the last reset.

Failure injection wraps os.replace and os.fsync. A replacement under out is
"events" when it targets one of the adapters' EVENT_FILES, "other" elsewhere
in micro_event, "legacy" for the Forbidden zone and Long dwell state files,
and "state" otherwise. Checkpoints of unselected adapters are excluded from
fault injection and phase accounting. A Crash (BaseException) stops the process, and a
restart follows; an OSError is handled by the runtime and retried by the next
step. In a run without faults, the commit is the last state replacement
before the event file's first replacement, and the acknowledgement the first
state replacement after its last. Frames are synthetic (R3), from
tests/data/samples_data/ct1/frame_detector_recovery.json.
"""

import copy
import json
import logging
import os
import shutil
import stat
from pathlib import Path

import pytest
from tests.python.level2.ct1.test_ct1_frame_detectors import (
    ADAPTERS,
    CASE,
    FOLDER,
    Detectors,
    errors_naming,
    file_name,
    frame_line,
)

ROOT = Path(__file__).resolve().parents[4]
RECOVERY = json.loads(
    (ROOT / "tests/data/samples_data/ct1/frame_detector_recovery.json").read_text()
)
SEQUENCES = RECOVERY["sequences"]
LEARNER = "ct1_test_learner"
LEARNER_FILE = "ct1_test_learner.rule.jsonl"
ALPHA = "ct1_test_alpha"
EXIT_ENTRY = "ct1_test_exit_entry"
EVENT_FILES = {
    LEARNER: (LEARNER_FILE,),
    ALPHA: ("ct1_test_alpha.rule.jsonl",),
    EXIT_ENTRY: ("ct1_test_exit.rule.jsonl", "ct1_test_entry.rule.jsonl"),
}
LEGACY = ("forbidden_zone_state.json", "long_dwell_state.json")
CAUSES = ("config_version", "backwards_time", "missing_buffer")
POINTS = [
    (point, when)
    for point in ("commit", "publish", "acknowledge")
    for when in ("before", "after")
]
REPLACED = "os.replace"  # the label of the wrapper's lines in the call log
REAL_REPLACE, REAL_FSYNC = os.replace, os.fsync
TRACKS = {track_id: key for key, track_id in CASE["tracks"].items()}

pytestmark = [
    pytest.mark.issue(834),
]


class Crash(BaseException):
    """The process stops here: the runtime's error handling does not run."""


def ref(camera, file, line):
    return f"{camera}/{file_name(file)}:{line}"


def refs(camera, file, sequence, first=1):
    return [
        ref(camera, file, line)
        for line in range(first, first + len(SEQUENCES[sequence]))
    ]


def file_of(raw_ref):
    name = raw_ref.split("/", 1)[1].rsplit(":", 1)[0]
    return next(i for i in range(6) if file_name(i) == name)


class Recovery(Detectors):
    """#832's harness with this file's frames, faults and os.replace wrapper."""

    def __init__(self, tmp_path, monkeypatch, adapters, cameras=(1,)):
        super().__init__(tmp_path, monkeypatch, adapters, cameras)
        shutil.copy(ADAPTERS / "_ct1_recovery.py", tmp_path / FOLDER)
        self.adapters = list(adapters)
        self.faults = tmp_path / "adapter_faults.json"
        self.baselines = tmp_path / "baselines"
        monkeypatch.setenv("FRAME_ADAPTER_TEST_FAULTS", str(self.faults))
        monkeypatch.setenv("BASELINE_DIR", str(self.baselines))
        self.event_files = {f for a in adapters for f in EVENT_FILES.get(a, ())}
        self.sequence, self.armed, self.fault = [], 0, None
        monkeypatch.setattr(os, "replace", self._replace)
        monkeypatch.setattr(os, "fsync", self._fsync)

    def write(self, camera, sequence, file=0):
        path = self.frames / str(camera) / file_name(file)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as sink:
            for spec in SEQUENCES[sequence]:
                sink.write(frame_line(spec) + "\n")

    def kind(self, target):
        path = Path(os.path.realpath(target))
        out = Path(os.path.realpath(self.out))
        if out not in path.parents:
            return None
        if path.relative_to(out).parts[0] == "micro_event":
            return "events" if path.name in self.event_files else "other"
        if path.parent == out / "frame_detectors" and path.stem not in self.adapters:
            return None
        return "legacy" if path.name in LEGACY else "state"

    def replaced(self):
        """The kinds of the replacements since arm()."""
        return [kind for kind in self.sequence[self.armed :] if kind != "fsync"]

    def arm(self, error=None, index=None, kind=None, when="before"):
        """Count replacements from here, and raise error at the index-th one
        or at the first of the kind, before or after it replaces."""
        self.armed = len(self.sequence)
        self.fault = None
        if error is not None:
            self.fault = {"error": error, "index": index, "kind": kind, "when": when}

    def _replace(self, src, dst, *args, **kwargs):
        kind = self.kind(dst)
        if kind is None:
            return REAL_REPLACE(src, dst, *args, **kwargs)
        fault, done = self.fault, self.replaced()
        hit = fault is not None and (
            fault["index"] == len(done)
            if fault["index"] is not None
            else kind == fault["kind"] and kind not in done
        )
        if hit:
            self.fault = None
            if fault["when"] == "before":
                raise fault["error"]
        REAL_REPLACE(src, dst, *args, **kwargs)
        self.sequence.append(kind)
        if kind == "events":
            lines = Path(dst).read_text().splitlines()
            with self.log.open("a") as log:
                entry = {"adapter": REPLACED, "call": kind, "name": Path(dst).name}
                entry["events"] = [json.loads(line) for line in lines]
                log.write(json.dumps(entry) + "\n")
        if hit:
            raise fault["error"]

    def _fsync(self, fd):
        self.sequence.append("fsync")
        return REAL_FSYNC(fd)

    def crash_step(self):
        try:
            self.step()
        except Crash:
            pass
        self.runtime = None  # the process is gone

    def entries(self):
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [json.loads(line) for line in lines]

    def mark(self):
        return len(self.entries())

    def of(self, adapter, call, since=0, camera=None):
        return [
            entry
            for entry in self.entries()[since:]
            if entry["adapter"] == adapter
            and entry["call"] == call
            and (camera is None or entry.get("camera_id") == camera)
        ]

    def processed(self, adapter, since=0, camera=1):
        return [
            e["frame"]["raw_ref"] for e in self.of(adapter, "process", since, camera)
        ]

    def decided(self, adapter, since=0):
        return [e["event"] for e in self.of(adapter, "decided", since)]

    def restores(self, adapter, since=0):
        return [e["state"] for e in self.of(adapter, "restore", since)]

    def sequence_of(self, adapter, since=0, camera=1):
        """(call, cause, raw_ref) of the adapter's process and reset calls for
        the camera. From the start, a reset before the camera's first frame
        (its first configuration) is left out, as #832's tests allow it."""
        calls = [
            (e["call"], e.get("cause"), e.get("frame", {}).get("raw_ref"))
            for e in self.entries()[since:]
            if e["adapter"] == adapter
            and e["call"] in ("process", "reset")
            and e.get("camera_id") == camera
        ]
        while since == 0 and calls and calls[0][0] == "reset":
            calls.pop(0)
        return calls

    def resets(self, adapter, since=0, camera=1):
        return [
            c
            for call, c, _ in self.sequence_of(adapter, since, camera)
            if call == "reset"
        ]

    def published(self, name):
        path = self.out / "micro_event" / name
        lines = path.read_text().splitlines() if path.exists() else []
        events = [json.loads(line) for line in lines]
        ids = [event["event_id"] for event in events]
        assert len(ids) == len(set(ids)), f"{name} repeats an event id"
        return events

    def on_disk(self, camera=1):
        return [frame["raw_ref"] for frame in self.buffer(camera)]

    def committed(self):
        """What a restart restores, per adapter: a new runtime steps once."""
        mark = self.mark()
        self.start()
        self.step()
        return {a: (self.restores(a, since=mark) or [None])[-1] for a in self.adapters}


def clean_run(folder, monkeypatch, adapters=(LEARNER,)):
    """warm, next and later in three steps without faults, with the second
    step's replacements."""
    detectors = Recovery(folder, monkeypatch, adapters)
    detectors.write(1, "warm")
    detectors.step()
    detectors.write(1, "next", file=1)
    detectors.arm()
    detectors.step()
    sequence = detectors.sequence[detectors.armed :]
    detectors.write(1, "later", file=2)
    detectors.step()
    return {
        "sequence": sequence,
        "published": detectors.published(LEARNER_FILE),
        "states": detectors.committed(),
    }


def point_index(sequence, point):
    """The index among the replacements of the commit, the publication or
    the acknowledgement."""
    kinds = [kind for kind in sequence if kind != "fsync"]
    assert "events" in kinds, f"the step published nothing: {kinds}"
    first = kinds.index("events")
    last = len(kinds) - 1 - kinds[::-1].index("events")
    commits = [i for i in range(first) if kinds[i] == "state"]
    acknowledgements = [i for i in range(last + 1, len(kinds)) if kinds[i] == "state"]
    assert commits, f"no state was committed before publishing: {kinds}"
    assert acknowledgements, f"the publication was not acknowledged: {kinds}"
    return {
        "commit": commits[-1],
        "publish": first,
        "acknowledge": acknowledgements[0],
    }[point]


def test_47_ct1_36_cursor_state_and_pending_events_are_committed_together(
    tmp_path, monkeypatch
):
    adapters = (LEARNER, ALPHA)  # with a baseline and without one
    clean = clean_run(tmp_path / "clean", monkeypatch, adapters)
    sequence = clean["sequence"]
    previous = 0
    for position, kind in enumerate(sequence):
        if kind == "fsync":
            continue
        if kind == "state":
            assert "fsync" in sequence[previous:position], (
                f"state replacement {position} was not synced first: {sequence}"
            )
        previous = position + 1
    kinds = [kind for kind in sequence if kind != "fsync"]
    warm = len(SEQUENCES["warm"])
    both = warm + len(SEQUENCES["next"])

    for index in range(len(kinds)):
        for when in ("before", "after"):
            label = f"a crash {when} replacement {index} ({kinds[index]})"
            run = Recovery(tmp_path / f"{when}_{index}", monkeypatch, adapters)
            run.write(1, "warm")
            run.step()
            run.write(1, "next", file=1)
            run.arm(Crash(label), index=index, when=when)
            run.crash_step()
            mark = run.mark()
            run.start()
            run.step()
            run.write(1, "later", file=2)
            run.step()

            on_disk = run.on_disk()
            learner, alpha = run.restores(LEARNER, mark), run.restores(ALPHA, mark)
            assert learner and alpha, label
            learned = list(learner[0]["learned"]["1"])
            assert learned in (on_disk[:warm], on_disk[:both]), label
            assert run.processed(LEARNER, mark) == on_disk[len(learned) :], label
            assert alpha[0]["frames"] in (warm, both), label
            assert run.processed(ALPHA, mark) == on_disk[alpha[0]["frames"] :], label
            assert run.published(LEARNER_FILE) == clean["published"], label
            assert run.committed() == clean["states"], label


def test_47_ct1_37_a_restart_publishes_pending_events_first_then_resumes(
    tmp_path, monkeypatch
):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.step()
    published = detectors.published(LEARNER_FILE)
    detectors.write(1, "next", file=1)
    start = detectors.mark()
    detectors.arm(Crash("before publishing"), kind="events")
    detectors.crash_step()
    pending = detectors.decided(LEARNER, start)
    assert pending, "next decided no event"
    detectors.write(1, "later", file=2)

    mark = detectors.mark()
    detectors.start()
    detectors.step()

    after = detectors.entries()[mark:]
    first = next(
        i
        for i, e in enumerate(after)
        if e["adapter"] == LEARNER and e["call"] == "process"
    )
    publications = [
        e
        for e in after[:first]
        if e["adapter"] == REPLACED and e["name"] == LEARNER_FILE
    ]
    assert publications, "the pending events were not published before new frames"
    assert publications[0]["events"] == published + pending
    restored = detectors.restores(LEARNER, mark)
    assert list(restored[0]["learned"]["1"]) == refs(1, 0, "warm") + refs(1, 1, "next")
    assert detectors.processed(LEARNER, mark) == refs(1, 2, "later")
    later = detectors.decided(LEARNER, mark)
    assert [e["raw_ref"] for e in later] == [ref(1, 2, 2)]
    assert detectors.published(LEARNER_FILE) == published + pending + later


@pytest.mark.parametrize("point, when", POINTS)
def test_47_ct1_39_a_crash_loses_repeats_and_relearns_nothing(
    tmp_path, monkeypatch, point, when
):
    clean = clean_run(tmp_path / "clean", monkeypatch)
    index = point_index(clean["sequence"], point)
    detectors = Recovery(tmp_path / "crash", monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.step()
    detectors.write(1, "next", file=1)
    start = detectors.mark()
    detectors.arm(Crash(f"{when} {point}"), index=index, when=when)
    detectors.crash_step()
    decided = detectors.decided(LEARNER, start)

    mark = detectors.mark()
    detectors.start()
    detectors.step()
    detectors.write(1, "later", file=2)
    detectors.step()

    published = detectors.published(LEARNER_FILE)
    assert published == clean["published"]
    restored = detectors.restores(LEARNER, mark)
    assert restored, "the committed state was not restored"
    learned = list(restored[0]["learned"]["1"])
    on_disk = detectors.on_disk()
    warm = len(SEQUENCES["warm"])
    assert learned in (on_disk[:warm], on_disk[: warm + len(SEQUENCES["next"])])
    assert detectors.processed(LEARNER, mark) == on_disk[len(learned) :]
    if (point, when) != ("commit", "before"):  # the step was committed
        assert detectors.processed(LEARNER, mark) == refs(1, 2, "later")
        assert decided and all(event in published for event in decided)
    assert detectors.committed() == clean["states"]


@pytest.mark.parametrize("point, when", POINTS)
def test_47_ct1_40_a_failed_step_is_retried_without_a_restart(
    tmp_path, monkeypatch, point, when
):
    clean = clean_run(tmp_path / "clean", monkeypatch)
    index = point_index(clean["sequence"], point)
    detectors = Recovery(tmp_path / "error", monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.step()
    detectors.write(1, "next", file=1)
    detectors.arm(OSError(f"{when} {point}"), index=index, when=when)
    detectors.step()  # the runtime handles the error
    detectors.step()  # and retries
    detectors.write(1, "later", file=2)
    detectors.step()

    assert detectors.published(LEARNER_FILE) == clean["published"]
    assert detectors.committed() == clean["states"]


@pytest.mark.parametrize("fault", ["process", "export_state"])
def test_47_ct1_41_an_adapter_failure_is_retried_without_learning_twice(
    tmp_path, monkeypatch, fault
):
    clean = clean_run(tmp_path / "clean", monkeypatch)
    detectors = Recovery(tmp_path / "fault", monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.step()
    first = detectors.published(LEARNER_FILE)
    detectors.write(1, "next", file=1)
    call = f"process:{ref(1, 1, 2)}" if fault == "process" else "export_state"
    detectors.faults.write_text(json.dumps({LEARNER: [call]}))
    detectors.step()
    assert detectors.published(LEARNER_FILE) == first, "an uncommitted event"
    detectors.faults.unlink()
    detectors.step()
    detectors.write(1, "later", file=2)
    detectors.step()

    assert detectors.published(LEARNER_FILE) == clean["published"]
    assert detectors.committed() == clean["states"]


@pytest.mark.parametrize("cause", CAUSES)
def test_47_ct1_42_a_reset_clears_detection_state_only(tmp_path, monkeypatch, cause):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.arm(OSError("publication fails"), kind="events")
    detectors.step()
    pending = detectors.decided(LEARNER)
    assert [e["raw_ref"] for e in pending] == [ref(1, 0, 2)]
    assert detectors.published(LEARNER_FILE) == []
    if cause == "config_version":
        detectors.configure({LEARNER: {"1": {"version": "v2"}}})
    if cause == "missing_buffer":
        (detectors.frames / "1" / file_name(0)).unlink()
    sequence = "back" if cause == "backwards_time" else "next"
    detectors.write(1, sequence, file=1)
    detectors.step()

    assert detectors.sequence_of(LEARNER) == (
        [("process", None, r) for r in refs(1, 0, "warm")]
        + [("reset", cause, None)]
        + [("process", None, r) for r in refs(1, 1, sequence)]
    )
    published = detectors.published(LEARNER_FILE)
    assert published[0] == pending[0], "the pending event changed"
    # the person frame before the reset is not counted with those after it
    assert [e["raw_ref"] for e in published] == [ref(1, 0, 2), ref(1, 1, 2)]
    assert len(detectors.decided(LEARNER)) == 2
    state = detectors.committed()[LEARNER]
    every = refs(1, 0, "warm") + refs(1, 1, sequence)
    assert state["learned"]["1"] == {r: 1 for r in every}
    assert state["position"]["1"] == every[-1]
    assert state["baseline_id"] == "b1"
    assert state["frames"] == len(every)


def test_47_ct1_43_only_the_state_under_derived_dir_is_restored(tmp_path, monkeypatch):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.arm(Crash("before publishing"), kind="events")
    detectors.crash_step()
    pending = detectors.decided(LEARNER)
    warm = refs(1, 0, "warm")
    expected = {
        "frames": len(warm),
        "baseline_id": "b1",
        "learned": {"1": {r: 1 for r in warm}},
        "position": {"1": warm[-1]},
        "in_a_row": {"1": 1},
    }
    tampered = json.dumps(RECOVERY["tampered_state"])
    if detectors.baselines.exists():
        for copied in detectors.baselines.rglob("*"):
            if copied.is_file():
                copied.write_text(tampered)
    fake = detectors.baselines / "1" / LEARNER / "state.json"
    fake.parent.mkdir(parents=True, exist_ok=True)
    fake.write_text(tampered)

    mark = detectors.mark()
    detectors.start()
    detectors.step()

    assert detectors.restores(LEARNER, mark) == [expected]
    assert detectors.published(LEARNER_FILE) == pending

    detectors.out = tmp_path / "other_derived"  # the copies are still there
    mark = detectors.mark()
    detectors.start()
    detectors.step()

    assert detectors.restores(LEARNER, mark) == []
    assert detectors.processed(LEARNER, mark) == warm


def test_47_ct1_44_starts_and_resets_are_logged_with_detector_camera_and_cause(
    tmp_path, monkeypatch, caplog
):
    caplog.set_level(logging.INFO)
    adapters = [LEARNER, ALPHA]
    detectors = Recovery(tmp_path, monkeypatch, adapters, cameras=(1, 2))
    for camera in (1, 2):
        detectors.write(camera, "warm")
    detectors.step()
    detectors.configure({a: {"1": {"version": "v2"}} for a in adapters})
    detectors.write(1, "next", file=1)
    detectors.step()
    detectors.write(1, "back", file=2)
    detectors.step()
    (detectors.frames / "1" / file_name(2)).unlink()
    detectors.write(1, "later", file=3)
    detectors.step()
    detectors.start()
    detectors.step()

    messages = [record.getMessage() for record in caplog.records]
    for adapter in adapters:
        assert detectors.resets(adapter) == list(CAUSES), adapter
        for camera in (1, 2):
            starts = [
                m
                for m in messages
                if adapter in m and f"camera {camera}" in m and "start" in m.lower()
            ]
            assert len(starts) >= 2, (adapter, camera, "a start was not logged")
        for cause in CAUSES:
            assert [
                m for m in messages if adapter in m and "camera 1" in m and cause in m
            ], (adapter, cause, "the reset was not logged")
        assert detectors.resets(adapter, camera=2) == [], adapter


def test_47_ct1_45_a_restore_failure_keeps_the_detector_files_for_a_later_start(
    tmp_path, monkeypatch, caplog
):
    caplog.set_level(logging.WARNING)
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER, ALPHA])
    detectors.write(1, "warm")
    detectors.arm(OSError("publication fails"), kind="events")
    detectors.step()
    pending = detectors.decided(LEARNER)
    events = detectors.out / "micro_event" / LEARNER_FILE
    kept = events.read_bytes() if events.exists() else None
    detectors.faults.write_text(json.dumps({LEARNER: ["restore"]}))
    caplog.clear()

    mark = detectors.mark()
    detectors.start()
    detectors.write(1, "next", file=1)
    detectors.step()
    detectors.step()

    failed = detectors.restores(LEARNER, mark)
    assert len(failed) == 1
    assert errors_naming(caplog, LEARNER), "the restore failure was not logged"
    assert detectors.processed(LEARNER, mark) == []
    assert detectors.processed(ALPHA, mark) == refs(1, 1, "next")
    assert (events.read_bytes() if events.exists() else None) == kept

    detectors.faults.unlink()
    mark = detectors.mark()
    detectors.start()
    detectors.step()

    assert detectors.restores(LEARNER, mark) == failed, "the files were not kept"
    assert detectors.processed(LEARNER, mark) == refs(1, 1, "next")
    published = detectors.published(LEARNER_FILE)
    assert published[0] == pending[0]
    assert [e["raw_ref"] for e in published] == [ref(1, 0, 2), ref(1, 1, 1)]


def test_47_ct1_46_frames_kept_while_stopped_are_processed_once_in_order(
    tmp_path, monkeypatch
):
    def run(folder, crash):
        detectors = Recovery(folder, monkeypatch, [LEARNER])
        detectors.write(1, "warm")
        detectors.step()
        detectors.write(1, "next", file=1)
        start = detectors.mark()
        if crash:
            detectors.arm(Crash("before publishing"), kind="events")
            detectors.crash_step()
        else:
            detectors.step()
        decided = detectors.decided(LEARNER, start)
        detectors.write(1, "later", file=1)  # appended while stopped
        detectors.write(1, "last", file=2)
        mark = detectors.mark()
        detectors.start()
        detectors.step()
        after = detectors.processed(LEARNER, mark), detectors.resets(LEARNER, mark)
        published = detectors.published(LEARNER_FILE)
        return decided, after, published, detectors.committed()

    _, _, clean_published, clean_states = run(tmp_path / "clean", crash=False)
    pending, (processed, resets), published, states = run(tmp_path / "crash", True)

    assert processed == refs(1, 1, "later", first=len(SEQUENCES["next"]) + 1) + refs(
        1, 2, "last"
    )
    assert resets == []
    assert published == clean_published
    assert pending and all(event in published for event in pending)
    assert states == clean_states


def test_47_ct1_47_expired_frames_reset_once_and_keep_learned_and_pending(
    tmp_path, monkeypatch
):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.arm(Crash("before publishing"), kind="events")
    detectors.crash_step()
    pending = detectors.decided(LEARNER)
    detectors.write(1, "next", file=1)
    detectors.write(1, "later", file=2)
    for file in (0, 1):  # expired while stopped
        (detectors.frames / "1" / file_name(file)).unlink()

    mark = detectors.mark()
    detectors.start()
    detectors.step()

    assert detectors.sequence_of(LEARNER, mark) == [
        ("reset", "missing_buffer", None)
    ] + [("process", None, r) for r in refs(1, 2, "later")]
    published = detectors.published(LEARNER_FILE)
    assert published[0] == pending[0]
    assert [e["raw_ref"] for e in published] == [ref(1, 0, 2), ref(1, 2, 2)]
    learned = detectors.committed()[LEARNER]["learned"]["1"]
    assert learned == {r: 1 for r in refs(1, 0, "warm") + refs(1, 2, "later")}


def test_47_ct1_49_forbidden_zone_and_long_dwell_are_unchanged_next_to_recovery(
    tmp_path, monkeypatch
):
    def run(folder, adapters):
        detectors = Recovery(folder, monkeypatch, adapters)
        for rule, values in RECOVERY["rules"].items():
            detectors.store.save(1, rule, copy.deepcopy(values))
        detectors.write(1, "fz")
        if adapters:
            detectors.arm(Crash("before publishing"), kind="events")
            detectors.crash_step()
        else:
            detectors.step()
        detectors.start()  # the same restart in both runs
        detectors.write(1, "fz_more", file=1)
        detectors.step()
        return detectors

    plain = run(tmp_path / "plain", [])
    recovering = run(tmp_path / "recovering", [LEARNER])

    for name in (
        "micro_event/forbidden_zone.rule.jsonl",
        "micro_event/long_dwell.rule.jsonl",
        "forbidden_zone_state.json",
        "long_dwell_state.json",
    ):
        assert (recovering.out / name).read_bytes() == (
            plain.out / name
        ).read_bytes(), name
    assert len(plain.published("forbidden_zone.rule.jsonl")) == 2
    assert len(plain.published("long_dwell.rule.jsonl")) == 1
    for rule in ("forbidden_zone", "long_dwell"):
        state = json.loads((recovering.out / f"{rule}_state.json").read_text())
        assert set(state) == {"cameras"}, rule
        for entry in state["cameras"]:
            assert set(entry) == {"camera_id", "cursor", "since", "version"}, rule
    decided = recovering.decided(LEARNER)
    assert len(decided) == 2
    assert recovering.published(LEARNER_FILE) == decided


def test_47_ct1_50_a_retried_camera_keeps_the_other_cameras_committed_progress(
    tmp_path, monkeypatch
):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER], cameras=(1, 2))
    for camera in (1, 2):
        detectors.write(camera, "warm")
    detectors.step()
    for camera in (1, 2):
        detectors.write(camera, "next", file=1)
    detectors.faults.write_text(json.dumps({LEARNER: [f"process:{ref(1, 1, 2)}"]}))
    mark = detectors.mark()
    detectors.step()  # camera 1 fails, camera 2 commits
    assert detectors.processed(LEARNER, mark, camera=2) == refs(2, 1, "next")

    detectors.faults.unlink()
    retry = detectors.mark()
    detectors.step()  # camera 1 is retried from its committed state

    assert detectors.processed(LEARNER, retry, camera=2) == []
    assert detectors.processed(LEARNER, retry, camera=1) == refs(1, 1, "next")
    learned = detectors.committed()[LEARNER]["learned"]
    for camera in ("1", "2"):
        c = int(camera)
        every = refs(c, 0, "warm") + refs(c, 1, "next")
        assert learned[camera] == {r: 1 for r in every}, camera


@pytest.mark.parametrize("fault", ["process", "export_state", "commit"])
def test_first_step_failure_restores_initial_state(tmp_path, monkeypatch, fault):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.start()
    if fault == "commit":
        detectors.arm(OSError("first commit fails"), kind="state")
    else:
        call = f"process:{ref(1, 0, 2)}" if fault == "process" else fault
        detectors.faults.write_text(json.dumps({LEARNER: [call]}))

    detectors.step()
    assert detectors.published(LEARNER_FILE) == []
    detectors.faults.unlink(missing_ok=True)
    detectors.step()

    learned = detectors.committed()[LEARNER]["learned"]["1"]
    assert learned == {r: 1 for r in refs(1, 0, "warm")}
    assert [e["raw_ref"] for e in detectors.published(LEARNER_FILE)] == [ref(1, 0, 2)]


@pytest.mark.parametrize("point", ["commit", "publish", "acknowledge"])
def test_directory_sync_failure_keeps_replaced_progress(tmp_path, monkeypatch, point):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER])
    detectors.write(1, "warm")
    detectors.step()
    detectors.write(1, "next", file=1)
    detectors.arm()
    fired, synced = False, []
    events = detectors.out / "micro_event"

    def fsync(fd):
        nonlocal fired
        info = os.fstat(fd)
        replaced = detectors.replaced()
        states = replaced.count("state")
        phase = None
        if stat.S_ISDIR(info.st_mode) and states:
            if states == 2:
                phase = "acknowledge"
            elif "events" in replaced:
                phase = "publish"
            else:
                phase = "commit"
        if not fired and phase == point:
            fired = True
            raise OSError(f"{point} directory sync failed")
        if fired:
            for label, path in (
                ("event_file", events / LEARNER_FILE),
                ("event_directory", events),
            ):
                target = path.stat()
                if (info.st_dev, info.st_ino) == (target.st_dev, target.st_ino):
                    synced.append((label, states))
        return detectors._fsync(fd)

    monkeypatch.setattr(os, "fsync", fsync)
    detectors.step()
    assert fired
    mark = detectors.mark()
    detectors.step()

    assert detectors.processed(LEARNER, mark) == []
    if point == "publish":
        assert ("event_file", 1) in synced
        assert ("event_directory", 1) in synced
    monkeypatch.setattr(os, "fsync", detectors._fsync)
    state = detectors.committed()[LEARNER]
    every = refs(1, 0, "warm") + refs(1, 1, "next")
    assert state["learned"]["1"] == {r: 1 for r in every}
    assert [e["raw_ref"] for e in detectors.published(LEARNER_FILE)] == [
        ref(1, 0, 2),
        ref(1, 1, 1),
    ]


@pytest.mark.parametrize("when", ["before", "after"])
def test_commit_error_keeps_other_camera_progress(tmp_path, monkeypatch, when):
    detectors = Recovery(tmp_path, monkeypatch, [LEARNER], cameras=(1, 2))
    for camera in (1, 2):
        detectors.write(camera, "warm")
    detectors.step()
    for camera in (1, 2):
        detectors.write(camera, "next", file=1)
    detectors.arm(OSError("camera 1 commit fails"), kind="state", when=when)
    detectors.step()

    mark = detectors.mark()
    detectors.step()

    assert detectors.processed(LEARNER, mark, camera=2) == []
    expected = refs(1, 1, "next") if when == "before" else []
    assert detectors.processed(LEARNER, mark, camera=1) == expected
    learned = detectors.committed()[LEARNER]["learned"]
    for camera in (1, 2):
        every = refs(camera, 0, "warm") + refs(camera, 1, "next")
        assert learned[str(camera)] == {r: 1 for r in every}


def test_partial_publication_retains_both_event_types(tmp_path, monkeypatch):
    def run(folder, failure):
        detectors = Recovery(folder, monkeypatch, [EXIT_ENTRY])
        detectors.write(1, "ct3_a")
        if failure:
            detectors.arm(
                OSError("after first event file"), kind="events", when="after"
            )
        detectors.step()
        detectors.configure({EXIT_ENTRY: {"1": {"version": "v2"}}})
        detectors.write(1, "ct3_b", file=1)
        if failure:
            detectors.start()
        detectors.step()
        return {name: detectors.published(name) for name in EVENT_FILES[EXIT_ENTRY]}

    expected = run(tmp_path / "clean", False)
    assert all(expected.values())
    assert run(tmp_path / "failure", True) == expected
