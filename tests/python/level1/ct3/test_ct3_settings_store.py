"""Tests for #291 CT3-FR096-01 Camera statistics settings store (test issue #301).

Written before development: each test is marked xfail until company1.detector
has ConfigurationStore. Imports of company1 stay inside the tests, so a
missing module fails the test instead of the whole test run.

The store mirrors CT2's ConfigurationStore (ADR 0014): one file per camera,
<RULES_DIR>/default/<camera_id>/statistics.json, with the 13 flat keys of ADR 0014 and
nothing else. save(camera_id, "statistics", settings) validates keys, types and the decided
ranges (alpha from 0.001 to below 1, dwell_percentile above 0 to 0.999, a
known time zone), raises ValueError naming the field and writes nothing on an
error, and returns the file version. It writes a temporary file in the same
folder, syncs it with os.fsync and replaces the saved file with os.replace.
The proposed ranges of #291 are not tested. Interrupted saves in a separate
process are tested in level2/ct3/test_ct3_settings_store.py.
"""

import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "tests/data/samples_data/ct3/config"
STATISTICS = CONFIG / "statistics"
RULES = CONFIG / "statistics-rules"
CASES = json.loads((CONFIG / "statistics-cases.json").read_text())


def settings(name="1.json", **changes):
    """A fixture's settings, without the key removed in #525, which the store
    drops (the fixtures still hold it, see 46-61)."""
    values = json.loads((STATISTICS / name).read_text()) | changes
    values.pop("learning_settling_minutes", None)
    return values


def files(folder):
    """Every file under folder, with its bytes."""
    return {
        path.relative_to(folder): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    """Statistics and CT2 rule files in tmp_path/rules, one file per type."""
    monkeypatch.setenv("DETECTOR_CONFIG_DIR", str(tmp_path / "statistics"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    (tmp_path / "statistics").mkdir()


def new_store():
    from company1.rules.config import ConfigurationStore

    return ConfigurationStore()


@pytest.mark.issue(291)
def test_42_14_save_writes_only_the_flat_keys_to_the_camera_file(tmp_path):
    store = new_store()
    import hashlib

    from company1.statistics.settings import load_statistics_settings

    # camera 2's file has another k and time zone than any default
    saved = settings("2.json")

    version = store.save(2, "statistics", saved)

    path = tmp_path / "rules/default/2/statistics.json"
    assert store.path(2, "statistics") == path
    assert json.loads(path.read_text()) == saved
    assert store.get(2, "statistics") == saved
    assert version == hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    loaded = load_statistics_settings(path)
    assert (loaded.k, loaded.timezone) == (12, "UTC")
    # the decided limits are inside the allowed range, and so are loose values
    for case in CASES["save_valid_edges"]:
        edge = settings(**case["change"])
        store.save(1, "statistics", edge)
        assert store.get(1, "statistics") == edge, case["name"]


@pytest.mark.issue(291)
def test_42_15_same_settings_give_same_bytes_and_version():
    store = new_store()
    first = store.save(1, "statistics", settings())
    saved = store.path(1, "statistics").read_bytes()

    assert store.save(1, "statistics", settings()) == first
    assert store.path(1, "statistics").read_bytes() == saved
    assert store.save(1, "statistics", settings(dwell_percentile=0.99)) != first
    # key order in the request does not matter
    reordered = dict(reversed(list(settings().items())))
    assert store.save(1, "statistics", reordered) == first
    assert store.path(1, "statistics").read_bytes() == saved


@pytest.mark.issue(291)
def test_42_16_save_leaves_other_camera_and_ct2_rules_byte_identical(tmp_path):
    store = new_store()
    import shutil

    shutil.copytree(RULES, tmp_path / "rules")
    store.save(1, "statistics", settings())
    store.save(2, "statistics", settings("2.json"))
    before = files(tmp_path)

    store.save(1, "statistics", settings(alpha=0.02, dwell_percentile=0.99))

    after = files(tmp_path)
    changed = {path for path in after if after[path] != before.get(path)}
    assert changed == {Path("rules/default/1/statistics.json")}
    assert set(after) == set(before)


@pytest.mark.issue(291)
@pytest.mark.parametrize(
    "case", CASES["save_invalid"], ids=[case["name"] for case in CASES["save_invalid"]]
)
@pytest.mark.parametrize("existing", [True, False], ids=["saved", "new"])
def test_42_17_invalid_settings_are_rejected_and_nothing_is_written(
    tmp_path, case, existing
):
    store = new_store()
    import re

    if existing:
        store.save(1, "statistics", settings())
    before = files(tmp_path)
    invalid = settings(**case.get("change", {}))
    for key in case.get("remove", []):
        del invalid[key]

    with pytest.raises(ValueError, match=rf"\b{re.escape(case['field'])}\b"):
        store.save(1, "statistics", invalid)

    assert files(tmp_path) == before


@pytest.mark.issue(291)
def test_42_18_temp_file_is_synced_before_replace(monkeypatch):
    store = new_store()
    calls = []
    fsync, replace = os.fsync, os.replace

    def recording_fsync(fd):
        calls.append(("fsync",))
        fsync(fd)

    def recording_replace(src, dst, **kwargs):
        calls.append(("replace", Path(src), Path(dst)))
        replace(src, dst, **kwargs)

    monkeypatch.setattr(os, "fsync", recording_fsync)
    monkeypatch.setattr(os, "replace", recording_replace)

    store.save(1, "statistics", settings())

    replaces = [call for call in calls if call[0] == "replace"]
    assert len(replaces) == 1
    _, src, dst = replaces[0]
    assert dst == store.path(1, "statistics")
    assert src != dst and src.parent == dst.parent
    assert ("fsync",) in calls[: calls.index(replaces[0])]


@pytest.mark.issue(291)
def test_42_19_failed_replace_keeps_saved_file(monkeypatch):
    store = new_store()
    store.save(1, "statistics", settings())
    saved = store.path(1, "statistics").read_bytes()

    def failing_replace(src, dst, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", failing_replace)

    with pytest.raises(OSError):
        store.save(1, "statistics", settings(dwell_percentile=0.99))

    assert store.path(1, "statistics").read_bytes() == saved
    assert store.get(1, "statistics") == settings()
