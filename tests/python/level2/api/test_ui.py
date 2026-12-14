"""#185: the Query API serves the built operator UI from UI_DIR.

Serving files has no database dependency. TestClient deliberately does not
enter the application's database lifespan.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.issue(185)
pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from fastapi.testclient import TestClient  # noqa: E402

from company1.api.app import create_app  # noqa: E402

DATA = Path(__file__).resolve().parents[4] / "tests/data/mocks_data/api"
UI = DATA / "ui"


def test_41_278_api_serves_the_ui_after_its_routes(tmp_path):
    clip = (DATA / "clip.txt").read_bytes()
    (tmp_path / "evt1.mp4").write_bytes(clip)
    client = TestClient(create_app(clips_dir=tmp_path, ui_dir=UI))

    page = client.get("/")
    assert page.status_code == 200
    assert page.text == (UI / "index.html").read_text()
    assert client.get("/assets/app.js").text == (UI / "assets/app.js").read_text()
    assert client.get("/openapi.json").json()["info"]["title"] == "TrackLens Query API"
    assert client.get("/clips/evt1.mp4").content == clip


def test_41_279_without_ui_dir_there_is_no_ui(tmp_path, monkeypatch):
    monkeypatch.delenv("UI_DIR", raising=False)
    client = TestClient(create_app(clips_dir=tmp_path))

    assert client.get("/").status_code == 404
