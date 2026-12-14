"""Approved independent examples for #158's keyword-only event-ID helper."""

import importlib.util
import json
from datetime import datetime
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[4] / "tests/data"
EXAMPLES = json.loads((DATA / "expected_results/ct1/event-id-vectors.json").read_text())
GRID = json.loads((DATA / "expected_results/ct1/grid-canonical-id.json").read_text())
INVALID = json.loads(
    (DATA / "mocks_data/ct1/detector-contract/event-id-invalid.json").read_text()
)
VECTORS = EXAMPLES["vectors"] + [dict(GRID, name="grid")]
BY_NAME = {v["name"]: v for v in VECTORS}
IDENTITY_CHANGES = [
    (BY_NAME["rule"], v) for v in VECTORS if v["name"].startswith("changed-")
] + [
    (BY_NAME["rule"], BY_NAME["statistical-null"]),
    (BY_NAME["statistical-null"], BY_NAME["statistical-baseline-change"]),
]


def shared_event_id():
    # Missing feature is an assertion; broken imports inside an existing helper fail.
    assert importlib.util.find_spec("company1.store.event_id") is not None, (
        "#158 shared event-ID helper is not implemented"
    )
    from company1.store.event_id import event_id

    return event_id


@pytest.mark.issue(158)
@pytest.mark.parametrize("example", VECTORS, ids=lambda v: v["name"])
def test_41_285_canonical_id_fixed_vectors(example):
    event_id = shared_event_id()
    assert event_id(**example["input"]) == example["event_id"]
    with pytest.raises(TypeError):
        event_id(*[example["input"].get(k) for k in EXAMPLES["field_order"]])


@pytest.mark.issue(158)
@pytest.mark.parametrize(
    "before,after", IDENTITY_CHANGES, ids=[v[1]["name"] for v in IDENTITY_CHANGES]
)
def test_41_286_canonical_id_changes_with_identity(before, after):
    event_id = shared_event_id()
    original = event_id(**before["input"])
    changed = event_id(**after["input"])
    assert original == before["event_id"]
    assert changed == after["event_id"]
    assert changed != original


@pytest.mark.issue(158)
@pytest.mark.parametrize("example", INVALID["required"], ids=lambda v: v["name"])
def test_41_326_canonical_id_rejects_invalid_required_values(example):
    event_id = shared_event_id()
    assert event_id(**BY_NAME["rule"]["input"]) == BY_NAME["rule"]["event_id"]
    # The architect requires rejection but does not prescribe an exception class.
    with pytest.raises(Exception):
        event_id(**example["input"])


@pytest.mark.issue(158)
@pytest.mark.parametrize("example", INVALID["event_time"], ids=lambda v: v["name"])
def test_41_327_canonical_id_rejects_invalid_event_time(example):
    event_id = shared_event_id()
    assert event_id(**BY_NAME["rule"]["input"]) == BY_NAME["rule"]["event_id"]
    arguments = dict(example["input"])
    if example["event_time_type"] == "datetime":
        arguments["event_time"] = datetime.fromisoformat(arguments["event_time"])
    with pytest.raises(Exception):
        event_id(**arguments)


# #593 CT1-FR143-02: a second track in the id (data model 01, section 9.3)
TWO_TRACK = EXAMPLES["two_track_vectors"]["vectors"]
TWO_TRACK_BASE = {
    k: v for k, v in TWO_TRACK[0]["input"].items() if k != "related_track_id"
}
TRACK_A = TWO_TRACK_BASE["object_track_id"]
WRONG_ORDER = [
    ("smaller", "00000000-0000-4000-8000-00000000000b", "00000000-0000-4000-8000-00000000000a"),
    ("equal", TRACK_A, TRACK_A),
    ("equal-apart-from-case", TRACK_A.upper(), TRACK_A),
    ("equal-apart-from-case-reversed", TRACK_A, TRACK_A.upper()),
    ("empty", TRACK_A, ""),
    # larger as written, smaller as lowercase strings
    ("case", "00000000-0000-4000-8000-00000000000B", "00000000-0000-4000-8000-00000000000a"),
]  # fmt: skip


@pytest.mark.issue(593)
@pytest.mark.parametrize("example", VECTORS, ids=lambda v: v["name"])
def test_46_300_no_related_track_keeps_every_id(example):
    event_id = shared_event_id()

    assert event_id(**example["input"], related_track_id=None) == example["event_id"]
    assert event_id(**example["input"]) == example["event_id"]


@pytest.mark.issue(593)
def test_46_301_related_track_is_appended_and_gives_its_own_id():
    event_id = shared_event_id()
    plain = event_id(**TWO_TRACK_BASE)

    for example in TWO_TRACK:
        related = example["input"]["related_track_id"]
        assert example["canonical_string"].endswith(f"|{related}")
        assert event_id(**example["input"]) == example["event_id"]
        assert example["event_id"] != plain
    # A-B and A-C with the same A
    assert TWO_TRACK[0]["event_id"] != TWO_TRACK[1]["event_id"]


@pytest.mark.issue(593)
@pytest.mark.parametrize(
    "first, second", [w[1:] for w in WRONG_ORDER], ids=[w[0] for w in WRONG_ORDER]
)
def test_46_302_related_track_not_larger_raises(first, second):
    event_id = shared_event_id()
    arguments = dict(TWO_TRACK_BASE, object_track_id=first)

    with pytest.raises(ValueError):
        event_id(**arguments, related_track_id=second)


# #1167 CT5-FR212-02: a camera-level event has no track (FR-204, FR-212,
# ADR 0022 decision 5). Test issue #1175.
TRACKLESS = json.loads(
    (DATA / "expected_results/ct5/trackless_event_id.json").read_text()
)
NO_TRACK = {k: v for k, v in TRACKLESS["input"].items() if k != "object_track_id"}


@pytest.mark.issue(1167)
def test_48_ct5_15_missing_track_hashes_as_empty_string():
    event_id = shared_event_id()
    assert "||camera_obstruction|" in TRACKLESS["canonical_string"]

    assert event_id(**NO_TRACK, object_track_id=None) == TRACKLESS["event_id"]
    assert event_id(**NO_TRACK) == TRACKLESS["event_id"]
    # only None and an omitted field mean no track; "" would collide with them
    with pytest.raises(ValueError):
        event_id(**NO_TRACK, object_track_id="")


@pytest.mark.issue(1167)
@pytest.mark.parametrize("given", [True, False], ids=["none", "omitted"])
def test_48_ct5_16_related_track_without_track_raises(given):
    event_id = shared_event_id()
    arguments = dict(NO_TRACK, object_track_id=None) if given else dict(NO_TRACK)
    assert event_id(**arguments) == TRACKLESS["event_id"]

    with pytest.raises(ValueError):
        event_id(**arguments, related_track_id=TRACKLESS["related_track_id"])
