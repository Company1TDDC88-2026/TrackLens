"""#1229, FR-184, FR-084, FR-255 to FR-257: Overcrowding's baseline copy,
status and distribution (test issue #1230). 48-CT2-41 to 48-CT2-46.

The frames go through CT1's frame-detector runtime with the real overcrowding
adapter (#848), with #847's Restarts harness, which sets BASELINE_DIR. The
runtime commits the adapter's export_state() at every step, also without new
frames, so each batch is stepped twice: the copy is then written from
committed state however the adapter times it. The copy's file layout is the
adapter's own (data model 02), so the tests read it through the API, as the
operator does, and only check that it is under
<BASELINE_DIR>/<camera_id>/overcrowding/.

The API answers, agreed for #1229 as Gathering's (#887):
- GET /cameras/{id}/baselines: one entry with feature "overcrowding" for the
  current local hour in the baseline's timezone, read with company1.api.app's
  datetime: baseline_id, source "learned", timezone, hour, n (that hour's
  samples), n_min (min_samples of config/defaults/overcrowding.json), active
  (n >= n_min), counts_by_hour (24 sample counts) and built_at (the
  frame_time of the last sample). No entry without a readable copy.
- GET /cameras/{id}/baselines/overcrowding/distribution?hour=: hour, n,
  n_min, active, percentile (the defaults file's), threshold and bins, one
  per people count from 0 to the hour's largest: {"people", "count",
  "flagged"}, as Gathering's {"size", "count", "flagged"}. A bin is flagged
  when its people count is strictly above threshold (FR-257); while not
  active, threshold and every flagged are null. There is no preview
  parameter. 422 {"errors": [...]}, 404 baseline_not_found and
  unknown_camera.

threshold is checked against company1.statistics.overcrowding.threshold, the
detector's own function, and the answers against a hand-worked golden file.
Frames: tests/data/samples_data/ct2/overcrowding-baseline/cases.json.
Expected: tests/data/expected_results/ct2/overcrowding-baseline-chart.json.
Today no copy is written and the generic distribution route answers 404
unknown_feature, so every test fails.
"""

import json
from collections import Counter
from datetime import datetime, timedelta

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_overcrowding import (
    ROOT,
    SAMPLES,
    detection,
    generated,
    record,
)
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line
from tests.python.level2.ct2.test_ct2_overcrowding_restart import (
    NAME,
    Restarts,
)

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api import app as api_module  # noqa: E402
from company1.statistics.overcrowding import threshold  # noqa: E402

CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct2/overcrowding-baseline/cases.json").read_text()
)
EXPECTED = json.loads(
    (
        ROOT / "tests/data/expected_results/ct2/overcrowding-baseline-chart.json"
    ).read_text()
)
DEFAULTS = json.loads((ROOT / "config/defaults/overcrowding.json").read_text())
CAMERA = CASE["camera_id"]
HOUR = CASE["hour"]
FRAME_RULES = ROOT / "tests/data/samples_data/ct1/frame_rules"
DISTRIBUTION_FIELDS = {"hour", "n", "n_min", "active", "percentile", "threshold"}


class Frozen(datetime):
    current = datetime.fromisoformat(CASE["now"])

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz) if tz else cls.current.replace(tzinfo=None)


def records(batch, first_line):
    """A batch's frame records: one every 10 s from each part's start, with
    that many Human detections."""
    found, line = [], first_line
    box = SAMPLES["boxes"]["generated"]
    for part in batch:
        start = datetime.fromisoformat(part["start"])
        for index, count in enumerate(part["counts"]):
            at = start + timedelta(seconds=10 * index)
            people = [
                detection(generated(CAMERA, i), "Human", box) for i in range(count)
            ]
            found.append(record(CAMERA, at, people, [], line))
            line += 1
    return found


class Site(Restarts):
    """The runtime with the real overcrowding adapter on camera 1, and an API
    client on the same folders, camera 2 listed without frames."""

    def __init__(self, tmp_path, monkeypatch):
        super().__init__(tmp_path, monkeypatch)
        self.monkeypatch = monkeypatch
        self.lines = 1
        self.client = None
        monkeypatch.setenv(
            "CAMERA_CONFIG",
            ",".join(str(FRAME_RULES / f"camera_{n}.json") for n in (1, 2)),
        )
        monkeypatch.setenv("DERIVED_DIR", str(self.out))
        monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
        monkeypatch.delenv("CORS_ORIGINS", raising=False)

    def feed(self, name, take=None):
        """Write a batch as one buffer file and commit it twice."""
        found = records(CASE["batches"][name], self.lines)
        if take is not None:
            # the first part, then take samples of the counts part, closed
            earlier, counts, closer = CASE["batches"][name]
            parts = [earlier, {**counts, "counts": counts["counts"][:take]}]
            end = datetime.fromisoformat(counts["start"]) + timedelta(seconds=10 * take)
            parts.append({**closer, "start": end.strftime("%Y-%m-%dT%H:%M:%S.%fZ")})
            found = records(parts, self.lines)
        self.lines += len(found)
        first = datetime.fromisoformat(found[0]["frame_time"])
        path = self.frames / str(CAMERA) / frame_name(first)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(raw_line(r) + "\n" for r in found))
        self.step()
        self.step()

    def api(self):
        if self.client is None:
            Frozen.current = datetime.fromisoformat(CASE["now"])
            self.client = TestClient(
                api_module.create_app(), raise_server_exceptions=False
            )
            # after create_app, whose route annotations name datetime
            self.monkeypatch.setattr(api_module, "datetime", Frozen)
        return self.client

    def entries(self, camera=CAMERA):
        response = self.api().get(f"/cameras/{camera}/baselines")
        assert response.status_code == 200, response.text
        found = response.json()["baselines"]
        return [entry for entry in found if entry["feature"] == "overcrowding"]

    def entry(self):
        found = self.entries()
        assert len(found) == 1, f"one overcrowding status entry, not {found}"
        return found[0]

    def distribution(self, query, camera=CAMERA):
        return self.api().get(
            f"/cameras/{camera}/baselines/overcrowding/distribution?{query}"
        )

    def answer(self, hour):
        response = self.distribution(f"hour={hour}")
        assert response.status_code == 200, response.text
        return response.json()

    def copy_folder(self, camera=CAMERA):
        return self.baselines / str(camera) / NAME

    def close(self):
        if self.client is not None:
            self.client.close()


@pytest.fixture
def site(tmp_path, monkeypatch):
    subject = Site(tmp_path, monkeypatch)
    yield subject
    subject.close()


@pytest.fixture
def learned(site):
    site.feed("learn")
    return site


def files(folder):
    return {
        str(p.relative_to(folder)): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file()
    }


def histogram(answer):
    return {b["people"]: b["count"] for b in answer["bins"] if b["count"]}


def check_copy_files(site):
    folder = site.copy_folder()
    assert folder.is_dir() and any(p.is_file() for p in folder.rglob("*")), (
        f"no Overcrowding baseline copy under {folder}"
    )


@pytest.mark.issue(1229)
def test_48_ct2_41_runtime_publishes_a_copy_per_hour_and_people_count(learned):
    check_copy_files(learned)
    # the detector's own baseline, committed by the runtime
    baseline = learned.adapter().detector.baseline(CAMERA)
    assert set(baseline["hours"]) == {CASE["earlier_hour"], HOUR}

    for hour in (HOUR, CASE["earlier_hour"]):
        answer = learned.answer(hour)
        # samples per people count of that local hour, zeros included (FR-255)
        assert histogram(answer) == {
            int(k): n for k, n in baseline["hours"][hour].items()
        }
        assert answer["n"] == sum(baseline["hours"][hour].values())
        assert [b["people"] for b in answer["bins"]] == list(
            range(max(baseline["hours"][hour]) + 1)
        )
    assert (
        learned.answer(HOUR)["bins"][0]["count"]
        == Counter(CASE["batches"]["learn"][1]["counts"])[0]
    )
    entry = learned.entry()
    assert entry["baseline_id"] == baseline["baseline_id"]


@pytest.mark.issue(1229)
def test_48_ct2_42_the_copy_is_never_read_back(tmp_path, monkeypatch):
    runs = {}
    for label in ("clean", "garbled", "removed"):
        site = Site(tmp_path / label, monkeypatch)
        site.feed("learn")
        check_copy_files(site)
        folder = site.copy_folder()
        for path in folder.rglob("*"):
            if path.is_file() and label == "garbled":
                path.write_bytes(b"not a baseline copy\n")
            elif path.is_file() and label == "removed":
                path.unlink()
        site.start()  # a restart restores the committed state, not the copy
        site.feed("high")
        runs[label] = (site.event_bytes(), site.committed())
        site.close()
    events, state = runs["clean"]
    assert events and len(events.splitlines()) == 1, "no Overcrowding event"
    assert runs["garbled"] == (events, state)
    assert runs["removed"] == (events, state)

    # events off (#1146): the baseline keeps learning and its copy is written
    off = Site(tmp_path / "off", monkeypatch)
    off.store.save(CAMERA, NAME, {"enabled": False})
    off.feed("learn")
    off.feed("high")
    assert off.event_bytes() in (None, b"")
    check_copy_files(off)
    assert off.answer(HOUR)["n"] == runs_learned_samples()
    off.close()


def runs_learned_samples():
    """Hour 10's samples after learn and high: the counts, learn's closer
    and high's first three intervals (its last one stays open)."""
    learn, high = CASE["batches"]["learn"], CASE["batches"]["high"]
    return (
        len(learn[1]["counts"]) + len(learn[2]["counts"]) + len(high[0]["counts"]) - 1
    )


@pytest.mark.issue(1229)
def test_48_ct2_43_baselines_route_has_one_overcrowding_entry_for_the_local_hour(
    learned,
):
    wanted = EXPECTED["status"]
    learned.api()
    before = {name: files(learned.tmp / name) for name in ("baselines", "derived")}

    entry = learned.entry()

    for key in ("feature", "source", "timezone", "n_min", "counts_by_hour"):
        assert entry[key] == wanted[key], key
    assert entry["n_min"] == DEFAULTS["settings"]["min_samples"]["default"]
    # now is 09:30 UTC: the hour is local (10), not UTC (9)
    for key, value in wanted["at_now"].items():
        assert entry[key] == value, key
    baseline = learned.adapter().detector.baseline(CAMERA)
    assert entry["baseline_id"] == baseline["baseline_id"]
    built_at = datetime.fromisoformat(entry["built_at"].replace("Z", "+00:00"))
    assert built_at == datetime.fromisoformat(CASE["last_learned"])
    assert learned.entries(CASE["camera_without_baseline"]) == []

    Frozen.current = datetime.fromisoformat(CASE["earlier_now"])
    earlier = learned.entry()
    for key, value in wanted["at_earlier_now"].items():
        assert earlier[key] == value, key
    after = {name: files(learned.tmp / name) for name in before}
    assert after == before, "the status GET wrote a file"


@pytest.mark.parametrize("samples", CASE["boundary"])
@pytest.mark.issue(1229)
def test_48_ct2_44_readiness_at_the_min_samples_boundary(site, samples):
    site.feed("learn", take=samples)
    minimum = DEFAULTS["settings"]["min_samples"]["default"]

    answer = site.answer(HOUR)
    entry = site.entry()

    assert answer["n"] == entry["n"] == samples
    assert answer["n_min"] == entry["n_min"] == minimum == 30
    ready = samples >= minimum
    assert answer["active"] is entry["active"] is ready
    assert answer["bins"], "the bins are answered also while not active"
    if ready:
        assert isinstance(answer["threshold"], int)
        assert all(isinstance(b["flagged"], bool) for b in answer["bins"])
    else:
        assert answer["threshold"] is None
        assert all(b["flagged"] is None for b in answer["bins"])


@pytest.mark.issue(1229)
def test_48_ct2_45_bins_and_threshold_match_the_detector(learned):
    percentile = DEFAULTS["settings"]["percentile"]["default"]
    entry = learned.entry()

    for hour, wanted in EXPECTED["distribution"].items():
        answer = learned.answer(int(hour))
        assert answer["baseline_id"] == entry["baseline_id"]
        assert {key: answer[key] for key in DISTRIBUTION_FIELDS} == {
            key: wanted[key] for key in DISTRIBUTION_FIELDS
        }
        assert answer["bins"] == wanted["bins"]
        assert answer["percentile"] == percentile == 95

    answer = learned.answer(HOUR)
    computed = threshold(histogram(answer), percentile)
    assert answer["threshold"] == computed
    for b in answer["bins"]:
        # strictly above, so a count equal to the threshold is not flagged
        assert b["flagged"] is (b["people"] > computed), b
    assert any(b["people"] == computed and not b["flagged"] for b in answer["bins"])


@pytest.mark.issue(1229)
def test_48_ct2_46_hour_is_required_and_there_is_no_preview(learned):
    plain = learned.answer(HOUR)
    for case in CASE["invalid_queries"]:
        response = learned.distribution(case["query"])
        assert response.status_code == 422, (case, response.text)
        errors = response.json()["errors"]
        assert any(case["field"] in str(e.get("field")) for e in errors), case

    response = learned.distribution(
        f"hour={HOUR}&percentile={CASE['ignored_percentile']}"
    )
    assert response.status_code == 200, response.text
    assert response.json() == plain

    response = learned.distribution(
        f"hour={HOUR}", camera=CASE["camera_without_baseline"]
    )
    assert response.status_code == 404, response.text
    assert response.json()["error"] == "baseline_not_found"
    response = learned.distribution(f"hour={HOUR}", camera=CASE["unknown_camera"])
    assert response.status_code == 404, response.text
    assert response.json()["error"] == "unknown_camera"
