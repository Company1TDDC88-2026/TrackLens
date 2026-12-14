"""Synthetic long histories for #1244; generated files stay outside git."""

import copy
import json
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[5]
SPEC = json.loads(Path(__file__).with_name("scenario.json").read_text())
EVENT = json.loads(
    (ROOT / "tests/data/expected_results/ct3/statistical-run-one-camera.jsonl")
    .read_text()
    .splitlines()[0]
)
RECORDS = ROOT / "tests/data/simulations_data/ct3/records/1/track_completed/v1"
RECORD = json.loads(
    next(iter(sorted(RECORDS.glob("*.jsonl")))).read_text().splitlines()[0]
)


def event(index):
    value = copy.deepcopy(EVENT)
    value["event_id"] = f"{index:016x}"
    value["camera_id"] = index % 2 + 1
    value["object_track_id"] = str(UUID(int=index + 1))
    value.setdefault("attributes", {})["memory_fixture"] = "x" * SPEC["padding_bytes"]
    return value


def write_events(path, count, *, start=0, event_type="wrong_direction"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as output:
        for index in range(start, start + count):
            value = event(index)
            value["event_type"] = event_type
            output.write(json.dumps(value) + "\n")


def write_records(root, count):
    path = root / "1/track_completed/v1/2026-10-01T08.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as output:
        for index in range(count):
            record = copy.deepcopy(RECORD)
            record["record_id"] = f"{index:016x}"
            record["payload"]["memory_fixture"] = "x" * SPEC["padding_bytes"]
            output.write(json.dumps(record) + "\n")
    return path


def recovery_messages():
    """One raw-hour checkpoint spanning the next records-hour boundary."""
    source = ROOT / "tests/data/samples_data/derivation/hallway-3-away-3-toward.jsonl"
    templates = source.read_text().splitlines()
    for template, stamp in zip(templates, SPEC["recovery"]["timestamps"]):
        value = json.loads(template)
        value["params"]["timestamp"] = stamp
        yield json.dumps(value)
