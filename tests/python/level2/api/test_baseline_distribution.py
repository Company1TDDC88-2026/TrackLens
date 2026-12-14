"""Tests for #675 CT1-FR097-01: GET /cameras/{camera_id}/baselines/{feature}/distribution.

Written before development: every test is marked xfail until company1.api.app
has the route. The route answers a statistical detector's baseline as chart
data, with the cut-off the detector applies under the saved or a previewed
setting (FR-097, approved under it on 2026-11-12).

The baselines come from tests/data/samples_data/ct1/baseline-distribution/
cases.json. They are saved with the detectors' own save functions, where GET
/cameras/{id}/baselines reads them before the run has a history.json:
BASELINE_DIR/<camera>/track_duration_s.hourly.json and direction.json. The
camera's settings are the CT3 sample settings with the fixture's values on top.

"Same logic as the detectors" is tested by behaviour: the route's cut-off and
flags are checked against score_dwell and detect_wrong_way themselves, so the
tests do not depend on the names of the functions #675 extracts.

- 46-514: Long dwell answers every field, with the pool score_dwell uses for
  the hour (its neighbouring hours, or the whole day below n_min).
- 46-515: cutoff_s and cutoff_inclusive, worked out by hand and checked
  against score_dwell, with and without a tie at the cut-off.
- 46-516: 20 equal-width bins between the smallest and the largest pooled
  stay; one bin when every stay is equal; none for an empty baseline.
- 46-517: Wrong way answers every field and one bin per direction, whose
  flagged agrees with detect_wrong_way, also at share == alpha.
- 46-518: without a preview value the saved setting applies; an invalid preview
  value answers 422 with PUT /statistics' message.
- 46-519: below n_min the answer is inactive, cut-off and flags are null, and
  the bins are still there.
- 46-520: 404 unknown_camera, unknown_feature and baseline_not_found.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402
from company1.statistics.direction import (  # noqa: E402
    Baseline,
    detect_wrong_way,
    direction_bin,
    save_baseline,
    track_heading,
)
from company1.statistics.dwell import (  # noqa: E402
    DwellBaseline,
    save_dwell_baseline,
    score_dwell,
)
from company1.statistics.settings import statistics_settings  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct1/baseline-distribution/cases.json").read_text()
)
CT3 = ROOT / "tests/data/samples_data/ct3"
CAMERAS = CT3 / "cameras"
SAVED = json.loads((CT3 / "config/statistics/1.json").read_text()) | CASES["settings"]
DWELL_FIELDS = {
    "baseline_id",
    "n",
    "n_min",
    "active",
    "hour",
    "hours_pooled",
    "fallback_applied",
    "sample_count",
    "typical_s",
    "dwell_percentile",
    "cutoff_s",
    "cutoff_inclusive",
    "bins",
}
DIRECTION_FIELDS = {"baseline_id", "n", "n_min", "active", "k", "alpha", "bins"}
DAY = "2026-11-04"


def dwell_baseline(durations):
    """A DwellBaseline of camera 1 holding durations, {hour: [seconds]}."""
    hourly = [sorted(durations.get(str(hour), [])) for hour in range(24)]
    counts = [len(values) for values in hourly]
    return DwellBaseline(
        id=f"fictional-dwell-{sum(counts)}",
        camera_id=1,
        dataset_id="fictional",
        schema_version=1,
        timezone="UTC",
        n=sum(counts),
        counts=counts,
        durations=hourly,
        period_start=f"{DAY}T00:00:00.000000Z" if sum(counts) else None,
        period_end=f"{DAY}T23:00:00.000000Z" if sum(counts) else None,
        built_at=f"{DAY}T23:00:00.000000Z" if sum(counts) else None,
    )


def direction_baseline():
    counts = CASES["direction_counts"]
    return Baseline(
        id="fictional-direction",
        camera_id=1,
        dataset_id="fictional",
        schema_version=1,
        k=len(counts),
        n=sum(counts),
        counts=counts,
        built_at=datetime(2026, 11, 4, 23, tzinfo=timezone.utc),
    )


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Cameras 1 and 2 listed. Camera 1 has the fixture's settings and both
    baselines; camera 2 has neither. Returns the client, camera 1's baseline
    folder and its settings path, so a test can replace either."""
    folder = tmp_path / "baselines" / "1"
    folder.mkdir(parents=True)
    save_dwell_baseline(
        dwell_baseline(CASES["dwell_durations"]),
        folder / "track_duration_s.hourly.json",
    )
    save_baseline(direction_baseline(), folder / "direction.json")
    statistics = tmp_path / "statistics"
    statistics.mkdir()
    (statistics / "1.json").write_text(json.dumps(SAVED))
    monkeypatch.setenv(
        "CAMERA_CONFIG", ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2))
    )
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(statistics))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, folder, statistics / "1.json"
    client.close()


def distribution(client, feature, camera=1, **params):
    return client.get(
        f"/cameras/{camera}/baselines/{feature}/distribution",
        params={key: value for key, value in params.items() if value is not None},
    )


def stay_record(hour, seconds, number=0):
    """A camera 1 Human track starting at hour (UTC) and lasting seconds."""
    start = datetime.fromisoformat(f"{DAY}T{hour:02d}:10:00+00:00")
    end = start + timedelta(seconds=seconds)
    box = {"left": 0.4, "top": 0.4, "right": 0.5, "bottom": 0.6}
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": f"fictional-{hour}-{seconds}-{number}",
        "camera_id": 1,
        "payload": {
            "track_id": f"00000000-0000-4000-8000-{number:012d}",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "duration_s": seconds,
            "class_type": "Human",
            "path": [
                {"t": start.isoformat(), "box": box},
                {"t": end.isoformat(), "box": box},
            ],
        },
    }


def flagged_stay(hour, seconds, dwell_percentile):
    settings = statistics_settings(SAVED | {"dwell_percentile": dwell_percentile})
    baseline = dwell_baseline(CASES["dwell_durations"])
    return score_dwell(stay_record(hour, seconds), baseline, settings) is not None


def heading_record(dx, dy, number=0):
    """A camera 1 Human track moving by (dx, dy) in image units."""
    first = {"left": 0.45, "top": 0.45, "right": 0.55, "bottom": 0.55}
    last = {
        "left": 0.45 + dx,
        "top": 0.45 + dy,
        "right": 0.55 + dx,
        "bottom": 0.55 + dy,
    }
    return {
        "record_type": "track_completed",
        "schema_version": 1,
        "record_id": f"fictional-heading-{number}",
        "camera_id": 1,
        "payload": {
            "track_id": f"00000000-0000-4000-9000-{number:012d}",
            "start_time": f"{DAY}T10:00:00+00:00",
            "end_time": f"{DAY}T10:00:02+00:00",
            "class_type": "Human",
            "path": [
                {"t": f"{DAY}T10:00:00+00:00", "box": first},
                {"t": f"{DAY}T10:00:02+00:00", "box": last},
            ],
        },
    }


# moves of 0.3 image units: the axis directions land exactly on bin
# boundaries (0, 90, 180 and 270 degrees with k = 8), the diagonals inside bins
MOVES = [
    (0.3, 0),
    (0, -0.3),
    (-0.3, 0),
    (0, 0.3),
    (0.2, -0.2),
    (-0.2, -0.2),
    (-0.2, 0.2),
    (0.2, 0.2),
]


@pytest.mark.issue(675)
@pytest.mark.parametrize("case", CASES["dwell_cases"], ids=lambda case: case["name"])
def test_46_514_dwell_answers_the_pool_score_dwell_uses(api, case):
    client, _, _ = api
    response = distribution(
        client, "dwell", hour=case["hour"], dwell_percentile=case["dwell_percentile"]
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == DWELL_FIELDS
    expected = case["expected"]
    assert body["n"] == sum(len(v) for v in CASES["dwell_durations"].values())
    assert body["n_min"] == SAVED["n_min"]
    assert body["active"] is True
    assert body["hour"] == case["hour"]
    assert body["dwell_percentile"] == expected["dwell_percentile"]
    for key in ("hours_pooled", "fallback_applied", "sample_count", "typical_s"):
        assert body[key] == expected[key], key
    # the same pool as score_dwell's anomaly, for a stay starting at hour
    settings = statistics_settings(SAVED | {"dwell_percentile": 0.001})
    event = score_dwell(
        stay_record(case["hour"], 10_000),
        dwell_baseline(CASES["dwell_durations"]),
        settings,
    )
    anomaly = event["anomaly"]
    assert body["hours_pooled"] == anomaly["hours_pooled"]
    assert body["fallback_applied"] == anomaly["fallback_applied"]
    assert body["sample_count"] == anomaly["baseline_sample_count"]
    assert body["typical_s"] == anomaly["typical_duration_s"]


@pytest.mark.issue(675)
@pytest.mark.parametrize("case", CASES["dwell_cases"], ids=lambda case: case["name"])
def test_46_515_dwell_cutoff_is_where_score_dwell_starts_to_flag(api, case):
    client, _, _ = api
    body = distribution(
        client, "dwell", hour=case["hour"], dwell_percentile=case["dwell_percentile"]
    ).json()
    expected = case["expected"]
    assert body["cutoff_s"] == expected["cutoff_s"]
    assert body["cutoff_inclusive"] is expected["cutoff_inclusive"]
    # checked against the detector: every stay longer than the cut-off is
    # flagged, a stay of exactly the cut-off as cutoff_inclusive says, and a
    # stay between the next shorter pooled stay and the cut-off is not
    percentile = expected["dwell_percentile"]
    cutoff = body["cutoff_s"]
    hours = body["hours_pooled"]
    pooled = sorted(
        value for hour in hours for value in CASES["dwell_durations"].get(str(hour), [])
    )
    for longer in [cutoff + 0.5, *(value for value in pooled if value > cutoff)]:
        assert flagged_stay(case["hour"], longer, percentile), longer
    assert flagged_stay(case["hour"], cutoff, percentile) is body["cutoff_inclusive"]
    shorter = [value for value in pooled if value < cutoff]
    if shorter:
        assert not flagged_stay(case["hour"], (shorter[-1] + cutoff) / 2, percentile)


@pytest.mark.issue(675)
def test_46_516_dwell_bins_cover_the_pool(api):
    client, folder, _ = api
    for case in CASES["dwell_cases"]:
        expected = case["expected"]
        bins = distribution(client, "dwell", hour=case["hour"]).json()["bins"]
        assert len(bins) == 20, case["name"]
        assert all(set(b) == {"from_s", "to_s", "count"} for b in bins)
        assert bins[0]["from_s"] == expected["min_s"]
        assert bins[-1]["to_s"] == pytest.approx(expected["max_s"])
        width = (expected["max_s"] - expected["min_s"]) / 20
        for index, b in enumerate(bins):
            assert b["from_s"] == pytest.approx(expected["min_s"] + index * width)
            assert b["to_s"] == pytest.approx(expected["min_s"] + (index + 1) * width)
        assert sum(b["count"] for b in bins) == expected["sample_count"]

    # every pooled stay equal: one bin from that stay to itself
    path = folder / "track_duration_s.hourly.json"
    save_dwell_baseline(dwell_baseline(CASES["equal_durations"]), path)
    equal = CASES["equal_case"]
    body = distribution(client, "dwell", hour=equal["hour"]).json()
    assert body["bins"] == equal["bins"]

    # an empty baseline: no bins
    save_dwell_baseline(dwell_baseline({}), path)
    response = distribution(client, "dwell", hour=10)
    assert response.status_code == 200, response.text
    assert response.json()["bins"] == []


@pytest.mark.issue(675)
@pytest.mark.parametrize(
    "case", CASES["direction_cases"], ids=lambda case: case["name"]
)
def test_46_517_direction_bins_flag_what_detect_wrong_way_flags(api, case):
    client, _, _ = api
    response = distribution(client, "direction", alpha=case["alpha"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == DIRECTION_FIELDS
    counts = CASES["direction_counts"]
    k = len(counts)
    assert body["n"] == sum(counts)
    assert body["n_min"] == SAVED["n_min"]
    assert body["active"] is True
    assert body["k"] == k
    assert body["alpha"] == case["expected_alpha"]
    assert [b["index"] for b in body["bins"]] == list(range(k))
    for b in body["bins"]:
        i = b["index"]
        assert b["from_deg"] == pytest.approx(i * 360 / k)
        assert b["to_deg"] == pytest.approx((i + 1) * 360 / k)
        assert b["count"] == counts[i]
        assert b["share"] == pytest.approx(counts[i] / sum(counts))
    assert [b["flagged"] for b in body["bins"]] == case["flagged"]
    # the detector agrees for a track in each direction, also on bin boundaries
    settings = statistics_settings(SAVED | {"alpha": case["expected_alpha"]})
    for number, (dx, dy) in enumerate(MOVES):
        record = heading_record(dx, dy, number)
        index = direction_bin(track_heading(record), k)
        flagged = bool(detect_wrong_way(record, direction_baseline(), settings))
        assert body["bins"][index]["flagged"] is flagged, (dx, dy)


@pytest.mark.issue(675)
@pytest.mark.parametrize("feature", ["dwell", "direction"])
def test_46_518_previews_default_to_the_saved_setting_and_are_checked(api, feature):
    client, _, _ = api
    name = "dwell_percentile" if feature == "dwell" else "alpha"
    hour = {"hour": 10} if feature == "dwell" else {}
    saved = distribution(client, feature, **hour).json()
    assert saved[name] == SAVED[name]
    # an invalid preview answers PUT /statistics' message for the same value
    value = CASES["invalid_previews"][feature][name]
    put = client.put("/cameras/1/statistics", json={"statistics": {name: value}})
    assert put.status_code == 422, put.text
    message = next(e["message"] for e in put.json()["errors"] if e["field"] == name)
    response = distribution(client, feature, **hour, **{name: value})
    assert response.status_code == 422, response.text
    assert message in response.text


@pytest.mark.issue(675)
def test_46_519_a_baseline_below_n_min_flags_nothing(api):
    client, _, settings_path = api
    settings_path.write_text(json.dumps(SAVED | {"n_min": CASES["too_small_n_min"]}))
    dwell = distribution(client, "dwell", hour=10).json()
    assert dwell["active"] is False
    assert dwell["cutoff_s"] is None
    assert dwell["cutoff_inclusive"] is None
    assert len(dwell["bins"]) == 20
    direction = distribution(client, "direction").json()
    assert direction["active"] is False
    assert len(direction["bins"]) == len(CASES["direction_counts"])
    assert all(b["flagged"] is None for b in direction["bins"])
    assert [b["count"] for b in direction["bins"]] == CASES["direction_counts"]


@pytest.mark.issue(675)
def test_46_520_unknown_camera_feature_or_baseline_answers_404(api):
    client, _, _ = api
    cases = [
        ("dwell", CASES["unknown_camera"], "unknown_camera"),
        (CASES["unknown_feature"], 1, "unknown_feature"),
        ("dwell", CASES["camera_without_baseline"], "baseline_not_found"),
        ("direction", CASES["camera_without_baseline"], "baseline_not_found"),
    ]
    for feature, camera, error in cases:
        response = distribution(client, feature, camera=camera, hour=10)
        assert response.status_code == 404, (feature, camera, response.text)
        assert response.json()["error"] == error, (feature, camera)


# #1102 CT1-FR184-01 Chart the High speed baseline (test issue #1147).
# GET /cameras/{id}/baselines/high_speed/distribution?class=&hour=&percentile=
# answers one class and local hour of the newest High speed baseline file
# (by mtime, manifests excluded), as GET /baselines reads it. The threshold is
# the one reuse_high_speed_baseline gives for the saved percentile of
# high_speed.json, or a previewed one, never the file's own percentile. A bin
# is flagged when its from is above the threshold. While the class is
# incompatible with the saved settings or below n_min, threshold and flags are
# null (FR-189). Bins are duration_bins with from_s/to_s renamed. The fixture
# is tests/data/samples_data/ct1/baseline-distribution/high-speed.json. Today
# the generic route answers 404 unknown_feature, so every test fails.

HIGH_SPEED = json.loads(
    (
        ROOT / "tests/data/samples_data/ct1/baseline-distribution/high-speed.json"
    ).read_text()
)
HS_CAMERA = HIGH_SPEED["camera_id"]
HS_FIELDS = {
    "baseline_id",
    "class",
    "hour",
    "n",
    "n_min",
    "active",
    "percentile",
    "threshold",
    "bins",
}


def high_speed_file(spec, percentile):
    """A #928 baseline of the fixture's speeds per class and hour, its stored
    percentile and thresholds deliberately not the saved ones."""
    base = HIGH_SPEED["baseline"]
    configuration = HIGH_SPEED["configuration"]
    classes = {}
    for class_type in ("Vehicle", "Human"):
        hours = spec["hours"].get(class_type, {})
        speeds = [sorted(hours.get(str(hour), [])) for hour in range(24)]
        classes[class_type] = {
            "t_speed": configuration[class_type]["t_speed"],
            "percentile": percentile,
            "sample_counts": [len(values) for values in speeds],
            "speeds": speeds,
            "thresholds": [values[-1] if values else None for values in speeds],
        }
    return {
        "id": spec["id"],
        "camera_id": HS_CAMERA,
        "data_period": dict(base["data_period"]),
        "speed_unit": "box heights per second",
        "metric_version": base["metric_version"],
        "timezone": base["timezone"],
        "vehicle_classes": list(base["vehicle_classes"]),
        "classes": classes,
    }


@pytest.fixture
def high_speed(tmp_path, monkeypatch):
    """Camera 1 with the fixture's High speed baseline and saved
    high_speed.json; camera 2 with neither. Returns the client, the baseline
    folder and a save function for other settings."""
    from company1.rules.config import ConfigurationStore

    folder = tmp_path / "baselines" / str(HS_CAMERA) / "high_speed"
    folder.mkdir(parents=True)
    built = high_speed_file(
        HIGH_SPEED["baseline"], HIGH_SPEED["baseline"]["file_percentile"]
    )
    (folder / f"{built['id']}.json").write_text(json.dumps(built, indent=2))
    monkeypatch.setenv(
        "CAMERA_CONFIG", ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2))
    )
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    def save(**classes):
        values = json.loads(json.dumps(HIGH_SPEED["configuration"]))
        for class_type, changes in classes.items():
            if class_type in ("Vehicle", "Human"):
                values[class_type] |= changes
            else:
                values[class_type] = changes
        ConfigurationStore().save(HS_CAMERA, "high_speed", values)
        return ConfigurationStore().get(HS_CAMERA, "high_speed")

    save()
    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client, folder, save
    client.close()


def high_speed_distribution(client, query, camera=HS_CAMERA):
    return client.get(f"/cameras/{camera}/baselines/high_speed/distribution?{query}")


def high_speed_answer(client, class_type, hour, percentile=None):
    query = f"class={class_type}&hour={hour}"
    if percentile is not None:
        query += f"&percentile={percentile}"
    response = high_speed_distribution(client, query)
    assert response.status_code == 200, response.text
    return response.json()


def expected_high_speed(folder, configuration, class_type, hour, percentile=None):
    """What the run scores with: reuse_high_speed_baseline under the saved or
    previewed percentile, and duration_bins of the hour's speeds."""
    from company1.api.app import duration_bins
    from company1.statistics.high_speed import (
        high_speed_compatibility,
        reuse_high_speed_baseline,
    )

    (path,) = [p for p in folder.glob("*.json") if "manifest" not in p.name]
    built = json.loads(path.read_text())
    used = json.loads(json.dumps(configuration))
    if percentile is not None:
        used[class_type]["percentile"] = percentile
    reused = reuse_high_speed_baseline(built, used)["classes"][class_type]
    speeds = built["classes"][class_type]["speeds"][hour]
    active = (
        high_speed_compatibility(built, used)[class_type]
        and len(speeds) >= used["n_min"]
    )
    threshold = reused["thresholds"][hour] if active else None
    bins = [
        {
            "from": b["from_s"],
            "to": b["to_s"],
            "count": b["count"],
            "flagged": (b["from_s"] > threshold) if active else None,
        }
        for b in duration_bins(speeds)
    ]
    return {
        "baseline_id": built["id"],
        "class": class_type,
        "hour": hour,
        "n": len(speeds),
        "n_min": used["n_min"],
        "active": active,
        "percentile": used[class_type]["percentile"],
        "threshold": threshold,
        "bins": bins,
    }


def shown_fields(answer):
    return {key: answer[key] for key in HS_FIELDS}


@pytest.mark.issue(1102)
def test_48_ct1_34_high_speed_answers_every_field_with_the_saved_percentile(
    high_speed,
):
    client, folder, save = high_speed
    configuration = save()
    hour = HIGH_SPEED["active_hour"]
    for class_type in ("Vehicle", "Human"):
        answer = high_speed_answer(client, class_type, hour)
        assert HS_FIELDS <= set(answer), class_type
        wanted = expected_high_speed(folder, configuration, class_type, hour)
        assert shown_fields(answer) == wanted, class_type
        # the saved percentile, never the file's own 99
        saved = HIGH_SPEED["configuration"][class_type]["percentile"]
        assert answer["percentile"] == saved
        assert answer["percentile"] != HIGH_SPEED["baseline"]["file_percentile"]
        assert answer["active"] is True
    # the same baseline that GET /baselines reports
    listed = client.get(f"/cameras/{HS_CAMERA}/baselines").json()["baselines"]
    (entry,) = [e for e in listed if e["feature"] == "high_speed"]
    assert answer["baseline_id"] == entry["baseline_id"]


@pytest.mark.issue(1102)
def test_48_ct1_35_threshold_is_the_runs_and_only_bins_above_it_are_flagged(
    high_speed,
):
    client, _, _ = high_speed
    hour = HIGH_SPEED["active_hour"]
    for class_type in ("Vehicle", "Human"):
        answer = high_speed_answer(client, class_type, hour)
        saved = str(HIGH_SPEED["configuration"][class_type]["percentile"])
        threshold = HIGH_SPEED["expected"][class_type][str(hour)][saved]
        assert answer["threshold"] == pytest.approx(threshold), class_type
        bins = answer["bins"]
        assert len(bins) == 20
        assert sum(b["count"] for b in bins) == answer["n"]
        for b in bins:
            assert b["flagged"] is (b["from"] > threshold), (class_type, b)
        # the bin holding the threshold is not flagged; one above it is
        holding = [b for b in bins if b["from"] <= threshold <= b["to"]]
        assert holding and not any(b["flagged"] for b in holding)
        assert any(b["flagged"] for b in bins), class_type


@pytest.mark.issue(1102)
def test_48_ct1_36_a_previewed_percentile_changes_the_answer_and_saves_nothing(
    high_speed, tmp_path
):
    client, folder, save = high_speed
    configuration = save()
    hour, preview = HIGH_SPEED["active_hour"], HIGH_SPEED["preview"]
    files = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    answer = high_speed_answer(client, "Vehicle", hour, preview)

    assert answer["percentile"] == preview
    threshold = HIGH_SPEED["expected"]["Vehicle"][str(hour)][str(preview)]
    assert answer["threshold"] == pytest.approx(threshold)
    wanted = expected_high_speed(folder, configuration, "Vehicle", hour, preview)
    assert shown_fields(answer) == wanted
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == files
    # without the preview the saved percentile applies again
    saved = HIGH_SPEED["configuration"]["Vehicle"]["percentile"]
    assert high_speed_answer(client, "Vehicle", hour)["percentile"] == saved


@pytest.mark.issue(1102)
def test_48_ct1_37_an_hour_below_n_min_is_inactive_with_its_bins(high_speed):
    client, _, _ = high_speed
    hour = HIGH_SPEED["small_hour"]
    speeds = HIGH_SPEED["baseline"]["hours"]["Vehicle"][str(hour)]
    assert len(speeds) < HIGH_SPEED["configuration"]["n_min"]

    answer = high_speed_answer(client, "Vehicle", hour)

    assert answer["active"] is False
    assert answer["n"] == len(speeds)
    assert answer["threshold"] is None
    assert answer["bins"] and all(b["flagged"] is None for b in answer["bins"])
    assert sum(b["count"] for b in answer["bins"]) == len(speeds)


@pytest.mark.issue(1102)
def test_48_ct1_38_an_incompatible_class_is_inactive(high_speed):
    client, folder, save = high_speed
    hour = HIGH_SPEED["active_hour"]

    # a new Human t_speed: only Human's samples no longer fit
    configuration = save(Human={"t_speed": 4})
    human = high_speed_answer(client, "Human", hour)
    assert human["active"] is False
    assert human["threshold"] is None
    assert human["bins"] and all(b["flagged"] is None for b in human["bins"])
    vehicle = high_speed_answer(client, "Vehicle", hour)
    assert vehicle["active"] is True
    assert shown_fields(vehicle) == expected_high_speed(
        folder, configuration, "Vehicle", hour
    )

    # another timezone: neither class fits
    save(timezone="Europe/Stockholm")
    for class_type in ("Vehicle", "Human"):
        answer = high_speed_answer(client, class_type, hour)
        assert answer["active"] is False, class_type
        assert answer["threshold"] is None, class_type


@pytest.mark.issue(1102)
def test_48_ct1_39_the_newest_baseline_file_is_charted_not_a_manifest(high_speed):
    import os

    client, folder, _ = high_speed
    (current,) = list(folder.glob("*.json"))
    older = high_speed_file(HIGH_SPEED["older_baseline"], 95)
    older_path = folder / f"{older['id']}.json"
    older_path.write_text(json.dumps(older))
    manifest = folder / f"{older['id']}.manifest.json"
    manifest.write_text(json.dumps({"id": "not-a-baseline"}))
    stat = current.stat()
    os.utime(older_path, ns=(stat.st_atime_ns, stat.st_mtime_ns - 10**9))
    os.utime(manifest, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))

    answer = high_speed_answer(client, "Vehicle", HIGH_SPEED["active_hour"])

    assert answer["baseline_id"] == HIGH_SPEED["baseline"]["id"]

    os.utime(older_path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2 * 10**9))
    answer = high_speed_answer(client, "Vehicle", HIGH_SPEED["active_hour"])
    assert answer["baseline_id"] == HIGH_SPEED["older_baseline"]["id"]
    assert answer["n"] == len(HIGH_SPEED["older_baseline"]["hours"]["Vehicle"]["9"])


@pytest.mark.issue(1102)
def test_48_ct1_40_rule_settings_never_change_the_chart(high_speed):
    client, _, save = high_speed
    hour = HIGH_SPEED["active_hour"]
    before = {c: high_speed_answer(client, c, hour) for c in ("Vehicle", "Human")}

    save(**HIGH_SPEED["rule_changes"])

    for class_type, answer in before.items():
        assert high_speed_answer(client, class_type, hour) == answer, class_type


@pytest.mark.issue(1102)
def test_48_ct1_41_invalid_queries_answer_422_and_no_baseline_404(high_speed):
    client, _, _ = high_speed
    for case in HIGH_SPEED["invalid"]:
        response = high_speed_distribution(client, case["query"])
        assert response.status_code == 422, (case, response.text)
        errors = response.json()["errors"]
        assert any(case["field"] in str(e.get("field")) for e in errors), case

    response = high_speed_distribution(
        client, "class=Vehicle&hour=9", camera=CASES["camera_without_baseline"]
    )
    assert response.status_code == 404, response.text
    assert response.json()["error"] == "baseline_not_found"


@pytest.mark.issue(1102)
def test_high_speed_distribution_matches_review_fixture(high_speed):
    client, _, _ = high_speed
    fixture = json.loads(
        (
            ROOT / "tests/data/expected_results/ct1/high-speed-distribution.json"
        ).read_text()
    )
    for case in fixture["cases"]:
        response = high_speed_distribution(client, case["query"])
        assert response.status_code == 200, response.text
        assert shown_fields(response.json()) == case["answer"]
