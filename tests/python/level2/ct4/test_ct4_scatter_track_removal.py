"""#1221: retire the track producer without changing published data."""

import json
import shutil
from types import SimpleNamespace

import pytest
from tests.python.ct4_scatter_support import (
    CAMERA,
    DATA,
    EVENT_FILE,
    TYPE,
    append_records,
    files,
    group,
    isolate_runtime,
    scoring_settings,
)

from company1.rules.config import ConfigurationStore
from company1.statistics import run as stats

LEGACY = DATA / "samples_data/ct4/scatter/legacy-track"
pytestmark = pytest.mark.issue(1221)


def copy_legacy_baselines(target):
    shutil.copytree(LEGACY / "baselines", target)
    # The manifest hashes LF bytes, also when Git checks out fixtures with CRLF.
    for path in target.rglob("*.json"):
        path.write_bytes(path.read_text(encoding="utf-8").encode("utf-8"))


def scatter_artifacts(baselines):
    return {
        name: data
        for name, data in files(baselines).items()
        if "sudden_scatter" in name
    }


@pytest.mark.parametrize("existing_events", [False, True])
def test_48_ct4_180_old_cursor_ignores_scatter_and_preserves_artifacts(
    tmp_path, monkeypatch, existing_events
):
    isolate_runtime(tmp_path, monkeypatch)
    ConfigurationStore().save(CAMERA, TYPE, scoring_settings())
    baselines = tmp_path / "baselines"
    copy_legacy_baselines(baselines)
    before = scatter_artifacts(baselines)
    folder = tmp_path / "derived/micro_event"
    folder.mkdir(parents=True)
    state_path = folder / "wrong_direction.statistical.state.json"
    shutil.copyfile(LEGACY / "cursor.json", state_path)
    previous = json.loads(state_path.read_text())["cameras"][str(CAMERA)]["cursor"]
    event_path = folder / EVENT_FILE
    if existing_events:
        shutil.copyfile(LEGACY / "events.jsonl", event_path)
    records = tmp_path / "records"
    append_records(records, group())
    args = SimpleNamespace(
        records=records, out=tmp_path / "derived", once=True, snapshot=None
    )

    for _ in range(2):
        stats.run(args)
        state = json.loads(state_path.read_text())
        assert tuple(state["cameras"][str(CAMERA)]["cursor"]) > tuple(previous)
        assert "scatter_pending" not in state
        assert all(
            "scatter_reported" not in entry for entry in state["cameras"].values()
        )
        assert scatter_artifacts(baselines) == before
        if existing_events:
            assert event_path.read_bytes() == (LEGACY / "events.jsonl").read_bytes()
        else:
            assert not event_path.exists()
