"""Tests for the raw store: #46 CT1: FR-002 Ingest track updates from the
selected camera into the raw store, and #154 CT1: Name raw-store files by
arrival hour, with a host folder.

41-6 to 41-9 were written for #46 and are updated for #154; 41-165 to 41-167
are new for #154. #46 and #154 are implemented, so none is marked xfail. The
raw store has the layout of ADR 0009,
  <raw>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl
with the hour taken from the computer's clock when the message arrives. #154
names no interface, so the tests assume
  raw_store.append(root, host, line, now)
where host is the host capture connects to, line the text as received and now
the UTC time of arrival. 41-10 passes since #46. 42-115 is for #205 CT1:
Keep an unfinished append-file line from corrupting the next record.
Imports of company1 stay inside the tests, so a missing module fails the
test instead of the whole test run.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from tests.python.ct1_support import HOST, INVALID, TRACKS, UNFINISHED, message_lines

# the sample messages carry camera timestamps of 2026-10-01T09
ARRIVAL = datetime(2026, 10, 7, 14, 5, tzinfo=timezone.utc)


def store(root, lines, host=HOST, now=ARRIVAL):
    from company1.ingestion import raw_store

    for line in lines:
        raw_store.append(root, host, line, now)


def stored_files(root):
    return sorted(Path(root).rglob("*.jsonl"))


def stored_lines(root):
    return [line for f in stored_files(root) for line in f.read_text().splitlines()]


def file_names(root):
    return [f.relative_to(root).as_posix() for f in stored_files(root)]


@pytest.mark.issue(46)
@pytest.mark.issue(154)
def test_41_6_message_is_stored_unchanged(tmp_path):
    lines = message_lines()
    # a received text may end with a line break; it is not stored twice
    store(tmp_path, [line + "\n" for line in lines])

    assert sorted(stored_lines(tmp_path)) == sorted(lines)
    for f in stored_files(tmp_path):
        text = f.read_text()
        assert text.endswith("\n")
        assert "\n\n" not in text


@pytest.mark.issue(46)
@pytest.mark.issue(154)
def test_41_7_every_message_is_kept_in_order_per_topic(tmp_path):
    lines = []
    samples = [json.loads(line) for line in message_lines()]
    for seq in range(1000):
        message = json.loads(json.dumps(samples[seq % len(samples)]))
        # the camera's clock jumps between hours; arrival order is what counts
        message["params"]["timestamp"] = (
            f"2026-10-01T{9 + seq % 3:02d}:{seq % 60:02d}:00.000Z"
        )
        message["params"]["data"]["seq"] = seq
        lines.append(json.dumps(message, separators=(",", ":")))

    for host in [HOST, "192.0.2.10"]:
        store(tmp_path, lines, host=host)

    assert len(stored_lines(tmp_path)) == 2000
    assert len(stored_files(tmp_path)) == 4  # two topics for each host
    for f in stored_files(tmp_path):
        messages = [json.loads(line) for line in f.read_text().splitlines()]
        assert len({m["params"]["topic"] for m in messages}) == 1, f
        topic = messages[0]["params"]["topic"]
        expected = [
            line for line in lines if json.loads(line)["params"]["topic"] == topic
        ]
        assert [json.dumps(m, separators=(",", ":")) for m in messages] == expected


@pytest.mark.issue(46)
@pytest.mark.issue(154)
def test_41_8_raw_store_is_only_appended_to(tmp_path):
    lines = message_lines()

    store(tmp_path, lines[:2])
    before = {f: f.read_text() for f in stored_files(tmp_path)}
    # a restart of capture writes into the same raw store
    store(tmp_path, lines[2:], now=ARRIVAL + timedelta(minutes=1))

    assert sorted(stored_lines(tmp_path)) == sorted(lines)
    for f, text in before.items():
        assert f.read_text().startswith(text)


@pytest.mark.issue(46)
@pytest.mark.issue(154)
def test_41_9_message_without_topic_or_timestamp_is_not_dropped(tmp_path):
    no_topic = '{"jsonrpc":"2.0","id":"sub","result":{}}'
    track = json.loads(message_lines()[2])
    del track["params"]["timestamp"]
    no_timestamp = json.dumps(track)
    track["params"]["timestamp"] = "not a time"
    wrong_timestamp = json.dumps(track)

    store(tmp_path, [no_topic, no_timestamp, wrong_timestamp])

    assert sorted(stored_lines(tmp_path)) == sorted(
        [no_topic, no_timestamp, wrong_timestamp]
    )
    # the camera's timestamp never decides the file
    tracks = tmp_path / HOST / TRACKS / "2026-10-07T14.jsonl"
    assert tracks.read_text().splitlines() == [no_timestamp, wrong_timestamp]
    assert {f.name for f in stored_files(tmp_path)} == {"2026-10-07T14.jsonl"}


@pytest.mark.issue(154)
def test_41_165_message_goes_to_host_topic_and_arrival_hour(tmp_path):
    track = message_lines()[2]  # the camera says 2026-10-01T09

    store(tmp_path, [track])
    store(tmp_path, [track], host="192.0.2.10", now=ARRIVAL + timedelta(hours=1))

    # the host folder is the host string as given, the hour is the arrival hour
    assert file_names(tmp_path) == [
        f"192.0.2.10/{TRACKS}/2026-10-07T15.jsonl",
        f"{HOST}/{TRACKS}/2026-10-07T14.jsonl",
    ]


@pytest.mark.issue(154)
def test_41_166_clock_stepping_back_keeps_the_current_file(tmp_path):
    lines = []
    for seq in range(4):
        message = json.loads(message_lines()[2])
        message["params"]["data"]["seq"] = seq
        lines.append(json.dumps(message))

    store(tmp_path, lines[:1])
    # the computer's clock steps back into the hour before
    store(tmp_path, lines[1:2], now=ARRIVAL - timedelta(minutes=10))
    store(tmp_path, lines[2:3], now=ARRIVAL + timedelta(minutes=1))
    store(tmp_path, lines[3:], now=ARRIVAL + timedelta(hours=1))

    folder = tmp_path / HOST / TRACKS
    assert file_names(folder) == ["2026-10-07T14.jsonl", "2026-10-07T15.jsonl"]
    assert (folder / "2026-10-07T14.jsonl").read_text().splitlines() == lines[:3]
    assert (folder / "2026-10-07T15.jsonl").read_text().splitlines() == lines[3:]


@pytest.mark.issue(154)
def test_41_167_line_that_is_not_json_is_stored_as_unparseable(tmp_path):
    not_json = json.loads(INVALID.read_text())["unparseable_json"]

    store(tmp_path, [not_json])

    assert file_names(tmp_path) == [f"{HOST}/_unparseable/2026-10-07T14.jsonl"]
    assert stored_lines(tmp_path) == [not_json]


@pytest.mark.issue(46)
def test_41_10_subscription_uses_channel_and_topics_from_camera_config():
    from company1.ingestion.capture import subscribe_request

    # stands in for the camera config of #51, so this test does not need it
    camera = SimpleNamespace(
        channel_id=2, capture_topics=["com.axis.scene.object_track.v1"]
    )

    request = subscribe_request(camera)

    assert request["method"] == "data-hub_v1:subscribe"
    assert request["params"]["filters"] == [
        {
            "topics": ["com.axis.scene.object_track.v1"],
            "instanceFilter": [{"channel_id": 2}],
        }
    ]


@pytest.mark.issue(205)
def test_42_115_raw_store_ends_an_unfinished_last_line(tmp_path):
    before = (UNFINISHED / "raw.jsonl").read_bytes()  # ends without a newline
    path = tmp_path / HOST / TRACKS / "2026-10-07T14.jsonl"  # the arrival hour
    path.parent.mkdir(parents=True)
    path.write_bytes(before)
    track = message_lines()[2]

    store(tmp_path, [track])

    # the fragment keeps its own line; nothing is truncated or rewritten
    assert path.read_bytes() == before + b"\n" + track.encode() + b"\n"
