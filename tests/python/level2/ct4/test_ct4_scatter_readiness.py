"""#1137 / FR-309: real baseline status route, per camera and local hour."""

from datetime import datetime

import pytest
from tests.python.ct4_scatter_support import (
    TYPE,
)

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")


from company1.api import app as api_module  # noqa: E402
from company1.rules.config import ConfigurationStore  # noqa: E402


@pytest.mark.issue(1222)
def test_48_ct4_154_scatter_frame_status_filters_saved_minimum(tmp_path, monkeypatch):
    from tests.python import ct4_readiness_support as frame

    with frame.status_client(tmp_path, monkeypatch, TYPE) as client:
        info = frame.scatter_copy(tmp_path)
        before = frame.snapshot(tmp_path / "baselines")
        _, entries = frame.status(client, "scatter_size")
        assert len(entries) == 1
        frame.assert_status(entries[0], frame.EXPECTED["filtered"])
        assert entries[0]["baseline_id"] == info["baseline"]["baseline_id"]
        assert frame.snapshot(tmp_path / "baselines") == before
        store = ConfigurationStore()
        store.save(
            frame.CASE["camera_id"],
            TYPE,
            frame.settings(TYPE) | {"n_min_scatter": frame.CASE["changed_minimum"]},
        )
        _, lowered = frame.status(client, "scatter_size")
        frame.assert_status(lowered[0], frame.EXPECTED["lowered"])
        assert lowered[0]["baseline_id"] == info["baseline"]["baseline_id"]
        assert frame.snapshot(tmp_path / "baselines") == before
        monkeypatch.setattr(
            frame.Frozen, "current", datetime.fromisoformat(frame.CASE["later"])
        )
        _, later = frame.status(client, "scatter_size")
        frame.assert_status(later[0], frame.EXPECTED["other_hour"])
        _, other = frame.status(client, "scatter_size", frame.CASE["other_camera_id"])
        assert other == []


@pytest.mark.issue(1222)
def test_48_ct4_155_scatter_without_frame_copy_has_no_status(tmp_path, monkeypatch):
    from tests.python import ct4_readiness_support as frame

    from company1.statistics import sudden_scatter

    with frame.status_client(tmp_path, monkeypatch, TYPE) as client:
        calls = []
        legacy = getattr(sudden_scatter, "read_baseline", None)
        if legacy is not None:
            # Detect even an unsuccessful legacy lookup. No track fixture is
            # supplied, and the route's status calculation is never mocked.
            def record_legacy_read(*args, **kwargs):
                calls.append(args)
                return None

            for name, value in list(vars(api_module).items()):
                if value is legacy:
                    monkeypatch.setattr(api_module, name, record_legacy_read)
        before = frame.snapshot(tmp_path / "baselines")
        _, entries = frame.status(client, "scatter_size")
        assert entries == []
        assert calls == [], "#1222 status must never read a completed-track baseline"
        assert frame.snapshot(tmp_path / "baselines") == before


@pytest.mark.issue(1222)
@pytest.mark.parametrize("damage", ["hash", "baseline_id", "camera_id"])
def test_48_ct4_156_scatter_torn_frame_copy_warns_and_has_no_status(
    tmp_path, monkeypatch, caplog, damage
):
    import json
    import logging
    from pathlib import Path

    from tests.python import ct4_readiness_support as frame

    with frame.status_client(tmp_path, monkeypatch, TYPE) as client:
        info = frame.scatter_copy(tmp_path)
        path = Path(info["manifest_path"])
        manifest = json.loads(path.read_text())
        if damage == "hash":
            # Valid JSON with different bytes: reject its hash, not its syntax.
            baseline_path = Path(info["baseline_path"])
            baseline_path.write_bytes(baseline_path.read_bytes() + b"\n")
        elif damage == "baseline_id":
            manifest["baseline_id"] = frame.CASE["torn_id"]
        else:
            manifest["camera_id"] = frame.CASE["other_camera_id"]
        path.write_text(json.dumps(manifest))
        before = frame.snapshot(tmp_path / "baselines")
        with caplog.at_level(logging.WARNING):
            _, entries = frame.status(client, "scatter_size")
        assert entries == []
        assert any(
            record.levelno >= logging.WARNING
            and (
                "scatter" in record.message.lower()
                or str(path.parent) in record.message
            )
            for record in caplog.records
        ), "#1222 a torn scatter frame copy must log a warning"
        assert frame.snapshot(tmp_path / "baselines") == before


@pytest.mark.issue(1222)
def test_48_ct4_157_scatter_completed_track_readers_are_removed():
    import ast
    import inspect

    from company1.statistics import sudden_scatter

    tree = ast.parse(inspect.getsource(sudden_scatter))
    definitions = {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert not {"read_baseline", "read_history", "_history"} & definitions
