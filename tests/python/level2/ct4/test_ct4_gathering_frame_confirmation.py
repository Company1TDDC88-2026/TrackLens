"""#874 / FR-219, FR-220: live confirmation through normalized complete frames.

Use the documented adapter factory and methods from #832. This test package
proposes adapter.judge_group(group, configuration) as the handoff to the later
scoring/publication issues. A confirmed group mapping holds camera_id, moment
(six-decimal UTC), sorted track_ids, size, common_point and bounding_box.
Tests replace that handoff with a recorder returning no events. They run the
real frame adapter and group logic, without requiring baseline readiness,
canonical publication or episode suppression from #877–881.
"""

import copy
import importlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from tests.python import ct4_frames_only_support as bundle
from tests.python.ct1_support import frame_camera

from company1.derivation.frame_rules import FrameRulesRuntime
from company1.ingestion.frame_buffer import read_frames
from company1.ingestion.normaliser import normalise_frame
from company1.rules.config import ConfigurationStore

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data"
SAMPLE = json.loads(
    (DATA / "samples_data/ct4/gathering_frame_confirmation.json").read_text()
)
EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_frame_confirmation.json").read_text()
)
LIFECYCLE = json.loads(
    (DATA / "samples_data/ct4/gathering_frame_lifecycle.json").read_text()
)
MODULE = "company1.derivation.frame_detectors.gathering"
ORIGIN = datetime.fromisoformat(SAMPLE["origin"])


class MissingGatheringFrames(AssertionError):
    """The Gathering frame adapter or its confirmed-group handoff is pending."""


def stamp(seconds):
    return (ORIGIN + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def raw_frame(step):
    detections = []
    for track_id, (x, y) in SAMPLE["layouts"][step["layout"]].items():
        half_width = SAMPLE["box_half_width"]
        if step.get("wide_box") == track_id:
            half_width = SAMPLE["confirmation_box_half_width"]
        detection = {
            "object_track_id": track_id,
            "bounding_box": {
                "left": x - half_width,
                "right": x + half_width,
                "top": y - SAMPLE["box_half_height"],
                "bottom": y + SAMPLE["box_half_height"],
            },
        }
        classification = step.get("classes", {}).get(track_id, "Human")
        if classification is not None:
            detection["class"] = {"type": classification, "score": 0.9}
        if step.get("invalid") == track_id:
            detection["bounding_box"]["left"] = SAMPLE["invalid_left"]
        detections.append(detection)
    return json.dumps(
        {
            "params": {
                "timestamp": stamp(step["t"]),
                "data": {
                    "timestamp": stamp(step["t"]),
                    "detections": detections,
                },
            }
        }
    )


def normalized(step, index, camera_id=None):
    camera = frame_camera(
        camera_id=SAMPLE["camera_id"] if camera_id is None else camera_id
    )
    return normalise_frame(
        raw_frame(step), camera, f"{SAMPLE['record_filename']}:{index + 1}"
    )


@pytest.fixture
def live(monkeypatch, tmp_path):
    for name, folder in [
        ("DERIVED_DIR", "derived"),
        ("BASELINE_DIR", "baselines"),
        ("RULES_DIR", "rules"),
    ]:
        monkeypatch.setenv(name, str(tmp_path / folder))
    try:
        module = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name not in (MODULE, "company1.statistics.gathering"):
            raise
        raise MissingGatheringFrames(f"#874 requires {MODULE}") from error
    factory = getattr(module, "create", None)
    if not callable(factory):
        raise MissingGatheringFrames(f"#874 requires {MODULE}.create")
    calls = []

    def fresh():
        detector = factory()
        if not callable(getattr(detector, "judge_group", None)):
            raise MissingGatheringFrames(
                "#874 requires the proposed judge_group handoff"
            )

        def record(group, configuration):
            calls.append(copy.deepcopy(group))
            return []

        monkeypatch.setattr(detector, "judge_group", record)
        return detector

    return fresh(), fresh, module, calls


def deliver(detector, step, index, camera_id=None):
    kind, item = normalized(step, index, camera_id)
    before = copy.deepcopy(item)
    if kind == "rejection":
        detector.rejected(SAMPLE["camera_id"] if camera_id is None else camera_id, item)
    else:
        detector.process(item, copy.deepcopy(SAMPLE["settings"]))
    assert item == before
    return kind


def run(detector, sequence, camera_id=None):
    for index, step in enumerate(sequence):
        deliver(detector, step, index, camera_id)


def moments(calls):
    return [group["moment"] for group in calls]


def at_minimum(calls, configuration):
    """Groups of at least n_min_group; #1215 also judges smaller pairs."""
    return [group for group in calls if group["size"] >= configuration["n_min_group"]]


@pytest.mark.issue(1217)
def test_48_ct4_111_holds_missing_member_position_and_box(live):
    detector, _, _, calls = live
    bundle.feed(
        detector, bundle.CASE["sequences"]["held"], bundle.CASE["configuration"]
    )
    assert moments(calls) == [bundle.stamp(bundle.EXPECTED["confirmation_seconds"])]
    assert calls[0]["track_ids"] == bundle.EXPECTED["held_members"]
    assert calls[0]["size"] == len(bundle.EXPECTED["held_members"])
    assert calls[0]["bounding_box"] == bundle.EXPECTED["held_box"]
    assert list(calls[0]["common_point"]) == bundle.CASE["group"]["common_point"]


@pytest.mark.issue(1217)
def test_48_ct4_112_ended_and_not_yet_human_tracks_are_absent(live):
    detector, fresh, _, calls = live
    # Never hold a Vehicle/null-class track before its first Human detection.
    bundle.feed(
        detector, bundle.CASE["sequences"]["never_human"], bundle.CASE["configuration"]
    )
    assert at_minimum(calls, bundle.CASE["configuration"]) == []
    calls.clear()
    detector = fresh()
    configuration = bundle.CASE["configuration"] | {
        "n_min_group": bundle.CASE["changed_minimum"]
    }
    bundle.feed(detector, bundle.CASE["sequences"]["ended"], configuration)
    assert moments(calls) == [
        bundle.stamp(bundle.EXPECTED["ended_confirmation_seconds"])
    ]
    assert calls[0]["track_ids"] == bundle.EXPECTED["ended_members"]


@pytest.mark.issue(1217)
def test_48_ct4_113_held_members_can_form_new_groups(live):
    detector, _, _, calls = live
    bundle.feed(
        detector,
        bundle.CASE["sequences"]["held_new_group"],
        bundle.CASE["configuration"],
    )
    assert moments(calls) == [bundle.stamp(bundle.EXPECTED["new_group_seconds"])]
    assert calls[0]["track_ids"] == bundle.EXPECTED["held_members"]


@pytest.mark.issue(1217)
@pytest.mark.parametrize("cause", ["restart", *bundle.CASE["reset_causes"]])
def test_48_ct4_114_restart_and_resets_handle_held_members(
    live, tmp_path, monkeypatch, cause
):
    detector, fresh, module, calls = live
    configuration = copy.deepcopy(bundle.CASE["configuration"])
    sequence = bundle.CASE["sequences"]["held"]
    if cause == "restart":
        monkeypatch.setattr(module, "create", fresh)
        runtime = bundle.runtime(tmp_path, configuration, detector)
        bundle.append_frames(tmp_path, sequence[:4])
        runtime.step()
        assert calls == []
        bundle.append_frames(tmp_path, sequence[4:])
        runtime = FrameRulesRuntime(
            runtime.frames_dir, runtime.out, runtime.cameras, runtime.store
        )
        runtime.step()
        assert moments(calls) == [bundle.stamp(5)]
        return
    store = ConfigurationStore(tmp_path / "rules")
    bundle.save_settings(store, configuration)
    configuration = detector.configuration(bundle.CASE["camera_id"], store)
    bundle.feed(detector, sequence[:4], configuration)
    if cause in ("config_version", "learning_only"):
        updated = configuration | (
            {"learning_enabled": False}
            if cause == "learning_only"
            else bundle.CASE["configuration_change"]
        )
        bundle.save_settings(store, updated)
        configuration = detector.configuration(bundle.CASE["camera_id"], store)
        detector.reset(bundle.CASE["camera_id"], "config_version")
    elif cause == "rejected":
        detector.rejected(bundle.CASE["camera_id"], bundle.CASE["rejection"])
    else:
        bundle.feed(detector, [bundle.CASE["reset_frames"][cause]], configuration)
    if cause == "learning_only":
        bundle.feed(detector, sequence[4:7], configuration)
        assert moments(calls) == [bundle.stamp(5)]
        return
    probe = bundle.CASE["reset_probes"][cause]
    bundle.feed(detector, probe["absent"], configuration)
    assert at_minimum(calls, configuration) == [], (
        "reset must clear the held member and its old confirmation"
    )
    # Requalify after reset; the new interval must itself hold missing members.
    bundle.feed(detector, probe["recovery"], configuration)
    assert moments(at_minimum(calls, configuration)) == [
        bundle.stamp(probe["confirmation"])
    ]


@pytest.mark.issue(874)
@pytest.mark.parametrize("case", ["boundary", "first_later_frame"])
def test_47_ct4_26_confirmation_uses_first_delivered_frame_at_or_after_interval(
    live, case
):
    detector, _, _, calls = live
    for index, step in enumerate(SAMPLE["sequences"][case]):
        deliver(detector, step, index)
        expected = [stamp(t) for t in EXPECTED[case] if t <= step["t"]]
        assert moments(calls) == expected


@pytest.mark.issue(874)
def test_47_ct4_27_confirmed_group_uses_members_size_and_box_at_its_moment(live):
    detector, _, _, calls = live
    sequence = copy.deepcopy(SAMPLE["sequences"]["boundary"])
    for step in sequence:
        if step["t"] == EXPECTED["boundary"][0]:
            step["wide_box"] = EXPECTED["group"]["track_ids"][-1]
    run(detector, sequence)
    assert len(calls) == 1
    expected = {
        **EXPECTED["group"],
        "moment": stamp(EXPECTED["boundary"][0]),
        "bounding_box": EXPECTED["confirmation_box"],
    }
    actual = {key: calls[0][key] for key in expected}
    actual["common_point"] = list(actual["common_point"])
    assert actual == expected


@pytest.mark.issue(874)
def test_47_ct4_28_moving_group_cannot_confirm_by_following_a_moving_centre(live):
    detector, _, _, calls = live
    run(detector, SAMPLE["sequences"]["drift"])
    assert moments(calls) == [stamp(t) for t in EXPECTED["drift"]]


@pytest.mark.issue(874)
def test_47_ct4_29_member_join_just_before_confirmation_starts_a_new_interval(live):
    detector, _, _, calls = live
    run(detector, SAMPLE["sequences"]["join"])
    assert moments(calls) == [stamp(t) for t in EXPECTED["join"]]
    assert calls[0]["track_ids"] == EXPECTED["joined_members"]
    assert calls[0]["size"] == len(EXPECTED["joined_members"])


@pytest.mark.issue(874)
@pytest.mark.parametrize("case", ["absence", "missing_member"])
def test_47_ct4_30_absent_or_missing_members_are_held_through_confirmation(live, case):
    # FR-377 (#1217): a missing member stays at its last position.
    detector, _, _, calls = live
    run(detector, SAMPLE["sequences"][case])
    assert moments(calls) == [stamp(t) for t in EXPECTED[case]]


@pytest.mark.issue(874)
def test_47_ct4_31_class_dropouts_match_an_otherwise_identical_all_human_sequence(live):
    detector, fresh, _, calls = live
    sequence = SAMPLE["sequences"]["boundary"]
    run(detector, sequence)
    control = copy.deepcopy(calls)
    calls.clear()
    detector = fresh()
    changed = copy.deepcopy(sequence)
    changed[2]["classes"] = {"A": None}
    changed[3]["classes"] = {"A": "Vehicle"}
    run(detector, changed)
    assert calls == control
    assert moments(calls) == [stamp(t) for t in EXPECTED["boundary"]]


@pytest.mark.issue(874)
def test_47_ct4_32_repeated_frames_and_unchanged_group_are_judged_once(live):
    detector, _, _, calls = live
    for index, step in enumerate(SAMPLE["sequences"]["boundary"]):
        deliver(detector, step, index)
        deliver(detector, step, index)
    assert moments(calls) == [stamp(t) for t in EXPECTED["boundary"]]


@pytest.mark.issue(874)
def test_47_ct4_33_restart_restores_pending_interval_first_positions_and_human_latch(
    live,
):
    detector, fresh, _, calls = live
    sequence = SAMPLE["sequences"]["restart"]
    run(detector, sequence[:3])
    assert calls == []
    restored = fresh()
    restored.restore_state(json.loads(json.dumps(detector.export_state())))
    for index, step in enumerate(copy.deepcopy(sequence[3:]), start=3):
        step["classes"] = {track: None for track in EXPECTED["group"]["track_ids"]}
        deliver(restored, step, index)
    assert moments(calls) == [stamp(t) for t in EXPECTED["restart"]]
    assert calls[0]["track_ids"] == EXPECTED["group"]["track_ids"]


@pytest.mark.issue(874)
@pytest.mark.parametrize(
    "cause", ["missing_buffer", "config_version", "backwards_time"]
)
def test_47_ct4_34_continuity_reset_does_not_preserve_pending_confirmation(live, cause):
    detector, _, _, calls = live
    sequence = SAMPLE["sequences"]["restart"]
    run(detector, sequence[:3])
    detector.reset(SAMPLE["camera_id"], cause)
    run(detector, sequence[3:])
    assert calls == []


@pytest.mark.issue(874)
def test_47_ct4_35_invalid_frame_cannot_confirm_a_group_at_its_timestamp(live):
    detector, _, _, calls = live
    sequence = copy.deepcopy(SAMPLE["sequences"]["rejected"])
    sequence[2]["invalid"] = EXPECTED["group"]["track_ids"][-1]
    for index, step in enumerate(sequence[:3]):
        kind = deliver(detector, step, index)
        if step.get("invalid"):
            assert kind == "rejection"
            assert calls == []
    assert calls == []


@pytest.mark.issue(874)
def test_47_ct4_36_groups_already_together_at_first_human_observation_are_not_judged(
    live,
):
    detector, _, _, calls = live
    run(detector, SAMPLE["sequences"]["all_initially_inside"])
    assert calls == []


@pytest.mark.issue(874)
def test_47_ct4_37_confirmation_progress_is_independent_between_cameras(live):
    detector, _, _, calls = live
    sequence = SAMPLE["sequences"]["boundary"]
    for index, step in enumerate(sequence):
        deliver(detector, step, index)
        other = {**step, "t": step["t"] + 0.5}
        deliver(detector, other, index, SAMPLE["other_camera_id"])
    assert sorted((group["camera_id"], group["moment"]) for group in calls) == [
        (SAMPLE["camera_id"], stamp(EXPECTED["boundary"][0])),
        (SAMPLE["other_camera_id"], stamp(EXPECTED["boundary"][0] + 0.5)),
    ]


@pytest.mark.issue(874)
def test_47_ct4_38_adapter_declares_documented_registration_and_state_methods(live):
    detector, _, module, _ = live
    assert module.NAME == "gathering"
    assert module.EVENT_FILES == ("gathering_frames.statistical.jsonl",)
    for name in (
        "configuration",
        "process",
        "rejected",
        "reset",
        "export_state",
        "restore_state",
    ):
        assert callable(getattr(detector, name, None))
    state = json.loads(json.dumps(detector.export_state()))
    detector.restore_state(state)


@pytest.mark.issue(874)
@pytest.mark.parametrize("case", ["boundary", "backwards"])
def test_47_ct4_39_shared_runtime_reads_normalized_frames_in_capture_order(
    live, tmp_path, monkeypatch, case
):
    detector, _, module, calls = live
    camera = frame_camera(camera_id=SAMPLE["camera_id"])
    frames = tmp_path / "frames"
    folder = frames / str(camera.camera_id)
    folder.mkdir(parents=True)
    path = folder / SAMPLE["record_filename"]
    path.write_text(
        "\n".join(raw_frame(step) for step in SAMPLE["sequences"][case]) + "\n"
    )
    settings = copy.deepcopy(SAMPLE["settings"])
    monkeypatch.setattr(detector, "configuration", lambda camera_id, store: settings)
    monkeypatch.setattr(module, "create", lambda: detector)
    runtime = FrameRulesRuntime(
        frames, tmp_path / "derived", [camera], ConfigurationStore(tmp_path / "rules")
    )
    assert module.NAME in runtime.adapters
    seen = []
    original = detector.process

    def observe(frame, configuration):
        seen.append(frame["frame_time"])
        return original(frame, configuration)

    monkeypatch.setattr(detector, "process", observe)
    runtime.step()
    assert seen == [stamp(step["t"]) for step in SAMPLE["sequences"][case]]
    assert moments(calls) == [stamp(t) for t in EXPECTED[case]]
    assert all(kind == "frame" for kind, _, _ in read_frames(frames, camera))


@pytest.mark.issue(874)
def test_47_ct4_40_disable_and_reenable_clear_qualification_and_pending_interval(
    live, tmp_path, monkeypatch
):
    detector, _, module, calls = live
    camera = frame_camera(camera_id=SAMPLE["camera_id"])
    folder = tmp_path / "frames" / str(camera.camera_id)
    folder.mkdir(parents=True)
    path = folder / SAMPLE["record_filename"]
    sequence = SAMPLE["sequences"]["restart"]
    path.write_text("\n".join(raw_frame(step) for step in sequence[:3]) + "\n")
    active = {"settings": copy.deepcopy(SAMPLE["settings"])}
    monkeypatch.setattr(
        detector, "configuration", lambda camera_id, store: active["settings"]
    )
    monkeypatch.setattr(module, "create", lambda: detector)
    runtime = FrameRulesRuntime(
        tmp_path / "frames",
        tmp_path / "derived",
        [camera],
        ConfigurationStore(tmp_path / "rules"),
    )
    assert module.NAME in runtime.adapters
    runtime.step()
    assert calls == []
    active["settings"] = None
    runtime.step()
    active["settings"] = copy.deepcopy(SAMPLE["settings"])
    with path.open("a") as output:
        for step in copy.deepcopy(sequence[3:]):
            step["classes"] = {track: None for track in EXPECTED["group"]["track_ids"]}
            output.write(raw_frame(step) + "\n")
    runtime.step()
    assert calls == []
    # Null classifications after re-enable cannot start new eligibility.
    # Requalifying while already inside cannot reuse the old outside evidence.
    with path.open("a") as output:
        for seconds in (5, 7):
            output.write(raw_frame({"t": seconds, "layout": "tight"}) + "\n")
    runtime.step()
    assert calls == []


@pytest.mark.issue(874)
def test_47_ct4_103_configuration_reads_only_enabled_saved_camera_settings(live):
    detector, _, _, _ = live
    store = ConfigurationStore()
    camera_id = SAMPLE["camera_id"]
    assert detector.configuration(camera_id, store) is None
    assert not store.dir.exists()
    values = {
        key: value for key, value in SAMPLE["settings"].items() if key != "version"
    }
    store.save(camera_id, "gathering", values)
    saved = store.get(camera_id, "gathering")
    assert detector.configuration(camera_id, store) == saved
    assert detector.configuration(SAMPLE["other_camera_id"], store) is None
    # Disabled Gathering still learns by default; it runs while either is on (#1014)
    store.save(
        camera_id, "gathering", values | {"enabled": False, "learning_enabled": False}
    )
    assert detector.configuration(camera_id, store) is None
    store.delete(camera_id, "gathering")
    assert detector.configuration(camera_id, store) is None


@pytest.mark.issue(874)
@pytest.mark.parametrize("case", ["health_boundary", "health_gap", "rejection_resume"])
def test_47_ct4_104_missing_or_rejected_data_cannot_bridge_confirmation(live, case):
    detector, _, _, calls = live
    for index, step in enumerate(LIFECYCLE["sequences"][case]):
        deliver(detector, step, index)
        expected = [t for t in LIFECYCLE["expected_moments"][case] if t <= step["t"]]
        assert moments(calls) == [stamp(t) for t in expected]


@pytest.mark.issue(874)
def test_47_ct4_105_checkpoint_snapshots_do_not_share_mutable_state(live):
    detector, fresh, _, calls = live
    sequence = SAMPLE["sequences"]["restart"]
    run(detector, sequence[:3])
    saved = detector.export_state()
    before = copy.deepcopy(saved)
    restored = fresh()
    restored.restore_state(saved)
    deliver(restored, sequence[3], 3)
    assert saved == before
    assert detector.export_state() == before
    deliver(detector, sequence[3], 3)
    assert saved == before
    assert moments(calls) == [stamp(3), stamp(3)]


@pytest.mark.issue(874)
def test_47_ct4_106_real_runtime_restart_keeps_pending_and_judged_groups(
    live, tmp_path, monkeypatch
):
    detector, fresh, module, calls = live
    camera = frame_camera(camera_id=SAMPLE["camera_id"])
    frames, derived = tmp_path / "frames", tmp_path / "derived"
    folder = frames / str(camera.camera_id)
    folder.mkdir(parents=True)
    path = folder / SAMPLE["record_filename"]
    sequence = SAMPLE["sequences"]["boundary"]
    path.write_text("\n".join(raw_frame(step) for step in sequence[:3]) + "\n")
    store = ConfigurationStore()
    values = {
        key: value for key, value in SAMPLE["settings"].items() if key != "version"
    }
    store.save(camera.camera_id, "gathering", values)
    monkeypatch.setattr(module, "create", lambda: detector)
    FrameRulesRuntime(frames, derived, [camera], store).step()
    assert calls == []
    for step in sequence[3:]:
        changed = {**step, "classes": dict.fromkeys(EXPECTED["group"]["track_ids"])}
        with path.open("a") as output:
            output.write(raw_frame(changed) + "\n")
    restored = fresh()
    monkeypatch.setattr(module, "create", lambda: restored)
    FrameRulesRuntime(frames, derived, [camera], store).step()
    assert moments(calls) == [stamp(3)]
    # Start again after confirmation: the next frame must not judge it again.
    with path.open("a") as output:
        output.write(raw_frame({**changed, "t": 5}) + "\n")
    monkeypatch.setattr(module, "create", fresh)
    FrameRulesRuntime(frames, derived, [camera], store).step()
    assert moments(calls) == [stamp(3)]
