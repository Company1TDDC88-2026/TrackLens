"""#865 / FR-272, FR-275: complete event payloads and camera resets.

Case 17 uses the confirmed public create/configuration/process contract and
test-owned defaults in the #861 shared file format. Case 14 calls reset
directly, as the #832 runtime does; process is not asked to detect resets.
There is no dependency on an implementation class or private state layout.

The observable reset oracles depend on #862's person/class tracking,
#863's stopped/remembered vehicles and #864's ordinary exit/entry paths.
Keeping emitted exit/entry history is explicit in #865 D5; observing that
history also uses #866's per-person repeat prevention. Restart/checkpoint
behavior and the already-covered loader/API delivery are outside this file.

Since #1110 (FR-363) the rule runs only on a camera with a saved enabled
file; configured() writes one directly, so these tests hold before and after
#1110. The configuration may carry that enabled; it is not compared.

Every raw fixture, including each fresh positive control, is normalised
before the missing adapter is looked up. An unrelated import, malformed
fixture or wrong output container type is not an expected failure.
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
SAMPLES = ROOT / "tests/data/samples_data/ct3/vehicle-exit-entry-865"
MANIFEST = json.loads((SAMPLES / "scenarios.json").read_text())
MESSAGES = [
    json.loads(line) for line in (SAMPLES / "frames.jsonl").read_text().splitlines()
]
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-865/events.json"
    ).read_text()
)
DEFAULTS = json.loads(
    (
        ROOT / "tests/data/expected_results/ct3/vehicle-exit-entry-defaults.json"
    ).read_text()
)["values"]
MODULE = "company1.derivation.frame_detectors.vehicle_exit_entry"


class VehicleOutputMismatch(AssertionError):
    """A confirmed public entry point, version, payload or reset is pending."""


pytestmark = [
    pytest.mark.issue(865),
]


def records(case, phase):
    cameras = {
        camera_id: load_camera_config(SAMPLES / f"camera_{camera_id}.json")
        for camera_id in (1, 2)
    }
    frames = []
    for number, message in enumerate(MESSAGES, start=1):
        if message["scenario"] != case or message["phase"] != phase:
            continue
        kind, frame = normalise_frame(
            json.dumps(message["message"]),
            cameras[message["camera_id"]],
            f"vehicle-exit-entry-865/frames.jsonl:{number}",
        )
        assert kind == "frame", (case, phase, number, frame)
        frames.append(frame)
    assert len(frames) == MANIFEST["scenarios"][case]["phases"][phase]
    assert frames, (case, phase)
    return frames


def new_detector(*methods):
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise VehicleOutputMismatch(f"#865 requires {MODULE}.create()") from error
    create = getattr(module, "create", None)
    if not callable(create):
        raise VehicleOutputMismatch(f"#865 requires {MODULE}.create()")
    detector = create()
    for name in methods:
        if not callable(getattr(detector, name, None)):
            raise VehicleOutputMismatch(f"#865 requires create().{name}()")
    return detector


def defaults_fixture(variant):
    directory = SAMPLES / "defaults" / variant
    defaults = json.loads((directory / "vehicle_exit_entry.json").read_text())
    values = {key: entry["default"] for key, entry in defaults.items()}
    assert values.keys() == DEFAULTS.keys()
    version = hashlib.sha256(json.dumps(defaults, sort_keys=True).encode()).hexdigest()[
        :16
    ]
    return directory, values, version


def configured(detector, variant, monkeypatch, tmp_path, camera_id=1):
    directory, values, version = defaults_fixture(variant)
    monkeypatch.setenv("DEFAULTS_DIR", str(directory))
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    rule = {"camera_id": camera_id, "enabled": True}
    saved = hashlib.sha256(json.dumps(rule, sort_keys=True).encode()).hexdigest()
    path = tmp_path / "default" / str(camera_id) / "vehicle_exit_entry.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": saved[:16], **rule}))
    configuration = detector.configuration(camera_id, ConfigurationStore())
    if configuration is None:
        raise VehicleOutputMismatch("#865 requires a non-null configuration version")
    assert isinstance(configuration, dict), configuration
    if "version" not in configuration:
        raise VehicleOutputMismatch("#865 requires a non-null configuration version")
    compared = {key: value for key, value in configuration.items() if key != "enabled"}
    if compared != values | {"version": version}:
        raise VehicleOutputMismatch(
            f"{variant}: expected flat values and version {version}, got {configuration}"
        )
    return configuration


def run_frames(detector, frames, configurations):
    events = []
    for frame in frames:
        emitted = detector.process(
            copy.deepcopy(frame), copy.deepcopy(configurations[frame["camera_id"]])
        )
        assert isinstance(emitted, list), emitted
        assert all(isinstance(event, dict) for event in emitted), emitted
        events.extend(emitted)
    return events


def assert_events(actual, expected, frames, configurations):
    if len(actual) != len(expected):
        raise VehicleOutputMismatch(f"expected {expected}, got {actual}")
    for event, supplied in zip(actual, expected, strict=True):
        wanted = copy.deepcopy(supplied)
        source = [
            frame
            for frame in frames
            if frame["camera_id"] == wanted["camera_id"]
            and frame["frame_time"] == wanted["event_time"]
        ]
        assert len(source) == 1, wanted
        wanted["schema_version"] = source[0]["schema_version"]
        wanted["config_version"] = configurations[wanted["camera_id"]]["version"]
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
        if not wanted.keys() <= event.keys():
            raise VehicleOutputMismatch(
                f"missing fields: expected {wanted}, got {event}"
            )
        attributes = event["attributes"]
        assert isinstance(attributes, dict), attributes
        expected_attributes = wanted.pop("attributes")
        projected = {key: event[key] for key in wanted}
        if projected != wanted:
            raise VehicleOutputMismatch(f"expected {wanted}, got {projected}")
        if attributes.get("vehicle_track_id") != expected_attributes[
            "vehicle_track_id"
        ] or attributes.get("distance") != pytest.approx(
            expected_attributes["distance"], abs=1e-6
        ):
            raise VehicleOutputMismatch(
                f"expected attributes {expected_attributes}, got {attributes}"
            )


def pure_configurations(case, cause=None):
    settings = (
        copy.deepcopy(DEFAULTS)
        | copy.deepcopy(MANIFEST["scenarios"][case]["configuration_overrides"])
        | {"version": MANIFEST["configuration_versions"]["before"]}
    )
    before = {camera_id: copy.deepcopy(settings) for camera_id in (1, 2)}
    after = copy.deepcopy(before)
    if cause == "config_version":
        after[1]["version"] = MANIFEST["configuration_versions"]["after_config_reset"]
    return before, after


def assert_reset_case(case, cause):
    direction = "backward" if cause == "backwards_time" else "forward"
    control = f"control-{direction}"
    # Load every phase before adapter lookup; no feature absence can hide a
    # broken negative stream or its qualifying independent positive control.
    prefix, suffix, control_frames = [
        records(case, phase) for phase in ("prefix", direction, control)
    ]
    assert EXPECTED[case][control], (case, control)
    before, after = pure_configurations(case, cause)
    detector = new_detector("process", "reset")
    emitted = run_frames(detector, prefix, before)
    assert_events(emitted, EXPECTED[case]["prefix"], prefix, before)
    detector.reset(1, cause)
    emitted = run_frames(detector, suffix, after)
    assert_events(emitted, EXPECTED[case][direction], prefix + suffix, after)
    emitted = run_frames(new_detector("process"), control_frames, after)
    assert_events(emitted, EXPECTED[case][control], control_frames, after)


@pytest.mark.issue(1178)
def test_47_ct3_70_vehicle_exit_has_every_field_and_the_defaults_version(
    monkeypatch, tmp_path
):
    case = "payload-exit"
    frames = records(case, "full")
    defaults_fixture("base")
    detector = new_detector("configuration", "process")
    configuration = configured(detector, "base", monkeypatch, tmp_path)
    actual = run_frames(detector, frames, {1: configuration})
    assert_events(actual, EXPECTED[case]["full"], frames, {1: configuration})


@pytest.mark.issue(1178)
def test_47_ct3_71_vehicle_entry_has_every_field_and_the_defaults_version(
    monkeypatch, tmp_path
):
    case = "payload-entry"
    frames = records(case, "full")
    defaults_fixture("base")
    detector = new_detector("configuration", "process")
    configuration = configured(detector, "base", monkeypatch, tmp_path)
    actual = run_frames(detector, frames, {1: configuration})
    assert_events(actual, EXPECTED[case]["full"], frames, {1: configuration})


@pytest.mark.parametrize("case", ["payload-exit", "payload-entry"])
def test_47_ct3_72_event_ids_follow_the_shared_recipe_and_are_stable_on_replay(case):
    frames = records(case, "full")
    before, after = pure_configurations(case, "config_version")
    results = []
    for configurations in (before, before, after):
        actual = run_frames(new_detector("process"), frames, configurations)
        assert_events(actual, EXPECTED[case]["full"], frames, configurations)
        results.append([event["event_id"] for event in actual])
    if results[0] != results[1]:
        raise VehicleOutputMismatch(
            "replaying the same observations changed the event ID"
        )
    if results[0] == results[2]:
        raise VehicleOutputMismatch("the shared event ID must include config_version")


@pytest.mark.issue(1178)
def test_47_ct3_73_configuration_hash_is_stable_for_reordered_defaults(
    monkeypatch, tmp_path
):
    # Both outer keys and keys inside entries are reordered; file whitespace
    # differs too. The canonical sorted JSON object determines the version.
    _, base, version = defaults_fixture("base")
    _, reordered, reordered_version = defaults_fixture("reordered")
    assert base == reordered == DEFAULTS
    assert version == reordered_version
    detector = new_detector("configuration")
    for variant in ("base", "reordered"):
        for camera_id in (1, 2):
            configuration = configured(
                detector, variant, monkeypatch, tmp_path, camera_id
            )
            if configuration["version"] != version:
                raise VehicleOutputMismatch(
                    "shared defaults must give the same version"
                )


@pytest.mark.issue(1178)
@pytest.mark.parametrize("variant", ["changed-value", "changed-metadata"])
def test_47_ct3_74_configuration_hash_includes_defaults_values_and_allowed_metadata(
    monkeypatch, tmp_path, variant
):
    _, _, version = defaults_fixture("base")
    _, _, changed_version = defaults_fixture(variant)
    assert version != changed_version
    detector = new_detector("configuration")
    configured(detector, "base", monkeypatch, tmp_path)
    configuration = configured(detector, variant, monkeypatch, tmp_path)
    if configuration["version"] != changed_version:
        raise VehicleOutputMismatch("the hash must cover the complete defaults object")


@pytest.mark.parametrize("cause", MANIFEST["reset_causes"])
def test_47_ct3_75_reset_clears_remembered_stopped_vehicles(cause):
    assert_reset_case("reset-vehicles", cause)


@pytest.mark.parametrize("cause", MANIFEST["reset_causes"])
def test_47_ct3_76_reset_clears_the_person_pending_an_exit(cause):
    assert_reset_case("reset-pending-exit", cause)


@pytest.mark.parametrize("cause", MANIFEST["reset_causes"])
def test_47_ct3_77_reset_clears_the_person_pending_an_entry(cause):
    assert_reset_case("reset-pending-entry", cause)


@pytest.mark.parametrize("cause", MANIFEST["reset_causes"])
def test_47_ct3_78_reset_preserves_the_other_cameras_active_tracks(cause):
    assert_reset_case("reset-camera-scope", cause)


@pytest.mark.parametrize("cause", MANIFEST["reset_causes"])
def test_47_ct3_79_reset_keeps_emitted_exit_history_for_the_same_person(cause):
    assert_reset_case("reset-exit-history", cause)


@pytest.mark.parametrize("cause", MANIFEST["reset_causes"])
def test_47_ct3_80_reset_keeps_emitted_entry_history_for_the_same_person(cause):
    assert_reset_case("reset-entry-history", cause)
