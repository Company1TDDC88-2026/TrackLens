"""FR-234: frame Gathering episodes across membership changes and restarts.

Scoring is isolated at its existing seam; production episode decisions run.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from company1.derivation.frame_detectors import gathering as frame_gathering
from company1.statistics import gathering

DATA = Path(__file__).resolve().parents[3] / "data"
CASES = json.loads((DATA / "samples_data/ct4/gathering_episode_cases.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_episode_cases.json").read_text()
)
CONFIGURATION = CASES["configuration"]
ORIGIN = datetime.fromisoformat(CASES["origin"])
FRAMES = CASES["frames"]
TRACKS = CASES["tracks"]

pytestmark = pytest.mark.issue(880)


def at(offset):
    return (ORIGIN + timedelta(seconds=offset)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def offset(moment):
    return (datetime.fromisoformat(moment) - ORIGIN).total_seconds()


def box(x, y):
    half = TRACKS["box_half_size"]
    return {"left": x - half, "right": x + half, "top": y - half, "bottom": y + half}


def decisions(groups):
    return [
        [offset(g["moment"]), g["size"], g["publish"], g["continuation"]]
        for g in groups
    ]


@pytest.fixture
def judged(monkeypatch, tmp_path):
    """Record groups at the episode seam, retaining production decisions."""
    monkeypatch.setenv("BASELINE_DIR", str(tmp_path / "baselines"))
    groups = []
    judge = gathering.GatheringEpisodes.judge

    def record(episodes, group, configuration):
        result = judge(episodes, group, configuration)
        groups.append(group)
        return result

    monkeypatch.setattr(gathering.GatheringEpisodes, "judge", record)
    monkeypatch.setattr(
        frame_gathering,
        "score_group",
        lambda group, **kw: {"qualifies": group["size"] >= 4},
    )
    monkeypatch.setattr(frame_gathering, "gathering_event", lambda group: {})
    return groups


def frames(adapter, people, start, until):
    configuration = {**CONFIGURATION, "camera_id": CASES["camera_id"]}
    for t in range(start, until + 1):
        detections, ended = [], []
        for name, person in people.items():
            if t == person.get("until"):
                ended.append(name)
            if person["from"] <= t < person.get("until", float("inf")):
                x, y = [p for p in person["points"] if p[0] <= t][-1][1:]
                detections.append(
                    {"object_track_id": name, "class_type": "Human", "box": box(x, y)}
                )
        frame = {
            "camera_id": CASES["camera_id"],
            "frame_time": at(t),
            "record_id": f"frame-{t}",
            "detections": detections,
            "ended_track_ids": ended,
        }
        adapter.process(
            frame | {"schema_version": 1}, configuration | {"version": "fixture"}
        )


def test_47_ct4_189_frame_path_publishes_once_across_membership_changes(judged):
    adapter = frame_gathering.Gathering()
    frames(adapter, FRAMES["people"], 0, FRAMES["until"])
    assert decisions(judged) == EXPECTED["frames"]["judged"]
    (episode,) = adapter.export_state()["episodes"]
    assert episode["reported"] is True
    # A missing-frames reset keeps the episode; presence refreshes it again.
    after = FRAMES["until"] + 6
    frames(adapter, FRAMES["people"], after, after)
    (kept,) = adapter.export_state()["episodes"]
    assert kept == {**episode, "last_group_moment": (ORIGIN.timestamp() + after)}


@pytest.mark.parametrize("episodes", [True, False])
def test_47_ct4_190_frame_restart_restores_episodes_without_deciding_again(
    judged, episodes
):
    adapter = frame_gathering.Gathering()
    frames(adapter, FRAMES["people"], 0, FRAMES["until"])
    state = json.loads(json.dumps(adapter.export_state()))
    if not episodes:
        state.pop("episodes")
    restarted = frame_gathering.Gathering()
    restarted.restore_state(state)
    del judged[:]
    people = {**FRAMES["people"], **FRAMES["restart_people"]}
    frames(restarted, people, FRAMES["until"] + 1, FRAMES["restart_until"])
    key = "after_restart" if episodes else "after_restart_without_episodes"
    assert decisions(judged) == EXPECTED["frames"][key]
