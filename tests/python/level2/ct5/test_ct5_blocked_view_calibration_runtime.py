"""#1288, FR-401/404/409/410/414: a new Blocked camera view reference across
restarts, through the Query API and next to Camera obstruction.
49-CT5-74 to 49-CT5-80 (test issue #1310).

Test contract, as in tests/python/level1/ct5/
test_ct5_blocked_view_calibration.py, plus, for the developer of #1288 to
revise:

- POST /cameras/{id}/rules/blocked_view/calibration writes a request with a
  new id and answers 202 with that id; nothing needs to be saved first.
- GET on the same route answers the camera's status file in STATUS_DIR, or
  state no_reference when there is none. Both answer 404 unknown_camera for a
  camera not in CAMERA_CONFIG.
"""

import json

import pytest
from tests.python.level1.ct5.test_ct5_blocked_view_calibration import (
    CAMERA,
    EXPECTED,
    Calibration,
    run,
)
from tests.python.level1.ct5.test_ct5_blocked_view_episodes import DATA, ROOT, TYPE
from tests.python.level2.ct5.test_ct5_blocked_view_runtime import (
    BLOCKED_VIEW,
    Crash,
    Replacements,
)

from company1.rules.config import ConfigurationStore

pytestmark = [
    pytest.mark.issue(1288),
]

# the cameras of CT1's camera configs
API_CAMERA, OTHER_CAMERA, UNKNOWN_CAMERA = DATA["camera"], DATA["other_camera"], 999
PIXELS = BLOCKED_VIEW["width"] * BLOCKED_VIEW["height"]


@pytest.fixture
def client(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("psycopg")
    from fastapi.testclient import TestClient

    from company1.api.app import create_app

    monkeypatch.setenv("RULES_DIR", str(tmp_path / "rules"))
    monkeypatch.setenv("STATUS_DIR", str(tmp_path / "status"))
    config = ROOT / "tests/data/samples_data/ct1/config"
    monkeypatch.setenv(
        "CAMERA_CONFIG", f"{config / 'camera.json'},{config / 'camera_2.json'}"
    )
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    test_client = TestClient(create_app(), raise_server_exceptions=False)
    yield test_client
    test_client.close()


def url(camera=API_CAMERA):
    return f"/cameras/{camera}/rules/{TYPE}/calibration"


def files(folder):
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def request_file(camera=API_CAMERA):
    return ConfigurationStore().dir / str(camera) / f"{TYPE}.calibration.json"


def values(value):
    """Every list and string in a JSON value."""
    if isinstance(value, dict):
        for item in value.values():
            yield from values(item)
    elif isinstance(value, list):
        yield value
        for item in value:
            yield from values(item)
    elif isinstance(value, str):
        yield value


@pytest.mark.parametrize("name", ["restart", "restart_failure"])
def test_49_ct5_74_restart_starts_the_15_samples_again_and_repeats_no_handled_request(
    tmp_path, name
):
    run(tmp_path, name)


@pytest.mark.parametrize("when", ["before", "after"])
def test_49_ct5_75_crash_at_the_result_leaves_the_old_or_the_new_reference_whole(
    tmp_path, monkeypatch, when
):
    episodes = Calibration(tmp_path, "crash").calibrate()
    *pending, last = episodes.entries()
    for entry in pending:
        episodes.deliver(entry)
    before = episodes.state.read_bytes()
    with monkeypatch.context() as patch:
        fault = Replacements(patch, episodes.state, Crash("state"), when)
        with pytest.raises(Crash):
            episodes.deliver(last)
        assert fault.fired
    assert (episodes.state.read_bytes() == before) == (when == "before")

    episodes.start()
    if when == "before":  # not handled yet: the 15 samples start again
        for _ in range(DATA["calibration_samples"]):
            episodes.sample({CAMERA: "moved"})
    assert len(episodes.published()) == 1
    for _ in range(4):
        episodes.sample({CAMERA: "cover"})
    assert episodes.found() == EXPECTED["crash"][when]
    first, second = episodes.versions()
    assert first != second


def test_49_ct5_76_calibration_stores_only_numbers(tmp_path):
    episodes = Calibration(tmp_path, "numbers").calibrate()
    allowed = {
        episodes.state,
        episodes.rules / str(CAMERA) / f"{TYPE}.calibration.json",
        episodes.status_dir / f"{CAMERA}.{TYPE}.json",
    }
    for entry in episodes.entries():  # also in the middle of a calibration
        episodes.deliver(entry)
        kept = {
            path: content
            for path, content in files(tmp_path).items()
            if episodes.buffer_dir not in path.parents
        }
        assert set(kept) <= allowed
        for path, content in kept.items():
            for value in values(json.loads(content)):
                assert len(value) < PIXELS, path
    assert set(kept) == allowed


def test_49_ct5_77_api_post_writes_a_new_request_and_leaves_the_settings(client):
    # with nothing saved
    response = client.post(url(OTHER_CAMERA))
    assert response.status_code == 202, response.text
    folder = ConfigurationStore().dir
    assert set(files(folder)) == {request_file(OTHER_CAMERA)}

    settings = f"/cameras/{API_CAMERA}/rules/{TYPE}"
    response = client.put(settings, json=DATA["settings"])
    assert response.status_code == 200, response.text
    saved = client.get(settings).json()
    before = files(folder)
    ids = []
    for _ in range(2):
        response = client.post(url())
        assert response.status_code == 202, response.text
        ids.append(response.json()["id"])
        assert json.loads(request_file().read_text())["id"] == ids[-1]
    assert ids[0] and ids[1] and ids[0] != ids[1]
    after = files(folder)
    assert set(after) == set(before) | {request_file()}
    assert {path: after[path] for path in before} == before
    assert client.get(settings).json() == saved

    response = client.post(url(UNKNOWN_CAMERA))
    assert response.status_code == 404
    assert response.json()["error"] == "unknown_camera"
    assert files(folder) == after


def test_49_ct5_78_api_get_answers_the_cameras_status(client, tmp_path):
    folder = tmp_path / "status"
    folder.mkdir()
    for state in ("calibrating", "insufficient_reference", "ready", "no_reference"):
        status = {
            "camera_id": API_CAMERA,
            "state": state,
            "updated_at": "2026-12-06T12:00:00+00:00",
        }
        (folder / f"{API_CAMERA}.{TYPE}.json").write_text(json.dumps(status))
        response = client.get(url())
        assert response.status_code == 200, response.text
        answer = response.json()
        assert {key: answer.get(key) for key in status} == status
        other = client.get(url(OTHER_CAMERA))
        assert other.status_code == 200, other.text
        assert other.json()["state"] == "no_reference"
    response = client.get(url(UNKNOWN_CAMERA))
    assert response.status_code == 404
    assert response.json()["error"] == "unknown_camera"


def test_49_ct5_79_request_through_the_api_fails_and_is_retried_to_success(
    client, tmp_path, monkeypatch
):
    from company1.rules import blocked_view_calibration

    response = client.put(f"/cameras/{API_CAMERA}/rules/{TYPE}", json=DATA["settings"])
    assert response.status_code == 200, response.text
    # its status folder is the API's STATUS_DIR
    episodes = Calibration(
        tmp_path, "idle", camera=API_CAMERA, store=ConfigurationStore()
    ).calibrate()

    def state():
        return client.get(url()).json()["state"]

    def samples(kind, count):
        for _ in range(count):
            episodes.sample({API_CAMERA: kind})

    assert state() == "ready"
    for kind, result in (("five_twelve", "insufficient_reference"), ("moved", "ready")):
        # Confirmation happens after the next segment starts but before its sample.
        monkeypatch.setattr(blocked_view_calibration, "time", lambda: episodes.now + 1)
        assert client.post(url()).status_code == 202
        samples(kind, 1)
        samples(kind, 14)
        assert state() == "calibrating"
        samples(kind, 1)
        assert state() == result
    samples("moved", 4)  # clear against the new reference
    assert episodes.published() == []
    samples("cover", 4)
    assert len(episodes.published()) == 1


def test_49_ct5_80_camera_obstruction_publishes_during_calibration(
    tmp_path, monkeypatch
):
    from tests.python.level2.ct5.test_ct5_obstruction_episodes_runtime import (
        Runs,
        expected_times,
    )

    (tmp_path / "statistical").mkdir()
    runs = Runs(tmp_path / "statistical", monkeypatch, "confirm")
    [camera] = runs.pending
    episodes = Calibration(tmp_path / "visual", "idle", out=runs.out, camera=camera)
    episodes.calibrate()
    episodes.request(camera)
    for _ in range(7):
        episodes.sample({camera: "moved"})
    runs.run()
    assert episodes.status(camera)["state"] == "calibrating"
    assert expected_times("confirm")
    assert runs.times() == expected_times("confirm")
    for _ in range(8):
        episodes.sample({camera: "moved"})
    runs.step()
    assert episodes.status(camera)["state"] == "ready"
    assert episodes.published() == []
    assert runs.times() == expected_times("confirm")
