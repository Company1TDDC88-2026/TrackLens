"""Pure scoring, repeat geometry and canonical Scatter event contract."""

from itertools import permutations

import pytest
from tests.python.ct4_scatter_support import (
    CAMERA,
    OTHER_CAMERA,
    SCORING,
    TYPE,
    MissingScatter,
    candidate,
    detection,
    require,
    scoring_settings,
    track_id,
)

from company1.store.event_id import event_id

PENDING = pytest.mark.xfail(
    reason="Scatter detector boundary pending", raises=MissingScatter
)


def baselines(values, camera=CAMERA, hour=SCORING["origin_hour"]):
    return {(camera, hour): {"baseline_id": SCORING["baseline_id"], "sizes": values}}


@pytest.mark.issue(1132)
@pytest.mark.parametrize("case", SCORING["minimum_cases"], ids=lambda case: case["id"])
def test_48_ct4_34_midrank_and_inclusive_cutoffs(case):
    score = require("score_candidate")
    for values, value, expected in [
        (SCORING["same_value"], 3, 0.5),
        (SCORING["mixed_values"], 2, 0.4),
    ]:
        # Repeat each distribution to reach the actual minimum without changing
        # its rank or relying on a private percentile helper.
        ranked = score(
            candidate(value=value), baselines(sorted(values * 4)), scoring_settings()
        )
        assert ranked["percentile_rank"] == pytest.approx(expected)
    result = score(
        candidate(value=case["value"]), baselines(case["values"]), scoring_settings()
    )
    assert result["qualifies"] is case["qualifies"]


@pytest.mark.issue(1132)
@pytest.mark.parametrize(
    "case", ["ready", "too-few", "other-camera", "other-hour", "disabled"]
)
def test_48_ct4_35_matching_ready_baseline_and_enablement(case):
    score = require("score_candidate")
    values = SCORING["qualified_values"]
    active = baselines(
        values[:-1] if case == "too-few" else values,
        camera=OTHER_CAMERA if case == "other-camera" else CAMERA,
        hour=SCORING["other_hour"] if case == "other-hour" else SCORING["origin_hour"],
    )
    before = list(next(iter(active.values()))["sizes"])
    result = score(candidate(), active, scoring_settings(enabled=case != "disabled"))
    assert result["qualifies"] is (case == "ready")
    assert next(iter(active.values()))["sizes"] == before, (
        "scoring learns as a side effect"
    )


@pytest.mark.issue(1133)
@pytest.mark.parametrize(
    "case", SCORING["duplicate_cases"], ids=lambda case: case["id"]
)
def test_48_ct4_37_only_reported_nearby_origins_suppress(case):
    repeated = require("is_repeat")
    earlier = candidate()
    current = candidate(
        OTHER_CAMERA if case["other_camera"] else CAMERA, seconds=case["elapsed"]
    )
    current["origin"][0] += case["dx"]
    settings = scoring_settings(r_origin=0.125, t_window=2)
    assert repeated(current, [], settings) is False  # qualifying but never reported
    assert repeated(current, [earlier], settings) is case["suppressed"]


@pytest.mark.issue(1134)
def test_48_ct4_39_canonical_group_evidence():
    create = require("scatter_event")
    found = create(detection())
    subject = detection()
    assert found["camera_id"] == CAMERA
    assert found["event_type"] == TYPE
    assert found["detector"] == "statistical"
    assert found["event_time"] == subject["moment"]
    assert found["object_track_id"] == track_id(SCORING["representative"])
    assert found["related_track_id"] is None
    assert found["attributes"]["track_ids"] == sorted(subject["accelerating_track_ids"])
    assert found["attributes"]["origin"] == subject["origin"]
    assert found["anomaly"] == subject["anomaly"]
    assert found["bounding_box"] == SCORING["bounding_box"]

    with_bystander = detection(include_smaller=True)
    grouped = create(with_bystander)
    assert grouped["bounding_box"] == SCORING["bounding_box"]
    assert grouped["attributes"]["track_ids"] == sorted(
        subject["accelerating_track_ids"]
    )


@pytest.mark.issue(1134)
def test_48_ct4_40_stable_event_id_and_representative():
    create = require("scatter_event")
    identity_fields = (
        "camera_id",
        "object_track_id",
        "event_type",
        "detector",
        "event_time",
        "schema_version",
        "config_version",
        "related_track_id",
    )
    subject = detection()
    identities = set()
    for order in permutations(subject["accelerating_track_ids"]):
        found = create(
            subject
            | {
                "accelerating_track_ids": list(order),
                "track_boxes": {key: subject["track_boxes"][key] for key in order},
            }
        )
        expected = event_id(
            **{key: found[key] for key in identity_fields},
            baseline_id=subject["baseline_id"],
        )
        assert found["event_id"] == expected
        assert found["attributes"]["track_ids"] == sorted(order)
        identities.add(expected)
    assert len(identities) == 1
