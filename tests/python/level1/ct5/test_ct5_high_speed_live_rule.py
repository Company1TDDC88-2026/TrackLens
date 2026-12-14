"""#918, FR-186/185/251: the live High speed rule as a frame adapter.

Test contract (test issue #963), derived from #918, FR-186 (#728), FR-185
(#727), FR-251 (#792), the frame adapter contract (#832-#834,
docs/deployment/README.md) and ADR 0021's runtime contract; it composes #916,
#900 and #901 without retesting them. The developer of #918 may revise it:

company1.derivation.frame_detectors.high_speed declares NAME "high_speed",
EVENT_FILES ("high_speed.rule.jsonl",) and create(), whose detector has
configuration, process, rejected, reset, export_state and restore_state.
- process(frame, configuration): configuration is the camera's saved
  high_speed.json (#917) with "version". Per camera and frame track, the class
  is the first reported one (Human; Car, Truck or Bus as Vehicle); earlier
  unclassified detections and other first classes are ignored. Each new
  observation of a class whose rule_enabled is true gives #916's
  segment_speed_body_heights(previous, current, frame["image"]) (#1246) to #900's
  HighSpeedEpisodes.rule({camera_id, object_track_id, segment_start,
  frame_time, exceeds}, t_speed); exceeds is speed > speed_limit, false at or
  below it, null without a valid speed. A confirmation returns #901's
  high_speed_event of {camera_id, object_track_id (the frame track),
  class_type, detector "rule", event_time (the confirming frame_time),
  bounding_box (its box), schema_version (the frame's), config_version,
  confirmation_time (t_speed), speed (#916's sustained_speed over the
  exceeding run), threshold (speed_limit)}. Each camera and track pair can
  confirm only once (#1015).
- rejected(camera_id, rejection) and reset(camera_id, cause) discard that
  camera's pending confirmations and last observations only. Confirmed
  tracks stay suppressed. A gap over 5 s or a step back in frame time interrupts.
- export_state() is JSON; restore_state(state) on a new instance continues
  exactly as if never stopped.
Configuration version changes (#902) are not tested here.

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import importlib
import importlib.util
import json

import pytest
from tests.python.ct1_support import as_kind, frame_camera
from tests.python.ct5_support import (
    LIVE,
    LIVE_EXPECTED,
    configuration,
    projected,
    raw_frame,
    stamp,
    timeline,
)

from company1.ingestion.normaliser import normalise_frame

MODULE = "company1.derivation.frame_detectors.high_speed"
SHARED = "company1.derivation.high_speed"
EVENTS = LIVE_EXPECTED["events"]


class MissingLiveHighSpeed(AssertionError):
    """The #918 adapter, or the #916/#900/#901 code it composes, is pending."""


def adapter():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingLiveHighSpeed(f"#918 requires {MODULE}")
    try:
        module = importlib.import_module(MODULE)
    except ImportError as error:
        if error.name not in (MODULE, SHARED) and SHARED not in str(error):
            raise
        raise MissingLiveHighSpeed(f"#918 requires {MODULE} and {SHARED}") from error
    for name in ("NAME", "EVENT_FILES", "create"):
        if not hasattr(module, name):
            raise MissingLiveHighSpeed(f"#918 requires {MODULE}.{name}")
    return module


def shared(name):
    if importlib.util.find_spec(SHARED) is None:
        raise MissingLiveHighSpeed(f"#918 requires {SHARED}.{name}")
    module = importlib.import_module(SHARED)
    if not hasattr(module, name):
        raise MissingLiveHighSpeed(f"#918 requires {SHARED}.{name}")
    return getattr(module, name)


def deliver(detector, item, index, configurations):
    """One timeline item; returns the events of a processed frame."""
    camera_id = item[2]
    if item[0] == "reset":
        detector.reset(camera_id, item[3])
        return []
    camera = frame_camera(camera_id=camera_id)
    kind, record = as_kind(
        normalise_frame(raw_frame(item), camera, f"{LIVE['record_filename']}:{index}")
    )
    if kind == "rejection":
        detector.rejected(camera_id, record)
        return []
    before = copy.deepcopy(record)
    events = detector.process(record, configurations[camera_id])
    assert record == before
    return list(events)


def run(name, kind=None, detector=None, items=None, start=0):
    """The scenario's events through one detector, as delivered."""
    detector = adapter().create() if detector is None else detector
    configurations = {
        int(camera): configuration(chosen)
        for camera, chosen in LIVE["scenarios"][name]["configurations"].items()
    }
    items = timeline(name, kind) if items is None else items
    events = []
    for index, item in enumerate(items, start=start + 1):
        events += deliver(detector, item, index, configurations)
    return events


def expected(name):
    return EVENTS[name]


def ordered(events):
    return sorted(events, key=lambda event: (event[3], event[0], event[1]))


@pytest.mark.issue(918)
def test_47_ct5_68_live_adapter_declares_name_files_and_methods():
    module = adapter()
    assert module.NAME == LIVE_EXPECTED["name"]
    assert list(module.EVENT_FILES) == LIVE_EXPECTED["event_files"]
    detector = module.create()
    for name in LIVE_EXPECTED["adapter_methods"]:
        assert callable(getattr(detector, name, None)), name
    state = json.loads(json.dumps(detector.export_state()))
    fresh = module.create()
    fresh.restore_state(state)
    assert fresh.export_state() == state


@pytest.mark.issue(918)
def test_47_ct5_69_each_class_uses_its_own_limit_and_t_speed():
    assert ordered(projected(run("classes"))) == ordered(expected("classes"))


@pytest.mark.issue(918)
def test_47_ct5_70_speed_equal_to_limit_never_confirms():
    assert run("equal_to_limit") == []


@pytest.mark.issue(918)
@pytest.mark.issue(1015)
@pytest.mark.parametrize("name", ["exactly_t_speed", "pending_interrupted"])
def test_47_ct5_71_exceedance_of_exactly_t_speed_confirms_shorter_does_not(name):
    assert ordered(projected(run(name))) == ordered(expected(name))


@pytest.mark.issue(918)
def test_47_ct5_72_confirmed_event_has_frame_track_time_box_speed_and_version():
    (event,) = run("one_event")
    items = timeline("one_event")
    confirming = items[-1]
    track = confirming[3][0][0]
    camera = frame_camera(camera_id=confirming[2])
    _, record = as_kind(
        normalise_frame(raw_frame(confirming), camera, f"{LIVE['record_filename']}:1")
    )
    settings = configuration("standard")
    vehicle = settings["Vehicle"]
    detection = {
        "camera_id": confirming[2],
        "object_track_id": LIVE["tracks"][track],
        "class_type": "Vehicle",
        "detector": "rule",
        "event_time": stamp(confirming[1]),
        "bounding_box": record["detections"][0]["box"],
        "schema_version": record["schema_version"],
        "config_version": settings["version"],
        "confirmation_time": vehicle["t_speed"],
        "speed": event["attributes"]["speed"],
        "threshold": vehicle["speed_limit"],
    }
    assert event == shared("high_speed_event")(detection)
    speed = event["attributes"]["speed"]
    assert speed == pytest.approx(LIVE_EXPECTED["one_event_speed"])


@pytest.mark.issue(918)
@pytest.mark.issue(1015)
@pytest.mark.parametrize("name", ["brief_dip", "stop_then_speed"])
def test_47_ct5_73_continued_or_renewed_speeding_does_not_repeat_the_event(name):
    assert ordered(projected(run(name))) == ordered(expected(name))


@pytest.mark.issue(918)
@pytest.mark.parametrize("name", ["gap_allowed", "gap_too_long", "step_back"])
def test_47_ct5_74_gap_over_five_seconds_or_step_back_interrupts_confirmation(name):
    assert projected(run(name)) == expected(name)


@pytest.mark.issue(918)
@pytest.mark.parametrize("kind", LIVE["interrupt_kinds"])
def test_47_ct5_75_rejected_frame_or_reset_interrupts_pending_but_keeps_episode(
    kind,
):
    for name in ("interrupt_pending", "interrupt_active"):
        found = projected(run(name, kind))
        assert ordered(found) == ordered(expected(name)), (name, kind)


@pytest.mark.issue(918)
def test_47_ct5_76_first_reported_class_is_retained_and_other_classes_ignored():
    found = projected(run("class_retention"))
    assert ordered(found) == ordered(expected("class_retention"))


@pytest.mark.issue(918)
def test_47_ct5_77_disabled_class_rule_gives_no_events_for_that_class():
    assert projected(run("vehicle_only")) == expected("vehicle_only")


@pytest.mark.issue(918)
def test_47_ct5_78_cameras_and_tracks_keep_separate_state():
    assert ordered(projected(run("cameras"))) == ordered(expected("cameras"))


@pytest.mark.issue(918)
def test_47_ct5_79_restored_state_continues_without_duplicate_or_lost_confirmation():
    module = adapter()
    name = "brief_dip"
    items = timeline(name)
    whole = run(name)
    for split in range(len(items) + 1):
        first = module.create()
        before = run(name, detector=first, items=items[:split])
        state = json.loads(json.dumps(first.export_state()))
        second = module.create()
        second.restore_state(state)
        after = run(name, detector=second, items=items[split:], start=split)
        assert before + after == whole, split
        assert run(name, detector=second) == [], split
