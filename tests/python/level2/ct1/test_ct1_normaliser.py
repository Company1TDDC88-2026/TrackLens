"""Tests for #114 CT1: Normalise completed tracks into track_completed records.

The record, the mapping and the rejections are defined in
docs/design/02-data-model-statistics.md (v0.2), sections 3 to 5; these are the
checks of its section 10.1. The ids, the fields of a rejection and the raw
store layout follow ADR 0009 and the acceptance criteria of #114.

Written before development (TDD); #114 is implemented, so none is marked
xfail. company1.ingestion.normaliser has
  normalise(line, host, cameras, raw_ref) -> ("record", record)
                                           or ("rejection", rejection)
  normalise_raw_store(raw_dir, cameras) -> (records, rejections)
where cameras are camera configs from company1.config (#51). Imports of
company1 stay inside the tests, so a missing module fails the test instead of
the whole test run.

The golden input is the anonymised hallway recording from #109. The tests
write their raw stores directly as <raw>/<host>/<topic>/<hour>.jsonl, so they
do not need capture's raw store (#154). The hour in a file name is the test's
own choice, so the golden comparison leaves raw_ref out and 41-129 checks it.
"""

import hashlib
import json
from datetime import datetime

import pytest
from tests.python.ct1_support import (
    DATA,
    HALLWAY_HOST,
    NORMALISER,
    TRACKS,
    hallway_lines,
)

EXPECTED = DATA / "expected_results/ct1/normaliser"

OTHER_HOST = "another-camera.invalid"  # no camera config, sorts before HALLWAY_HOST


def cameras():
    from company1.config import load_camera_config

    return [load_camera_config(NORMALISER / "camera.json")]


def normalise(line, host=HALLWAY_HOST, raw_ref=None):
    from company1.ingestion.normaliser import normalise

    return normalise(line, host, cameras(), raw_ref)


def invalid_lines():
    return json.loads((NORMALISER / "invalid-lines.json").read_text())


def raw_store_of(root, lines, host=HALLWAY_HOST, folder=TRACKS, hour="2026-09-25T13"):
    """Add one raw-store file and return its path inside the raw store."""
    path = root / host / folder / f"{hour}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines))
    return path.relative_to(root).as_posix()


def normalise_raw_store(raw_dir):
    from company1.ingestion.normaliser import normalise_raw_store

    return normalise_raw_store(raw_dir, cameras())


def sha256(text):
    return hashlib.sha256(text.encode()).hexdigest()


def rejection_id(host, raw_ref, line):
    return sha256(f"rejection|1|{host}|{raw_ref}|{sha256(line)}")[:16]


def without_raw_ref(record):
    return {key: value for key, value in record.items() if key != "raw_ref"}


def parse_time(stamp):
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def check_section_3_types(record):
    """Rule 1 of 5.2: every field of section 3, except raw_ref, has its type."""
    assert record["record_type"] == "track_completed"
    assert record["schema_version"] == 1
    assert isinstance(record["record_id"], str) and len(record["record_id"]) == 16
    int(record["record_id"], 16)
    assert isinstance(record["camera_id"], int)
    assert record["source_topic"] == "com.axis.scene.object_track.v1"
    payload = record["payload"]
    assert isinstance(payload["track_id"], str)
    assert isinstance(payload["duration_s"], (int, float))
    assert payload["class_type"] is None or isinstance(payload["class_type"], str)
    assert payload["class_score"] is None or isinstance(payload["class_score"], float)
    for item in payload["classes"]:
        assert isinstance(item["type"], str)
        assert isinstance(item["score"], (int, float))
        assert isinstance(item["attributes"], dict)
    assert len(payload["path"]) >= 1
    for point in payload["path"]:
        assert set(point["box"]) == {"left", "top", "right", "bottom"}
    assert all(isinstance(t, str) for t in payload["frame_track_ids"])


def check_section_5_2_rules(record):
    payload = record["payload"]
    start, end = parse_time(payload["start_time"]), parse_time(payload["end_time"])
    parse_time(record["published_at"])
    times = [parse_time(point["t"]) for point in payload["path"]]
    assert start <= end  # rule 2
    assert times == sorted(times)  # rule 3
    assert times[0] == start and times[-1] == end
    for point in payload["path"]:  # rule 4
        box = point["box"]
        assert 0 <= box["left"] <= box["right"] <= 1
        assert 0 <= box["top"] <= box["bottom"] <= 1
    if payload["class_type"] is not None:  # rule 5
        assert 0 <= payload["class_score"] <= 1
    elapsed = (end - start).total_seconds()  # rule 6
    assert abs(payload["duration_s"] - elapsed) <= 0.15


@pytest.mark.issue(114)
def test_41_124_example_message_gives_the_example_record():
    example = json.loads((NORMALISER / "example-message.json").read_text())
    expected = json.loads((EXPECTED / "example-record.json").read_text())

    kind, record = normalise(json.dumps(example["message"]), raw_ref=example["raw_ref"])

    assert kind == "record"
    assert record == expected
    track_id = example["message"]["params"]["data"]["id"]
    assert record["record_id"] == sha256(f"track_completed|1|1|{track_id}")[:16]
    assert record["record_id"] == "3228c6d93f5fd498"
    assert record["raw_ref"].startswith(HALLWAY_HOST + "/")


@pytest.mark.issue(114)
def test_41_125_class_type_and_empty_lists_follow_the_mapping():
    edge = json.loads((NORMALISER / "edge-messages.json").read_text())

    records = {name: normalise(json.dumps(m))[1]["payload"] for name, m in edge.items()}

    # highest score, the first one on a tie
    assert (records["tie"]["class_type"], records["tie"]["class_score"]) == (
        "Human",
        0.5,
    )
    assert [c["type"] for c in records["tie"]["classes"]] == ["Human", "Head", "Bag"]
    no_class = records["no_class"]
    assert (no_class["class_type"], no_class["class_score"], no_class["classes"]) == (
        None,
        None,
        [],
    )
    assert records["no_parts"]["frame_track_ids"] == []


@pytest.mark.issue(114)
def test_41_126_every_record_has_section_3_types_and_meets_rules_in_5_2():
    edge = json.loads((NORMALISER / "edge-messages.json").read_text())
    lines = hallway_lines() + [json.dumps(m) for m in edge.values()]

    for line in lines:
        kind, record = normalise(line)
        assert kind == "record"
        check_section_3_types(record)
        check_section_5_2_rules(record)


@pytest.mark.issue(114)
def test_41_127_invalid_message_gives_one_rejection_and_no_record():
    example = json.dumps(
        json.loads((NORMALISER / "example-message.json").read_text())["message"]
    )
    cases = [(reason, line, HALLWAY_HOST) for reason, line in invalid_lines().items()]
    cases.append(("unknown_camera", example, OTHER_HOST))

    for reason, line, host in cases:
        raw_ref = f"{host}/{TRACKS}/2026-09-25T13.jsonl:3"
        kind, rejection = normalise(line, host=host, raw_ref=raw_ref)

        assert kind == "rejection", reason
        assert rejection["reason"] == reason
        assert rejection["schema_version"] == 1
        assert rejection["host"] == host
        assert rejection["raw_ref"] == raw_ref
        assert rejection["rejection_id"] == rejection_id(host, raw_ref, line)
        assert rejection["detail"]
        assert {"camera_id", "published_at"} <= set(rejection)
        # the same message again, from the same place, gives the same id
        assert normalise(line, host=host, raw_ref=raw_ref)[1] == rejection
        # identical messages elsewhere each give their own rejection
        elsewhere = [
            normalise(line, host=host, raw_ref=raw_ref[:-1] + "4"),
            normalise(line, host="third-camera.invalid", raw_ref=raw_ref),
        ]
        for kind, other in elsewhere:
            assert kind == "rejection"
            assert other["rejection_id"] != rejection["rejection_id"]
    assert rejection["camera_id"] is None  # unknown_camera


@pytest.mark.issue(114)
def test_41_128_hallway_recording_gives_exactly_the_expected_records(tmp_path):
    expected = [
        json.loads(line)
        for line in (EXPECTED / "hallway-records.jsonl").read_text().splitlines()
    ]

    raw_store_of(tmp_path, hallway_lines())

    records, rejections = normalise_raw_store(tmp_path)

    assert rejections == []
    by_id = sorted((without_raw_ref(r) for r in records), key=lambda r: r["record_id"])
    assert by_id == sorted(expected, key=lambda r: r["record_id"])
    assert sum(r["payload"]["class_type"] is None for r in records) == 6


@pytest.mark.issue(114)
def test_41_129_normalising_is_repeatable_and_replays_the_raw_store(tmp_path):
    lines = hallway_lines()
    later = lines[12:] + [invalid_lines()["missing_field:path"]]
    # written out of order: the replay goes by host and file name
    files = [
        (raw_store_of(tmp_path, later, hour="2026-09-25T14"), HALLWAY_HOST, later),
        (
            raw_store_of(tmp_path, lines[:12], hour="2026-09-25T13"),
            HALLWAY_HOST,
            lines[:12],
        ),
        (raw_store_of(tmp_path, lines[:2], host=OTHER_HOST), OTHER_HOST, lines[:2]),
    ]
    # the host comes from the path, raw_ref is <file>:<line> in the raw store
    in_order = [
        normalise(line, host=host, raw_ref=f"{name}:{number}")
        for name, host, content in sorted(files)
        for number, line in enumerate(content, start=1)
    ]

    first = normalise_raw_store(tmp_path)
    second = normalise_raw_store(tmp_path)

    assert first == second
    records, rejections = first
    assert records == [item for kind, item in in_order if kind == "record"]
    assert rejections == [item for kind, item in in_order if kind == "rejection"]
    assert len(records) == 24
    for record in records:
        assert record["raw_ref"].startswith(HALLWAY_HOST + "/")
        name, number = record["raw_ref"].rsplit(":", 1)
        line = (tmp_path / name).read_text().splitlines()[int(number) - 1]
        assert json.loads(line)["params"]["data"]["id"] == record["payload"]["track_id"]
    # the other host has no camera config and sorts before the hallway camera
    assert [(r["reason"], r["host"]) for r in rejections] == [
        ("unknown_camera", OTHER_HOST),
        ("unknown_camera", OTHER_HOST),
        ("missing_field:path", HALLWAY_HOST),
    ]


@pytest.mark.issue(114)
def test_41_158_unparseable_line_in_the_raw_store_gives_a_rejection(tmp_path):
    invalid = invalid_lines()
    raw_store_of(tmp_path, [hallway_lines()[0], invalid["missing_field:path"]])
    stored = raw_store_of(
        tmp_path, [invalid["unparseable_json"]], folder="_unparseable"
    )

    records, rejections = normalise_raw_store(tmp_path)

    assert len(records) == 1
    # the object_track folder is read before _unparseable
    assert [r["reason"] for r in rejections] == [
        "missing_field:path",
        "unparseable_json",
    ]
    assert rejections[1]["host"] == HALLWAY_HOST
    assert rejections[1]["raw_ref"] == f"{stored}:1"
    assert rejections[1]["rejection_id"] == rejection_id(
        HALLWAY_HOST, f"{stored}:1", invalid["unparseable_json"]
    )


# #597 CT1-FR139-03: normalise_frame(line, camera, raw_ref), data model 02,
# sections 5.1 and 12.2 (46-323 to 46-329). camera is a CameraConfig with
# image; the result is the frame record or the rejection (as_kind accepts a
# bare one or a ("frame" | "rejection", item) pair). Frames are synthetic (R3).
FRAME_FIELDS = {
    "record_type",
    "schema_version",
    "record_id",
    "camera_id",
    "frame_time",
    "published_at",
    "raw_ref",
    "image",
    "detections",
    "ended_track_ids",
}
REJECTION_FIELDS = {
    "rejection_id",
    "schema_version",
    "host",
    "camera_id",
    "published_at",
    "raw_ref",
    "reason",
    "detail",
}
FRAME_REF = "9/20261110T120000.000000Z.jsonl"


def normalise_frame(line, raw_ref, camera=None):
    from tests.python.ct1_support import as_kind, frame_camera

    from company1.ingestion.normaliser import normalise_frame

    return as_kind(normalise_frame(line, camera or frame_camera(), raw_ref))


def frame_record(line, raw_ref=f"{FRAME_REF}:1"):
    kind, item = normalise_frame(line, raw_ref)
    assert kind == "frame", item
    return item


def without_carries_bag(detection):
    return {key: value for key, value in detection.items() if key != "carries_bag"}


@pytest.mark.issue(597)
def test_46_323_every_valid_line_gives_exactly_the_frame_record():
    from tests.python.ct1_support import expected_frame_records, frame_lines

    for number, (line, expected) in enumerate(
        zip(frame_lines(), expected_frame_records()), start=1
    ):
        record = frame_record(line, f"{FRAME_REF}:{number}")
        assert set(record) == FRAME_FIELDS
        assert record == expected, number
    # the empty frame: the camera leaves detections out
    assert expected_frame_records()[0]["detections"] == []


@pytest.mark.issue(597)
def test_46_324_record_id_comes_from_the_place_in_the_buffer():
    from tests.python.ct1_support import frame_lines

    line = frame_lines()[1]
    first = frame_record(line, f"{FRAME_REF}:2")
    again = frame_record(line, "9/20261110T120010.000000Z.jsonl:1")

    digest = hashlib.sha256(f"frame|1|9|{FRAME_REF}:2".encode()).hexdigest()
    assert first["record_id"] == digest[:16]
    # same frame_time, another place: another frame
    assert first["frame_time"] == again["frame_time"]
    assert first["record_id"] != again["record_id"]
    assert frame_record(line, f"{FRAME_REF}:2") == first


@pytest.mark.issue(597)
@pytest.mark.parametrize(
    "case",
    [c for c in json.loads(
        (DATA / "samples_data/ct1/frames/frame-cases.json").read_text()
    )["valid"]],
    ids=lambda c: c["name"],
)  # fmt: skip
def test_46_325_detections_keep_track_class_and_box_only(case):
    record = frame_record(case["line"])

    # carries_bag is added by #1007 (FR-334) and checked by 47-CT3-138 to 140
    assert [without_carries_bag(d) for d in record["detections"]] == case["detections"]
    for detection in record["detections"]:
        assert set(detection) - {"carries_bag"} == {
            "object_track_id",
            "class_type",
            "class_score",
            "box",
        }


@pytest.mark.issue(597)
def test_46_326_ended_track_ids_list_the_track_ended_events():
    from tests.python.ct1_support import FRAME_CASES, frame_lines

    assert frame_record(frame_lines()[3])["ended_track_ids"] == [
        "00000000-0000-4000-8000-0000000000f2"
    ]
    assert frame_record(frame_lines()[1])["ended_track_ids"] == []
    for case in FRAME_CASES["valid"]:
        assert frame_record(case["line"])["ended_track_ids"] == case["ended_track_ids"]


@pytest.mark.issue(597)
@pytest.mark.parametrize(
    "case",
    json.loads((DATA / "samples_data/ct1/frames/frame-cases.json").read_text())[
        "invalid"
    ],
    ids=lambda c: c["name"],
)
def test_46_327_invalid_lines_give_a_rejection_with_its_reason(case):
    raw_ref = f"{FRAME_REF}:4"
    kind, rejection = normalise_frame(case["line"], raw_ref)

    assert kind == "rejection", rejection
    assert set(rejection) == REJECTION_FIELDS
    assert rejection["reason"] == case["reason"]
    assert rejection["host"] == "frame-camera.invalid"
    assert rejection["camera_id"] == 9
    assert rejection["raw_ref"] == raw_ref
    assert rejection["schema_version"] == 1
    assert rejection["published_at"] == case["published_at"]
    assert isinstance(rejection["detail"], str) and rejection["detail"]
    line_hash = hashlib.sha256(case["line"].encode()).hexdigest()
    key = f"rejection|1|frame-camera.invalid|{raw_ref}|{line_hash}"
    assert rejection["rejection_id"] == hashlib.sha256(key.encode()).hexdigest()[:16]


@pytest.mark.issue(597)
def test_46_328_frame_time_stepping_back_is_not_rejected():
    from tests.python.ct1_support import frame_lines

    lines = frame_lines()
    before = frame_record(lines[3], f"{FRAME_REF}:4")
    back = frame_record(lines[4], f"{FRAME_REF}:5")

    assert back["frame_time"] < before["frame_time"]
    assert back["frame_time"] == json.loads(lines[4])["params"]["data"]["timestamp"]


@pytest.mark.issue(597)
def test_46_329_camera_without_image_raises():
    # a setup error, not bad data (data model 02, section 12.3, point 7)
    from tests.python.ct1_support import frame_camera, frame_lines

    from company1.ingestion.normaliser import normalise_frame

    with pytest.raises(ValueError):
        normalise_frame(frame_lines()[1], frame_camera(image=None), f"{FRAME_REF}:1")


# #1007 CT3-FR334-01: each frame detection keeps the camera's carries_bag, true
# or null when not reported, and the frame record stays at schema version 1
# (FR-334, ADR 0021, data model 02, section 12.2) (47-CT3-138 to 140). A
# reported false is left open by FR-334 and not checked. The synthetic line has
# a Human with carries_bag true (b1), a Human without it (b2) and a detection
# without a class (b3). The key is read with [], never .get(), so a missing
# key fails until #1007 adds it.
BAG_FRAME = DATA / "samples_data/ct3/bag-handover/carries-bag-frames.jsonl"
BAG_REF = "9/20261120T100000.000000Z.jsonl:1"


def bag_detections():
    record = frame_record(BAG_FRAME.read_text().splitlines()[0], BAG_REF)
    return {d["object_track_id"][-2:]: d for d in record["detections"]}, record


@pytest.mark.issue(1007)
def test_47_ct3_138_reported_carries_bag_stays_true():
    detections, record = bag_detections()

    assert detections["b1"]["carries_bag"] is True
    assert detections["b1"]["class_type"] == "Human"
    assert record["schema_version"] == 1
    digest = hashlib.sha256(f"frame|1|9|{BAG_REF}".encode()).hexdigest()
    assert record["record_id"] == digest[:16]


@pytest.mark.issue(1007)
def test_47_ct3_139_omitted_carries_bag_becomes_null():
    detections, _ = bag_detections()

    assert "carries_bag" in detections["b2"]
    assert detections["b2"]["carries_bag"] is None
    # no class at all: nothing reported either
    assert detections["b3"]["class_type"] is None
    assert "carries_bag" in detections["b3"]
    assert detections["b3"]["carries_bag"] is None


@pytest.mark.issue(1007)
def test_47_ct3_140_frame_keeps_schema_version_and_existing_fields():
    from tests.python.ct1_support import expected_frame_records, frame_lines

    detections_seen = 0
    for number, (line, expected) in enumerate(
        zip(frame_lines(), expected_frame_records()), start=1
    ):
        record = frame_record(line, f"{FRAME_REF}:{number}")
        for detection in record["detections"]:
            assert "carries_bag" in detection, number
            detections_seen += 1

        assert set(record) == FRAME_FIELDS
        assert record["schema_version"] == 1
        assert record["record_id"] == expected["record_id"]
        assert {
            **record,
            "detections": [without_carries_bag(d) for d in record["detections"]],
        } == {
            **expected,
            "detections": [without_carries_bag(d) for d in expected["detections"]],
        }, number
    assert detections_seen > 0


@pytest.mark.issue(1007)
@pytest.mark.parametrize(
    "value",
    json.loads(BAG_FRAME.with_name("invalid-carries-bag-values.json").read_text()),
    ids=repr,
)
def test_48_ct3_42_invalid_carries_bag_type_rejects_frame(value):
    message = json.loads(BAG_FRAME.read_text().splitlines()[0])
    message["params"]["data"]["detections"][0]["class"]["carries_bag"] = value

    kind, rejection = normalise_frame(json.dumps(message), BAG_REF)

    assert kind == "rejection"
    assert rejection["reason"] == "wrong_type:detections.class.carries_bag"
