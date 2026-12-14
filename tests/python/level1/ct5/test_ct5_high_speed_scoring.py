"""#929, FR-188: scoring a completed track against the High speed baseline.

Test contract (test issue #965), derived from #929, FR-188 (#730), ADR 0021
decision 3, data model 01 section 4.2 and ADR 0022, the Long dwell and
proximity scoring (company1.statistics.dwell, company1.statistics.proximity)
and #901, which passes a statistical detection's anomaly on unchanged; it
composes #916, #928 and #901 without retesting them. The developer of #929
may revise it:

company1.statistics.high_speed provides score_high_speed(record, baseline,
configuration, image): the statistical high_speed event of one
track_completed record, or None. configuration is the camera's saved
high_speed.json (#917) with "version"; baseline is a #928 baseline, or None;
image is the camera config's {"width", "height"}.
- The record's class (#916's mapping) must have statistical_enabled true;
  rule_enabled and speed_limit are never read.
- The sample is #916's track_sample(record, image, t_speed of its class,
  configuration's timezone); no sample gives None.
- The threshold is baseline["classes"][class]["thresholds"][sample hour]. A
  null threshold, no baseline or another camera's baseline gives None. Only a
  speed strictly above the threshold gives an event; equal or below gives None.
- The event is #901's high_speed_event of {camera_id, object_track_id
  (payload.track_id), class_type, detector "statistical", event_time (the
  sample's window_start), bounding_box (the path box at window_start),
  schema_version (the record's), config_version (configuration's version),
  confirmation_time (the class's t_speed), speed (the sample's), threshold,
  baseline_id (the baseline's id), percentile (the baseline class's), anomaly}.
  anomaly holds feature_name "speed", value (the speed), threshold,
  percentile, baseline_id, baseline_sample_count (sample_counts at the hour)
  and a non-empty reason; other keys are allowed.
- It keeps no state and writes nothing; once per track and configuration
  version is the run's (#900). The input is not changed.
Baseline sufficiency (n_min) and compatibility (#902) are not tested: every
fixture group has at least n_min samples and matches the configuration.

Missing production code raises an explicit TDD assertion on invocation.
"""

import copy
import importlib
import importlib.util
import json
from datetime import datetime, timedelta

import pytest
from tests.python.ct5_support import (
    ROOT,
    SCORING,
    SCORING_EXPECTED,
    scoring_baseline,
    scoring_configuration,
    scoring_record,
    utc_text,
)

MODULE = "company1.statistics.high_speed"
CALCULATION = "company1.derivation.high_speed"
EXPECTED = SCORING_EXPECTED["events"]
IMAGE = SCORING["image"]
UNIT = SCORING["unit"]


class MissingHighSpeedScoring(AssertionError):
    """The #929 scoring, or the #916/#928/#901 code it composes, is pending."""


def provided(module_name, name):
    if importlib.util.find_spec(module_name) is None:
        raise MissingHighSpeedScoring(f"#929 requires {module_name}.{name}")
    module = importlib.import_module(module_name)
    if not hasattr(module, name):
        raise MissingHighSpeedScoring(f"#929 requires {module_name}.{name}")
    return getattr(module, name)


def baseline(name="utc"):
    version = provided(CALCULATION, "METRIC_VERSION")
    return scoring_baseline(name, version, provided(CALCULATION, "SPEED_UNIT"))


def score(name, configuration=None, chosen="utc"):
    """The scored event of the named track, checking the input stays as given."""
    scored = provided(MODULE, "score_high_speed")
    record = scoring_record(name)
    configuration = scoring_configuration() if configuration is None else configuration
    used = baseline(chosen) if isinstance(chosen, str) else chosen
    given = copy.deepcopy((record, used, configuration))
    event = scored(record, used, configuration, IMAGE)
    assert (record, used, configuration) == given
    return event


def expected_detection(name, outcome, configuration, used):
    """The detection #901 is given for the named track's expected outcome."""
    record = scoring_record(name)
    start = datetime.fromisoformat(record["payload"]["start_time"])
    window = utc_text(start + timedelta(seconds=outcome["window"]))
    point = next(p for p in record["payload"]["path"] if p["t"] == window)
    class_type = outcome["class_type"]
    return {
        "camera_id": record["camera_id"],
        "object_track_id": record["payload"]["track_id"],
        "class_type": class_type,
        "detector": "statistical",
        "event_time": window,
        "bounding_box": point["box"],
        "schema_version": record["schema_version"],
        "config_version": configuration["version"],
        "confirmation_time": configuration[class_type]["t_speed"],
        "speed": outcome["speed"] / UNIT,
        "threshold": outcome["threshold"] / UNIT,
        "baseline_id": used["id"],
        "percentile": used["classes"][class_type]["percentile"],
    }


def without_frame_track_ids(attributes):
    return {key: value for key, value in attributes.items() if key != "frame_track_ids"}


def assert_event(event, name, outcome, configuration=None, chosen="utc"):
    configuration = scoring_configuration() if configuration is None else configuration
    used = baseline(chosen)
    detection = expected_detection(name, outcome, configuration, used)
    wanted = provided(CALCULATION, "high_speed_event")(detection)
    assert event is not None, name
    shown = {key: value for key, value in event.items() if key != "anomaly"}
    # #1092 adds attributes.frame_track_ids; this contract does not read it.
    shown["attributes"] = without_frame_track_ids(shown["attributes"])
    assert shown == {key: value for key, value in wanted.items() if key != "anomaly"}


@pytest.mark.issue(929)
@pytest.mark.parametrize("name", SCORING["above"])
def test_47_ct5_86_track_above_the_hour_threshold_gives_one_statistical_event(name):
    assert_event(score(name), name, EXPECTED[name])


@pytest.mark.issue(929)
@pytest.mark.parametrize("name", SCORING["not_above"])
def test_47_ct5_87_speed_equal_to_or_below_the_threshold_gives_no_event(name):
    assert score(name) is None


@pytest.mark.issue(929)
def test_47_ct5_88_event_time_and_box_are_the_winning_windows_start():
    name = "v_highest_window"
    event = score(name)
    assert_event(event, name, EXPECTED[name])
    assert event["event_time"] != scoring_record(name)["payload"]["start_time"]


@pytest.mark.issue(929)
@pytest.mark.parametrize("zone", ["utc", "stockholm"])
def test_47_ct5_89_threshold_is_selected_by_the_winning_windows_local_hour(zone):
    changes = ("stockholm",) if zone == "stockholm" else ()
    configuration = scoring_configuration(*changes)
    event = score("v_hour_edge", configuration, zone)
    outcome = EXPECTED[f"v_hour_edge_{zone}"]
    assert_event(event, "v_hour_edge", outcome, configuration, zone)


@pytest.mark.issue(929)
@pytest.mark.parametrize("name", [*SCORING["no_event"], "no_baseline"])
def test_47_ct5_90_track_without_a_sample_or_hour_threshold_gives_no_event(name):
    if name == "no_baseline":
        assert score("v_above", chosen=None) is None
    else:
        assert score(name) is None


@pytest.mark.issue(929)
@pytest.mark.parametrize("disabled", ["Vehicle", "Human"])
def test_47_ct5_91_disabled_class_scores_nothing(disabled):
    configuration = scoring_configuration(f"{disabled.lower()}_disabled")
    for name in SCORING["above"]:
        event = score(name, configuration)
        if EXPECTED[name]["class_type"] == disabled:
            assert event is None, name
        else:
            assert_event(event, name, EXPECTED[name], configuration)


@pytest.mark.issue(929)
@pytest.mark.parametrize("change", SCORING["rule_changes"])
def test_47_ct5_92_rule_settings_never_change_the_statistical_decision(change):
    configuration = scoring_configuration(change)
    for name in [*SCORING["above"], *SCORING["not_above"]]:
        assert score(name, configuration) == score(name), name


@pytest.mark.issue(929)
def test_47_ct5_93_anomaly_block_names_baseline_percentile_and_threshold():
    provided(MODULE, "score_high_speed")
    used = baseline()
    for name in SCORING["above"]:
        outcome = EXPECTED[name]
        anomaly = score(name)["anomaly"]
        assert set(SCORING_EXPECTED["anomaly_fields"]) <= set(anomaly), name
        assert anomaly["feature_name"] == SCORING_EXPECTED["feature_name"]
        assert anomaly["value"] == outcome["speed"] / UNIT
        assert anomaly["threshold"] == outcome["threshold"] / UNIT
        class_values = used["classes"][outcome["class_type"]]
        assert anomaly["percentile"] == class_values["percentile"]
        assert anomaly["baseline_id"] == used["id"]
        assert anomaly["baseline_sample_count"] == outcome["count"]
        assert isinstance(anomaly["reason"], str) and anomaly["reason"], name


# #1092 QAT-FR348-02 Link High speed to frame tracks (test issue #1144).
# The statistical High speed event carries the completed track's frame-track
# IDs in attributes.frame_track_ids, so the store can link it to the rule
# detections on those frame tracks (FR-348, US-043, ADR 0023 decision 3, as
# #1091 does for Long dwell). The linked track is v_above with two fictional
# frame-track IDs (frame-track-links README). The order of the IDs is not
# fixed, nor what a track without frame tracks publishes. 48-CT1-24 already
# passes: adding the IDs must not change the event's identity.

HIGH_SPEED_LINKED = json.loads(
    (
        ROOT
        / "tests/data/simulations_data/ct3/frame-track-links"
        / "high-speed-linked.json"
    ).read_text()
)


def linked_record():
    record = scoring_record(HIGH_SPEED_LINKED["track"])
    record["payload"]["frame_track_ids"] = list(HIGH_SPEED_LINKED["frame_track_ids"])
    return record


def scored_linked():
    """The statistical event of the plain and the linked v_above track."""
    scored = provided(MODULE, "score_high_speed")
    configuration = scoring_configuration()
    used = baseline()
    plain = scored(
        scoring_record(HIGH_SPEED_LINKED["track"]), used, configuration, IMAGE
    )
    linked = scored(linked_record(), used, configuration, IMAGE)
    assert plain is not None and linked is not None
    return plain, linked


@pytest.mark.issue(1092)
def test_48_ct1_23_high_speed_publishes_both_frame_track_ids():
    frame_track_ids = HIGH_SPEED_LINKED["frame_track_ids"]
    assert len(set(frame_track_ids)) == 2

    _, event = scored_linked()

    assert event["object_track_id"] == linked_record()["payload"]["track_id"]
    published = event["attributes"]["frame_track_ids"]
    assert sorted(published) == sorted(frame_track_ids)


@pytest.mark.issue(1092)
def test_48_ct1_24_frame_track_ids_keep_the_high_speed_event_id():
    from company1.store.event_id import event_id

    plain, linked = scored_linked()

    assert linked["event_id"] == plain["event_id"]
    assert linked["event_id"] == event_id(
        camera_id=plain["camera_id"],
        object_track_id=plain["object_track_id"],
        event_type="high_speed",
        detector="statistical",
        zone_id=None,
        event_time=plain["event_time"],
        schema_version=plain["schema_version"],
        config_version=plain["config_version"],
        baseline_id=plain["attributes"]["baseline_id"],
    )
    for event in (plain, linked):
        event["attributes"] = without_frame_track_ids(event["attributes"])
    assert linked == plain
