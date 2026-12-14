"""Fictional Bundle A inputs and real Gathering adapter/runtime setup.

No publishing gate, scorer, group finder or episode logic is replaced here.
The optional judge recorder isolates #1217 from the scoring changes in #1215.
"""

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path

from tests.python.ct1_support import frame_camera

from company1.derivation.frame_detectors.gathering import Gathering
from company1.derivation.frame_rules import FrameRulesRuntime
from company1.rules.config import ConfigurationStore

DATA = Path(__file__).resolve().parents[1] / "data"
CASE = json.loads((DATA / "samples_data/ct4/gathering_frames_only.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_frames_only.json").read_text()
)


def stamp(seconds):
    return (
        datetime.fromisoformat(CASE["origin"]) + timedelta(seconds=seconds)
    ).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def frame(step):
    """Expand data-file layouts into the existing normalized frame contract."""
    detections = []
    for track_id, point in CASE["layouts"][step["layout"]].items():
        if track_id in step.get("missing", []):
            continue
        x, y = point
        width, height = CASE["half_box"]
        detections.append(
            {
                "object_track_id": track_id,
                "class_type": step.get("classes", {}).get(track_id, "Human"),
                "box": {
                    "left": x - width,
                    "right": x + width,
                    "top": y - height,
                    "bottom": y + height,
                },
            }
        )
    return {
        "camera_id": CASE["camera_id"],
        "schema_version": 1,
        "record_id": f"fictional-bundle-a-{step['t']}-{step['layout']}",
        "frame_time": stamp(step["t"]),
        "detections": detections,
        "ended_track_ids": step.get("ended", []),
    }


def adapter(tmp_path, monkeypatch, *, counts=None, legacy=False):
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    monkeypatch.setenv("DERIVED_DIR", str(tmp_path / "derived"))
    baseline = copy.deepcopy(CASE["baseline"])
    if counts is not None:
        baseline["buckets"][0]["size_counts"] = copy.deepcopy(counts)
    if legacy:
        baseline.update(copy.deepcopy(CASE["legacy_baseline_fields"]))
    detector = Gathering()
    detector.restore_state({"baselines": [baseline]})
    return detector, copy.deepcopy(CASE["configuration"])


def feed(detector, sequence, configuration):
    events = []
    for step in sequence:
        item = frame(step)
        before = copy.deepcopy(item)
        events.extend(detector.process(item, configuration))
        assert item == before
    return events


def group(size, seconds=5):
    value = copy.deepcopy(CASE["group"])
    value.update(size=size, moment=stamp(seconds))
    value["track_ids"] = value["track_ids"][:size]
    return value


def runtime(tmp_path, configuration, detector):
    """Persist seeded state, then use normal discovery and committed delivery."""
    camera = frame_camera(camera_id=CASE["camera_id"])
    store = ConfigurationStore(tmp_path / "rules")
    save_settings(store, configuration)
    live = FrameRulesRuntime(tmp_path / "frames", tmp_path / "derived", [camera], store)
    live._save_adapter(
        "gathering", {"state": detector.export_state(), "cameras": [], "pending": []}
    )
    return FrameRulesRuntime(tmp_path / "frames", tmp_path / "derived", [camera], store)


def save_settings(store, configuration):
    """The store accepts settings only, returning its own saved version."""
    store.save(
        CASE["camera_id"],
        "gathering",
        {
            key: value
            for key, value in configuration.items()
            if key not in ("version", "camera_id")
        },
    )


def append_frames(tmp_path, sequence):
    path = tmp_path / "frames" / str(CASE["camera_id"]) / CASE["frame_filename"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as output:
        for step in sequence:
            item = frame(step)
            detections = [
                {
                    "object_track_id": d["object_track_id"],
                    "bounding_box": d["box"],
                    "class": {"type": d["class_type"], "score": 0.9},
                }
                for d in item["detections"]
            ]
            output.write(
                json.dumps(
                    {
                        "params": {
                            "timestamp": item["frame_time"],
                            "data": {
                                "timestamp": item["frame_time"],
                                "detections": detections,
                                "ended_track_ids": item["ended_track_ids"],
                            },
                        }
                    }
                )
                + "\n"
            )
