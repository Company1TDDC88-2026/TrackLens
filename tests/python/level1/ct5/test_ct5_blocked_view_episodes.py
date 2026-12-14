"""#1287, FR-405/406/408/411/412: Blocked camera view episodes.
49-CT5-40 to 49-CT5-52 (test issue #1309).

Test contract, derived from #1287, FR-405 (#1272), FR-406 (#1273), FR-408
(#1275), FR-409 (#1276), FR-411 (#1278), FR-412 (#1279), ADR 0024 and the
check of #1285 (test issue #1299). The developer of #1287 may revise it:

- company1.video.blocked_view.Runtime(camera_ids, buffer_dir, out, state_path,
  store, decode=...) checks every camera's folder <buffer_dir>/<camera_id>.
  step(now) samples each camera once (now is epoch seconds), then replaces
  the state file state_path and, when it has a new event,
  <out>/micro_event/blocked_view.rule.jsonl, both with os.replace.
- store is a ConfigurationStore; get and get_versioned are used, for type
  "blocked_view" with enabled and confirmation_seconds (#1286).
- The time of a sample is its segment's start in the buffer's index. Blocked
  samples at 0, 2, 4 and 6 s confirm a duration of 6 s at 6: event_time is 0
  and attributes.confirmation_time is 6, both written as
  YYYY-MM-DDThh:mm:ss.ffffffZ.
- event_id is company1.store.event_id.event_id's, with no track. The other
  attributes are confirmation_seconds, usable_regions, changed_regions,
  region_losses (numbers) and reference_version; the requirements do not name
  these keys.

The cases are fictional, in tests/data/samples_data/ct5/
blocked_view_episodes.json, and their events in tests/data/expected_results/
ct5/. A case that expects no event first checks that the confirm case gives
one. Recalibration after a settings change is #1288's (FR-410), so the cases
with a save end before it could matter. Missing production code raises
MissingEpisodes.
"""

import hashlib
import importlib
import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from tests.python.ct5_support import BLOCKED_VIEW, BlockedViewBuffer

ROOT = Path(__file__).resolve().parents[4]
DATA = json.loads(
    (ROOT / "tests/data/samples_data/ct5/blocked_view_episodes.json").read_text()
)
EXPECTED = json.loads(
    (ROOT / "tests/data/expected_results/ct5/blocked_view_episodes.json").read_text()
)
MODULE = "company1.video.blocked_view"
TYPE = "blocked_view"
EVENT_FILE = "blocked_view.rule.jsonl"
CAMERA = DATA["camera"]
ORIGIN = BLOCKED_VIEW["buffer"]["start"]
SEGMENT = BLOCKED_VIEW["buffer"]["segment_seconds"]
NO_OBSERVATION = ("missing", "unreadable", "repeated", "stale")

pytestmark = [
    pytest.mark.issue(1287),
]


class MissingEpisodes(AssertionError):
    """The #1287 episodes of Blocked camera view are not implemented."""


def runtime_class():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingEpisodes(f"#1287 requires {MODULE}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "Runtime"):
        raise MissingEpisodes(f"#1287 requires {MODULE}.Runtime")
    return module.Runtime


def stamp(seconds):
    moment = datetime.fromtimestamp(ORIGIN + seconds, UTC)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def seconds_of(text):
    return datetime.fromisoformat(text).timestamp() - ORIGIN


class Store:
    """The saved blocked_view settings per camera, as ConfigurationStore
    gives them."""

    def __init__(self, camera_ids, settings):
        self.saved = {}
        if settings is not None:
            for camera_id in camera_ids:
                self.saved[camera_id] = DATA["settings"] | settings

    def save(self, camera_id, changes):
        self.saved[camera_id] = self.saved[camera_id] | changes

    def get_versioned(self, camera_id, type):
        if type != TYPE or camera_id not in self.saved:
            return None, None
        values = {"camera_id": camera_id, **self.saved[camera_id]}
        content = json.dumps(values, sort_keys=True).encode()
        version = hashlib.sha256(content).hexdigest()[:16]
        return {"version": version, **values}, version

    def get(self, camera_id, type):
        return self.get_versioned(camera_id, type)[0]


def expanded(entries):
    """The entries with kind*n written out."""
    result = []
    for entry in entries:
        if isinstance(entry, str):
            kind, _, count = entry.partition("*")
            result.extend([kind] * int(count or 1))
        else:
            result.append(entry)
    return result


class Episodes:
    """One case driven as the 2-second loop drives the check, one step per
    sample. camera replaces the case's camera."""

    def __init__(self, folder, name, *, out=None, camera=CAMERA):
        self.name = name
        self.case = DATA["cases"][name]
        self.cameras = [int(c) for c in self.case.get("cameras", [camera])]
        self.lag = self.case.get("lag", DATA["lag"])
        self.store = Store(self.cameras, self.case.get("settings", {}))
        self.buffer_dir = folder / "buffer"
        self.buffers = {
            c: BlockedViewBuffer(self.buffer_dir / str(c)) for c in self.cameras
        }
        self.out = out or folder / "derived"
        self.state = folder / "state" / "blocked_view.json"
        self.state.parent.mkdir(parents=True)
        self.out.mkdir(parents=True, exist_ok=True)
        self.now = 0
        self.at = -DATA["calibration_samples"] * DATA["interval"]
        self.seen = {}
        self.start()

    def start(self):
        """A new runtime: the first start, or a restart."""
        self.runtime = runtime_class()(
            self.cameras,
            self.buffer_dir,
            self.out,
            self.state,
            self.store,
            decode=self.decode,
        )

    def decode(self, path):
        return self.buffers[int(Path(path).parent.name)].decode(path)

    def entries(self):
        """The case's samples, {camera: kind} each, with its skips and saves."""
        if "cameras" in self.case:
            kinds = [expanded(self.case["cameras"][str(c)]) for c in self.cameras]
            return [
                dict(zip(self.cameras, row, strict=True))
                for row in zip(*kinds, strict=True)
            ]
        [camera] = self.cameras
        return [
            {camera: entry} if isinstance(entry, str) else entry
            for entry in expanded(self.case["samples"])
        ]

    def deliver(self, entry):
        if "skip" in entry:
            self.at += entry["skip"]
        elif "save" in entry:
            for camera_id in self.cameras:
                self.store.save(camera_id, entry["save"])
        else:
            self.sample(entry)

    def sample(self, kinds):
        end = ORIGIN + self.at + SEGMENT
        for camera_id, kind in kinds.items():
            buffer = self.buffers[camera_id]
            if kind == "missing":
                buffer.prune()
                buffer.add("cover", end, present=False)
            elif kind == "unreadable":
                buffer.add("cover", end, readable=False)
            elif kind == "stale":
                buffer.add("cover", end)
            elif kind != "repeated":
                buffer.add(kind, end)
        lag = DATA["stale_lag"] if "stale" in kinds.values() else self.lag
        assert end + lag > self.now, "the case's time runs backwards"
        self.now = end + lag
        at, self.at = self.at, self.at + DATA["interval"]
        self.runtime.step(self.now)
        for event in self.published():
            self.seen.setdefault(event["event_id"], at)

    def calibrate(self):
        for _ in range(DATA["calibration_samples"]):
            self.sample(dict.fromkeys(self.cameras, "clear"))
        assert self.at == 0
        assert self.published() == []
        return self

    def run(self, restart=False):
        """The whole case; restart starts a new runtime before every entry."""
        self.calibrate()
        for entry in self.entries():
            if restart:
                self.start()
            self.deliver(entry)
        return self

    def event_bytes(self):
        path = self.out / "micro_event" / EVENT_FILE
        return path.read_bytes() if path.exists() else b""

    def published(self):
        return [json.loads(line) for line in self.event_bytes().splitlines()]

    def found(self):
        """[camera, event_time, confirmation_time] of each event, in seconds."""
        return [
            [
                event["camera_id"],
                seconds_of(event["event_time"]),
                seconds_of(event["attributes"]["confirmation_time"]),
            ]
            for event in self.published()
        ]

    def check(self):
        """The case's events, each once."""
        assert self.found() == EXPECTED["events"][self.name]
        ids = [event["event_id"] for event in self.published()]
        assert len(set(ids)) == len(ids)
        return self


def control(folder):
    """The confirm case gives its event, so that a check that publishes
    nothing cannot pass a case that expects none."""
    return Episodes(folder / "control", "confirm").run().check()


def test_49_ct5_40_blocked_at_0_2_4_6_gives_one_event_confirmed_at_6(tmp_path):
    episodes = Episodes(tmp_path / "confirm", "confirm").run().check()
    # published by the sample that confirms it, not earlier or later
    assert list(episodes.seen.values()) == [6]
    Episodes(tmp_path / "not_yet", "not_yet").run().check()


@pytest.mark.parametrize("name", ["duration_2", "duration_5", "duration_540"])
def test_49_ct5_41_confirmation_follows_the_saved_duration(tmp_path, name):
    episodes = Episodes(tmp_path, name).run().check()
    [[_, _, confirmed]] = EXPECTED["events"][name]
    assert list(episodes.seen.values()) == [confirmed]


def test_49_ct5_42_clear_sample_resets_pending_confirmation(tmp_path):
    Episodes(tmp_path, "clear_resets").run().check()


@pytest.mark.parametrize("reason", NO_OBSERVATION)
def test_49_ct5_43_no_observation_resets_pending_confirmation(tmp_path, reason):
    Episodes(tmp_path, f"pending_{reason}").run().check()


@pytest.mark.parametrize("gap", ["short", "long"])
def test_49_ct5_44_gap_over_4_seconds_interrupts_pending_confirmation(tmp_path, gap):
    Episodes(tmp_path, f"pending_gap_{gap}").run().check()


def test_49_ct5_45_open_episode_gives_no_further_event(tmp_path):
    Episodes(tmp_path, "long_cover").run().check()


@pytest.mark.parametrize("name", ["rearm", "two_clear"])
def test_49_ct5_46_third_clear_sample_rearms_and_a_later_episode_gets_its_own_id(
    tmp_path, name
):
    Episodes(tmp_path, name).run().check()


@pytest.mark.parametrize("reason", ["cover", *NO_OBSERVATION, "gap_long", "gap_short"])
def test_49_ct5_47_blocked_sample_no_observation_or_gap_resets_recovery(
    tmp_path, reason
):
    Episodes(tmp_path, f"recovery_{reason}").run().check()


@pytest.mark.parametrize("name", ["settings_duration", "settings_off_on"])
def test_49_ct5_48_settings_change_during_an_open_episode_gives_no_second_event(
    tmp_path, name
):
    Episodes(tmp_path, name).run().check()


@pytest.mark.parametrize("name", ["unsaved", "disabled", "disabled_mid_streak"])
def test_49_ct5_49_unsaved_or_disabled_camera_gives_no_event(tmp_path, name):
    control(tmp_path)
    Episodes(tmp_path / name, name).run().check()


def test_49_ct5_50_every_camera_has_its_own_episode(tmp_path):
    Episodes(tmp_path, "two_cameras").run().check()


def test_49_ct5_51_event_has_the_fr_412_shape(tmp_path):
    from company1.store.event_id import event_id

    episodes = Episodes(tmp_path, "confirm").run().check()
    [event] = episodes.published()
    _, version = episodes.store.get_versioned(CAMERA, TYPE)
    assert event["event_type"] == TYPE
    assert event["detector"] == "rule"
    assert event["camera_id"] == CAMERA
    assert event["config_version"] == version
    assert event["bounding_box"] == EXPECTED["box"]
    for field in EXPECTED["null_fields"]:
        assert field in event and event[field] is None, field
    assert event["event_time"] == stamp(0)
    assert event["event_id"] == event_id(
        camera_id=CAMERA,
        event_type=TYPE,
        detector="rule",
        event_time=stamp(0),
        schema_version=event["schema_version"],
        config_version=version,
    )
    attributes = event["attributes"]
    assert attributes["confirmation_time"] == stamp(6)
    assert (
        attributes["confirmation_seconds"] == DATA["settings"]["confirmation_seconds"]
    )
    regions = EXPECTED["regions"]
    assert {name: attributes[name] for name in regions} == regions
    losses = attributes["region_losses"]
    losses = list(losses.values()) if isinstance(losses, dict) else losses
    assert len(losses) == regions["usable_regions"]
    assert all(type(loss) in (int, float) for loss in losses)
    assert attributes["reference_version"] not in (None, "")


def test_49_ct5_52_recovery_leaves_the_published_event_unchanged(tmp_path):
    episodes = Episodes(tmp_path, "rearm").calibrate()
    entries = episodes.entries()
    for entry in entries[:4]:
        episodes.deliver(entry)
    written = episodes.event_bytes()
    assert len(written.splitlines()) == 1
    for entry in entries[4:7]:  # the three clear samples
        episodes.deliver(entry)
        assert episodes.event_bytes() == written
    for entry in entries[7:]:
        episodes.deliver(entry)
    assert episodes.event_bytes().splitlines()[0] == written.splitlines()[0]
    episodes.check()
