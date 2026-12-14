"""#1284 (FR-184, FR-289 to FR-291, FR-296): Dead Zone's hourly baseline as
chart data (test issue #1313). 49-CT2-20 to 49-CT2-27.

Test contract, derived from #1284 and the Overcrowding distribution route
(#1229). The developer of #1284 may revise it:

    GET /cameras/{camera_id}/baselines/dead_zone/distribution
        reads <BASELINE_DIR>/<camera_id>/dead_zone/baseline.json with
        read_baseline_copy and answers 200 with camera_id, baseline_id,
        timezone (the copy's), reference_date (today in that timezone,
        YYYY-MM-DD), current_hour (0 to 23 in that timezone),
        min_observed_dates and max_presence_share (the defaults of
        config/defaults/dead_zone.json), detector_enabled (the camera's saved
        dead_zone rule, false without one) and hours: 24 entries, hour 0 to
        23, each {hour, observed_dates, presence_dates, presence_share,
        readiness, qualifies}.
        observed_dates and presence_dates count the observed date-hours
        strictly before reference_date, as observed_prior_dates and
        presence_share of company1.statistics.dead_zone. presence_share is
        presence_dates / observed_dates, null without observed dates.
        readiness is "missing" without observed dates, "insufficient" below
        min_observed_dates and "ready" otherwise. qualifies is true only when
        ready and presence_share <= max_presence_share.
        404 {"error": "unknown_camera"} for an unlisted camera, 404
        {"error": "baseline_not_found"} without a copy, 503
        {"error": "baseline_unavailable"} for an unreadable or malformed copy.
        It writes no file. The current time is datetime.now of
        company1.api.app, as for the other baseline routes.

The copies are written straight from
tests/data/samples_data/ct2/dead-zone-chart/copies.json; the expected
answers are hand-worked in tests/data/expected_results/ct2/dead-zone-chart.json.
"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api import app as api_module  # noqa: E402
from company1.statistics.dead_zone import observed_prior_dates  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CASES = json.loads(
    (ROOT / "tests/data/samples_data/ct2/dead-zone-chart/copies.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-chart.json").read_text()
)
DEFAULTS = json.loads((ROOT / "config/defaults/dead_zone.json").read_text())
CAMERAS = ROOT / "tests/data/samples_data/ct3/cameras"
URL = "/cameras/{}/baselines/dead_zone/distribution"
HOUR_FIELDS = {
    "hour",
    "observed_dates",
    "presence_dates",
    "presence_share",
    "readiness",
    "qualifies",
}

pytestmark = pytest.mark.issue(1284)


class Frozen(datetime):
    current = datetime.fromisoformat(CASES["now"])

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz) if tz else cls.current.replace(tzinfo=None)


def date_hours(spec):
    """A copy's date_hours from copies.json's compact form."""
    coverage = CASES["full_coverage"]
    rows = []
    for entry in spec["hours"]:
        last = entry.get("last")
        last = (
            date.fromisoformat(last)
            if last
            else date.fromisoformat(spec["reference_date"]) - timedelta(days=1)
        )
        for back in range(entry["observed"]):
            rows.append(
                {
                    "date": (last - timedelta(days=back)).isoformat(),
                    "hour": entry["hour"],
                    "human": back < entry["human"],
                    "coverage": coverage,
                    "observed": True,
                }
            )
        rows.extend(entry.get("extra", []))
    return sorted(rows, key=lambda row: (row["date"], row["hour"]))


def copy_of(camera):
    spec = CASES["copies"][str(camera)]
    return {
        "camera_id": spec["camera_id"],
        "baseline_id": spec["baseline_id"],
        "timezone": spec["timezone"],
        "date_hours": date_hours(spec),
    }


class Site:
    def __init__(self, tmp_path, monkeypatch):
        self.baselines = tmp_path / "baselines"
        self.rules = tmp_path / "rules"
        monkeypatch.setenv("BASELINE_DIR", str(self.baselines))
        monkeypatch.setenv("RULES_DIR", str(self.rules))
        monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
        monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
        monkeypatch.setenv(
            "CAMERA_CONFIG",
            f"{CAMERAS / 'camera_1.json'},{CAMERAS / 'camera_2.json'}",
        )
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        Frozen.current = datetime.fromisoformat(CASES["now"])
        self.client = TestClient(api_module.create_app(), raise_server_exceptions=False)
        # after create_app, whose route annotations name datetime
        monkeypatch.setattr(api_module, "datetime", Frozen)

    def path(self, camera):
        return self.baselines / str(camera) / "dead_zone" / "baseline.json"

    def write(self, camera, body=None):
        path = self.path(camera)
        path.parent.mkdir(parents=True, exist_ok=True)
        if body is None:
            body = json.dumps(copy_of(camera))
        path.write_text(body, encoding="utf-8")

    def get(self, camera):
        return self.client.get(URL.format(camera))

    def answer(self, camera):
        response = self.get(camera)
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def site(tmp_path, monkeypatch):
    subject = Site(tmp_path, monkeypatch)
    subject.write(1)
    yield subject
    subject.client.close()


def hour_entry(answer, hour):
    hours = answer["hours"]
    assert [entry["hour"] for entry in hours] == list(range(24))
    return hours[hour]


def check_hour(entry, wanted):
    for key, value in wanted.items():
        assert entry[key] == value, (entry["hour"], key, entry)
    observed, present = wanted["observed_dates"], wanted["presence_dates"]
    if observed:
        assert entry["presence_share"] == pytest.approx(present / observed)
    else:
        assert entry["presence_share"] is None, entry


def check_answer(answer, wanted):
    assert answer["reference_date"] == wanted["reference_date"]
    assert answer["current_hour"] == wanted["current_hour"]
    for hour in range(24):
        expected = wanted["hours"].get(str(hour), EXPECTED["missing"])
        check_hour(hour_entry(answer, hour), expected)


def files(folder):
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def test_49_ct2_20_chart_has_24_hours_context_and_defaults_settings(site):
    answer = site.answer(1)
    spec = CASES["copies"]["1"]
    settings = DEFAULTS["settings"]

    assert answer["camera_id"] == 1
    assert answer["baseline_id"] == spec["baseline_id"]
    assert answer["timezone"] == spec["timezone"]
    assert answer["min_observed_dates"] == settings["min_observed_dates"]["default"]
    assert answer["max_presence_share"] == settings["max_presence_share"]["default"]
    assert answer["min_observed_dates"] == EXPECTED["min_observed_dates"]
    assert answer["max_presence_share"] == EXPECTED["max_presence_share"]
    assert len(answer["hours"]) == 24
    rows = copy_of(1)["date_hours"]
    for entry in answer["hours"]:
        assert HOUR_FIELDS <= set(entry), entry
        # the detector's own count, on the copy it reads
        assert entry["observed_dates"] == observed_prior_dates(
            rows, answer["reference_date"], entry["hour"]
        )
    check_answer(answer, EXPECTED["camera_1_at_now"])

    # the status entry of #1077 keeps its contract
    listed = site.client.get("/cameras/1/baselines")
    assert listed.status_code == 200, listed.text
    found = [e for e in listed.json()["baselines"] if e["feature"] == "dead_zone"]
    assert len(found) == 1, found
    assert found[0]["baseline_id"] == spec["baseline_id"]
    assert found[0]["n"] == 7
    assert found[0]["n_min"] == 7
    assert found[0]["active"] is True


def test_49_ct2_21_six_observed_dates_insufficient_seven_ready(site):
    answer = site.answer(1)
    hours = EXPECTED["camera_1_at_now"]["hours"]

    six, seven = hour_entry(answer, 1), hour_entry(answer, 2)
    check_hour(six, hours["1"])
    check_hour(seven, hours["2"])
    assert six["readiness"] == "insufficient"
    assert six["observed_dates"] < answer["min_observed_dates"]
    assert six["qualifies"] is False
    assert seven["readiness"] == "ready"


def test_49_ct2_22_seven_dates_without_presence_qualify_at_zero(site):
    answer = site.answer(1)

    entry = hour_entry(answer, 2)
    assert entry["presence_dates"] == 0
    assert entry["presence_share"] == 0
    assert entry["presence_share"] is not None
    assert entry["readiness"] == "ready"
    assert entry["qualifies"] is True


def test_49_ct2_23_one_in_20_qualifies_one_in_19_does_not(site):
    answer = site.answer(1)
    hours = EXPECTED["camera_1_at_now"]["hours"]

    twenty, nineteen = hour_entry(answer, 3), hour_entry(answer, 4)
    check_hour(twenty, hours["3"])
    check_hour(nineteen, hours["4"])
    # inclusive: 1/20 is exactly the 5 % maximum
    assert twenty["presence_share"] == pytest.approx(answer["max_presence_share"])
    assert twenty["qualifies"] is True
    assert nineteen["presence_share"] > answer["max_presence_share"]
    assert nineteen["qualifies"] is False
    # ready but above the maximum
    check_hour(hour_entry(answer, 6), hours["6"])


def test_49_ct2_24_current_date_and_unobserved_rows_excluded_missing_is_not_zero(site):
    answer = site.answer(1)
    hours = EXPECTED["camera_1_at_now"]["hours"]

    # a Human row on the reference date does not count
    check_hour(hour_entry(answer, 0), hours["0"])
    # unobserved and incomplete prior rows do not count
    check_hour(hour_entry(answer, 5), hours["5"])
    # only unobserved rows, or no rows at all: missing history, never 0 %
    for hour in [7, *range(8, 24)]:
        entry = hour_entry(answer, hour)
        assert entry["readiness"] == "missing", entry
        assert entry["presence_share"] is None, entry
        assert entry["qualifies"] is False, entry


def test_49_ct2_25_reference_date_follows_the_baseline_timezone(site):
    site.write(2)

    # 23:30 UTC: 7 December in Stockholm, still 6 December in UTC
    first = site.answer(1)
    assert first["reference_date"] == "2026-12-07"
    second = site.answer(2)
    assert second["timezone"] == CASES["copies"]["2"]["timezone"]
    assert second["baseline_id"] == CASES["copies"]["2"]["baseline_id"]
    check_answer(second, EXPECTED["camera_2_at_now"])

    # one hour later the UTC date has turned and the seventh date counts
    Frozen.current = datetime.fromisoformat(CASES["next_day_now"])
    check_answer(site.answer(2), EXPECTED["camera_2_at_next_day_now"])


def test_49_ct2_26_disabled_publication_still_answers_and_get_writes_nothing(site):
    before = files(site.baselines)

    off = site.answer(1)
    assert off["detector_enabled"] is False
    check_answer(off, EXPECTED["camera_1_at_now"])
    assert files(site.baselines) == before
    assert not any(path.is_file() for path in site.rules.rglob("*"))

    saved = site.client.put("/cameras/1/rules/dead_zone", json={"enabled": True})
    assert saved.status_code == 200, saved.text
    rules = files(site.rules)
    on = site.answer(1)
    assert on["detector_enabled"] is True
    assert on["hours"] == off["hours"]
    assert files(site.baselines) == before
    assert files(site.rules) == rules


@pytest.mark.parametrize(
    "body",
    [
        "not a baseline copy\n",
        json.dumps({"camera_id": 1, "baseline_id": "x", "timezone": "UTC"}),
        json.dumps(copy_of(2)),
    ],
    ids=["unreadable", "without_date_hours", "another_cameras_copy"],
)
def test_49_ct2_27_missing_unreadable_and_unknown_camera_are_errors(site, body):
    unknown = site.get(99)
    assert unknown.status_code == 404, unknown.text
    assert unknown.json()["error"] == "unknown_camera"

    missing = site.get(2)
    assert missing.status_code == 404, missing.text
    assert missing.json()["error"] == "baseline_not_found"

    site.write(1, body)
    broken = site.get(1)
    assert broken.status_code == 503, broken.text
    assert broken.json()["error"] == "baseline_unavailable"
    assert "hours" not in broken.json()
