"""#902, FR-210: the live High speed rule applies a new configuration version.

Test contract (test issue #975), derived from #902, FR-210 (#752), #918's
adapter (tests/python/level1/ct5/test_ct5_high_speed_live_rule.py, which
leaves version changes to #902), #900's HighSpeedEpisodes (reset keeps
active episodes, FR-191) and the Gathering adapter, which compares the
camera's config version itself; the developer of #902 may revise it:

company1.derivation.frame_detectors.high_speed's detector applies the
configuration passed to process(frame, configuration) from that frame on;
no restart and no reset call are needed. When configuration["version"]
differs from the one of the camera's previous frame, before the frame is
processed, every track of that camera whose class (Vehicle or Human) has a
changed rule_enabled, speed_limit or t_speed loses its pending confirmation
and its last observation, as reset(camera_id, "config_version") does for the
whole camera in #918. Its next segment starts a new pending run under the new
settings. Classes whose rule settings are unchanged (a change of only
statistical settings, n_min or timezone) and other cameras keep their
pending confirmation. Confirmed tracks stay suppressed after the change
even if they drop to or below the new limit (#1015).
The camera's version is part of export_state(), so a restored detector applies
a later change the same way.

The adapter exists since #918; a missing #902 shows as wrong events.
"""

import copy
import importlib
import importlib.util
import json

import pytest
from tests.python.ct1_support import as_kind, frame_camera
from tests.python.ct5_support import (
    LIVE,
    VERSIONS,
    VERSIONS_EXPECTED,
    projected,
    raw_frame,
    version_configuration,
    version_timeline,
)

from company1.ingestion.normaliser import normalise_frame

MODULE = "company1.derivation.frame_detectors.high_speed"
EVENTS = VERSIONS_EXPECTED["live_events"]


class MissingHighSpeedVersions(AssertionError):
    """The #918 adapter that #902 extends is not implemented."""


def adapter():
    if importlib.util.find_spec(MODULE) is None:
        raise MissingHighSpeedVersions(f"#902 requires {MODULE}")
    module = importlib.import_module(MODULE)
    if not hasattr(module, "create"):
        raise MissingHighSpeedVersions(f"#902 requires {MODULE}.create")
    return module


def configurations(name):
    chosen = VERSIONS["scenarios"][name]["configurations"]
    return {int(c): version_configuration(n, int(c)) for c, n in chosen.items()}


def run(name, detector, items, saved, start=0):
    """Deliver the items; a version item changes the camera's saved
    configuration, which the next frame of that camera is given."""
    events = []
    for index, item in enumerate(items, start=start + 1):
        camera_id = item[2]
        if item[0] == "version":
            saved[camera_id] = version_configuration(item[3], camera_id)
            continue
        camera = frame_camera(camera_id=camera_id)
        filename = f"{LIVE['record_filename']}:{index}"
        _, record = as_kind(normalise_frame(raw_frame(item), camera, filename))
        before = copy.deepcopy(record)
        events += detector.process(record, saved[camera_id])
        assert record == before
    return events


def ordered(events):
    return sorted(events, key=lambda event: (event[3], event[0], event[1]))


@pytest.mark.issue(902)
@pytest.mark.parametrize("name", VERSIONS["applied_scenarios"])
def test_47_ct5_139_new_version_clears_pending_of_changed_class_on_next_frame(name):
    detector = adapter().create()
    found = run(name, detector, version_timeline(name), configurations(name))
    assert ordered(projected(found)) == ordered(EVENTS[name])


@pytest.mark.issue(902)
@pytest.mark.issue(1015)
def test_47_ct5_140_version_change_keeps_active_episode_and_published_events():
    name = "active_kept"
    items = version_timeline(name)
    change = next(i for i, item in enumerate(items) if item[0] == "version")
    detector = adapter().create()
    saved = configurations(name)
    before = run(name, detector, items[:change], saved)
    published = copy.deepcopy(before)
    after = run(name, detector, items[change:], saved, start=change)
    assert before == published
    assert projected(before) == VERSIONS_EXPECTED["published_before_change"][name]
    assert ordered(projected(before + after)) == ordered(EVENTS[name])


@pytest.mark.issue(902)
@pytest.mark.parametrize("name", ["limit_change", "active_kept"])
def test_47_ct5_141_restored_state_applies_a_later_version_change(name):
    module = adapter()
    items = version_timeline(name)
    for split in range(len(items) + 1):
        saved = configurations(name)
        first = module.create()
        before = run(name, first, items[:split], saved)
        state = json.loads(json.dumps(first.export_state()))
        second = module.create()
        second.restore_state(state)
        after = run(name, second, items[split:], saved, start=split)
        assert ordered(projected(before + after)) == ordered(EVENTS[name]), split
