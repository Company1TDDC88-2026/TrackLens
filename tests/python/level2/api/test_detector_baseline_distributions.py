"""#1257 / FR-390/391: detector observations, readiness and exact boundaries.

Published copies are made by the real Scatter and obstruction publishers;
the synthetic observations and selections live under tests/data/.
These API contract tests do not need PostgreSQL or video.
"""

import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api import app as api_module  # noqa: E402
from company1.derivation.frame_detectors.sudden_scatter import (  # noqa: E402
    SuddenScatter,
)
from company1.rules.config import ConfigurationStore, load_defaults  # noqa: E402
from company1.statistics.camera_obstruction import ObstructionDetector  # noqa: E402
from company1.statistics.overcrowding import (  # noqa: E402
    OvercrowdingDetector,
    threshold,
)
from company1.statistics.sudden_scatter import (  # noqa: E402
    score_candidate,
    score_speed,
)

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (
        ROOT / "tests/data/samples_data/ct1/detector-baseline-distributions.json"
    ).read_text()
)
FEATURES = ("sudden_scatter", "overcrowding", "camera_obstruction")
pytestmark = pytest.mark.issue(1257)


class Site:
    def __init__(self, tmp_path):
        self.root = tmp_path / "baselines"
        self.client = TestClient(api_module.create_app(), raise_server_exceptions=False)
        self.settings = {}
        for feature, key in zip(FEATURES, ("scatter", "overcrowding", "obstruction")):
            settings = {
                name: entry["default"]
                for name, entry in load_defaults(feature)["settings"].items()
            }
            settings.update(DATA[key].get("settings", {}))
            self.settings[feature] = settings
            self.save(feature)
        self.publish_scatter()
        self.publish_obstruction()
        self.write(
            "overcrowding",
            {
                "camera_id": DATA["camera_id"],
                "baseline_id": "fictional-overcrowding",
                "timezone": DATA["timezone"],
                "hours": DATA["overcrowding"]["hours"],
            },
        )

    def path(self, feature, camera=None):
        return self.root / str(camera or DATA["camera_id"]) / feature

    def write(self, feature, value, camera=None):
        folder = self.path(feature, camera)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "baseline.json"
        path.write_text(json.dumps(value))
        return path

    def save(self, feature, **changes):
        self.settings[feature].update(changes)
        path = ConfigurationStore().path(DATA["camera_id"], feature)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.settings[feature] | {"version": "fictional"}))

    def publish_scatter(self):
        settings = self.settings["sudden_scatter"]
        adapter = SuddenScatter()
        adapter.committed = [
            {
                "camera_id": DATA["camera_id"],
                "baseline_id": "fictional-scatter",
                "timezone": DATA["timezone"],
                "learning_window_days": settings["learning_window_days"],
                "definition": {
                    key: settings[key]
                    for key in ("r_origin", "t_window", "speed_floor")
                },
                "buckets": copy.deepcopy(DATA["scatter"]["buckets"]),
                "speed_buckets": copy.deepcopy(DATA["scatter"]["speed_buckets"]),
            }
        ]
        adapter._publish_copies()

    def publish_obstruction(self):
        detector = ObstructionDetector(self.settings["camera_obstruction"])
        detector.baselines[DATA["camera_id"]] = {
            "baseline_id": "fictional-obstruction",
            "learned": None,
            "hours": {
                int(hour): dict(pairs)
                for hour, pairs in DATA["obstruction"]["hours"].items()
            },
        }
        value = detector.baseline_copy(DATA["camera_id"])
        value["input_readiness"] = DATA["obstruction"]["input_readiness"]
        self.write("camera_obstruction", value)

    def get(self, feature, hour=DATA["hour"], camera=DATA["camera_id"], **params):
        query = params | ({"hour": hour} if hour is not None else {})
        return self.client.get(
            f"/cameras/{camera}/baselines/{feature}/distribution", params=query
        )

    def answer(self, feature, **params):
        response = self.get(feature, **params)
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def site(tmp_path, monkeypatch):
    cameras = ROOT / "tests/data/samples_data/ct3/cameras"
    monkeypatch.setenv(
        "CAMERA_CONFIG", ",".join(str(cameras / f"camera_{n}.json") for n in (1, 2))
    )
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    result = Site(tmp_path)
    yield result
    result.client.close()


@pytest.mark.parametrize("feature", FEATURES)
def test_49_ct1_28_distribution_contract_counts_and_context(site, feature):
    answer = site.answer(feature)
    assert answer["camera_id"] == DATA["camera_id"]
    assert answer["hour"] == DATA["hour"]
    assert answer["timezone"] == DATA["timezone"]
    assert answer["baseline_id"]
    assert answer["active"] is True
    assert answer["readiness"] == answer["baseline_readiness"] == "Ready"
    distributions = answer.get("distributions", {"count": answer})
    for distribution in distributions.values():
        assert distribution["unit"]
        assert (
            sum(b["count"] for b in distribution["bins"])
            == distribution["sample_count"]
            == answer["n"]
        )
        assert any(
            b["count"] > 0 and b.get("value", b.get("people", b.get("tracks"))) == 0
            for b in distribution["bins"]
        )


@pytest.mark.parametrize("percentile", DATA["scatter"]["rank_cases"])
def test_49_ct1_29_scatter_cutoffs_and_flags_match_both_detector_functions(
    site, percentile
):
    site.save("sudden_scatter", scatter_percentile=percentile)
    answer = site.answer("sudden_scatter")
    settings = site.settings["sudden_scatter"]
    values = {}
    for key, distribution in answer["distributions"].items():
        values["sizes" if key == "size" else "speeds"] = [
            b["value"] for b in distribution["bins"] for _ in range(b["count"])
        ]
    baselines = {
        (DATA["camera_id"], DATA["hour"]): values
        | {"baseline_id": answer["baseline_id"]}
    }
    candidate = {
        "camera_id": DATA["camera_id"],
        "moment": datetime(
            2026, 12, 1, DATA["hour"], tzinfo=ZoneInfo(DATA["timezone"])
        ).isoformat(),
        "scatter_size": settings["n_min_scatter"],
    }
    for key, score, field in (
        ("size", score_candidate, "scatter_size"),
        ("speed", score_speed, "scatter_speed"),
    ):
        distribution = answer["distributions"][key]
        for b in distribution["bins"]:
            scored = score(candidate | {field: b["value"]}, baselines, settings)
            assert b["flagged"] == scored["qualifies"]
            assert b["percentile_rank"] == scored["percentile_rank"]
        cutoff = distribution["cutoff"]
        assert score(candidate | {field: cutoff}, baselines, settings)["qualifies"]
        assert not score(
            candidate | {field: cutoff - distribution["step"]}, baselines, settings
        )["qualifies"]
        assert distribution["cutoff_inclusive"] is True


def test_49_ct1_30_scatter_includes_equality_and_filters_by_candidate_members(site):
    answer = site.answer("sudden_scatter")
    assert answer["n"] == 10  # Seven candidates of two members are excluded.
    for key in ("size", "speed"):
        distribution = answer["distributions"][key]
        boundary = DATA["scatter"][f"boundary_{key}"]
        tied = next(b for b in distribution["bins"] if b["value"] == boundary)
        assert tied["percentile_rank"] == answer["condition"]["percentile_rank"]
        assert tied["flagged"] is True
        assert distribution["cutoff"] == boundary
    selected = site.answer(
        "sudden_scatter", n_min_scatter=DATA["scatter"]["excluded_member_minimum"]
    )
    assert selected["n"] == 2
    assert selected["readiness"] == "Insufficient baseline"
    assert all(d["cutoff"] is None for d in selected["distributions"].values())
    assert (
        site.answer("sudden_scatter")["settings"]["n_min_scatter"]
        == DATA["scatter"]["settings"]["n_min_scatter"]
    )


def test_49_ct1_31_overcrowding_strict_boundary_matches_detector(site):
    answer = site.answer("overcrowding")
    samples = {b["people"]: b["count"] for b in answer["bins"]}
    boundary = DATA["overcrowding"]["boundary"]
    assert answer["threshold"] == threshold(samples, answer["percentile"]) == boundary
    detector = OvercrowdingDetector(site.settings["overcrowding"])
    detector._baseline(DATA["camera_id"], 0)["hours"][DATA["hour"]] = samples
    for b in answer["bins"]:
        found = {
            "camera_id": DATA["camera_id"],
            "hour": DATA["hour"],
            "interval": 1,
            "count": b["people"],
        }
        detector.evaluate(found)
        assert b["flagged"] == found["high"]
    assert (
        next(b for b in answer["bins"] if b["people"] == boundary)["flagged"] is False
    )


def test_49_ct1_32_obstruction_expected_equality_low_and_insufficient(site):
    answer = site.answer("camera_obstruction")
    assert (
        answer["expected"]
        == answer["settings"]["a_min"]
        == DATA["obstruction"]["boundary_expected"]
    )
    assert answer["active"]
    assert answer["condition"]["value"] == 0
    low = site.answer("camera_obstruction", hour=DATA["zero_hour"])
    assert low["expected"] == 0
    assert low["baseline_readiness"] == low["readiness"] == "Low expected activity"
    assert low["condition"]["value"] is None
    insufficient = site.answer(
        "camera_obstruction", hour=DATA["insufficient_obstruction_hour"]
    )
    assert insufficient["n"] == 9
    assert insufficient["expected"] is None
    assert insufficient["readiness"] == "Insufficient baseline"


@pytest.mark.parametrize("feature", FEATURES)
def test_49_ct1_33_disabled_keeps_samples_but_never_flags_an_event_condition(
    site, feature
):
    before = site.answer(feature)
    site.save(feature, enabled=False)
    answer = site.answer(feature)
    assert answer["n"] == before["n"]
    assert answer["baseline_readiness"] == "Ready"
    assert answer["readiness"] == "Disabled"
    assert answer["active"] is False
    for distribution in answer.get("distributions", {"count": answer}).values():
        assert all(b["flagged"] is None for b in distribution["bins"])


@pytest.mark.parametrize("feature", FEATURES)
def test_49_ct1_34_empty_hour_and_absent_camera_are_distinct_from_zero_observations(
    site, feature
):
    empty = site.answer(feature, hour=DATA["empty_hour"])
    assert empty["n"] == 0
    assert empty["readiness"] == "Insufficient baseline"
    assert all(
        not d["bins"] for d in empty.get("distributions", {"count": empty}).values()
    )
    zeros = site.answer(feature, hour=DATA["zero_hour"])
    assert zeros["n"] > 0
    response = site.get(feature, camera=DATA["other_camera"])
    assert response.status_code == 404
    assert response.json()["error"] == "baseline_not_found"
    assert site.answer(feature)["hour"] == DATA["hour"]


@pytest.mark.parametrize("feature", FEATURES)
@pytest.mark.parametrize("hour", DATA["invalid_hours"])
def test_49_ct1_35_invalid_hours_use_baseline_validation_errors(site, feature, hour):
    response = site.get(feature, hour=hour)
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "hour"


@pytest.mark.parametrize("minimum", DATA["scatter"]["invalid_minimums"])
def test_49_ct1_36_invalid_scatter_selection_is_rejected(site, minimum):
    response = site.get("sudden_scatter", n_min_scatter=minimum)
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "n_min_scatter"


@pytest.mark.parametrize("feature", FEATURES)
def test_49_ct1_37_unknown_camera_and_unreadable_copy_errors(site, feature):
    response = site.get(feature, camera=DATA["unknown_camera"])
    assert response.status_code == 404
    assert response.json()["error"] == "unknown_camera"
    filename = "frame.json" if feature == "sudden_scatter" else "baseline.json"
    (site.path(feature) / filename).write_text(DATA["corrupt_copy"])
    response = site.get(feature)
    assert response.status_code == 503
    assert response.json()["error"] == "baseline_unavailable"


def test_49_ct1_38_obstruction_unhealthy_input_and_changed_window_are_unavailable(site):
    path = site.path("camera_obstruction") / "baseline.json"
    value = json.loads(path.read_text())
    value["input_readiness"] = DATA["unhealthy_input"]
    path.write_text(json.dumps(value))
    answer = site.answer("camera_obstruction")
    assert answer["readiness"] == "Data unavailable"
    assert not answer["active"]
    site.save("camera_obstruction", window_seconds=value["window_seconds"] + 10)
    answer = site.answer("camera_obstruction")
    assert answer["readiness"] == "Incompatible baseline"
    assert answer["condition"]["value"] is None


def test_49_ct1_39_scatter_torn_copy_is_a_retrieval_failure(site):
    (site.path("sudden_scatter") / "frame.manifest.json").unlink()
    response = site.get("sudden_scatter")
    assert response.status_code == 503
    assert response.json()["error"] == "baseline_unavailable"


def test_49_ct1_40_scatter_malformed_frequencies_are_not_an_empty_distribution(site):
    folder = site.path("sudden_scatter")
    path = folder / "frame.json"
    value = json.loads(path.read_text())
    value["speed_buckets"][0]["counts"] = DATA["corrupt_scatter_counts"]
    path.write_text(json.dumps(value))
    manifest_path = folder / "frame.manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["baseline_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    response = site.get("sudden_scatter")
    assert response.status_code == 503
    assert response.json()["error"] == "baseline_unavailable"


@pytest.mark.parametrize(
    "feature,reader",
    [
        ("sudden_scatter", "read_scatter_copy"),
        ("overcrowding", "read_overcrowding_copy"),
        ("camera_obstruction", "read_obstruction_copy"),
    ],
)
def test_49_ct1_41_retrieval_failure_never_looks_like_zero_samples(
    site, monkeypatch, feature, reader
):
    def unavailable(*args):
        raise PermissionError("fictional unreadable baseline")

    monkeypatch.setattr(api_module, reader, unavailable)
    response = site.get(feature)
    assert response.status_code == 503
    assert response.json() == {
        "error": "baseline_unavailable",
        "camera_id": DATA["camera_id"],
        "feature": feature,
    }


def test_49_ct1_42_populated_cameras_stay_isolated(site):
    before = site.answer("overcrowding")
    site.write(
        "overcrowding",
        {
            "camera_id": DATA["other_camera"],
            "baseline_id": "fictional-other-camera",
            "timezone": DATA["timezone"],
            "hours": DATA["other_camera_hours"],
        },
        camera=DATA["other_camera"],
    )
    other = site.answer("overcrowding", camera=DATA["other_camera"])
    assert other["threshold"] != before["threshold"]
    assert other["baseline_id"] != before["baseline_id"]
    assert site.answer("overcrowding") == before


def test_49_ct1_43_obstruction_sample_minimum_is_inclusive(site):
    answer = site.answer("camera_obstruction")
    site.save("camera_obstruction", n_min_baseline=answer["n"])
    assert site.answer("camera_obstruction")["active"]
    site.save("camera_obstruction", n_min_baseline=answer["n"] + 1)
    answer = site.answer("camera_obstruction")
    assert answer["readiness"] == "Insufficient baseline"
    assert answer["condition"]["value"] is None


@pytest.mark.parametrize("scenario", DATA["obstruction_window_scenarios"])
def test_49_ct1_44_obstruction_frequencies_exclude_incomplete_and_unhealthy_windows(
    site, scenario
):
    from tests.python.level1.ct5.test_ct5_obstruction_baseline import (
        Harness,
        case,
        timeline,
    )

    # Reuse the detector's frame fixtures, including gaps and rejected frames.
    harness = Harness(scenario).run(timeline(scenario))
    copy = harness.copy(DATA["camera_id"])
    site.write("camera_obstruction", copy)
    healthy = [n for n in case(scenario)["cameras"]["1"] if isinstance(n, int)]
    returned = []
    for hour, n in enumerate(copy["sample_counts"]):
        if n:
            answer = site.answer("camera_obstruction", hour=hour)
            assert answer["n"] == n
            returned.extend(
                b["tracks"] for b in answer["bins"] for _ in range(b["count"])
            )
    assert sorted(returned) == sorted(healthy)


@pytest.mark.parametrize("feature", ("sudden_scatter", "overcrowding"))
def test_49_ct1_45_changed_sample_definition_keeps_chart_but_disables_conditions(
    site, feature
):
    before = site.answer(feature)
    site.save(feature, timezone="UTC")
    after = site.answer(feature)
    assert after["n"] == before["n"]
    assert after["timezone"] == before["timezone"]
    assert after["readiness"] == "Incompatible baseline"
    assert not after["active"]


@pytest.mark.parametrize("feature", FEATURES)
def test_49_ct1_46_missing_defaults_are_a_retrieval_failure_with_existing_baseline(
    site, monkeypatch, tmp_path, feature
):
    before = site.answer(feature)
    defaults = tmp_path / "missing-defaults"
    defaults.mkdir()
    monkeypatch.setenv("DEFAULTS_DIR", str(defaults))
    response = site.get(feature)
    assert response.status_code == 503, response.text
    assert response.json() == {
        "error": "baseline_unavailable",
        "camera_id": before["camera_id"],
        "feature": feature,
    }


def test_49_ct1_47_legacy_scatter_state_exports_and_resumes_without_fabricated_speed_samples(
    site,
):
    state = copy.deepcopy(DATA["legacy_scatter_state"])
    original = copy.deepcopy(state)
    adapter = SuddenScatter()
    adapter.restore_state(state)

    # Publishing the old committed state must not prevent a new checkpoint.
    assert adapter.export_state() == original
    folder = site.path("sudden_scatter")
    published = json.loads((folder / "frame.json").read_text())
    assert published["buckets"] == original["baselines"][0]["buckets"]
    assert "speed_buckets" not in published
    response = site.get("sudden_scatter")
    assert response.status_code == 503, response.text
    assert response.json()["error"] == "baseline_unavailable"

    # Existing sample-definition handling starts the new baseline on input.
    candidate = copy.deepcopy(DATA["post_upgrade_candidate"])
    assert adapter.judge_candidate(candidate, site.settings["sudden_scatter"]) == []
    committed = adapter.export_state()
    assert (
        committed["baselines"][0]["baseline_id"]
        != original["baselines"][0]["baseline_id"]
    )
    assert state == original
    adapter.export_state()
    answer = site.answer("sudden_scatter")
    assert answer["n"] == 1
    assert answer["readiness"] == "Insufficient baseline"
    for distribution in answer["distributions"].values():
        assert distribution["sample_count"] == 1
        assert distribution["bins"][0]["value"] == 0

    restarted = SuddenScatter()
    restarted.restore_state(committed)
    restarted.export_state()
    assert site.answer("sudden_scatter") == answer
