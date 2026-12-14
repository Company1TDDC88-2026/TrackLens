"""#848 (FR-252, FR-256, FR-257): Overcrowding runs in the frame rules
process (test issue #1003). 47-CT2-99 to 47-CT2-102.

The frames go through CT1's frame-detector runtime (#832, #833) with its
Detectors harness and the real adapters in company1.derivation.frame_detectors.
Overcrowding runs on every camera of the camera config (FR-048) from
config/defaults/overcrowding.json. Since #1146 (test issue #1157) a camera
has a saved setting that holds only enabled, so 47-CT2-99 tests that the
detector settings cannot be saved per camera.

Whether a camera runs is read from the runtime's checkpoint
<DERIVED_DIR>/frame_detectors/<NAME>.json (docs/deployment/README.md): a
camera that processed frames has the adapter's version and a latest frame
time; a disabled camera has neither. The frames are the level 1 "published"
sequence, written as the frame.v1 messages capture stores. Every test needs
only #848's code, so each has one issue and one xfail marker; 47-CT2-99 also
needs #1146's.
"""

import hashlib
import importlib
import json
import logging
from datetime import datetime

import pytest
from tests.python.ct1_support import frame_name
from tests.python.level1.ct2.test_ct2_overcrowding import ROOT, steps
from tests.python.level1.ct2.test_ct2_overcrowding_config import EXPECTED
from tests.python.level2.ct1.test_ct1_frame_detectors import Detectors
from tests.python.level2.ct2.test_ct2_overcrowding_publish import DEFAULTS, raw_line

from company1.rules.config import CONFIGURATION_TYPES, ConfigurationStore

NAME = "overcrowding"
EVENT_FILE = "overcrowding.statistical.jsonl"
CAMERAS = (1, 2)
pytestmark = pytest.mark.issue(848)


def version():
    content = json.dumps(json.loads(DEFAULTS.read_text()), sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()[:16]


def with_frames(tmp_path, monkeypatch):
    """The harness for cameras 1 and 2, each with the published sequence."""
    detectors = Detectors(tmp_path, monkeypatch, [], cameras=CAMERAS)
    records = [item for kind, item in steps("published") if kind == "frame"]
    first = datetime.fromisoformat(records[0]["frame_time"])
    for camera in CAMERAS:
        path = detectors.frames / str(camera) / frame_name(first)
        path.parent.mkdir(parents=True)
        path.write_text("".join(raw_line(r) + "\n" for r in records))
    return detectors


def positions(detectors, name):
    """The committed camera positions of an adapter's checkpoint."""
    path = detectors.out / "frame_detectors" / f"{name}.json"
    saved = json.loads(path.read_text())
    return {entry["camera_id"]: entry for entry in saved["cameras"]}


@pytest.mark.issue(1146)
def test_47_ct2_99_the_saved_setting_holds_only_enabled(monkeypatch, tmp_path):
    pytest.importorskip("fastapi")
    from company1.api.app import RULE_TYPES

    monkeypatch.setenv("DEFAULTS_DIR", str(ROOT / "config/defaults"))
    monkeypatch.setenv("RULES_DIR", str(tmp_path))
    store = ConfigurationStore()
    adapter = importlib.import_module(f"company1.derivation.frame_detectors.{NAME}")

    assert isinstance(adapter.create().configuration(1, store), dict)
    assert NAME in RULE_TYPES
    assert NAME in CONFIGURATION_TYPES
    with pytest.raises(ValueError):
        store.save(1, NAME, EXPECTED["values"])
    with pytest.raises(ValueError):
        store.save(1, NAME, {"enabled": False, **EXPECTED["values"]})
    assert not list(tmp_path.rglob("*.json"))
    version = store.save(1, NAME, {"enabled": False})
    saved = json.loads((tmp_path / "default/1" / f"{NAME}.json").read_text())
    assert saved == {"version": version, "camera_id": 1, "enabled": False}


def test_47_ct2_100_the_runtime_discovers_overcrowding(tmp_path, monkeypatch):
    detectors = Detectors(tmp_path, monkeypatch, [], cameras=CAMERAS)

    adapters = detectors.start().adapters

    assert NAME in adapters
    for other in ("gathering", "high_speed", "vehicle_exit_entry"):
        assert other in adapters, other
    module = importlib.import_module(f"company1.derivation.frame_detectors.{NAME}")
    assert EVENT_FILE in module.EVENT_FILES


def test_47_ct2_101_overcrowding_runs_on_every_configured_camera(tmp_path, monkeypatch):
    detectors = with_frames(tmp_path, monkeypatch)

    detectors.step()

    found = positions(detectors, NAME)
    assert set(found) == set(CAMERAS)
    for camera in CAMERAS:
        assert found[camera]["version"] == version(), camera
        assert found[camera]["cursor"] is not None, camera
        assert found[camera]["latest"] is not None, camera
    assert not list((tmp_path / "rules").rglob(f"{NAME}.json"))


def test_47_ct2_102_invalid_defaults_disable_only_overcrowding(
    tmp_path, monkeypatch, caplog
):
    detectors = with_frames(tmp_path, monkeypatch)
    # vehicle_exit_entry runs only on cameras with a saved enabled file (#1110)
    for camera in CAMERAS:
        rule = {"camera_id": camera, "enabled": True}
        saved = hashlib.sha256(json.dumps(rule, sort_keys=True).encode()).hexdigest()
        path = tmp_path / "rules/default" / str(camera) / "vehicle_exit_entry.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"version": saved[:16], **rule}))
    defaults = json.loads(DEFAULTS.read_text())
    rejected = EXPECTED["rejected"]["percentile"]
    defaults["settings"]["percentile"]["default"] = rejected
    (tmp_path / "defaults" / f"{NAME}.json").write_text(json.dumps(defaults))

    with caplog.at_level(logging.ERROR):
        detectors.step()

    assert NAME in detectors.runtime.adapters
    assert any(
        record.levelno >= logging.ERROR
        and "percentile" in record.getMessage()
        and str(rejected) in record.getMessage()
        for record in caplog.records
    )
    found = positions(detectors, NAME)
    others = positions(detectors, "vehicle_exit_entry")
    for camera in CAMERAS:
        assert found[camera]["version"] is None, camera
        assert found[camera]["latest"] is None, camera
        assert others[camera]["version"] is not None, camera
        assert others[camera]["latest"] is not None, camera
