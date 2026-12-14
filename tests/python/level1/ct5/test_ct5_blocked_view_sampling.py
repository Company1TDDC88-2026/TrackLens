"""#1285, FR-400/401/402/411/414: Blocked camera view, sampling and
classification. 49-CT5-6 to 49-CT5-20 (test issue #1299).

Test contract, derived from #1285, FR-400 (#1267), FR-401 (#1268), FR-402
(#1269), FR-411 (#1278), FR-414 (#1281) and ADR 0024. The developer of #1285
may revise it:

company1.video.blocked_view is the visual check (ADR 0024, decision 3: its
own process, apart from the metadata processes). Pixels are 64 x 36
greyscale bytes, row by row, in 4 x 3 regions of 16 x 9.

- edge_pairs(pixels): the numeric positions of the neighbouring pixel pairs
  whose brightness differs by at least 24.
- build_reference(samples): the reference of the samples' pixels. A pair is
  in it when it is an edge in at least 12 of the 15 samples; a region is
  usable with at least 12 reference pairs. reference.ready is True with at
  least six usable regions; reference.usable_regions is their number.
- classify(pixels, reference): blocked, usable_regions, changed_regions and
  losses (numbers). A region is changed when it lost strictly more than half
  of its reference pairs; the sample is blocked when at least two-thirds of
  the usable regions changed.
- Check(buffer_dir, decode=...) checks one camera's buffer folder.
  decode(path) answers the segment's first frame as pixels, in memory, or
  None when it cannot be read. check.sample(now, enabled) samples the newest
  completed segment of the index once (now is epoch seconds) and answers an
  observation: valid, reason (None, or missing, unreadable, repeated or
  stale for no observation), interrupted (pending confirmation must reset)
  and classification (classify's answer, or None without a ready
  reference). Disabled, it decodes nothing. check.status is "Calibrating"
  or "Insufficient reference" until the reference is ready, then something
  else. check.export_state() is the state #1287 persists.

The images and buffers are fictional, built from tests/data/samples_data/
ct5/blocked_view.json; the expected results are in tests/data/
expected_results/ct5/blocked_view.json. A test that expects nothing to happen
first checks the case where it does. Missing production code raises
MissingBlockedView.
"""

import importlib
import importlib.util
import json

import pytest
from tests.python.ct5_support import (
    BLOCKED_VIEW,
    BLOCKED_VIEW_EXPECTED,
    BlockedViewBuffer,
    blocked_view_pixels,
)

MODULE = "company1.video.blocked_view"
TIMES = BLOCKED_VIEW["buffer"]
SAMPLES = TIMES["reference_samples"]
STATUS = BLOCKED_VIEW_EXPECTED["status"]
NOT_READY = set(STATUS.values())

pytestmark = [
    pytest.mark.issue(1285),
]


class MissingBlockedView(AssertionError):
    """The #1285 visual check is not implemented."""


def blocked_view():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingBlockedView(f"#1285 requires {MODULE}")
    module = importlib.import_module(MODULE)
    for name in ("edge_pairs", "build_reference", "classify", "Check"):
        if not hasattr(module, name):
            raise MissingBlockedView(f"#1285 requires {MODULE}.{name}")
    return module


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Whatever the check writes goes under tmp_path."""
    for name in ("BASELINE_DIR", "RULES_DIR", "DERIVED_DIR", "VIDEO_BUFFER_DIR"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))


def end_of(k):
    """The end of the k-th sampled segment: one every interval seconds."""
    return TIMES["start"] + k * TIMES["interval"]


def sample_time(k):
    return end_of(k) + TIMES["sample_lag"]


def reference(scene):
    return blocked_view().build_reference([blocked_view_pixels(scene)] * SAMPLES)


def check_of(buffer):
    return blocked_view().Check(buffer.folder, decode=buffer.decode)


def feed(check, buffer, scenes, first=0):
    """Index one segment per scene and sample it, as the 2-second loop
    does; the observations."""
    observations = []
    for k, scene in enumerate(scenes, first):
        buffer.add(scene, end_of(k))
        observations.append(check.sample(sample_time(k), enabled=True))
    return observations


def calibrated(folder):
    """A buffer and a check whose reference is ready from SAMPLES clear
    samples, at indexes 0 to SAMPLES - 1."""
    buffer = BlockedViewBuffer(folder)
    check = check_of(buffer)
    feed(check, buffer, ["clear"] * SAMPLES)
    assert check.status not in NOT_READY
    return buffer, check


def assert_expected(result, expected):
    assert result.blocked is expected["blocked"]
    assert result.usable_regions == expected["usable_regions"]
    assert result.changed_regions == expected["changed_regions"]


def assert_no_observation(observation, reason):
    assert observation.valid is False
    assert observation.reason == reason
    assert observation.interrupted is True
    assert observation.classification is None


def test_49_ct5_6_newest_completed_segment_sampled_through_index(tmp_path):
    buffer = BlockedViewBuffer(tmp_path / "buffer")
    check = check_of(buffer)
    buffer.add("clear", end_of(0) - 2)
    buffer.add("clear", end_of(0) - 1)
    newest = buffer.add("clear", end_of(0))
    assert check.sample(sample_time(0), enabled=True).valid is True
    assert buffer.decoded == [newest]

    buffer.add("clear", end_of(1) - 1)
    later = buffer.add("clear", end_of(1))
    assert check.sample(sample_time(1), enabled=True).valid is True
    assert buffer.decoded == [newest, later]


def test_49_ct5_7_each_segment_decoded_at_most_once(tmp_path):
    buffer = BlockedViewBuffer(tmp_path / "buffer")
    check = check_of(buffer)
    name = buffer.add("clear", end_of(0))
    assert check.sample(sample_time(0), enabled=True).valid is True
    again = check.sample(sample_time(1), enabled=True)
    assert again.valid is False
    assert again.reason == "repeated"
    assert buffer.decoded == [name]


def test_49_ct5_8_disabled_monitoring_decodes_nothing(tmp_path):
    buffer = BlockedViewBuffer(tmp_path / "buffer")
    check = check_of(buffer)
    name = buffer.add("clear", end_of(0))
    check.sample(sample_time(0), enabled=False)
    assert buffer.decoded == []
    assert check.status == STATUS["calibrating"]

    assert check.sample(sample_time(0), enabled=True).valid is True
    assert buffer.decoded == [name]


def test_49_ct5_9_calibrating_until_fifteen_distinct_valid_samples(tmp_path):
    buffer = BlockedViewBuffer(tmp_path / "buffer")
    check = check_of(buffer)
    assert check.status == STATUS["calibrating"]
    observations = feed(check, buffer, ["clear"] * (SAMPLES - 1))
    assert all(observation.valid for observation in observations)
    assert check.status == STATUS["calibrating"]

    feed(check, buffer, ["clear"], first=SAMPLES - 1)
    assert check.status not in NOT_READY


def test_49_ct5_10_edge_qualifies_at_difference_24_not_23():
    edge_pairs = blocked_view().edge_pairs
    for scene, count in BLOCKED_VIEW_EXPECTED["edge_pairs"].items():
        assert len(edge_pairs(blocked_view_pixels(scene))) == count, scene


@pytest.mark.parametrize("case", ["kept", "dropped"])
def test_49_ct5_11_pair_kept_in_12_of_15_samples_not_11(case):
    samples = [
        blocked_view_pixels(scene)
        for scene, repeats in BLOCKED_VIEW["persistence"][case]
        for _ in range(repeats)
    ]
    assert len(samples) == SAMPLES
    result = blocked_view().build_reference(samples)
    expected = BLOCKED_VIEW_EXPECTED["persistence"][case]
    assert result.ready is expected["ready"]
    assert result.usable_regions == expected["usable_regions"]


@pytest.mark.parametrize("scene", ["six_twelve", "five_twelve"])
def test_49_ct5_12_region_usable_at_12_pairs_ready_at_6_regions(tmp_path, scene):
    expected = BLOCKED_VIEW_EXPECTED["references"][scene]
    result = reference(scene)
    assert result.ready is expected["ready"]
    assert result.usable_regions == expected["usable_regions"]

    buffer = BlockedViewBuffer(tmp_path / "buffer")
    check = check_of(buffer)
    feed(check, buffer, [scene] * SAMPLES)
    if expected["ready"]:
        assert check.status not in NOT_READY
    else:
        assert check.status == STATUS["insufficient"]


def test_49_ct5_13_no_classification_before_reference_ready(tmp_path):
    buffer, check = calibrated(tmp_path / "ready")
    (covered,) = feed(check, buffer, ["cover"], first=SAMPLES)
    assert_expected(
        covered.classification, BLOCKED_VIEW_EXPECTED["classifications"]["cover"]
    )

    buffer = BlockedViewBuffer(tmp_path / "calibrating")
    check = check_of(buffer)
    observations = feed(check, buffer, ["clear"] * (SAMPLES - 1))
    assert [observation.classification for observation in observations] == [None] * (
        SAMPLES - 1
    )

    buffer = BlockedViewBuffer(tmp_path / "insufficient")
    check = check_of(buffer)
    feed(check, buffer, ["five_twelve"] * SAMPLES)
    assert check.status == STATUS["insufficient"]
    (covered,) = feed(check, buffer, ["cover"], first=SAMPLES)
    assert covered.classification is None


@pytest.mark.parametrize("case", ["four_of_six", "three_of_six"])
def test_49_ct5_14_blocked_at_two_thirds_of_usable_regions(case):
    expected = BLOCKED_VIEW_EXPECTED["classifications"][case]
    result = blocked_view().classify(
        blocked_view_pixels(expected["sample"]), reference(expected["reference"])
    )
    assert_expected(result, expected)


@pytest.mark.parametrize("case", ["over_half", "exactly_half", "clear"])
def test_49_ct5_15_region_changed_only_above_half_loss(case):
    expected = BLOCKED_VIEW_EXPECTED["classifications"][case]
    result = blocked_view().classify(
        blocked_view_pixels(expected["sample"]), reference(expected["reference"])
    )
    assert_expected(result, expected)


@pytest.mark.parametrize(
    "reason, prune",
    [("missing", True), ("missing", False), ("unreadable", False), ("repeated", False)],
)
def test_49_ct5_16_missing_unreadable_or_repeated_segment_is_no_observation(
    tmp_path, reason, prune
):
    buffer, check = calibrated(tmp_path / "control")
    (covered,) = feed(check, buffer, ["cover"], first=SAMPLES)
    assert covered.valid is True
    assert covered.classification.blocked is True

    buffer, check = calibrated(tmp_path / reason)
    if reason == "missing":
        if prune:
            buffer.prune()
        buffer.add("cover", end_of(SAMPLES), present=False)
    elif reason == "unreadable":
        buffer.add("cover", end_of(SAMPLES), readable=False)
    observation = check.sample(sample_time(SAMPLES), enabled=True)
    assert_no_observation(observation, reason)


@pytest.mark.parametrize("age", ["fresh_age", "stale_age"])
def test_49_ct5_17_segment_stale_when_end_over_4_seconds_before_sampling(tmp_path, age):
    buffer, check = calibrated(tmp_path / "buffer")
    buffer.add("cover", end_of(SAMPLES))
    observation = check.sample(end_of(SAMPLES) + TIMES[age], enabled=True)
    if age == "fresh_age":
        assert observation.valid is True
        assert observation.interrupted is True  # Sampling gap exceeds 4 seconds.
        assert observation.classification.blocked is True
    else:
        assert_no_observation(observation, "stale")


def test_49_ct5_18_no_observation_excluded_from_reference_learning(tmp_path):
    buffer = BlockedViewBuffer(tmp_path / "buffer")
    check = check_of(buffer)
    k = 0
    for valid in range(SAMPLES - 1):
        buffer.add("clear", end_of(k))
        assert check.sample(sample_time(k), enabled=True).valid is True
        k += 1
        if valid % 3 == 0:
            buffer.add("clear", end_of(k), readable=False)
            reason = "unreadable"
            now = sample_time(k)
        elif valid % 3 == 1:
            buffer.add("clear", end_of(k))
            reason = "stale"
            now = end_of(k) + TIMES["stale_age"]
        else:
            reason = "repeated"
            now = sample_time(k)
        assert check.sample(now, enabled=True).reason == reason
        # the next segment ends after a stale sample's time
        k += 2 if reason == "stale" else 1
    assert check.status == STATUS["calibrating"]

    buffer.add("clear", end_of(k))
    assert check.sample(sample_time(k), enabled=True).valid is True
    assert check.status not in NOT_READY


@pytest.mark.parametrize("gap", ["short_gap", "long_gap"])
def test_49_ct5_19_gap_over_4_seconds_between_valid_samples_interrupts(tmp_path, gap):
    buffer, check = calibrated(tmp_path / "buffer")
    last = sample_time(SAMPLES - 1)
    buffer.add("cover", end_of(SAMPLES - 1) + TIMES[gap])
    observation = check.sample(last + TIMES[gap], enabled=True)
    assert observation.valid is True
    assert observation.classification.blocked is True
    assert observation.interrupted is (gap == "long_gap")


def numeric(value):
    return isinstance(value, int | float) and not isinstance(value, bool)


def leaves(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from leaves(item)
    elif isinstance(value, list | tuple):
        yield value
        for item in value:
            yield from leaves(item)
    else:
        yield value


def test_49_ct5_20_state_holds_numbers_only_and_buffer_unchanged(tmp_path):
    module = blocked_view()
    for position in module.edge_pairs(blocked_view_pixels("clear")):
        parts = position if isinstance(position, tuple | list) else [position]
        assert parts and all(numeric(part) for part in parts), position

    buffer, check = calibrated(tmp_path / "buffer")
    (covered,) = feed(check, buffer, ["cover"], first=SAMPLES)
    buffer.add("cover", end_of(SAMPLES + 1), readable=False)
    check.sample(sample_time(SAMPLES + 1), enabled=True)
    result = covered.classification
    assert numeric(result.usable_regions) and numeric(result.changed_regions)
    losses = result.losses
    losses = losses.values() if isinstance(losses, dict) else losses
    assert losses and all(numeric(loss) for loss in losses)

    state = check.export_state()
    assert json.loads(json.dumps(state)) == state
    pixel_count = BLOCKED_VIEW["width"] * BLOCKED_VIEW["height"]
    images = [list(blocked_view_pixels(scene)) for scene in ("clear", "cover")]
    for leaf in leaves(state):
        assert not isinstance(leaf, bytes | bytearray | memoryview)
        if isinstance(leaf, list | tuple):
            assert len(leaf) != pixel_count
            assert list(leaf) not in images

    files = {path for path in tmp_path.rglob("*") if path.is_file()}
    assert files == set(buffer.written)
    for path, (content, mtime) in buffer.written.items():
        assert path.read_bytes() == content
        assert path.stat().st_mtime_ns == mtime
