"""Tests for #1292: Statistical Tailgating (statistical proximity) is removed.
49-CT2-14 to 49-CT2-18.

US-021 and FR-127 to FR-131, FR-135, FR-137 and FR-182 were retired on
3 December 2026, so these tests check that the behaviour is gone:

- 49-CT2-14: the statistical run (--once, in-process) publishes no proximity
  event and does not read proximity.json, leaves proximity.statistical.jsonl
  as it was, and Wrong way and Long dwell publish the same bytes as before.
- 49-CT2-15: the baseline command refuses --event-type proximity (argparse,
  exit code 2) and writes no proximity baseline.
- 49-CT2-16: GET and PUT /cameras/{id}/rules/proximity answer 404, as for
  any unknown rule type, and a saved proximity.json is left alone.
- 49-CT2-17: GET /cameras/{id}/baselines has no proximity entry, and
  /baselines/proximity/distribution answers 404.
- 49-CT2-18: proximity events already published are still served by the
  event API with both tracks, minimum distance and percentile rank (ADR 0015).

Saved proximity.json files and proximity baselines stay on disk, so every test
writes them and checks that nothing fails because they exist. The tests do not
import company1.statistics.proximity, which #1292 deletes: the proximity
baseline is a static file of tests/data/samples_data/ct2/proximity-removed-1292,
saved with a manifest of its SHA-256 at run time.

49-CT2-18 needs the event store (docker compose up -d).
"""

import hashlib
import json
import logging
import runpy
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
DATA = ROOT / "tests/data/samples_data/ct2/proximity-removed-1292"
CASES = json.loads((DATA / "cases.json").read_text())
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct2/proximity-removed-1292.json").read_text()
)
CT3_CONFIG = ROOT / "tests/data/samples_data/ct3/config"
CT3_CAMERA = ROOT / "tests/data/samples_data/ct3/cameras/camera_1.json"
CT3_RECORDS = ROOT / "tests/data/simulations_data/ct3/records"
CT3_RUN = ROOT / "tests/data/simulations_data/ct3/run"
CAMERA = CASES["camera_id"]
PROXIMITY = "proximity.statistical.jsonl"

pytestmark = pytest.mark.issue(1292)


def json_lines(path):
    """The file's lines, written again with LF line endings."""
    return "".join(
        json.dumps(json.loads(line)) + "\n"
        for line in path.read_text().splitlines()
        if line.strip()
    )


class Setup:
    """The folders of one camera, with the files #1292 leaves on disk."""

    def __init__(self, tmp_path, monkeypatch):
        self.tmp = tmp_path
        self.monkeypatch = monkeypatch
        self.records = tmp_path / "records"
        self.baselines = tmp_path / "baselines"
        self.rules = tmp_path / "rules"
        self.out = tmp_path / "derived"

    def rule_file(self):
        return self.rules / "default" / str(CAMERA) / "proximity.json"

    def save_proximity(self):
        """Save proximity.json as it lies on disk before #1292; returns its bytes."""
        path = self.rule_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(CASES["saved_proximity"], indent=2) + "\n")
        return path.read_bytes()

    def save_baseline(self):
        """Save the proximity baseline and its manifest; returns the folder."""
        built = json.loads((DATA / "proximity-baseline.json").read_text())
        folder = self.baselines / str(CAMERA) / "proximity"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{built['id']}.json"
        path.write_text(json.dumps(built, indent=2) + "\n")
        manifest = CASES["baseline_manifest"] | {
            "baseline_sha256": hashlib.sha256(path.read_bytes()).hexdigest()
        }
        path.with_name(f"{built['id']}.manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n"
        )
        return folder

    def publish_before(self):
        """proximity.statistical.jsonl as published before #1292; returns its bytes."""
        path = self.out / "micro_event" / PROXIMITY
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json_lines(DATA / "published.jsonl"))
        return path.read_bytes()

    def command(self, *argv):
        """Run company1.statistics.run in-process; returns its exit code."""
        self.monkeypatch.setattr(sys, "argv", ["run", *argv])
        try:
            runpy.run_module("company1.statistics.run", run_name="__main__")
        except SystemExit as exit:
            return exit.code or 0
        return 0


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("CAMERA_CONFIG", str(CT3_CAMERA))
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    return Setup(tmp_path, monkeypatch)


def ct3_camera_1(setup):
    """Camera 1's records, statistics settings and Wrong way and Long dwell
    baselines, built with the baseline command, and its added tracks in the
    latest hour, as 46-293 did."""
    shutil.copytree(CT3_RECORDS, setup.records)
    direction = json.loads((CT3_CONFIG / "baseline.json").read_text())
    settings = json.loads((CT3_CONFIG / "statistics/1.json").read_text()) | {
        key: direction[key] for key in ("k", "alpha", "d_min", "n_min")
    }
    for path in (
        setup.rules / "default" / str(CAMERA) / "statistics.json",
        setup.tmp / "statistics" / f"{CAMERA}.json",
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2) + "\n")
    folder = setup.baselines / str(CAMERA)
    folder.mkdir(parents=True, exist_ok=True)
    training = CASES["training"]
    for baseline in CASES["ct3_baselines"]:
        code = setup.command(
            "baseline",
            *("--records", str(setup.records), "--camera", str(CAMERA)),
            *("--from", training["from"], "--to", training["to"]),
            *("--dataset", training["dataset"]),
            *("--out", str(folder / baseline["name"])),
            *("--event-type", baseline["event_type"]),
        )
        assert code == 0, baseline
    latest = setup.records / str(CAMERA) / "track_completed" / "v1"
    with (latest / CASES["ct3_latest"]).open("a") as sink:
        for name in CASES["ct3_added"]:
            sink.write((CT3_RUN / name).read_text())
        sink.write(json_lines(DATA / "added-tracks.jsonl"))


def test_49_ct2_14_statistical_run_publishes_no_proximity_and_keeps_old_events(
    setup, caplog
):
    ct3_camera_1(setup)
    setup.save_proximity()
    setup.save_baseline()
    published = setup.publish_before()

    caplog.clear()
    with caplog.at_level(logging.INFO):
        code = setup.command(
            "run", "--records", str(setup.records), "--out", str(setup.out), "--once"
        )

    assert code == 0
    for name, expected in EXPECTED["other_detectors"].items():
        lines = (setup.out / "micro_event" / name).read_bytes().splitlines(True)
        assert len(lines) == expected["events"], name
        assert hashlib.sha256(b"".join(lines)).hexdigest() == expected["sha256"], name
    assert (setup.out / "micro_event" / PROXIMITY).read_bytes() == published
    assert not (setup.baselines / str(CAMERA) / "proximity_settings").exists()
    warnings = [
        item.getMessage()
        for item in caplog.records
        if item.levelno >= logging.WARNING and "proximity" in item.getMessage().lower()
    ]
    assert warnings == []


def test_49_ct2_15_baseline_command_refuses_proximity(setup, capsys):
    shutil.copytree(CT3_RECORDS, setup.records)
    setup.save_proximity()
    training = CASES["training"]

    code = setup.command(
        "baseline",
        *("--records", str(setup.records), "--camera", str(CAMERA)),
        *("--from", training["from"], "--to", training["to"]),
        *("--event-type", "proximity"),
    )

    assert code == 2
    assert "proximity" in capsys.readouterr().err
    assert not (setup.baselines / str(CAMERA) / "proximity").exists()


@pytest.fixture
def client(setup):
    """A client for the camera and baseline routes; they need no database."""
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client
    client.close()


def test_49_ct2_16_proximity_rule_routes_answer_404(setup, client):
    before = setup.save_proximity()
    route = f"/cameras/{CAMERA}/rules/proximity"

    got = client.get(route)
    put = client.put(route, json=CASES["put_proximity"])

    assert got.status_code == 404, got.text
    assert put.status_code == 404, put.text
    assert setup.rule_file().read_bytes() == before


def test_49_ct2_17_baselines_have_no_proximity(setup, client):
    setup.save_proximity()
    folder = setup.save_baseline()
    files = {path.name: path.read_bytes() for path in folder.iterdir()}

    listed = client.get(f"/cameras/{CAMERA}/baselines")
    distribution = client.get(
        f"/cameras/{CAMERA}/baselines/proximity/distribution",
        params={"hour": CASES["baseline_hour"]},
    )

    assert listed.status_code == 200, listed.text
    features = [entry["feature"] for entry in listed.json()["baselines"]]
    assert "proximity" not in features
    assert distribution.status_code == 404, distribution.text
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == files


def test_49_ct2_18_published_proximity_events_stay_readable(setup, conn, test_url):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app
    from company1.store.load import step

    setup.publish_before()
    written = [
        json.loads(line) for line in (DATA / "published.jsonl").read_text().splitlines()
    ]
    step(conn, setup.out, log=lambda message: None)

    app = create_app(dsn=test_url, clips_dir=setup.tmp)
    with TestClient(app) as client:
        listed = client.get("/events", params={"event_type": "proximity"})
        assert listed.status_code == 200, listed.text
        served = {event["event_id"]: event for event in listed.json()["events"]}
        assert sorted(served) == sorted(event["event_id"] for event in written)
        for event in written:
            one = client.get(f"/events/{event['event_id']}")
            assert one.status_code == 200, one.text
            for body in (served[event["event_id"]], one.json()):
                assert shown(body) == shown(event)


def shown(event):
    """What the Operator UI shows of a proximity event (ADR 0015)."""
    return {
        "event_type": event["event_type"],
        "detector": event["detector"],
        "object_track_id": event["object_track_id"],
        "related_track_id": event["related_track_id"],
        "min_distance": event["attributes"]["min_distance"],
        "percentile_rank": event["anomaly"]["percentile_rank"],
    }
