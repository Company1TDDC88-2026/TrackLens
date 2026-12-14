"""Event store fixtures. Tests using them need the event store running
(docker compose up -d) and get their own database, tracklens_test, migrated to
the latest schema and emptied before each test, so local data is left alone.
Without the event store they are skipped in optional local runs. CI passes
--require-services to require dependencies/database access, and --require-video
to require ffmpeg/ffprobe. The 60-second smoke replay requires explicit --run-replay.
Nightly measurements (tests/python/nightly/, @pytest.mark.nightly) run only with
--run-nightly and record their values with the nightly_metric fixture.

The --issue option runs only the tests marked @pytest.mark.issue(<n>)."""

import importlib
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from scripts.nightly_report import wt_id

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("DEFAULTS_DIR", str(ROOT / "config/defaults"))
TEST_DB = "tracklens_test"
NIGHTLY_REPORTS = ROOT / "reports/nightly"


@pytest.fixture(scope="session")
def nightly_suites():
    """Metrics per suite folder, written to reports/nightly/<suite>.json at the end."""
    suites = {}
    yield suites
    measured = datetime.now(UTC).isoformat(timespec="seconds")
    for suite, metrics in suites.items():
        NIGHTLY_REPORTS.mkdir(parents=True, exist_ok=True)
        report = {
            "schemaVersion": 1,
            "suite": suite,
            "commit": os.environ.get("CI_COMMIT_SHA"),
            "measuredAt": measured,
            "metrics": metrics,
        }
        (NIGHTLY_REPORTS / f"{suite}.json").write_text(json.dumps(report, indent=2))


@pytest.fixture
def nightly_metric(request, nightly_suites):
    """Record one measurement. Nightly tests report values; they do not gate.

    group names the status page row shared by one requirement's measures; what
    and why are the texts behind its (i) button. wt is the recording test's W-T ID.
    """
    suite = request.path.parent.name
    wt = wt_id(request.node.originalname)

    def record(
        name,
        value,
        *,
        unit,
        target,
        met,
        requirement,
        goal,
        group=None,
        what=None,
        why=None,
    ):
        nightly_suites.setdefault(suite, []).append(
            {
                "goal": goal,
                "name": name,
                "value": value,
                "unit": unit,
                "target": target,
                "met": met,
                "requirement": requirement,
                "group": group,
                "wt": wt,
                "what": what,
                "why": why,
            }
        )

    return record


@pytest.fixture(scope="session")
def test_url(pytestconfig):
    psycopg = pytest.importorskip("psycopg")
    from alembic import command
    from alembic.config import Config

    from company1.store import db

    try:
        admin = psycopg.connect(db.url(), autocommit=True, connect_timeout=2)
    except psycopg.OperationalError:
        if pytestconfig.getoption("--require-services"):
            pytest.fail("required test database is unreachable", pytrace=False)
        pytest.skip("event store not reachable, run: docker compose up -d")
    with admin:
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)
        ).fetchone()
        if not exists:
            admin.execute(f'CREATE DATABASE "{TEST_DB}"')
    url = urlsplit(db.url())._replace(path=f"/{TEST_DB}").geturl()
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")
    return url


@pytest.fixture
def conn(test_url):
    import psycopg

    with psycopg.connect(test_url, autocommit=True) as conn:
        conn.execute("TRUNCATE micro_event, load_progress")
        yield conn


def pytest_addoption(parser):
    parser.addoption("--status-json", help="Export outcomes for the deploy overview")
    parser.addoption("--issue", help="Run only tests marked with this issue number")
    parser.addoption(
        "--require-services",
        action="store_true",
        help="Fail when database/API prerequisites are missing (CI Level 2/3)",
    )
    parser.addoption(
        "--require-video",
        action="store_true",
        help="Fail when ffmpeg or ffprobe is missing (CI Level 3)",
    )
    parser.addoption(
        "--run-replay",
        action="store_true",
        help="Explicitly run the 60-second smoke replay; CI allows this only on main "
        "and in main MRs",
    )
    parser.addoption(
        "--run-nightly",
        action="store_true",
        help="Run the report-only nightly measurements (CI: the nightly pipeline)",
    )


def pytest_sessionstart(session):
    config = session.config
    if config.getoption("--require-services"):
        for module in ("fastapi", "psycopg", "psycopg_pool", "alembic"):
            try:
                importlib.import_module(module)
            except ImportError as error:
                raise pytest.UsageError(
                    f"required service dependency missing: {module}"
                ) from error
    if config.getoption("--require-video"):
        for program in ("ffmpeg", "ffprobe"):
            if not shutil.which(program):
                raise pytest.UsageError(f"required video program missing: {program}")
    if config.getoption("--run-replay") and os.environ.get("CI"):
        main_mr = (
            os.environ.get("CI_PIPELINE_SOURCE") == "merge_request_event"
            and os.environ.get("CI_MERGE_REQUEST_TARGET_BRANCH_NAME") == "main"
        )
        on_main = os.environ.get("CI_COMMIT_BRANCH") == "main"
        if not (main_mr or on_main):
            raise pytest.UsageError(
                "the 60-second smoke replay is restricted to main and MRs targeting main"
            )


def pytest_collection_modifyitems(config, items):
    issue = config.getoption("--issue")
    selected, deselected = [], []
    for item in items:
        markers = list(item.iter_markers("issue"))
        is_replay = item.get_closest_marker("replay")
        is_nightly = item.get_closest_marker("nightly")
        if (
            (issue and not any(str(marker.args[0]) == issue for marker in markers))
            or (is_replay and not config.getoption("--run-replay"))
            or (is_nightly and not config.getoption("--run-nightly"))
        ):
            deselected.append(item)
        else:
            selected.append(item)
    config.hook.pytest_deselected(items=deselected)
    items[:] = selected


def pytest_configure(config):
    path = config.getoption("--status-json")
    if path:
        from tests.ci.status_report import StatusReporter

        config.pluginmanager.register(StatusReporter(path), "deploy-status-report")
