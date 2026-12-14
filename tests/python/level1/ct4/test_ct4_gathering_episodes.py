"""FR-234: one existing episode's inclusive continuation limits (#880).

Proposed pure test interface, since Gathering is not implemented on main:
is_episode_continuation(episode, group, *, r_gather, t_gap) returns a bool.
Both mappings carry camera_id/common_point; the episode has last_group_moment
and the group has moment (observation seconds). This only tests the matching
predicate for one episode in a single path, not publication or restoration.
"""

import copy
import importlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from company1.statistics.gathering import GatheringEpisodes

DATA = Path(__file__).resolve().parents[3] / "data"
MODULE = "company1.statistics.gathering"
SAMPLE = json.loads((DATA / "samples_data/ct4/gathering_episodes.json").read_text())
EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_episodes.json").read_text()
)


class MissingGatheringEpisodeFunction(AssertionError):
    """The Gathering continuation predicate has not been implemented."""


@pytest.mark.issue(880)
@pytest.mark.parametrize("case", SAMPLE["groups"])
def test_47_ct4_7_gathering_episode_continuation_has_inclusive_limits(case):
    try:
        gathering = importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        raise MissingGatheringEpisodeFunction(
            f"#880 requires {MODULE}.is_episode_continuation"
        ) from error

    continuation = getattr(gathering, "is_episode_continuation", None)
    if continuation is None:
        raise MissingGatheringEpisodeFunction(
            f"#880 requires {MODULE}.is_episode_continuation"
        )

    # The boundary is an exactly representable 3-4-5 triangle scaled by 1/16:
    # offsets (0.1875, 0.25), Euclidean radius 0.3125, and an integer 60 s gap.
    actual = continuation(
        SAMPLE["episode"],
        SAMPLE["groups"][case],
        r_gather=SAMPLE["r_gather"],
        t_gap=SAMPLE["t_gap"],
    )

    assert actual is EXPECTED[case]


CASES = json.loads((DATA / "samples_data/ct4/gathering_episode_cases.json").read_text())
CASES_EXPECTED = json.loads(
    (DATA / "expected_results/ct4/gathering_episode_cases.json").read_text()
)
CONFIGURATION = CASES["configuration"]
ORIGIN = datetime.fromisoformat(CASES["origin"])


def seconds(offset):
    return (ORIGIN + timedelta(seconds=offset)).timestamp()


def judged(offset, point, *, size=3, publish_allowed=True, camera=1):
    """A judged group after its score (#878)."""
    return {
        "camera_id": camera,
        "moment": (ORIGIN + timedelta(seconds=offset)).strftime(
            "%Y-%m-%dT%H:%M:%S.%fZ"
        ),
        "track_ids": [f"p{index}" for index in range(size)],
        "size": size,
        "common_point": list(point),
        "publish_allowed": publish_allowed,
    }


def present(episodes, offset, point, camera=1):
    return episodes.refresh(
        camera,
        point,
        seconds(offset),
        r_gather=CONFIGURATION["r_gather"],
        t_gap=CONFIGURATION["t_gap"],
    )


def decision(group):
    return group["publish"], group["continuation"]


@pytest.mark.issue(880)
@pytest.mark.parametrize("reverse", [False, True])
def test_47_ct4_182_nearest_episode_wins_with_stable_ties(reverse):
    selection = CASES["selection"]

    def chosen(names):
        episodes = GatheringEpisodes()
        stored = [
            {**e, "camera_id": 1, "last_group_moment": e["start"]}
            for e in selection["episodes"]
            if names is None or e["episode_id"] in names
        ]
        episodes.restore_state(stored[::-1] if reverse else stored)
        before = {e["episode_id"]: e["last_group_moment"] for e in stored}
        episode = episodes.refresh(
            1,
            selection["point"],
            selection["moment"],
            r_gather=CONFIGURATION["r_gather"],
            t_gap=CONFIGURATION["t_gap"],
        )
        after = {e["episode_id"]: e["last_group_moment"] for e in episodes.episodes}
        # No merging, and only the selected episode is refreshed.
        assert after.keys() == before.keys()
        assert after == {**before, episode["episode_id"]: selection["moment"]}
        return episode["episode_id"]

    assert chosen(None) == CASES_EXPECTED["selection"]
    assert chosen(selection["without_ties"]) == CASES_EXPECTED["selection_without_ties"]


@pytest.mark.issue(880)
def test_47_ct4_183_anchor_stays_fixed_and_radius_limit_is_inclusive():
    drift = CASES["drift"]
    episodes = GatheringEpisodes()
    first = judged(0, drift["anchor"])
    episode = episodes.judge(first, CONFIGURATION)
    assert present(episodes, 10, drift["at_limit"]) is episode
    assert episode["common_point"] == drift["anchor"]
    assert present(episodes, 20, drift["beyond"]) is None
    # Beyond the anchor, a new event still needs normal qualification.
    ordinary = judged(25, drift["beyond"], publish_allowed=False)
    episodes.judge(ordinary, CONFIGURATION)
    assert decision(ordinary) == (False, False)
    qualifying = judged(26, drift["beyond"])
    episodes.judge(qualifying, CONFIGURATION)
    assert decision(qualifying) == (True, True)
    assert len(episodes.episodes) == 2


@pytest.mark.issue(880)
def test_47_ct4_184_presence_refresh_only_updates_last_group_moment():
    point = CASES["drift"]["anchor"]
    episodes = GatheringEpisodes()
    episode = episodes.judge(judged(0, point, size=4), CONFIGURATION)
    saved = copy.deepcopy(episode)
    # Other members and a non-anomalous size, without a confirmation wait.
    assert present(episodes, 20, point) is episode
    assert episode == {**saved, "last_group_moment": seconds(20)}
    later = judged(40, point, publish_allowed=False)
    episodes.judge(later, CONFIGURATION)
    assert decision(later) == (False, True)
    assert len(episodes.episodes) == 1


@pytest.mark.issue(880)
@pytest.mark.parametrize("gap", ["equal", "above"])
def test_47_ct4_185_gap_limit_uses_moments_and_cameras_are_independent(gap):
    point = CASES["drift"]["anchor"]
    episodes = GatheringEpisodes()
    episodes.judge(judged(0, point), CONFIGURATION)
    other = judged(0, point, camera=CASES["other_camera_id"])
    episodes.judge(other, CONFIGURATION)
    assert decision(other) == (True, False)
    later = judged(CASES["gaps"][gap], point)
    episodes.judge(later, CONFIGURATION)
    assert decision(later) == ((False, True) if gap == "equal" else (True, False))
    # The other camera's episode is neither refreshed nor expired.
    assert {e["camera_id"] for e in episodes.episodes} == {1, 2}


@pytest.mark.issue(880)
def test_47_ct4_186_ordinary_group_growing_into_anomaly_publishes_once():
    point = CASES["drift"]["anchor"]
    episodes = GatheringEpisodes()
    groups = [
        judged(0, point, size=3, publish_allowed=False),
        judged(15, point, size=5),
        judged(30, point, size=5),
    ]
    for group in groups:
        episodes.judge(group, CONFIGURATION)
    assert [decision(g) for g in groups] == [
        (False, False),
        (True, True),
        (False, True),
    ]
    assert len({g["episode_id"] for g in groups}) == 1


@pytest.mark.issue(880)
def test_47_ct4_188_episodes_survive_export_and_restore():
    point = CASES["drift"]["anchor"]
    episodes = GatheringEpisodes()
    episodes.judge(judged(0, point), CONFIGURATION)
    restored = GatheringEpisodes()
    restored.restore_state(json.loads(json.dumps(episodes.export_state())))
    assert restored.export_state() == episodes.export_state()
    within = judged(20, point)
    restored.judge(within, CONFIGURATION)
    assert decision(within) == (False, True)
    after = judged(20 + CASES["gaps"]["above"], point)
    restored.judge(after, CONFIGURATION)
    assert decision(after) == (True, False)
