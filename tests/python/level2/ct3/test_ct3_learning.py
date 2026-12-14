"""Tests for the US-014 learning core, batches 4, 5 and 7: #528 (rebuild loop
and learned baselines), #529 (rebuilds beside scoring), #530 (thin rebuild and
learning off) and #531 (frozen snapshot for evaluations).

US-014 Brief Tests 1, 2, 4, 5, 6, 7 and 8 from "CT3 Brief - US-014 Learning
baseline" (8 Nov), Tests 3, 10, 11 and 14 of batch 5, and Test 9 of batch 7.
While learning is on for a camera, the statistical run rebuilds its direction
and dwell baselines every learning_update_minutes of record time, from every
scored track of the last learning_window_days days.

- 46-235 (Test 1): 200 scored tracks in the window give learned direction and
  dwell baselines holding those 200 tracks, with new ids, and later events
  record the new direction baseline id.
- 46-236 (Test 2): tracks with a statistical event or a rule violation are
  used too.
- 46-237 (Test 4): a track that ended 8 days before the rebuild is left out,
  one that ended 6 days before is used (window 7 days).
- 46-238 (Test 5): a track that started at 03:10 local time adds its duration
  to dwell hour 3 only.
- 46-239 (Test 6): with 30 tracks in the window, the 120-track baseline stays
  in use and the log says the rebuild was insufficient.
- 46-135 (Test 7): learning off, 500 scored tracks leave the baselines
  unchanged. This holds today, so the test has no xfail and guards it.
- 46-136 (Test 8): events published before a rebuild stay in
  long_dwell.statistical.jsonl, unchanged.
- 46-137 (Test 3): 30 flagged tracks in a bin the old baseline never saw are
  counted, so the bin's probability comes from them like any other bin's.
- 46-240 (Test 10): two replays from empty folders give byte-identical
  baselines, manifests and event files.
- 46-241 (Test 11): a rebuild that fails keeps every later track scored with
  the previous baseline. The test makes every baseline builder in company1
  raise, so it does not depend on the learning module's name.
- 46-242 (Test 14): the rebuilt baseline applies from the first record read
  after the rebuild, and current.json (or history.json) records it with that
  record. Whether scoring waits for a rebuild that runs beside it can't be
  timed reliably here; it is a step in Thursday's integration checklist.
- 48-CT1-98 to 101 (#1120, test issue #1171): a camera without a baseline of
  n_min tracks uses each thin rebuild, flags nothing below n_min, reaches n
  61 after the next rebuild (no xfail: this holds today too), shows the thin baseline as not active in the
  routes, and never takes a rebuild with no tracks.
- 46-425 (Test 9): a snapshot labelled eval-2026-11-12 keeps the baselines in
  use by id; after a live rebuild, an evaluation run with that snapshot scores
  only against them and changes nothing under <BASELINE_DIR>/1.

Every scenario starts from camera 1's initial baselines in
tests/data/simulations_data/ct3/learning/baselines (120 tracks at 10 degrees
on 1 Nov, built with the baseline command) and its settings file there, which
are the defaults with learning on (update 60 min, window 7 days, n_min 50).
The records are written by that folder's generate.py. A Head track, which is
not scored, moves record time past the last hourly rebuild; the tests always
look at the newest learned baseline. As ADR 0015 asks, the tests supply the
stored settings and baseline history.

Where learned baselines are written is #528's choice, so the tests find them
by their manifests: every *.manifest.json under <BASELINE_DIR>/1 with
"source": "learned", next to its baseline file; a dwell baseline has
durations. The newest is the one with the latest built_at (record time).
"""

import importlib.util
import json
import runpy
import shutil
import sys
import tracemalloc
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
LEARNING = ROOT / "tests/data/simulations_data/ct3/learning"
CAMERA = ROOT / "tests/data/samples_data/ct3/cameras/camera_1.json"
INITIAL = {
    "direction": json.loads((LEARNING / "baselines/1/direction.json").read_text()),
    "dwell": json.loads(
        (LEARNING / "baselines/1/track_duration_s.hourly.json").read_text()
    ),
}
DIRECTION_EVENTS = "micro_event/wrong_direction.statistical.jsonl"
DWELL_EVENTS = "micro_event/long_dwell.statistical.jsonl"

_spec = importlib.util.spec_from_file_location(
    "learning_data", LEARNING / "generate.py"
)
data = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(data)


def utc(*parts):
    return datetime(*parts, tzinfo=timezone.utc)


@pytest.fixture
def make_camera(monkeypatch, capsys, caplog):
    """make_camera(root, fresh=False): camera 1 under root, with its initial
    baselines and records, or with neither when fresh. Returns an object with add(records), settings(name), run(*extra,
    out=None) and command(*argv), which both return (exit code, log text) and
    point the environment at root first."""

    def make(root, fresh=False):
        # fresh: no baselines and no initial training records (#1120)
        baselines = root / "baselines"
        if fresh:
            (baselines / "1").mkdir(parents=True)
        else:
            shutil.copytree(LEARNING / "baselines", baselines)
        statistics = root / "statistics"
        statistics.mkdir()
        shutil.copyfile(LEARNING / "settings/learning-on.json", statistics / "1.json")
        records = root / "records"
        if not fresh:
            data.write(records, data.initial_training())

        class Camera:
            out = root / "derived"
            folder = baselines / "1"

            def add(self, items):
                data.write(records, items)

            def settings(self, name):
                shutil.copyfile(LEARNING / "settings" / name, statistics / "1.json")

            def run(self, *extra, out=None):
                return self.command(
                    "run",
                    "--records",
                    records,
                    "--out",
                    out or self.out,
                    "--once",
                    *extra,
                )

            def command(self, *argv):
                monkeypatch.setenv("CAMERA_CONFIG", str(CAMERA))
                monkeypatch.setenv("BASELINE_DIR", str(baselines))
                monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(statistics))
                monkeypatch.setenv("RULES_DIR", str(root / "rules"))
                monkeypatch.setattr(sys, "argv", ["statistical", *map(str, argv)])
                caplog.clear()
                code = 0
                try:
                    runpy.run_module("company1.statistics.run", run_name="__main__")
                except SystemExit as exit:
                    code = exit.code if isinstance(exit.code, int) else 1
                return code, capsys.readouterr().err + caplog.text

        return Camera()

    return make


@pytest.fixture
def camera(make_camera, tmp_path):
    return make_camera(tmp_path)


def learned(folder, feature):
    """(baseline, manifest) of the newest learned baseline of a feature."""
    found = []
    for manifest_file in folder.rglob("*.manifest.json"):
        manifest = json.loads(manifest_file.read_text())
        if manifest.get("source") != "learned":
            continue
        name = manifest_file.name.replace(".manifest.json", ".json")
        baseline = json.loads((manifest_file.parent / name).read_text())
        if ("durations" in baseline) == (feature == "dwell"):
            found.append((baseline, manifest))
    assert found, f"no learned {feature} baseline under {folder}"
    return max(found, key=lambda pair: pair[0]["built_at"])


def events(out, name):
    path = out / name
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def ids(records):
    return {item["record_id"] for item in records}


@pytest.mark.issue(528)
def test_46_235_rebuild_learns_every_scored_track_of_the_window(camera):
    window = data.tracks(1001, 200, utc(2026, 11, 9, 9))
    camera.add(window + [data.clock(9001, utc(2026, 11, 9, 15))])
    probe = data.track(9101, utc(2026, 11, 9, 15, 10), heading=190)
    camera.add([probe])

    code, log = camera.run()

    assert code == 0, log
    for feature in ("direction", "dwell"):
        baseline, manifest = learned(camera.folder, feature)
        assert baseline["n"] == 200, feature
        assert set(manifest["record_ids"]) == ids(window), feature
        assert baseline["id"] != INITIAL[feature]["id"], feature
    direction, _ = learned(camera.folder, "direction")
    flagged = [
        event
        for event in events(camera.out, DIRECTION_EVENTS)
        if event["object_track_id"] == probe["payload"]["track_id"]
    ]
    assert flagged, "the probe after the rebuild was not scored"
    assert flagged[0]["anomaly"]["baseline_id"] == direction["id"]


@pytest.mark.issue(528)
def test_46_236_tracks_with_events_or_rule_violations_are_learned(camera):
    # every track ends before 10:00, so the first rebuild that holds them is
    # the one the clock starts, and all of them are scored before it
    start = utc(2026, 11, 9, 9)
    window = data.tracks(1001, 190, start, every_s=15)
    # 10 tracks at 190 degrees, a bin the initial baseline has never seen
    rare = data.tracks(
        2001, 10, start + timedelta(seconds=30), every_s=300, heading=190
    )
    rules = window[:5]
    micro = camera.out / "micro_event"
    micro.mkdir(parents=True)
    (micro / "forbidden_zone.rule.jsonl").write_text(
        "".join(
            json.dumps(
                {
                    "event_type": "forbidden_zone",
                    "detector": "rule",
                    "camera_id": 1,
                    "object_track_id": item["payload"]["track_id"],
                }
            )
            + "\n"
            for item in rules
        )
    )
    camera.add(window + rare + [data.clock(9001, utc(2026, 11, 9, 15))])

    code, log = camera.run()

    assert code == 0, log
    flagged = {
        event["object_track_id"] for event in events(camera.out, DIRECTION_EVENTS)
    }
    assert {item["payload"]["track_id"] for item in rare} <= flagged
    for feature in ("direction", "dwell"):
        baseline, manifest = learned(camera.folder, feature)
        assert baseline["n"] == 200, feature
        assert ids(rare) | ids(rules) <= set(manifest["record_ids"]), feature


@pytest.mark.issue(528)
def test_46_237_window_keeps_the_6_day_old_track_and_drops_the_8_day_old_one(
    camera,
):
    rebuild = utc(2026, 11, 12, 12)
    old = data.track(3001, rebuild - timedelta(days=8, seconds=60))
    recent = data.track(3002, rebuild - timedelta(days=6, seconds=60))
    window = data.tracks(1001, 60, rebuild - timedelta(days=1))
    camera.add([old, recent, *window, data.clock(9001, rebuild)])

    code, log = camera.run()

    assert code == 0, log
    for feature in ("direction", "dwell"):
        baseline, manifest = learned(camera.folder, feature)
        assert recent["record_id"] in manifest["record_ids"], feature
        assert old["record_id"] not in manifest["record_ids"], feature
        assert baseline["n"] == 61, feature


@pytest.mark.issue(528)
def test_46_238_dwell_rebuild_adds_a_track_to_its_local_start_hour_only(camera):
    # 03:10 in Stockholm on 9 Nov is 02:10 UTC; the others start at 10:00 local
    night = data.track(4001, utc(2026, 11, 9, 2, 10), duration_s=7.5)
    window = data.tracks(1001, 60, utc(2026, 11, 9, 9))
    camera.add([night, *window, data.clock(9001, utc(2026, 11, 9, 13))])

    code, log = camera.run()

    assert code == 0, log
    baseline, manifest = learned(camera.folder, "dwell")
    assert night["record_id"] in manifest["record_ids"]
    assert baseline["counts"][3] == 1
    assert baseline["durations"][3] == [7.5]
    assert all(
        7.5 not in values
        for hour, values in enumerate(baseline["durations"])
        if hour != 3
    )
    assert sum(baseline["counts"]) == 61


@pytest.mark.issue(530)
def test_46_239_thin_rebuild_keeps_the_working_baseline_and_logs_it(camera):
    window = data.tracks(1001, 30, utc(2026, 11, 9, 9))
    camera.add(window + [data.clock(9001, utc(2026, 11, 9, 12))])
    probe = data.track(9101, utc(2026, 11, 9, 12, 10), heading=190)
    camera.add([probe])

    code, log = camera.run()

    assert code == 0, log
    assert "insufficient" in log.lower(), log
    flagged = [
        event
        for event in events(camera.out, DIRECTION_EVENTS)
        if event["object_track_id"] == probe["payload"]["track_id"]
    ]
    assert flagged, "the probe was not scored"
    assert flagged[0]["anomaly"]["baseline_id"] == INITIAL["direction"]["id"]
    for path in ("direction.json", "track_duration_s.hourly.json"):
        assert (camera.folder / path).read_bytes() == (
            LEARNING / "baselines/1" / path
        ).read_bytes()


@pytest.mark.issue(530)
def test_46_135_learning_off_leaves_the_baselines_unchanged(camera):
    camera.settings("learning-off.json")
    window = data.tracks(1001, 500, utc(2026, 11, 9, 9), every_s=30)
    camera.add(window + [data.clock(9001, utc(2026, 11, 9, 15))])
    before = {
        path.name: path.read_bytes() for path in (LEARNING / "baselines/1").iterdir()
    }

    code, log = camera.run()

    assert code == 0, log
    assert {name: (camera.folder / name).read_bytes() for name in before} == before
    assert not [
        path
        for path in camera.folder.rglob("*.manifest.json")
        if json.loads(path.read_text()).get("source") == "learned"
    ]


@pytest.mark.issue(528)
def test_46_136_events_published_before_a_rebuild_stay_unchanged(camera):
    # three 60 s stays, far beyond the initial 2.0-3.9 s, are Long dwell events
    stays = data.tracks(5001, 3, utc(2026, 11, 9, 8), every_s=600, duration_s=60.0)
    camera.add(stays)
    code, log = camera.run()
    assert code == 0, log
    published = (camera.out / DWELL_EVENTS).read_text().splitlines()
    stay_ids = {item["payload"]["track_id"] for item in stays}
    before = [
        line for line in published if json.loads(line)["object_track_id"] in stay_ids
    ]
    assert len(before) == 3, published

    camera.add(
        data.tracks(1001, 200, utc(2026, 11, 9, 9))
        + [data.clock(9001, utc(2026, 11, 9, 15))]
    )
    code, log = camera.run()

    assert code == 0, log
    baseline, _ = learned(camera.folder, "dwell")
    assert baseline["id"] != INITIAL["dwell"]["id"]
    after = (camera.out / DWELL_EVENTS).read_text().splitlines()
    assert [line for line in after if line in before] == before


@pytest.mark.issue(528)
def test_46_137_flagged_tracks_of_a_rare_bin_are_counted_like_any_other(camera):
    # 170 tracks at 10 degrees and 30 at 190 degrees, a bin the initial
    # baseline has never seen, so all 30 are flagged before the rebuild. Every
    # track ends before 10:00, so the first rebuild that holds them is the
    # one the clock starts
    start = utc(2026, 11, 9, 9)
    common = data.tracks(1001, 170, start, every_s=20)
    rare = data.tracks(
        2001, 30, start + timedelta(seconds=30), every_s=110, heading=190
    )
    camera.add(common + rare + [data.clock(9001, utc(2026, 11, 9, 15))])
    probe = data.track(9101, utc(2026, 11, 9, 15, 10), heading=190)
    camera.add([probe])

    code, log = camera.run()

    assert code == 0, log
    flagged = {
        event["object_track_id"] for event in events(camera.out, DIRECTION_EVENTS)
    }
    assert {item["payload"]["track_id"] for item in rare} <= flagged
    baseline, manifest = learned(camera.folder, "direction")
    assert ids(rare) <= set(manifest["record_ids"])
    assert baseline["n"] == 200
    assert sorted(baseline["counts"], reverse=True)[:2] == [170, 30]
    # 30 of 200 is far above alpha, so a new track in that bin is not flagged
    assert probe["payload"]["track_id"] not in flagged


# #1120 CT3-FR074-02 (test issue #1171): while a camera has no direction or
# Long dwell baseline holding at least n_min tracks, each thin rebuild (not an
# empty one) becomes the baseline in use; the detectors flag nothing below
# n_min. Once a baseline of at least n_min is in use, FR-074 applies as before
# (46-239). The camera starts with no baselines and no records.


@pytest.fixture
def fresh(make_camera, tmp_path):
    return make_camera(tmp_path, fresh=True)


def in_use(camera):
    """The newest history change: (direction id, dwell id)."""
    changes = json.loads((camera.folder / "history.json").read_text())["changes"]
    assert changes, "history.json has no change"
    return changes[-1]["baseline_id"], changes[-1].get("dwell_baseline_id")


def by_id(camera, feature, baseline_id):
    """The baseline file of that id, wherever #528 keeps learned baselines."""
    found = [
        json.loads(path.read_text())
        for path in camera.folder.rglob(f"{baseline_id}.json")
        if ("durations" in json.loads(path.read_text())) == (feature == "dwell")
    ]
    assert found, f"no {feature} baseline {baseline_id} under {camera.folder}"
    return found[0]


def thin_scenario(camera):
    """30 tracks at 10 degrees on 9 Nov from 09:00 UTC, the clock at 12:00,
    and a 190 degree track at 12:10, the first record after the rebuild."""
    window = data.tracks(1001, 30, utc(2026, 11, 9, 9))
    camera.add(window + [data.clock(9001, utc(2026, 11, 9, 12))])
    probe = data.track(9101, utc(2026, 11, 9, 12, 10), heading=190)
    camera.add([probe])
    return window, probe


def flagged_ids(camera, name):
    return {event["object_track_id"] for event in events(camera.out, name)}


@pytest.mark.issue(1120)
def test_48_ct1_98_thin_rebuilds_become_the_baselines_in_use_and_flag_nothing(
    fresh,
):
    window, probe = thin_scenario(fresh)
    # a stay far beyond the 2.0-3.9 s of the window
    stay = data.track(9102, utc(2026, 11, 9, 12, 20), duration_s=600.0)
    fresh.add([stay])

    code, log = fresh.run()

    assert code == 0, log
    learned_ids = []
    for feature in ("direction", "dwell"):
        baseline, manifest = learned(fresh.folder, feature)
        assert baseline["n"] == 30, feature
        assert set(manifest["record_ids"]) == ids(window), feature
        learned_ids.append(baseline["id"])
    assert in_use(fresh) == tuple(learned_ids)
    # below n_min the detectors flag nothing
    assert probe["payload"]["track_id"] not in flagged_ids(fresh, DIRECTION_EVENTS)
    assert stay["payload"]["track_id"] not in flagged_ids(fresh, DWELL_EVENTS)


# 61 tracks reach n_min, so this holds today as well: it has no xfail and
# guards the switch from the thin baselines to the first full one
@pytest.mark.issue(1120)
def test_48_ct1_99_the_next_rebuild_holds_61_tracks_and_flags_a_190_degree_track(
    fresh,
):
    _, probe = thin_scenario(fresh)
    more = data.tracks(1101, 30, utc(2026, 11, 9, 13))
    fresh.add(more + [data.clock(9002, utc(2026, 11, 9, 15))])
    later = data.track(9103, utc(2026, 11, 9, 15, 10), heading=190)
    fresh.add([later])

    code, log = fresh.run()

    assert code == 0, log
    direction, manifest = learned(fresh.folder, "direction")
    # the 60 tracks and the 190 degree track
    assert direction["n"] == 61
    assert probe["record_id"] in manifest["record_ids"]
    assert in_use(fresh)[0] == direction["id"]
    assert probe["payload"]["track_id"] not in flagged_ids(fresh, DIRECTION_EVENTS)
    scored = [
        event
        for event in events(fresh.out, DIRECTION_EVENTS)
        if event["object_track_id"] == later["payload"]["track_id"]
    ]
    assert len(scored) == 1, scored
    assert scored[0]["anomaly"]["baseline_id"] == direction["id"]


@pytest.mark.issue(1120)
def test_48_ct1_100_baseline_routes_show_the_thin_baseline_as_not_active(fresh):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    window, _ = thin_scenario(fresh)
    code, log = fresh.run()
    assert code == 0, log
    direction, _ = learned(fresh.folder, "direction")
    dwell, _ = learned(fresh.folder, "dwell")
    # the window's tracks start at 10:00 Stockholm time
    hour = 10

    # the run left the environment pointing at this camera's folders
    with TestClient(create_app(), raise_server_exceptions=False) as client:
        listed = client.get("/cameras/1/baselines")
        charts = {
            "direction": client.get("/cameras/1/baselines/direction/distribution"),
            "dwell": client.get(f"/cameras/1/baselines/dwell/distribution?hour={hour}"),
        }

    assert listed.status_code == 200, listed.text
    entries = {entry["feature"]: entry for entry in listed.json()["baselines"]}
    for feature, baseline in (("direction", direction), ("dwell", dwell)):
        assert entries[feature]["baseline_id"] == baseline["id"], feature
        assert entries[feature]["n"] == len(window), feature
        assert entries[feature]["active"] is False, feature
        chart = charts[feature]
        assert chart.status_code == 200, (feature, chart.text)
        body = chart.json()
        assert body["baseline_id"] == baseline["id"], feature
        assert body["n"] == len(window), feature
        assert body["active"] is False, feature
        assert body["bins"], feature


@pytest.mark.issue(1120)
def test_48_ct1_101_a_rebuild_with_no_tracks_never_replaces_the_baseline_in_use(
    fresh,
):
    thin_scenario(fresh)
    # 8 days later the window holds no track
    fresh.add([data.clock(9002, utc(2026, 11, 17, 12))])
    after = data.track(9103, utc(2026, 11, 17, 12, 10))
    fresh.add([after])

    code, log = fresh.run()

    assert code == 0, log
    direction_id, dwell_id = in_use(fresh)
    assert direction_id is not None and dwell_id is not None
    assert by_id(fresh, "direction", direction_id)["n"] > 0
    assert by_id(fresh, "dwell", dwell_id)["n"] > 0
    for feature in ("direction", "dwell"):
        baseline, _ = learned(fresh.folder, feature)
        assert baseline["n"] > 0, feature


@pytest.mark.issue(1120)
@pytest.mark.parametrize(
    "disabled",
    [
        ("direction_enabled",),
        ("dwell_enabled",),
        ("direction_enabled", "dwell_enabled"),
    ],
)
def test_thin_rebuild_keeps_full_baselines_when_detector_is_disabled(
    camera, monkeypatch, caplog, disabled
):
    from company1.ingestion.records import read_records
    from company1.statistics.learning import LearningRebuild
    from company1.statistics.run import RunHistory
    from company1.statistics.settings import load_statistics_settings

    monkeypatch.setenv("BASELINE_DIR", str(camera.folder.parent))
    config = load_statistics_settings(LEARNING / "settings/learning-on.json")
    history = RunHistory(1, config)
    for current in history.baselines:
        history.refresh_baseline(current)
        assert current.built.id == INITIAL[current.name]["id"]
        assert current.built.n >= config.n_min

    # The old training tracks are outside the learning window. Only these
    # 30 tracks count in the rebuild that is pending when settings change.
    at = utc(2026, 11, 9, 12)
    camera.add(data.tracks(1001, 30, utc(2026, 11, 9, 9)) + [data.clock(9001, at)])
    records = camera.folder.parent.parent / "records"
    _, before = list(read_records(records, 1, 1))[-1]
    history.learning = LearningRebuild(records, 1, config, at, before)
    history.apply(replace(config, **{name: False for name in disabled}))

    caplog.clear()
    history.finish_learning(records, wait=True)

    for name in disabled:
        feature = name.removesuffix("_enabled")
        assert f"learned {feature} baseline insufficient" not in caplog.text
    history.apply(config)
    for current in history.baselines:
        history.refresh_baseline(current)
        assert current.built.id == INITIAL[current.name]["id"]
        assert current.built.n >= config.n_min


def files(folder):
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def scenario(camera):
    """Test 1's records: 200 tracks at 10 degrees, 5 of them preceded by a
    190 degree track, the clock, and a probe in an empty bin after it."""
    start = utc(2026, 11, 9, 9)
    rare = data.tracks(2001, 5, start + timedelta(seconds=30), every_s=600, heading=190)
    camera.add(
        data.tracks(1001, 195, start) + rare + [data.clock(9001, utc(2026, 11, 9, 15))]
    )
    probe = data.track(9101, utc(2026, 11, 9, 15, 10), heading=280)
    camera.add([probe])
    return rare, probe


def event_of(camera, item):
    found = [
        event
        for event in events(camera.out, DIRECTION_EVENTS)
        if event["object_track_id"] == item["payload"]["track_id"]
    ]
    assert len(found) == 1, f"{item['payload']['track_id']}: {found}"
    return found[0]


@pytest.mark.issue(529)
def test_46_240_two_replays_give_byte_identical_baselines_and_events(
    make_camera, tmp_path
):
    first, second = make_camera(tmp_path / "a"), make_camera(tmp_path / "b")
    for replay in (first, second):
        scenario(replay)
        code, log = replay.run()
        assert code == 0, log

    learned(first.folder, "direction")
    learned(first.folder, "dwell")
    assert files(first.folder) == files(second.folder)
    assert files(first.out / "micro_event") == files(second.out / "micro_event")


@pytest.mark.issue(529)
def test_46_241_failed_rebuild_keeps_scoring_with_the_previous_baseline(
    camera, monkeypatch
):
    import company1.statistics.direction  # noqa: F401
    import company1.statistics.dwell  # noqa: F401

    calls = []

    def fails(*args, **kwargs):
        calls.append(args)
        raise RuntimeError("rebuild failed half-way")

    for name, module in list(sys.modules.items()):
        if name.startswith("company1") and module is not None:
            for attribute in ("build_baseline", "build_dwell_baseline"):
                if hasattr(module, attribute):
                    monkeypatch.setattr(module, attribute, fails)
    rare, probe = scenario(camera)
    later = [
        data.track(9102 + n, utc(2026, 11, 9, 15, 20 + 10 * n), heading=280)
        for n in range(3)
    ]
    camera.add(later)

    code, log = camera.run()

    assert code == 0, log
    assert calls, "no rebuild was started"
    for item in [*rare, probe, *later]:
        assert (
            event_of(camera, item)["anomaly"]["baseline_id"]
            == (INITIAL["direction"]["id"])
        )


@pytest.mark.issue(529)
def test_46_242_rebuilt_baseline_applies_from_the_next_record_and_is_recorded(
    camera,
):
    rare, probe = scenario(camera)

    code, log = camera.run()

    assert code == 0, log
    for item in rare:
        assert (
            event_of(camera, item)["anomaly"]["baseline_id"]
            == (INITIAL["direction"]["id"])
        )
    direction, _ = learned(camera.folder, "direction")
    assert event_of(camera, probe)["anomaly"]["baseline_id"] == direction["id"]
    record = next(
        path
        for path in (camera.folder / "current.json", camera.folder / "history.json")
        if path.is_file()
    )
    changes = json.loads(record.read_text())["changes"]
    applied = [c for c in changes if c.get("baseline_id") == direction["id"]]
    assert applied, changes
    assert applied[0]["first_record"][0] == probe["published_at"][:13] + ".jsonl"


# #531 CT3-FR077-01 (test issue #643): US-014 Brief Test 9. Interface agreed
# with #531's developer:
#   statistical snapshot --camera 1 --label <label>
#       saves <BASELINE_DIR>/1/snapshots/<label>.json, {"baseline_ids": [...]},
#       and keeps those baselines by id under direction/ and dwell/
#   statistical run --records ... --out <new folder> --once --snapshot <label>
#       scores only against the snapshot's baselines and is read-only: it
#       does not learn and writes nothing under <BASELINE_DIR>
# The live run, which shares the camera's history, rebuilds before the
# evaluation, so the evaluation reads records the live run has already scored.

LABEL = "eval-2026-11-12"


def snapshot_ids(folder, label):
    saved = json.loads((folder / "snapshots" / f"{label}.json").read_text())
    return set(saved["baseline_ids"])


def kept(folder):
    """The initial baselines that are missing from their by-id folders."""
    return [
        name
        for name in ("direction", "dwell")
        if not (folder / name / f"{INITIAL[name]['id']}.json").is_file()
    ]


@pytest.mark.issue(531)
def test_46_425_evaluation_scores_only_against_its_frozen_snapshot(camera, tmp_path):
    code, log = camera.command("snapshot", "--camera", "1", "--label", LABEL)

    assert code == 0, log
    assert snapshot_ids(camera.folder, LABEL) == {
        INITIAL["direction"]["id"],
        INITIAL["dwell"]["id"],
    }
    assert not kept(camera.folder), "the snapshot did not keep its baselines by id"

    _, probe = scenario(camera)
    code, log = camera.run()

    assert code == 0, log
    direction, _ = learned(camera.folder, "direction")
    assert event_of(camera, probe)["anomaly"]["baseline_id"] == direction["id"]
    assert not kept(camera.folder), "the rebuild deleted a frozen baseline"
    before = files(camera.folder)
    evaluation = tmp_path / "evaluation"

    code, log = camera.run("--snapshot", LABEL, out=evaluation)

    assert code == 0, log
    scored = [
        event
        for event in events(evaluation, DIRECTION_EVENTS)
        if event["object_track_id"] == probe["payload"]["track_id"]
    ]
    assert len(scored) == 1, scored
    assert scored[0]["anomaly"]["baseline_id"] == INITIAL["direction"]["id"]
    assert files(camera.folder) == before, "the evaluation changed the baselines"


@pytest.mark.issue(1244)
def test_learning_does_not_retain_the_windows_track_payloads(tmp_path):
    from company1.statistics.learning import rebuild
    from company1.statistics.settings import load_statistics_settings

    fixture = runpy.run_path(
        str(ROOT / "tests/data/simulations_data/ct3/memory/generate.py")
    )
    spec = fixture["SPEC"]
    count = max(spec["history_sizes"])
    fixture["write_records"](tmp_path, count)
    config = load_statistics_settings(LEARNING / "settings/learning-on.json")
    tracemalloc.start()
    try:
        results = rebuild(
            tmp_path,
            1,
            config,
            datetime.fromisoformat(spec["rebuild_at"]),
            (spec["rebuild_file"], count + 1),
        )
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert {result.feature.name for result in results} == {"direction", "dwell"}
    for result in results:
        assert result.baseline.n == count
        assert len(result.manifest["record_ids"]) == count
    assert peak < spec["learning_peak_bytes"]
