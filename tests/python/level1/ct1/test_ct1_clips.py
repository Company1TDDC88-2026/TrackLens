"""Tests for the clip service: #48 CT1: FR-008 Cut event clip from the video
buffer, #49 CT1: FR-012 Store available pre-event footage when the event is
close to capture start, and the per-camera clips of #320 CT1: FR-048 Record
video, cut clips and take stills for every configured camera. Also covers
rule-event image selection (#635, FR-052) and the vehicle's blue box on vehicle
exit and entry images (#1188, FR-278).

The buffer holds one folder per camera, <VIDEO_BUFFER_DIR>/<camera_id>/.
The clip service's event store is replaced by FakeEventStore. Cutting and
taking images are stubbed, so no database or ffmpeg is needed. Imports of
company1 stay inside the tests, so a missing module fails the test instead of
the whole run. Shared CT1 test data and helpers are in tests/python/ct1_support.py.
"""

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from tests.python.ct1_support import START, VIDEO, record_segments

CAMERA = str(VIDEO["camera_id"])  # its folder in the video buffer (#320)


def event(name):
    data = VIDEO["events"][name]
    moment = START + data["offset_s"]
    return data["event_id"], moment


class FakeEventStore:
    """Stands in for the micro_event table: the clip service selects pending
    events and settles each one with status, path and clip start time. A
    SELECT gets the columns it names, in its order. Events are (event_id,
    moment), from the camera of VIDEO, or (event_id, moment, camera_id)."""

    def __init__(self, *events):
        self.rows = {
            event_id: {
                "event_id": event_id,
                "camera_id": camera_id[0] if camera_id else VIDEO["camera_id"],
                "object_track_id": event_id,
                "event_time": datetime.fromtimestamp(moment, timezone.utc),
                "bounding_box": {"left": 0, "top": 0, "right": 1, "bottom": 1},
                "detector": None,
                "event_type": None,
                "attributes": None,
                "clip_status": "pending",
                "clip_path": None,
                "clip_start_time": None,
                "image_path": None,
            }
            for event_id, moment, *camera_id in events
        }

    def execute(self, sql, params=None):
        # only the queries' own condition keeps settled events from coming back
        only_pending = "clip_status = 'pending'" in sql
        # the image pass (#328): clips without an image yet
        imageless = "image_path IS NULL" in sql
        if sql.lstrip().upper().startswith("SELECT"):
            names = re.search(r"SELECT\s+(.*?)\s+FROM", sql, re.S | re.I)[1]
            columns = [name.strip() for name in names.split(",")]
            found = [
                tuple(row[column] for column in columns)
                for row in self.rows.values()
                if (row["clip_status"] == "pending" or not only_pending)
                and (row["clip_path"] and not row["image_path"] or not imageless)
            ]
            return FakeResult(found)
        if len(params) == 2:
            image_path, event_id = params
            self.rows[event_id]["image_path"] = image_path
            return FakeResult([], rowcount=1)
        status, path, start, event_id = params
        if self.rows[event_id]["clip_status"] == "pending" or not only_pending:
            self.rows[event_id].update(
                clip_status=status, clip_path=path, clip_start_time=start
            )
            return FakeResult([], rowcount=1)
        return FakeResult([])


class FakeResult:
    # rowcount: how many rows an UPDATE changed, which the clip service checks
    # to find an event deleted while its clip was made (#949)
    def __init__(self, rows, rowcount=0):
        self.rows = rows
        self.rowcount = rowcount

    def fetchall(self):
        return self.rows


@pytest.fixture
def cuts(monkeypatch):
    """Replaces ffmpeg cutting and taking images; records every cut instead."""
    from company1.video import clips

    made = []

    def cut(chosen, target):
        made.append((list(chosen), target))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"clip")

    monkeypatch.setattr(clips, "cut", cut)
    monkeypatch.setattr(clips, "frame", lambda *_: b"image")
    return made


def settle(store, buffer_dir, clips_dir, now):
    from company1.video import clips

    return clips.step(store, buffer_dir, clips_dir, now=now, log=lambda _: None)


@pytest.mark.issue(48)
def test_41_116_no_clip_before_video_through_event_plus_five_seconds(tmp_path, cuts):
    event_id, moment = event("middle")
    store = FakeEventStore((event_id, moment))
    record_segments(tmp_path / CAMERA, until_offset_s=24)  # event + 3.6 s

    settled = settle(store, tmp_path, tmp_path / "clips", now=START + 24.5)

    assert settled == 0
    assert store.rows[event_id]["clip_status"] == "pending"
    assert cuts == []


@pytest.mark.issue(48)
@pytest.mark.issue(320)
def test_41_117_clip_covers_five_seconds_before_to_five_after_event(tmp_path, cuts):
    event_id, moment = event("middle")
    store = FakeEventStore((event_id, moment))
    record_segments(tmp_path / CAMERA, until_offset_s=30)

    settle(store, tmp_path, tmp_path / "clips", now=START + 30.5)

    row = store.rows[event_id]
    assert row["clip_status"] == "ready"
    assert row["clip_path"] == f"clips/{event_id}.mp4"
    [(chosen, _)] = cuts
    assert chosen[0].start <= moment - 5 and chosen[-1].end >= moment + 5
    # the clip starts at a segment boundary, at most one segment early
    lead = (moment - 5) - row["clip_start_time"].timestamp()
    assert 0 <= lead <= VIDEO["segment_s"]


@pytest.mark.issue(48)
@pytest.mark.issue(320)
def test_41_118_settled_clip_is_never_cut_twice(tmp_path, cuts):
    event_id, moment = event("middle")
    store = FakeEventStore((event_id, moment))
    record_segments(tmp_path / CAMERA, until_offset_s=30)

    first = settle(store, tmp_path, tmp_path / "clips", now=START + 30.5)
    # the clip service runs again, as after a restart
    second = settle(store, tmp_path, tmp_path / "clips", now=START + 31.5)

    assert (first, second) == (1, 0)
    assert len(cuts) == 1


@pytest.mark.issue(49)
@pytest.mark.issue(320)
def test_41_119_event_near_capture_start_gets_partial_clip(tmp_path, cuts):
    event_id, moment = event("near_start")  # 2 s after capture start
    store = FakeEventStore((event_id, moment))
    record_segments(tmp_path / CAMERA, until_offset_s=30)

    settle(store, tmp_path, tmp_path / "clips", now=START + 30.5)

    row = store.rows[event_id]
    assert row["clip_status"] == "partial"
    assert row["clip_path"] == f"clips/{event_id}.mp4"
    [(chosen, _)] = cuts
    assert chosen[0].start == START  # all the pre-event footage there is
    assert row["clip_start_time"].timestamp() == START


@pytest.mark.issue(49)
@pytest.mark.issue(320)
def test_41_120_event_near_start_does_not_wait_for_missing_footage(tmp_path, cuts):
    event_id, moment = event("near_start")
    store = FakeEventStore((event_id, moment))
    record_segments(tmp_path / CAMERA, until_offset_s=8)  # just past event + 5 s

    settled = settle(store, tmp_path, tmp_path / "clips", now=START + 8.5)

    assert settled == 1
    assert store.rows[event_id]["clip_status"] == "partial"


@pytest.mark.issue(320)
def test_42_95_clip_is_cut_from_the_event_cameras_folder(tmp_path, cuts):
    _, moment = event("middle")
    store = FakeEventStore(
        ("evt_camera_7", moment, 7),
        ("evt_camera_9", moment, 9),
        ("evt_camera_5", moment, 5),  # a camera with no video
    )
    record_segments(tmp_path / "7", until_offset_s=30)
    record_segments(tmp_path / "9", until_offset_s=30)

    # past the grace period, so an event without video settles too
    settle(store, tmp_path, tmp_path / "clips", now=START + 60)

    statuses = {event_id: row["clip_status"] for event_id, row in store.rows.items()}
    assert statuses == {
        "evt_camera_7": "ready",
        "evt_camera_9": "ready",
        "evt_camera_5": "unavailable",
    }
    folders = {target.stem: {s.path.parent for s in chosen} for chosen, target in cuts}
    assert folders == {
        "evt_camera_7": {tmp_path / "7"},
        "evt_camera_9": {tmp_path / "9"},
    }


@pytest.fixture
def settled_rule_event():
    event_id, moment = event("middle")
    store = FakeEventStore((event_id, moment))
    row = store.rows[event_id]
    row.update(
        detector="rule",
        clip_status="ready",
        clip_path=f"clips/{event_id}.mp4",
        clip_start_time=row["event_time"] - timedelta(seconds=5.4),
    )
    return store, row


@pytest.mark.issue(635)
def test_46_398_rule_image_never_looks_up_the_track(
    tmp_path, monkeypatch, settled_rule_event
):
    from company1.video import clips

    store, row = settled_rule_event
    track_path = Mock(return_value=[])
    frame = Mock(return_value=b"image")
    monkeypatch.setattr(clips, "track_path", track_path)
    monkeypatch.setattr(clips, "frame", frame)
    records_dir = tmp_path / "records"
    records_dir.mkdir()
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()

    clips.step(store, tmp_path, clips_dir, records_dir=records_dir)

    assert row["image_path"] == f"clips/{row['event_id']}.jpg"
    frame.assert_called_once_with(
        clips_dir / f"{row['event_id']}.mp4", 5.4, row["bounding_box"]
    )
    track_path.assert_not_called()


@pytest.mark.issue(635)
def test_46_399_imageless_selects_the_detector_column(settled_rule_event):
    from company1.video import clips

    store, row = settled_rule_event
    # The fake reads only the plain column names projected by the actual query.
    [selected] = store.execute(clips.IMAGELESS).fetchall()
    assert row["detector"] in selected, (
        "IMAGELESS must select the plain detector column"
    )


# #1188 (FR-278): the image of an event with attributes.vehicle_bounding_box
# also has the vehicle's box, in blue; the person's box stays red. The clip
# service reads the stored attributes column, which is null or lacks the key
# for older events. ffmpeg is replaced, so the tests read the filter it gets.
IMAGE_EVENTS = json.loads(
    (
        Path(__file__).resolve().parents[3]
        / "data/samples_data/ct3/vehicle-exit-entry-1188/image-events.json"
    ).read_text()
)


def drawn_boxes(arguments):
    """(colour, box) of every drawbox in the ffmpeg call's -vf filter."""
    chain = arguments[arguments.index("-vf") + 1]
    boxes = []
    for part in re.split(r"(?<!\\),", chain):
        name, _, options = part.partition("=")
        if name.strip() != "drawbox":
            continue
        values = dict(option.split("=", 1) for option in re.split(r"(?<!\\):", options))
        x, y, w, h = (float(values[k].split("*")[1]) for k in ("x", "y", "w", "h"))
        boxes.append(
            (values["color"], {"left": x, "top": y, "right": x + w, "bottom": y + h})
        )
    return boxes


def take_images(tmp_path, monkeypatch, *rows):
    """Run one image pass over settled rule events with these event types and
    attributes; returns the store and each event's drawn boxes."""
    from company1.video import clips

    _, moment = event("middle")
    store = FakeEventStore(*((f"evt_1188_{n}", moment) for n in range(len(rows))))
    for stored, (event_type, attributes) in zip(store.rows.values(), rows):
        stored.update(
            detector="rule",
            event_type=event_type,
            attributes=attributes,
            bounding_box=IMAGE_EVENTS["bounding_box"],
            clip_status="ready",
            clip_path=f"clips/{stored['event_id']}.mp4",
            clip_start_time=stored["event_time"] - timedelta(seconds=5.4),
        )
    calls = []

    def run(arguments, **_):
        calls.append(arguments)
        return SimpleNamespace(stdout=b"image")

    monkeypatch.setattr(clips.subprocess, "run", run)
    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    clips.step(store, tmp_path, clips_dir, log=lambda _: None)
    drawn = {}
    for arguments in calls:
        clip = Path(arguments[arguments.index("-i") + 1])
        drawn[clip.stem] = drawn_boxes(arguments)
    return store, drawn


def assert_boxes(drawn, expected):
    """The same colours and boxes, in any drawing order."""
    drawn, expected = (sorted(b, key=lambda box: box[0]) for b in (drawn, expected))
    assert [colour for colour, _ in drawn] == [colour for colour, _ in expected]
    for (_, actual), (_, wanted) in zip(drawn, expected):
        assert actual == pytest.approx(wanted, abs=1e-3)


@pytest.mark.issue(1188)
@pytest.mark.parametrize("event_type", ["vehicle_exit", "vehicle_entry"])
def test_49_ct3_4_vehicle_box_is_drawn_blue_next_to_the_red_person_box(
    tmp_path, monkeypatch, event_type
):
    attributes = {
        **IMAGE_EVENTS["attributes_before_1188"],
        "vehicle_bounding_box": IMAGE_EVENTS["vehicle_bounding_box"],
    }
    store, drawn = take_images(tmp_path, monkeypatch, (event_type, attributes))

    [row] = store.rows.values()
    assert row["image_path"] == f"clips/{row['event_id']}.jpg"
    assert_boxes(
        drawn[row["event_id"]],
        [
            ("red", IMAGE_EVENTS["bounding_box"]),
            ("blue", IMAGE_EVENTS["vehicle_bounding_box"]),
        ],
    )


@pytest.mark.issue(1188)
@pytest.mark.parametrize("attributes", ["without_key", "null"])
def test_49_ct3_5_vehicle_event_without_vehicle_box_gets_only_the_red_box(
    tmp_path, monkeypatch, attributes
):
    """Events stored, waiting or restored before #1188; the next event in the
    same pass still gets its image, so the clip service keeps running."""
    old = (
        IMAGE_EVENTS["attributes_before_1188"] if attributes == "without_key" else None
    )
    store, drawn = take_images(
        tmp_path,
        monkeypatch,
        ("vehicle_exit", old),
        ("vehicle_entry", old),
    )

    for row in store.rows.values():
        assert row["image_path"] == f"clips/{row['event_id']}.jpg"
        assert_boxes(drawn[row["event_id"]], [("red", IMAGE_EVENTS["bounding_box"])])


@pytest.mark.issue(1188)
def test_49_ct3_6_other_event_types_keep_one_red_box(tmp_path, monkeypatch):
    other = IMAGE_EVENTS["other_event"]
    store, drawn = take_images(
        tmp_path, monkeypatch, (other["event_type"], other["attributes"])
    )

    [row] = store.rows.values()
    assert row["image_path"] == f"clips/{row['event_id']}.jpg"
    assert_boxes(drawn[row["event_id"]], [("red", IMAGE_EVENTS["bounding_box"])])
