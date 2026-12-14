"""#553, FR-165 with FR-163, FR-166, FR-169 to FR-173, FR-175, FR-176 and
FR-179 to FR-181: Man down through the shared frame runtime (#1265,
test issue #1282), reusing the runtime checks from test issue #604.

Approved internal test contract: company1.derivation.frame_rules.FrameRulesRuntime(
frames_dir, out, cameras, store), where cameras come from
company1.config.load_cameras and store is the shared ConfigurationStore.
.step() reads every camera's new frames once and publishes its events to
<out>/micro_event/man_down.rule.jsonl. A restart is a new instance with the same
out. Nothing below that is replaced: the runtime reads the buffer with CT1's
read_frames (#598, company1.ingestion.frame_buffer), which passes each line to
normalise_frame (#597), and uses ManDownDetector (#549), the configuration
service (#551) and the event producer (#552). This test file never reads frame
files itself, and does not test read_frames' own file handling; CT1's #598
tests own that.

What the tests rely on, and where it comes from:

- The buffer layout, <FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl,
  lines stored as the camera sent them: ADR 0018, decisions 1 and 3.
- The frame.v1 lines are written as data model 02, sections 12.2 and 12.5
  describe them (params.data.timestamp, params.timestamp and detections with
  object_track_id, bounding_box and class), in the envelope of
  tests/data/samples_data/ct1/raw_store/messages.jsonl. They move to CT1's
  synthetic frames in tests/data/samples_data/ct1/frames/ when #597 and #598
  add them. No TrackEnded is written, because the raw shape of track_events is
  not documented; #549 tests TrackEnded on frame records.
- A saved version takes effect before the next frames are evaluated, and
  G_max is max_gap_seconds in config/defaults/man_down.json: data model 01,
  section 5 (#547). The
  tests copy the defaults folder and set max_gap_seconds in the copy.
- A gap in read_frames clears that camera's state: ADR 0018, decision 5.
- Restart restores the adapter's checkpoint and pending publications. The
  deterministic event id stops a second publication (#832, #834, #1265).
- Cutover starts the shared runtime only after the standalone runtime stops,
  retaining its progress, frame buffer and published event file.

46-226 also loads the published file into the event store and reads it
through the Query API, so it needs docker compose up -d. The others check the
published file. The live run on a real camera is a manual check, not here.
"""

import copy
import importlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402
from tests.python.ct4_support import (  # noqa: E402
    EXPECTED,
    SAMPLES,
    TRACK_NAMES,
    contract,
    offset,
    records,
)

from company1.api.app import create_app  # noqa: E402
from company1.config import load_cameras  # noqa: E402
from company1.derivation.frame_rules import FrameRulesRuntime  # noqa: E402
from company1.ingestion.frame_buffer import read_frames  # noqa: E402
from company1.rules.config import (  # noqa: E402
    ConfigurationStore,
    man_down_configuration,
)
from company1.store.load import step as load  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = json.loads(
    (ROOT / "tests/data/samples_data/ct4/man_down_runtime.json").read_text()
)
RUNTIME_EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct4/man_down_runtime.json").read_text()
)
CAMERAS = ROOT / "tests/data/samples_data/ct4/cameras"

pytestmark = [pytest.mark.issue(553), pytest.mark.issue(1265)]
ADAPTER = "company1.derivation.frame_detectors.man_down"


class MissingManDownAdapter(AssertionError):
    """The production adapter required by #1265 has not been implemented."""


def man_down_adapter():
    if importlib.util.find_spec(ADAPTER) is None:
        raise MissingManDownAdapter(f"#1265 requires {ADAPTER}")
    adapter = importlib.import_module(ADAPTER)
    assert adapter.NAME == "man_down"
    assert adapter.EVENT_FILES == ("man_down.rule.jsonl",)
    return adapter


def frame_line(record):
    """A record as the camera's frame.v1 message, the way capture stores it."""
    data = {"channel_id": 1, "timestamp": record["frame_time"]}
    if record["detections"]:
        data["detections"] = [
            {
                "object_track_id": d["object_track_id"],
                "bounding_box": d["box"],
            }
            | (
                {"class": {"type": d["class_type"], "score": d["class_score"]}}
                if d["class_type"] is not None
                else {}
            )
            for d in record["detections"]
        ]
    return json.dumps(
        {
            "jsonrpc": "2.0",
            "method": "data-hub_v1:topicSample",
            "params": {
                "data": data,
                "instance": {"channel_id": 1},
                "isHistorical": False,
                "subscriptionId": "subscription0",
                "timestamp": record["published_at"],
                "topic": "com.axis.scene.frame.v1",
            },
        }
    )


class Pipeline:
    """A frame buffer, a rules folder and an output folder for one test."""

    def __init__(
        self, tmp_path, monkeypatch, max_gap_seconds=None, *, start_runtime=True
    ):
        self.tmp = tmp_path
        self.frames = tmp_path / "frames"
        self.out = tmp_path / "derived"
        self.files = {}
        defaults = tmp_path / "defaults"
        shutil.copytree(ROOT / "config/defaults", defaults)
        man_down = defaults / "man_down.json"
        gap = RUNTIME["max_gap_seconds"] if max_gap_seconds is None else max_gap_seconds
        if man_down.exists():
            values = json.loads(man_down.read_text())
            values["max_gap_seconds"] = {"default": gap}
            man_down.write_text(json.dumps(values))
        monkeypatch.setenv("DEFAULTS_DIR", str(defaults))
        monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
        monkeypatch.setenv(
            "CAMERA_CONFIG",
            ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2)),
        )
        monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
        monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
        (tmp_path / "statistics").mkdir()
        (tmp_path / "baselines").mkdir()
        self.cameras = load_cameras(
            ",".join(str(CAMERAS / f"camera_{n}.json") for n in (1, 2))
        )
        self.store = ConfigurationStore()
        self.runtime = self.start() if start_runtime else None

    def start(self):
        man_down_adapter()
        runtime = FrameRulesRuntime(self.frames, self.out, self.cameras, self.store)
        assert "man_down" in runtime.adapters, "Man down adapter was not registered"
        assert runtime.adapter_files["man_down"] == {"man_down.rule.jsonl"}
        return runtime

    def save(self, camera, name):
        self.store.save(camera, "man_down", copy.deepcopy(RUNTIME["settings"][name]))

    def write(self, record):
        """Append a record's line to its camera's current file; a new file
        every frames_per_file lines, named later than the one before."""
        camera = record["camera_id"]
        name, count, number = self.files.get(
            camera, (None, RUNTIME["frames_per_file"], 0)
        )
        if count == RUNTIME["frames_per_file"]:
            name, count, number = (
                f"20261110T09{number:02d}00.000000Z.jsonl",
                0,
                number + 1,
            )
        path = self.frames / str(camera) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as sink:
            sink.write(frame_line(record) + "\n")
        self.files[camera] = (name, count + 1, number)

    def published(self):
        path = self.out / "micro_event" / "man_down.rule.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]

    def summary(self):
        return [
            {
                "camera": e["camera_id"],
                "track": TRACK_NAMES[e["object_track_id"]],
                "event_time": offset(e["event_time"]),
            }
            for e in self.published()
        ]


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    return Pipeline(tmp_path, monkeypatch)


def feed(pipeline, sequence, every_frame=False, save=None):
    """Save each camera's settings, write the sequence and step the runtime:
    after every frame, or once at the end. A frame with "set" first steps the
    runtime on what is written, then saves those settings."""
    save = save or pipeline.save
    spec = SAMPLES["sequences"][sequence]
    for camera in {frame["camera"] for frame in spec["frames"]}:
        save(camera, spec["configs"].get(str(camera), "a"))
    for frame, record in zip(spec["frames"], records(sequence)):
        if "set" in frame:
            pipeline.runtime.step()
            save(record["camera_id"], "b" if frame["set"] == "b" else "a")
        pipeline.write(record)
        if every_frame:
            pipeline.runtime.step()
    pipeline.runtime.step()
    return pipeline.summary()


def expected(sequence):
    return [
        {
            "camera": e["camera"],
            "track": e["track"],
            "event_time": float(e["event_time"]),
        }
        for e in EXPECTED[sequence]["events"]
    ]


def test_46_226_qualifying_sequence_is_published_stored_and_served(
    pipeline, conn, test_url
):
    frames = records("confirm_basic")
    pipeline.save(1, "a")
    for record in frames[:-1]:
        pipeline.write(record)
    pipeline.runtime.step()
    assert pipeline.published() == [], "an event before lying was confirmed"

    pipeline.write(frames[-1])
    pipeline.runtime.step()

    (event,) = pipeline.published()
    assert event["event_type"] == "man_down"
    assert event["detector"] == "rule"
    assert event["event_time"] == frames[3]["frame_time"]
    assert event["config_version"] == pipeline.store.get(1, "man_down")["version"]
    load(conn, pipeline.out, log=lambda _: None)
    with TestClient(create_app(dsn=test_url, clips_dir=pipeline.tmp)) as client:
        served = client.get(f"/events/{event['event_id']}")
        assert served.status_code == 200, served.text
        assert served.json()["event_time"] == event["event_time"]
        feed_ids = [e["event_id"] for e in client.get("/events/feed").json()["events"]]
        assert feed_ids == [event["event_id"]]


@pytest.mark.parametrize(
    "sequence",
    ["lying_only", "suppressed_then_rearmed", "short_upright_does_not_rearm"],
)
def test_46_227_only_confirmed_transitions_publish(pipeline, sequence):
    assert feed(pipeline, sequence) == expected(sequence)
    ids = [e["event_id"] for e in pipeline.published()]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize(
    "sequence",
    ["independent_cameras", "independent_cameras_both_fire", "disabled_camera"],
)
def test_46_228_cameras_keep_their_own_state_and_switch(pipeline, sequence):
    assert feed(pipeline, sequence) == expected(sequence)


@pytest.mark.parametrize(
    "case",
    RUNTIME_EXPECTED["between_upright_and_lying"],
    ids=lambda case: case["id"],
)
def test_46_229_only_a_successful_save_resets_the_camera(pipeline, case):
    frames = records("confirm_basic")
    client = TestClient(create_app(), raise_server_exceptions=False)
    try:
        route = "/cameras/1/rules/man_down"
        saved = client.put(route, json=RUNTIME["settings"]["a"] | {"version": None})
        assert saved.status_code == 200, saved.text
        version = saved.json()["version"]
        for record in frames[:3]:
            pipeline.write(record)
        pipeline.runtime.step()

        if case["action"] == "save_b":
            answer = client.put(
                route, json=RUNTIME["settings"]["b"] | {"version": version}
            )
            assert answer.status_code == 200, answer.text
        elif case["action"] == "save_invalid":
            answer = client.put(route, json=RUNTIME["invalid"] | {"version": version})
            assert answer.status_code == 422, answer.text
        elif case["action"] == "save_stale":
            answer = client.put(
                route, json=RUNTIME["settings"]["b"] | {"version": None}
            )
            assert answer.status_code == 409, answer.text
        else:
            assert client.get(route).status_code == 200

        for record in frames[3:]:
            pipeline.write(record)
        pipeline.runtime.step()
    finally:
        client.close()

    assert pipeline.summary() == [
        {**e, "event_time": float(e["event_time"])} for e in case["events"]
    ]


@pytest.mark.parametrize("case", RUNTIME_EXPECTED["g_max"], ids=lambda c: c["id"])
def test_46_230_g_max_comes_from_the_backend_setting(tmp_path, monkeypatch, case):
    pipeline = Pipeline(tmp_path, monkeypatch, case["max_gap_seconds"])
    assert (tmp_path / "defaults" / "man_down.json").exists(), (
        "config/defaults/man_down.json is missing"
    )

    result = feed(pipeline, case["sequence"])

    assert result == [
        {**e, "event_time": float(e["event_time"])} for e in case["events"]
    ]


@pytest.mark.parametrize("case", RUNTIME_EXPECTED["pruned"], ids=lambda c: c["id"])
def test_46_231_pruned_file_at_the_cursor_clears_the_camera(pipeline, case):
    frames = records("confirm_basic")
    per_file = RUNTIME["frames_per_file"]
    pipeline.save(1, "a")
    for record in frames[:per_file]:
        pipeline.write(record)
    pipeline.runtime.step()

    if case["prune"]:
        (first,) = (pipeline.frames / "1").glob("*.jsonl")
        first.unlink()
    for record in frames[per_file:]:
        pipeline.write(record)
    pipeline.runtime.step()

    assert pipeline.summary() == [
        {**e, "event_time": float(e["event_time"])} for e in case["events"]
    ]


@pytest.mark.parametrize(
    "sequence",
    ["frame_time_irregular", "suppressed_then_rearmed", "version_after_event"],
)
def test_46_232_pace_of_reading_does_not_change_events(tmp_path, monkeypatch, sequence):
    at_once = feed(Pipeline(tmp_path / "once", monkeypatch), sequence)
    one_by_one = feed(
        Pipeline(tmp_path / "each", monkeypatch), sequence, every_frame=True
    )
    assert at_once == one_by_one == expected(sequence)


@pytest.mark.parametrize("stop_after", [5, 7], ids=["pending_lying", "after_event"])
def test_46_233_restart_rebuilds_state_and_publishes_once(pipeline, stop_after):
    frames = records("suppressed_then_rearmed")
    pipeline.save(1, "a")
    for record in frames[:stop_after]:
        pipeline.write(record)
    pipeline.runtime.step()

    pipeline.runtime = pipeline.start()
    for record in frames[stop_after:]:
        pipeline.write(record)
    pipeline.runtime.step()
    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()

    assert pipeline.summary() == expected("suppressed_then_rearmed")


def test_46_234_no_saved_configuration_behaves_as_the_saved_defaults(
    tmp_path, monkeypatch
):
    unsaved = Pipeline(tmp_path / "unsaved", monkeypatch)
    defaults = json.loads((tmp_path / "unsaved/defaults/man_down.json").read_text())
    settings = {
        name: value["default"]
        for name, value in defaults.items()
        if name != "max_gap_seconds"
    }
    for record in records("suppressed_then_rearmed"):
        unsaved.write(record)
    unsaved.runtime.step()

    saved = Pipeline(tmp_path / "saved", monkeypatch)
    saved.store.save(1, "man_down", settings)
    for record in records("suppressed_then_rearmed"):
        saved.write(record)
    saved.runtime.step()

    assert unsaved.summary() == saved.summary()


@pytest.mark.issue(659)
@pytest.mark.parametrize("restart", [False, True], ids=["live", "replay"])
def test_46_454_two_people_publish_once_when_one_loses_human(pipeline, restart):
    frames = records("two_people_lose_one_class")
    pipeline.save(1, "a")
    for frame in frames[:6]:
        pipeline.write(frame)
    pipeline.runtime.step()
    assert pipeline.published() == [], "an event before lying was confirmed"

    if restart:
        pipeline.runtime = pipeline.start()
    pipeline.write(frames[6])
    pipeline.runtime.step()
    published = pipeline.published()
    first_lying = frames[3]
    assert len(published) == 2
    assert len({event["event_id"] for event in published}) == 2
    assert {event["object_track_id"]: event["bounding_box"] for event in published} == {
        detection["object_track_id"]: detection["box"]
        for detection in first_lying["detections"]
    }
    for event in published:
        assert event["event_time"] == first_lying["frame_time"]
        assert event["camera_id"] == first_lying["camera_id"]
        assert event["event_type"] == "man_down"
        assert event["class_type"] == "Human"

    pipeline.write(frames[7])
    pipeline.runtime.step()
    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()
    assert pipeline.published() == published


@pytest.mark.issue(659)
def test_46_455_missing_class_is_preserved_for_other_frame_consumers(
    tmp_path, monkeypatch
):
    pipeline = Pipeline(tmp_path, monkeypatch, start_runtime=False)
    frames = records("two_people_lose_one_class")
    pipeline.save(1, "a")
    for frame in frames:
        pipeline.write(frame)

    detector = contract("ManDownDetector", 659)()
    settings = man_down_configuration(pipeline.store, 1)
    for (kind, record, _), original in zip(
        read_frames(pipeline.frames, pipeline.cameras[0]), frames, strict=True
    ):
        assert kind == "frame"
        before = copy.deepcopy(record)
        detector.process(record, settings)
        assert record == before
        assert {
            detection["object_track_id"]: detection["class_type"]
            for detection in record["detections"]
        } == {
            detection["object_track_id"]: detection["class_type"]
            for detection in original["detections"]
        }


@pytest.mark.issue(659)
@pytest.mark.parametrize("restart", [False, True], ids=["live", "replay"])
def test_46_456_frame_buffer_gap_forgets_human_qualification(pipeline, restart):
    frames = records("classification_after_frame_buffer_gap")
    pipeline.save(1, "a")
    split = RUNTIME["frames_per_file"]
    for frame in frames[:split]:
        pipeline.write(frame)
    pipeline.runtime.step()
    (old_file,) = (pipeline.frames / "1").glob("*.jsonl")
    old_file.unlink()

    for frame in frames[split:]:
        pipeline.write(frame)
    pipeline.runtime.step()
    if restart:
        pipeline.runtime = pipeline.start()
        pipeline.runtime.step()

    assert pipeline.published() == []


@pytest.mark.issue(659)
def test_46_457_replay_starts_after_the_configuration_boundary(pipeline):
    frames = records("classification_after_frame_buffer_gap")
    pipeline.save(1, "a")
    split = RUNTIME["frames_per_file"]
    for frame in frames[:split]:
        pipeline.write(frame)
    pipeline.runtime.step()

    pipeline.save(1, "b")
    for frame in frames[split:]:
        pipeline.write(frame)
    pipeline.runtime.step()
    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()

    assert pipeline.published() == []


@pytest.mark.parametrize("stop_after", [5, 7], ids=["pending_lying", "after_event"])
@pytest.mark.parametrize("configuration_change", [None, "before_stop", "while_stopped"])
def test_49_ct4_10_standalone_cutover_keeps_pending_and_published_events(
    tmp_path, monkeypatch, stop_after, configuration_change
):
    pipeline = Pipeline(tmp_path, monkeypatch, start_runtime=False)
    pipeline.save(1, "a")
    frames = records("suppressed_then_rearmed")
    legacy = contract("ManDownRuntime", 553)(
        pipeline.frames, pipeline.out, pipeline.cameras, pipeline.store
    )
    for record in frames[:3]:
        pipeline.write(record)
    legacy.step()
    if configuration_change == "before_stop":
        pipeline.save(1, "b")
    for record in frames[3:stop_after]:
        pipeline.write(record)
    legacy.step()
    del legacy  # Stop the old writer before starting the shared runtime.

    progress = json.loads((pipeline.out / "man_down_state.json").read_text())
    (old_camera,) = [entry for entry in progress["cameras"] if entry["camera_id"] == 1]
    event_file = pipeline.out / "micro_event" / "man_down.rule.jsonl"
    before = event_file.read_bytes() if event_file.exists() else b""
    already_published = stop_after == 7 and configuration_change != "before_stop"
    assert len(pipeline.published()) == int(already_published)
    if configuration_change == "while_stopped":
        pipeline.save(1, "b")

    pipeline.runtime = pipeline.start()
    assert pipeline.runtime.adapter_positions["man_down"][1]["cursor"] == tuple(
        old_camera["cursor"]
    ), "handover must resume the old cursor, not start a fresh buffer replay"
    for record in frames[stop_after:]:
        pipeline.write(record)
    pipeline.runtime.step()
    wanted = expected("suppressed_then_rearmed")
    if configuration_change and not already_published:
        wanted = wanted[1:]
    assert pipeline.summary() == wanted
    assert event_file.read_bytes().startswith(before)
    published = event_file.read_bytes()

    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()
    assert event_file.read_bytes() == published


class PublicationCrash(BaseException):
    """Stop the process before publication is acknowledged in its checkpoint."""


@pytest.mark.parametrize("crash_at", ["before_write", "after_write"])
def test_49_ct4_11_publication_retry_keeps_each_event_once(
    pipeline, monkeypatch, crash_at
):
    from company1.derivation import watch

    pipeline.save(1, "a")
    frames = records("suppressed_then_rearmed")
    for record in frames[:7]:
        pipeline.write(record)

    real_publish = watch.publish
    attempted = []

    def publish_with_crash(events_dir, events, **kwargs):
        if kwargs.get("filename") == "man_down.rule.jsonl":
            assert events, "the fault must interrupt a real Man down publication"
            attempted.extend(copy.deepcopy(events))
            if crash_at == "before_write":
                raise PublicationCrash
        real_publish(events_dir, events, **kwargs)
        if kwargs.get("filename") == "man_down.rule.jsonl":
            raise PublicationCrash

    with monkeypatch.context() as fault:
        fault.setattr(watch, "publish", publish_with_crash)
        with pytest.raises(PublicationCrash):
            pipeline.runtime.step()

    (first,) = attempted
    assert pipeline.published() == ([] if crash_at == "before_write" else [first])
    event_file = pipeline.out / "micro_event" / "man_down.rule.jsonl"
    before = event_file.read_bytes() if event_file.exists() else b""
    checkpoint = json.loads(
        (pipeline.out / "frame_detectors" / "man_down.json").read_text()
    )
    assert checkpoint["pending"] == [first]
    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()
    assert pipeline.published() == [first]
    assert event_file.read_bytes().startswith(before)
    published = event_file.read_bytes()
    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()
    assert event_file.read_bytes() == published

    for record in frames[7:]:
        pipeline.write(record)
    pipeline.runtime.step()
    pipeline.runtime = pipeline.start()
    pipeline.runtime.step()
    assert pipeline.summary() == expected("suppressed_then_rearmed")
    ids = [event["event_id"] for event in pipeline.published()]
    assert len(ids) == len(set(ids)) == 2
    assert event_file.read_bytes().startswith(before)
