"""#1013, cases 14 and 11 (FR-343 #998, FR-342 #997, FR-341 #996): the bag
handover event's fields, its config_version and at most one event per
receiver and bag gain across reset and restore (test issue #1106).
48-CT3-34 to 48-CT3-39.

Test contract agreed in #1106: the adapter
company1.derivation.frame_detectors.bag_handover (#1011) runs the real rule
(#1009, #1010) through create(), configuration(camera_id, store),
process(frame, configuration), reset(camera_id, cause), export_state() and
restore_state(state). configuration() returns the flat defaults plus
"version", the first 16 hex characters of the SHA-256 of bag_handover.json
as JSON with sorted keys (ADR 0010). Attribute keys other than
giver_track_id and meeting_time are not checked.

"The same handover repeated" is the identical frames processed again. These
tests do not decide whether a later, different gain by the same receiver
may emit. Every suppression has a positive control: a fresh detector, or a
new receiver after the reset, still emits.

The frames are normalised here and given carries_bag from the raw message,
so they do not depend on #1007. Every test needs a bag_handover event, which
only #1013 builds, so none can pass before it; the adapter (#1011) and rule
(#1009, #1010) alone return no events. The xfail is explicitly not strict,
because pyproject.toml sets xfail_strict = true and these tests also need
#1009, #1010 and #1011.
"""

import copy
import hashlib
import importlib
import json
from pathlib import Path

import pytest

from company1.config import load_camera_config
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore
from company1.store.event_id import event_id

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLES = DATA / "samples_data/ct3/bag-handover-1013"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct3/bag-handover-1013/events.json").read_text()
)
DEFAULTS = json.loads(
    (DATA / "expected_results/ct3/bag-handover-defaults.json").read_text()
)["values"]
MODULE = "company1.derivation.frame_detectors.bag_handover"

pytestmark = pytest.mark.issue(1013)


def records(scenario):
    """The scenario's normalised frames, each detection with its carries_bag."""
    camera = load_camera_config(SAMPLES / "camera_1.json")
    rows = [
        json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
    ]
    frames = []
    for number, row in enumerate(rows, start=1):
        if row["scenario"] != scenario:
            continue
        kind, frame = normalise_frame(
            json.dumps(row["message"]), camera, f"bag-handover-1013:{number}"
        )
        assert kind == "frame", frame
        reported = row["message"]["params"]["data"]["detections"]
        for detection, source in zip(frame["detections"], reported, strict=True):
            detection["carries_bag"] = (source.get("class") or {}).get("carries_bag")
        frames.append(frame)
    assert len(frames) == MANIFEST["scenarios"][scenario]["frame_count"]
    return frames


def new_detector():
    # imported here, so this file collects before #1011 adds the module
    return importlib.import_module(MODULE).create()


def defaults_fixture(variant):
    directory = SAMPLES / "defaults" / variant
    defaults = json.loads((directory / "bag_handover.json").read_text())
    values = {
        name: entry["default"] for name, entry in defaults.items() if name != "enabled"
    }
    digest = hashlib.sha256(json.dumps(defaults, sort_keys=True).encode())
    return directory, values, digest.hexdigest()[:16]


def configured(detector, variant, monkeypatch, tmp_path):
    directory, values, version = defaults_fixture(variant)
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    store.save(1, "bag_handover", {"enabled": True})
    configuration = detector.configuration(1, store)
    assert configuration == values | {"version": version}, variant
    return configuration


def configuration(version="before"):
    return DEFAULTS | {"version": MANIFEST["configuration_versions"][version]}


def run(detector, frames, settings):
    events = []
    for frame in frames:
        emitted = detector.process(copy.deepcopy(frame), copy.deepcopy(settings))
        assert isinstance(emitted, list), emitted
        events.extend(emitted)
    return events


def expected_event(scenario, frames, settings):
    """The scenario's expected event, completed from its frame and settings."""
    wanted = copy.deepcopy(EXPECTED[scenario])
    (source,) = [f for f in frames if f["frame_time"] == wanted["event_time"]]
    (receiver,) = [
        d
        for d in source["detections"]
        if d["object_track_id"] == wanted["object_track_id"]
    ]
    assert receiver["box"] == wanted["bounding_box"]
    assert receiver["carries_bag"] is True, "event_time is not a bag report"
    wanted["schema_version"] = source["schema_version"]
    wanted["config_version"] = settings["version"]
    wanted["event_id"] = event_id(
        camera_id=wanted["camera_id"],
        object_track_id=wanted["object_track_id"],
        related_track_id=wanted["related_track_id"],
        event_type=wanted["event_type"],
        detector=wanted["detector"],
        zone_id=wanted["zone_id"],
        event_time=wanted["event_time"],
        schema_version=wanted["schema_version"],
        config_version=wanted["config_version"],
    )
    return wanted


def assert_one_event(events, scenario, frames, settings):
    assert len(events) == 1, f"expected one {scenario} event, got {events}"
    (event,) = events
    wanted = expected_event(scenario, frames, settings)
    attributes = wanted.pop("attributes")
    assert {key: event.get(key) for key in wanted} == wanted
    assert isinstance(event["attributes"], dict), event
    assert {key: event["attributes"].get(key) for key in attributes} == attributes
    return event


def test_48_ct3_34_event_has_every_agreed_field(monkeypatch, tmp_path):
    frames = records("handover")
    detector = new_detector()
    settings = configured(detector, "base", monkeypatch, tmp_path)

    events = run(detector, frames, settings)

    assert_one_event(events, "handover", frames, settings)


def test_48_ct3_35_config_version_is_the_defaults_hash(monkeypatch, tmp_path):
    _, _, base = defaults_fixture("base")
    _, _, reordered = defaults_fixture("reordered")
    _, _, changed = defaults_fixture("changed-value")
    assert base == reordered != changed
    frames = records("handover")
    versions = {}

    for variant in ("base", "reordered", "changed-value"):
        detector = new_detector()
        settings = configured(detector, variant, monkeypatch, tmp_path)
        events = run(detector, frames, settings)
        event = assert_one_event(events, "handover", frames, settings)
        versions[variant] = event["config_version"]

    assert versions == {"base": base, "reordered": base, "changed-value": changed}


def test_48_ct3_36_event_id_is_stable_on_replay_and_follows_config_version():
    frames = records("handover")
    ids = []
    for version in ("before", "before", "after"):
        settings = configuration(version)
        events = run(new_detector(), frames, settings)
        ids.append(assert_one_event(events, "handover", frames, settings)["event_id"])

    assert ids[0] == ids[1], "replaying the same frames changed the event id"
    assert ids[0] != ids[2], "the event id must include config_version"


def test_48_ct3_37_one_event_per_gain_over_a_long_meeting():
    frames = records("handover")
    settings = configuration()
    detector = new_detector()

    events = run(detector, frames, settings)

    assert_one_event(events, "handover", frames, settings)
    control = records("second-receiver")
    events = run(detector, control, settings)
    assert_one_event(events, "second-receiver", control, settings)


@pytest.mark.parametrize("cause", MANIFEST["reset_causes"])
def test_48_ct3_38_reset_keeps_the_emitted_handover(cause):
    frames, control = records("handover"), records("second-receiver")
    before = configuration()
    after = configuration("after" if cause == "config_version" else "before")
    detector = new_detector()
    assert_one_event(run(detector, frames, before), "handover", frames, before)

    detector.reset(1, cause)

    assert run(detector, frames, after) == [], f"handover repeated after {cause}"
    assert_one_event(run(detector, control, after), "second-receiver", control, after)
    assert_one_event(run(new_detector(), frames, after), "handover", frames, after)


@pytest.mark.parametrize("then", ["continue", "reset-and-replay"])
def test_48_ct3_39_restored_checkpoint_keeps_the_emitted_handover(then):
    frames, control = records("handover"), records("second-receiver")
    settings = configuration()
    split = [f["frame_time"] for f in frames].index(EXPECTED["handover"]["event_time"])
    split += 20  # 4 s later: the handover is decided and the pair still meets
    old = new_detector()
    assert_one_event(run(old, frames[:split], settings), "handover", frames, settings)

    detector = new_detector()
    detector.restore_state(json.loads(json.dumps(old.export_state())))

    if then == "continue":
        assert run(detector, frames[split:], settings) == [], "repeated on restart"
    else:
        detector.reset(1, "backwards_time")
        assert run(detector, frames, settings) == [], "repeated on restart and reset"
    assert_one_event(
        run(detector, control, settings), "second-receiver", control, settings
    )


def configured_regression(detector, monkeypatch, tmp_path):
    from tests.python.ct3_bag_handover_support import delayed_handover_configuration

    directory = DATA / "samples_data/ct3/bag-handover-1227/defaults"
    defaults = json.loads((directory / "bag_handover.json").read_text())
    version = hashlib.sha256(json.dumps(defaults, sort_keys=True).encode()).hexdigest()[
        :16
    ]
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    store.save(1, "bag_handover", {"enabled": True})
    settings = detector.configuration(1, store)
    assert settings == delayed_handover_configuration() | {"version": version}
    return settings


@pytest.mark.issue(1227)
def test_48_ct3_68_delayed_transfer_event_fields_and_replay_deduplication(
    monkeypatch, tmp_path
):
    from tests.python.ct3_bag_handover_support import delayed_handover_frames

    series, by_time = delayed_handover_frames()
    frames = list(by_time.values())
    detector = new_detector()
    settings = configured_regression(detector, monkeypatch, tmp_path)
    events = run(detector, frames, settings)
    assert len(events) == 1, events
    event = events[0]
    assert event["event_type"] == "bag_handover"
    assert event["camera_id"] == 1
    assert event["object_track_id"] == series["tracks"]["receiver"]
    assert event["attributes"]["giver_track_id"] == series["tracks"]["giver"]
    assert event["attributes"]["meeting_time"] == by_time[4]["frame_time"]
    assert event["event_time"] == by_time[4.6]["frame_time"]
    assert event["bounding_box"] == by_time[4.6]["detections"][1]["box"]
    restored = new_detector()
    restored.restore_state(json.loads(json.dumps(detector.export_state())))
    restored.reset(1, "backwards_time")
    assert run(restored, frames, settings) == []
    assert run(detector, frames, settings) == []


@pytest.mark.issue(1227)
@pytest.mark.parametrize(
    "case",
    [
        "short-tracking-gap",
        "medium-tracking-gap",
        "excessive-tracking-gap",
        "lower-confidence-transfer",
        "insufficient-bag-reports",
        "below-person-confidence",
        "calibrated-window-inside",
        "calibrated-window-outside",
        "bag-before-person-qualification",
        "early-bag-never-qualified",
        "early-receiver-bag-prevents-false-gain",
        "person-at-threshold",
        "person-below-threshold",
    ],
)
def test_48_ct3_71_calibrated_transfers_keep_evidence_required(
    case, monkeypatch, tmp_path
):
    from tests.python.ct3_bag_handover_support import delayed_handover_frames

    series, frames = delayed_handover_frames(case)
    detector = new_detector()
    settings = configured_regression(detector, monkeypatch, tmp_path)
    events = run(detector, list(frames.values()), settings)
    scenario = series["scenarios"][case]
    assert len(events) == int(scenario["expected_event"]), case
    if events:
        event = events[0]
        first = frames[scenario["first_report"]]
        assert event["event_time"] == first["frame_time"]
        assert event["object_track_id"] == series["tracks"]["receiver"]
        assert event["attributes"]["giver_track_id"] == series["tracks"]["giver"]
        assert event["bounding_box"] == first["detections"][1]["box"]
        assert len(run(new_detector(), list(frames.values()), settings)) == 1


@pytest.mark.issue(1227)
@pytest.mark.parametrize(
    "case,split",
    [
        ("delayed-transfer", 5),
        ("bag-before-person-qualification", 3.8),
    ],
)
def test_48_ct3_72_checkpoint_keeps_pending_loss_and_early_bag_history(
    case, split, monkeypatch, tmp_path
):
    from tests.python.ct3_bag_handover_support import delayed_handover_frames

    series, frames = delayed_handover_frames(case)
    detector = new_detector()
    settings = configured_regression(detector, monkeypatch, tmp_path)
    assert run(detector, [f for at, f in frames.items() if at <= split], settings) == []
    restored = new_detector()
    restored.restore_state(json.loads(json.dumps(detector.export_state())))
    remaining = [f for at, f in frames.items() if at > split]
    expected = run(detector, remaining, settings)
    assert len(expected) == 1
    assert (
        expected[0]["event_time"]
        == frames[series["scenarios"][case]["first_report"]]["frame_time"]
    )
    assert run(restored, remaining, settings) == expected
    restored.reset(1, "backwards_time")
    assert run(restored, list(frames.values()), settings) == []


# #1291 (test issue #1324): few bag reports, with the rule's own defaults.
def current_defaults(detector, monkeypatch, tmp_path):
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    store.save(1, "bag_handover", {"enabled": True})
    return detector.configuration(1, store)


def sparse_frames(case):
    from tests.python.ct3_bag_handover_support import sparse_handover_frames

    return list(sparse_handover_frames(case)[1].values())


@pytest.mark.issue(1291)
@pytest.mark.parametrize(
    "control",
    [
        "neither-carries",
        "both-carry",
        "giver-keeps",
        "one-receiver-report",
        "one-giver-report",
        "never-meet",
    ],
)
def test_50_ct5_5_sparse_handover_gives_one_event_and_no_transfer_gives_none(
    control, monkeypatch, tmp_path
):
    from tests.python.ct3_bag_handover_support import sparse_handover_frames

    settings = current_defaults(new_detector(), monkeypatch, tmp_path)
    series, frames = sparse_handover_frames("handover")
    (event,) = run(new_detector(), list(frames.values()), settings)
    assert event["object_track_id"] == series["tracks"]["receiver"]
    assert event["attributes"]["giver_track_id"] == series["tracks"]["giver"]
    assert event["attributes"]["meeting_time"] == frames[4]["frame_time"]
    assert event["event_time"] == frames[5]["frame_time"]

    assert run(new_detector(), sparse_frames(control), settings) == []


@pytest.mark.issue(1291)
def test_50_ct5_6_sparse_handover_is_reported_once(monkeypatch, tmp_path):
    detector = new_detector()
    settings = current_defaults(detector, monkeypatch, tmp_path)
    frames = sparse_frames("handover-more-reports")
    assert len(run(detector, frames, settings)) == 1
    restored = new_detector()
    restored.restore_state(json.loads(json.dumps(detector.export_state())))
    for repeated in (detector, restored):
        assert run(repeated, frames, settings) == []
        repeated.reset(1, "backwards_time")
        assert run(repeated, frames, settings) == []
