"""W-T 49-QA-5–9: the seeded synthetic site generator (#1196).

They are nightly checks of nightly test data, so they run only in the nightly
pipeline (--run-nightly), as W-T 49-QA-1–4 do for the ten-minute hallway.
"""

import json
import math
import statistics
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

pytestmark = [pytest.mark.issue(1196), pytest.mark.nightly]

ROOT = Path(__file__).resolve().parents[4]
GENERATOR = ROOT / "tests/data/simulations_data/nightly/synthetic-site/generate.py"
ALL = (
    "wrong_way:2,long_dwell:2,high_speed:2,forbidden_zone:4,man_down:2,"
    "gathering:2,overcrowding:2"
)
ALL_TYPES = [item.split(":")[0] for item in ALL.split(",")]
# 2.4 h of two cameras at 2 Hz: two whole hours, so two of every anomaly each
SITE = ("--days", "0.1", "--frame-rate", "2", "--cameras", "2")


def generate(out, *options, check=True):
    return subprocess.run(
        [sys.executable, str(GENERATOR), "--out", str(out), *options],
        cwd=ROOT,
        check=check,
        capture_output=True,
        text=True,
    )


def files(out):
    return {
        path.relative_to(out).as_posix(): path.read_bytes()
        for path in sorted(out.rglob("*"))
        if path.is_file()
    }


def time(text):
    return datetime.fromisoformat(text)


def cameras_of(out):
    from company1.config import load_cameras

    return load_cameras(
        ",".join(str(path) for path in sorted(out.glob("camera-*.json")))
    )


def tracks(out, cameras):
    """{camera_id: [track_completed record]} from the raw store, which must
    hold no rejections."""
    from company1.ingestion.normaliser import normalise, raw_lines

    records = {camera.camera_id: [] for camera in cameras}
    for host, raw_ref, line in raw_lines(out / "raw"):
        kind, item = normalise(line, host, cameras, raw_ref)
        assert kind == "record", item
        records[item["camera_id"]].append(item)
    return records


def frames(out, camera):
    """Every frame record of the camera, read as the detectors read them."""
    from company1.ingestion.frame_buffer import read_frames

    read = []
    for kind, item, _ in read_frames(out / "frames", camera):
        assert kind == "frame", item
        read.append(item)
    return read


def centre(box):
    return (box["left"] + box["right"]) / 2, (box["top"] + box["bottom"]) / 2


def ratio(box, image):
    """The box's height / width in pixels."""
    return (
        (box["bottom"] - box["top"])
        / (box["right"] - box["left"])
        * image["height"]
        / image["width"]
    )


def first_step(path, image):
    """Speed (box heights per second) and heading of the first path segment,
    measured as company1.derivation.high_speed and geometry do."""
    from company1.derivation.geometry import heading
    from company1.derivation.high_speed import segment_speed_body_heights

    a, b = path[0], path[1]
    return (
        segment_speed_body_heights(a, b, image),
        heading(centre(a["box"]), centre(b["box"])),
    )


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "out"
    generate(out, *SITE, "--inject", ALL)
    return out


def test_49_qa_5_same_seed_and_options_give_identical_files(tmp_path, site):
    again = tmp_path / "again"
    generate(again, *SITE, "--inject", ALL)
    assert files(again) == files(site)

    other = tmp_path / "other"
    generate(other, *SITE, "--inject", ALL, "--seed", "2")
    first, second = files(site), files(other)
    assert first["distributions.json"] == second["distributions.json"]
    assert first["labels.json"] != second["labels.json"]
    assert [name for name in first if name.startswith("raw/")] == [
        name for name in second if name.startswith("raw/")
    ]
    assert any(first[name] != second[name] for name in first if name.startswith("raw/"))


def test_49_qa_6_frames_and_tracks_match_in_the_system_layouts(site):
    cameras = cameras_of(site)
    assert [(c.camera_id, c.host) for c in cameras] == [
        (1, "synthetic-site-1.invalid"),
        (2, "synthetic-site-2.invalid"),
    ]
    assert sorted(path.name for path in (site / "raw").iterdir()) == [
        "synthetic-site-1.invalid",
        "synthetic-site-2.invalid",
    ]
    # raw store: each track in the hour file of its arrival
    for path in (site / "raw").glob("*/*/*.jsonl"):
        assert path.parent.name == "com.axis.scene.object_track.v1"
        for line in path.read_text().splitlines():
            assert json.loads(line)["params"]["timestamp"][:13] == path.stem
    records = tracks(site, cameras)
    for camera in cameras:
        folder = site / "frames" / str(camera.camera_id)
        # frame buffer: a file starts every 10 s, named by its first arrival
        for path in folder.iterdir():
            started = datetime.strptime(path.name, "%Y%m%dT%H%M%S.%fZ.jsonl")
            for line in path.read_text().splitlines():
                arrival = time(json.loads(line)["params"]["timestamp"])
                assert timedelta(0) <= arrival.replace(tzinfo=None) - started
                assert arrival.replace(tzinfo=None) - started < timedelta(seconds=10)
        read = frames(site, camera)
        assert len(read) == 0.1 * 86400 * 2
        seen, ended = {}, {}
        for number, record in enumerate(read):
            for detection in record["detections"]:
                assert detection["class_type"] == "Human"
                seen.setdefault(detection["object_track_id"], []).append(
                    {"t": record["frame_time"], "box": detection["box"]}
                )
            for part in record["ended_track_ids"]:
                ended[part] = number
        tracked = records[camera.camera_id]
        assert len({r["payload"]["track_id"] for r in tracked}) == len(tracked)
        assert sorted(seen) == sorted(
            r["payload"]["frame_track_ids"][0] for r in tracked
        )
        for record in tracked:
            payload = record["payload"]
            part = payload["frame_track_ids"][0]
            # the track's path is its frames: the same times and boxes
            assert seen[part] == payload["path"]
            assert payload["start_time"] == payload["path"][0]["t"]
            assert payload["end_time"] == payload["path"][-1]["t"]
            last = next(
                n for n, r in enumerate(read) if r["frame_time"] == payload["end_time"]
            )
            if last + 1 < len(read):
                assert ended[part] == last + 1


def test_49_qa_7_normal_behaviour_follows_distributions_json(tmp_path):
    out = tmp_path / "normal"
    generate(out, "--days", "0.1", "--frame-rate", "2", "--people-per-min", "30")
    written = json.loads((out / "distributions.json").read_text())
    laws, limits = written["distributions"], written["thresholds"]
    (camera,) = cameras_of(out)
    image = camera.image
    groups = {}
    for record in tracks(out, [camera])[1]:
        groups.setdefault(record["payload"]["start_time"], []).append(record["payload"])

    durations, speeds, deviations, ratios = [], [], [], []
    for members in groups.values():
        payload = members[0]
        durations.append(payload["duration_s"])
        speed, heading = first_step(payload["path"], image)
        speeds.append(speed)
        deviations.append((heading + 180) % 360 - 180)
        ratios += [ratio(member["path"][0]["box"], image) for member in members]
    assert len(groups) > 2500

    def close(values, mean, sd, label):
        assert statistics.fmean(values) == pytest.approx(mean, abs=0.1 * sd), label
        assert statistics.stdev(values) == pytest.approx(sd, rel=0.1), label

    logs = [math.log(d) for d in durations]
    close(logs, laws["duration_s"]["mu"], laws["duration_s"]["sigma"], "duration")
    for values, name in (
        (speeds, "speed_heights_per_s"),
        (deviations, "heading_deviation_degrees"),
        (ratios, "ratio"),
    ):
        close(values, laws[name]["mean"], laws[name]["sd"], name)

    # the true thresholds cut off about 2 % of normal behaviour
    def share(values):
        return len(values) / len(durations)

    assert share([d for d in durations if d > limits["duration_s"]]) == pytest.approx(
        0.02, abs=0.01
    )
    assert share([s for s in speeds if s > limits["speed_heights_per_s"]]) == (
        pytest.approx(0.02, abs=0.01)
    )
    assert share(
        [d for d in deviations if abs(d) > limits["heading_deviation_degrees"]]
    ) == pytest.approx(0.02, abs=0.01)
    in_view = [len(record["detections"]) for record in frames(out, camera)]
    above = [n for n in in_view if n > limits["people_in_view"]]
    assert len(above) / len(in_view) < 0.035


def test_49_qa_8_labels_list_every_injected_anomaly_at_its_size(site):
    written = json.loads((site / "distributions.json").read_text())
    limits, walkway = written["thresholds"], written["walkway"]
    forbidden = {(c["row"], c["column"]) for c in written["forbidden_zone"]["cells"]}
    labels = json.loads((site / "labels.json").read_text())
    cameras = cameras_of(site)
    image = cameras[0].image
    records = tracks(site, cameras)
    by_id = {
        r["payload"]["track_id"]: r["payload"] for rs in records.values() for r in rs
    }

    assert sorted((label["camera_id"], label["type"]) for label in labels) == sorted(
        (camera, kind) for camera in (1, 2) for kind in ALL_TYPES for _ in range(2)
    )
    for label in labels:
        assert set(label) == {
            "camera_id",
            "type",
            "size",
            "value",
            "track_ids",
            "start",
            "end",
        }
        own = {r["payload"]["track_id"] for r in records[label["camera_id"]]}
        assert set(label["track_ids"]) <= own
        injected = [by_id[track_id] for track_id in label["track_ids"]]
        assert label["start"] == min(p["start_time"] for p in injected)
        assert label["end"] == max(p["end_time"] for p in injected)
        kind, size, value = label["type"], label["size"], label["value"]
        path = injected[0]["path"]
        speed, heading = first_step(path, image)
        if kind == "wrong_way":
            assert value == pytest.approx(size * limits["heading_deviation_degrees"])
            assert abs((heading + 180) % 360 - 180) == pytest.approx(value, abs=0.5)
        elif kind == "long_dwell":
            assert value == pytest.approx(size * limits["duration_s"])
            assert injected[0]["duration_s"] == pytest.approx(value, abs=0.25)
        elif kind == "high_speed":
            assert value == pytest.approx(size * limits["speed_heights_per_s"])
            assert speed == pytest.approx(value, rel=0.01)
        elif kind == "forbidden_zone":
            assert value == pytest.approx(size * limits["offset"])
            x, y = centre(path[0]["box"])
            assert y == pytest.approx(walkway["centre_y"] - value, abs=1e-3)
            assert (int(y * 10), int(x * 10)) in forbidden
        elif kind == "man_down":
            assert value == pytest.approx(limits["ratio"] / size)
            assert ratio(path[0]["box"], image) > limits["ratio"]
            assert ratio(path[-1]["box"], image) == pytest.approx(value, rel=0.02)
        elif kind == "gathering":
            assert value == math.ceil(size * limits["group_size"])
            assert len(injected) == value
            places = [centre(p["path"][0]["box"]) for p in injected]
            assert max(math.dist(a, b) for a in places for b in places) < 0.1
        else:  # overcrowding
            assert value == math.ceil(size * limits["people_in_view"])
            assert len(injected) == value
            camera = next(c for c in cameras if c.camera_id == label["camera_id"])
            during = [
                r
                for r in frames(site, camera)
                if label["start"] <= r["frame_time"] <= label["end"]
            ]
            assert min(len(r["detections"]) for r in during) >= value


def test_49_qa_9_inject_none_adds_nothing_and_bad_options_exit_2(tmp_path, site):
    out = tmp_path / "none"
    generate(out, *SITE, "--inject", "none")
    assert json.loads((out / "labels.json").read_text()) == []

    # the injected run is the normal run plus exactly the labelled tracks
    def shapes(records, skip=()):
        return sorted(
            json.dumps([r["payload"]["start_time"], r["payload"]["path"]])
            for rs in records.values()
            for r in rs
            if r["payload"]["track_id"] not in skip
        )

    labels = json.loads((site / "labels.json").read_text())
    labelled = {(label["camera_id"], i) for label in labels for i in label["track_ids"]}
    injected = tracks(site, cameras_of(site))
    normal = {
        camera: [r for r in rs if (camera, r["payload"]["track_id"]) not in labelled]
        for camera, rs in injected.items()
    }
    assert shapes(normal) == shapes(tracks(out, cameras_of(out)))

    short = ("--days", "0.05", "--frame-rate", "1")
    for options in (
        ("--cameras", "0"),
        ("--days", "-1"),
        ("--frame-rate", "nan"),
        ("--people-per-min", "inf"),
        ("--seed", "x"),
        ("--inject", "teleport:2"),
        ("--inject", "long_dwell:2,long_dwell:3"),
        ("--inject", "long_dwell:0"),
        ("--inject", "long_dwell"),
        ("--inject", "overcrowding:10"),  # more people than the crowd's places
    ):
        result = generate(tmp_path / "bad", *short, *options, check=False)
        assert result.returncode == 2, options
        assert "error" in result.stderr
    assert generate(out, *short, check=False).returncode == 2  # --out not empty
