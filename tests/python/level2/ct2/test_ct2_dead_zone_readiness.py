"""#1077 (FR-290, #980): Dead Zone readiness, suppression and its entry in
GET /cameras/{camera_id}/baselines (test issue #1085). 47-CT2-132 to
47-CT2-138.

Approved test contract (ADR 0021 decision 6 and runtime contract 5, data
model 02 section 2.10):

    company1.derivation.frame_detectors.dead_zone
        NAME, EVENT_FILES and create(), the frame adapter contract of #832
        (docs/deployment/README.md). Its settings are DEFAULTS_DIR's
        dead_zone.json (#1075). It writes a copy of its baseline for readers
        under <BASELINE_DIR>/<camera_id>/dead_zone/ and never reads it back.
        The copy's file names and format are not pinned.
    GET /cameras/{camera_id}/baselines
        lists one entry with feature "dead_zone" while that copy exists:
        baseline_id, n (observed dates before the current local date, for the
        current local hour), n_min (min_observed_dates) and active (n >=
        n_min). Other section 2.10 fields may be present. The current time is
        datetime.now of company1.api.app, as for Gathering's entry (#887).

The frames go through CT1's frame-detector runtime (#832) with its Detectors
harness, written as the frame.v1 messages capture stores. Camera 1 gets 6
fully covered, unflagged dates of local hour 3, so a Human sighting on the
seventh date is one FR-291 (#1078) would alert on without FR-290. That 7
prior dates allow the event is #1078's test; here 7 dates are ready. Two
steps after the frames let the committed state's copy be written, as for
Gathering (#877). A missing adapter raises MissingDeadZoneReadiness.

Since #1181 (test issue for it, FR-294) a camera publishes Dead Zone events
only with a saved enabled: true. The Harness, which the readiness, gaps,
publish and restart tests share, therefore gives cameras 1 and 2 that saved
setting in its RULES_DIR, copied from tests/data in ConfigurationStore's
format, so their event assertions hold before and after #1181. Its defaults
file takes the real defaults' enabled entry once there is one.
"""

import importlib
import importlib.util
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_dead_zone import at, detection, record
from tests.python.level2.ct1.test_ct1_frame_detectors import Detectors
from tests.python.level2.ct2.test_ct2_overcrowding_publish import raw_line

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")
from fastapi.testclient import TestClient  # noqa: E402

from company1.api import app as api_module  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
CASE = json.loads(
    (ROOT / "tests/data/samples_data/ct2/dead_zone/readiness.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/dead-zone-readiness.json").read_text()
)
CT3_BASELINES = ROOT / "tests/data/samples_data/ct3/baselines/1"
ENABLED_RULES = ROOT / "tests/data/samples_data/ct2/dead_zone/rules"
REAL_DEFAULTS = ROOT / "config/defaults/dead_zone.json"
MODULE = "company1.derivation.frame_detectors.dead_zone"
FEATURE = "dead_zone"
CAMERA = CASE["camera_id"]
pytestmark = pytest.mark.issue(1077)


class MissingDeadZoneReadiness(AssertionError):
    """The #1077 frame adapter, which writes the copy, is not implemented."""


def adapter():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingDeadZoneReadiness(f"#1077 requires {MODULE}")
    return importlib.import_module(MODULE)


class Frozen(datetime):
    current = None

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz) if tz else cls.current.replace(tzinfo=None)


def lines(part):
    """The part's frame.v1 lines in frame_time order."""
    planned = {}  # moment -> (detections, ended)
    for step in CASE["parts"][part]:
        if "stream" in step:
            stream = step["stream"]
            moment, until = at(stream["from"]), at(stream["until"])
            while moment < until:
                planned.setdefault(moment, ([], []))
                moment += timedelta(seconds=stream["every"])
        else:
            found = [detection(*pair) for pair in step.get("detections", [])]
            planned[at(step["at"])] = (found, step.get("ended", []))
    return [
        raw_line(record(CAMERA, moment, found, ended, number))
        for number, (moment, (found, ended)) in enumerate(sorted(planned.items()), 1)
    ]


class Harness:
    """Camera 1's frames through the runtime, and the route on the same data."""

    runtime_harness = Detectors  # #834's Recovery for the restart tests (#1082)

    def __init__(self, tmp_path, monkeypatch):
        self.module = adapter()
        self.root = tmp_path
        self.baselines = tmp_path / "baselines"
        for name, folder in (
            ("BASELINE_DIR", "baselines"),
            ("DERIVED_DIR", "derived"),
            ("DETECTOR_CONFIG_DIR", "statistics"),
        ):
            monkeypatch.setenv(name, str(tmp_path / folder))
        self.detectors = self.runtime_harness(tmp_path, monkeypatch, [], cameras=(1, 2))
        # events on for cameras 1 and 2, as a saved enabled: true (#1181)
        shutil.copytree(ENABLED_RULES, self.detectors.store.dir, dirs_exist_ok=True)
        self.set_timezone(CASE["settings"]["timezone"])
        monkeypatch.setenv(
            "CAMERA_CONFIG",
            ",".join(
                str(ROOT / f"tests/data/samples_data/ct1/frame_rules/camera_{n}.json")
                for n in (1, 2)
            ),
        )
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        Frozen.current = datetime.fromisoformat(CASE["now"]["sighting"])
        self.client = TestClient(api_module.create_app(), raise_server_exceptions=False)
        # after create_app, whose route annotations need the real datetime
        monkeypatch.setattr(api_module, "datetime", Frozen)
        self.events = []
        self.path = None

    def set_timezone(self, timezone):
        settings = CASE["settings"] | {"timezone": timezone}
        defaults = {"settings": {k: {"default": v} for k, v in settings.items()}}
        real = json.loads(REAL_DEFAULTS.read_text())["settings"]
        if "enabled" in real:  # #1181's entry, not a detector setting
            defaults["settings"]["enabled"] = real["enabled"]
        path = self.root / "defaults" / f"{FEATURE}.json"
        path.write_text(json.dumps(defaults, indent=2) + "\n")

    def feed(self, *parts):
        """Append the parts to camera 1's frame file, then step twice."""
        for part in parts:
            found = lines(part)
            if self.path is None:
                first = json.loads(found[0])["params"]["data"]["timestamp"]
                self.path = self.detectors.frames / str(CAMERA) / frame_name(at(first))
                self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a") as sink:
                sink.write("".join(line + "\n" for line in found))
        if self.detectors.runtime is None:
            self.detectors.start()
            assert self.module.NAME in self.detectors.runtime.adapters
        for _ in range(2):
            self.events += self.detectors.runtime.step()[self.module.NAME]

    def forget(self, camera_id):
        """Remove the camera's saved Dead Zone setting (#1181)."""
        (self.detectors.store.dir / str(camera_id) / f"{FEATURE}.json").unlink()

    def restart(self):
        self.detectors.start()
        assert self.module.NAME in self.detectors.runtime.adapters

    def status(self, camera=CAMERA, now=None):
        if now is not None:
            Frozen.current = datetime.fromisoformat(CASE["now"][now])
        response = self.client.get(f"/cameras/{camera}/baselines")
        assert response.status_code == 200, response.text
        return response.json()

    def entries(self, camera=CAMERA, now=None):
        found = self.status(camera, now)["baselines"]
        return [e for e in found if e["feature"] == FEATURE]

    def entry(self, now):
        found = self.entries(now=now)
        assert len(found) == 1, found
        wanted = EXPECTED[now]
        assert {key: found[0].get(key) for key in wanted} == wanted, now
        assert found[0].get("baseline_id"), found[0]
        return found[0]

    def published(self):
        """Lines in the adapter's own event files."""
        folder = self.detectors.out / "micro_event"
        return [
            line
            for name in self.module.EVENT_FILES
            if (folder / name).exists()
            for line in (folder / name).read_text().splitlines()
        ]

    def copy_files(self):
        folder = self.baselines / str(CAMERA) / FEATURE
        return sorted(p for p in folder.rglob("*") if p.is_file())


@pytest.fixture
def harness(tmp_path, monkeypatch):
    subject = Harness(tmp_path, monkeypatch)
    yield subject
    subject.client.close()


def files(directory):
    return {
        str(path): path.read_bytes() for path in directory.rglob("*") if path.is_file()
    }


def test_47_ct2_132_six_prior_dates_suppress_and_report_not_ready(harness):
    harness.feed("six_dates", "sighting")

    harness.entry("sighting")
    assert harness.events == []
    assert harness.published() == []


def test_47_ct2_133_seven_prior_dates_report_ready(harness):
    harness.feed("six_dates", "sighting")
    before = harness.entry("sighting")["baseline_id"]
    harness.feed("seventh_date")

    assert harness.entry("seventh_date")["baseline_id"] == before


def test_47_ct2_134_n_follows_the_current_local_hour(harness):
    harness.feed("six_dates", "sighting", "seventh_date")
    ready = harness.entry("seventh_date")

    assert harness.entry("next_hour")["baseline_id"] == ready["baseline_id"]
    assert harness.entry("seventh_date") == ready


def test_47_ct2_135_time_zone_change_starts_a_new_baseline(harness):
    harness.feed("six_dates", "sighting", "seventh_date")
    old = harness.entry("seventh_date")["baseline_id"]
    harness.set_timezone(CASE["changed_timezone"])
    harness.restart()
    harness.feed("after_timezone_change")

    assert harness.entry("after_timezone_change")["baseline_id"] != old


def test_47_ct2_136_camera_without_copy_has_no_entry(harness):
    assert harness.entries(now="sighting") == []
    harness.feed("six_dates", "sighting")

    assert harness.entries(camera=CASE["without_copy"]) == []
    assert not (harness.baselines / str(CASE["without_copy"]) / FEATURE).exists()
    harness.entry("sighting")


def test_47_ct2_137_detector_writes_the_copy_and_never_reads_it(harness):
    harness.feed("six_dates", "sighting", "seventh_date")
    ready = harness.entry("seventh_date")
    copies = harness.copy_files()
    assert copies, f"#1077 requires a copy under {FEATURE}/"
    for path in copies:
        path.write_text("{")
    harness.restart()
    harness.feed("after_restart")

    assert all(path.read_text() != "{" for path in harness.copy_files())
    assert harness.entry("seventh_date")["baseline_id"] == ready["baseline_id"]


def test_47_ct2_138_other_entries_and_errors_unchanged(harness, monkeypatch):
    # Only Dead Zone may learn while checking that the other entries stay unchanged.
    runtime = importlib.import_module("company1.derivation.frame_rules")
    iter_modules = runtime.pkgutil.iter_modules
    monkeypatch.setattr(
        runtime,
        "pkgutil",
        SimpleNamespace(
            iter_modules=lambda paths: (
                module for module in iter_modules(paths) if module.name == FEATURE
            )
        ),
    )
    shutil.copytree(CT3_BASELINES, harness.baselines / str(CAMERA))
    without = harness.status(now="seventh_date")
    unknown = harness.client.get(f"/cameras/{CASE['unknown_camera']}/baselines")
    assert unknown.status_code == 404
    harness.feed("six_dates", "sighting", "seventh_date")
    assert set(harness.detectors.runtime.adapters) == {FEATURE}
    before = {name: files(harness.root / name) for name in ("baselines", "derived")}

    found = harness.status(now="seventh_date")
    others = [e for e in found["baselines"] if e["feature"] != FEATURE]
    assert others == without["baselines"]
    assert {k: v for k, v in found.items() if k != "baselines"} == {
        k: v for k, v in without.items() if k != "baselines"
    }
    harness.entry("seventh_date")
    again = harness.client.get(f"/cameras/{CASE['unknown_camera']}/baselines")
    assert (again.status_code, again.json()) == (404, unknown.json())
    after = {name: files(harness.root / name) for name in before}
    assert after == before, "the status GET wrote detector state or copies"
