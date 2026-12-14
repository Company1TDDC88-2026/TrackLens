"""#1231: Sudden scatter scored by speed in body heights per second.

The speed unit (FR-297), the speed and size values (FR-302), their rounding
(FR-305), scoring by either rank (FR-307, FR-313) and reading settings saved
before speed_floor replaced a_min (FR-324).
"""

import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from company1.derivation.frame_detectors import sudden_scatter as adapter
from company1.derivation.high_speed import segment_speed_body_heights
from company1.rules.config import ConfigurationStore, load_defaults
from company1.statistics.sudden_scatter import kth_speed_increase, round_to_step

IMAGE = {"width": 1600, "height": 900}
CAMERA = "camera-1231"
BASE = datetime.fromisoformat("2026-12-01T10:30:00+00:00")
SAVED_WITH_A_MIN = (
    Path(__file__).resolve().parents[3]
    / "data/samples_data/ct4/scatter/saved_with_a_min.json"
)


def point(seconds, x, height, y=0.5):
    return {
        "t": (BASE + timedelta(seconds=seconds)).isoformat(),
        "box": {
            "left": x - 0.02,
            "right": x + 0.02,
            "top": y - height / 2,
            "bottom": y + height / 2,
        },
    }


@pytest.mark.issue(1231)
@pytest.mark.parametrize("height", [0.4, 0.2])
def test_49_ct4_1_body_height_speed_is_the_same_near_and_far(height):
    """Moving one body height in one second is 1.0, whatever the box size."""
    body = height * IMAGE["height"] / IMAGE["width"]
    speed = segment_speed_body_heights(
        point(0, 0.3, height), point(1, 0.3 + body, height), IMAGE
    )
    assert speed == pytest.approx(1.0)


@pytest.mark.issue(1231)
def test_49_ct4_2_body_height_speed_without_box_height():
    assert segment_speed_body_heights(point(0, 0.3, 0), point(1, 0.4, 0), IMAGE) is None


@pytest.mark.issue(1231)
def test_49_ct4_3_kth_speed_increase():
    assert kth_speed_increase([0.5, 1.2, 0.9], 2) == 0.9
    assert kth_speed_increase([0.5, 1.2, 0.9], 3) == 0.5
    assert kth_speed_increase([0.5, 1.2, 0.9], 4) == 0.0


@pytest.mark.issue(1231)
@pytest.mark.parametrize(
    ("value", "step", "key"),
    [(0.34, 0.1, "0.3"), (1.26, 0.1, "1.3"), (0.0, 0.1, "0"), (2.6, 0.5, "2.5")],
)
def test_49_ct4_4_round_to_step(value, step, key):
    assert round_to_step(value, step) == key


class _NoSaved:
    def get(self, camera_id, name):
        return None


def configuration():
    values = adapter.SuddenScatter().configuration(CAMERA, _NoSaved())
    return values | {"enabled": True, "n_min_baseline": 10, "timezone": "UTC"}


def judged(seconds, speed, away=3, size=4):
    """A judged candidate whose away members move away with their speed
    rising from 0 to speed, in body heights per second."""
    track_ids = [f"t{seconds}-{member}" for member in range(size)]
    box = {"left": 0.4, "right": 0.45, "top": 0.3, "bottom": 0.7}
    return {
        "camera_id": CAMERA,
        "moment": (BASE + timedelta(seconds=seconds)).isoformat(),
        "origin": [0.5, 0.5],
        "track_ids": track_ids,
        "size": size,
        "value": away,
        "speed_value": speed if away >= 3 else 0.0,
        "accelerating_track_ids": track_ids[:away],
        "speeds": {
            track_id: {"before": 0.0, "after": speed, "after_duration": 2.0}
            for track_id in track_ids[:away]
        },
        "track_boxes": {track_id: box for track_id in track_ids[:away]},
        "schema_version": "1",
        "config_version": "v",
    }


def learned(detector, settings, walk_offs=20):
    """Groups of four where three walk off at 0.8 body heights/s."""
    for index in range(walk_offs):
        assert detector.judge_candidate(judged(-60 - index * 10, 0.8), settings) == []


@pytest.mark.issue(1231)
def test_49_ct4_5_run_off_flagged_by_speed_and_walk_off_not():
    """Three people running off are flagged where three usually walk off;
    the usual walk-off is not."""
    settings = configuration()
    detector = adapter.SuddenScatter()
    learned(detector, settings)
    assert detector.judge_candidate(judged(0, 0.8), settings) == []
    [event] = detector.judge_candidate(judged(30, 2.5), settings)
    assert event["anomaly"]["feature_name"] == "scatter_speed"
    assert event["anomaly"]["unit"] == "body heights per second"
    assert event["anomaly"]["triggered_by"] == "speed"
    assert event["anomaly"]["value"] == 2.5
    assert event["attributes"]["track_ids"] == sorted(["t30-0", "t30-1", "t30-2"])


@pytest.mark.issue(1231)
def test_49_ct4_6_large_group_at_normal_speed_flagged_by_size():
    """An unusually large group moving away at the usual speed."""
    settings = configuration()
    detector = adapter.SuddenScatter()
    learned(detector, settings)
    [event] = detector.judge_candidate(judged(0, 0.8, away=8, size=8), settings)
    assert event["anomaly"]["feature_name"] == "scatter_size"
    assert event["anomaly"]["unit"] == "people"
    assert event["anomaly"]["triggered_by"] == "size"
    assert event["anomaly"]["value"] == 8


@pytest.mark.issue(1231)
def test_49_ct4_7_too_few_moving_away_is_never_flagged():
    """Two fast members are below n_min_scatter 3, whatever their speed."""
    settings = configuration()
    detector = adapter.SuddenScatter()
    learned(detector, settings)
    assert detector.judge_candidate(judged(0, 5.0, away=2), settings) == []


@pytest.mark.issue(1231)
def test_49_ct4_8_settings_saved_with_a_min_read_with_default_speed_floor(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    path = store.path(2, "sudden_scatter")
    path.parent.mkdir(parents=True)
    shutil.copy(SAVED_WITH_A_MIN, path)
    saved = json.loads(SAVED_WITH_A_MIN.read_text())
    values, version = store.get_versioned(2, "sudden_scatter")
    assert "a_min" not in values
    default = load_defaults("sudden_scatter")["settings"]["speed_floor"]["default"]
    assert values["speed_floor"] == default
    assert version == saved["version"]
    assert {key: values[key] for key in saved if key != "a_min"} == {
        key: value for key, value in saved.items() if key != "a_min"
    }
