"""Fresh, disposable databases for migration contract checks."""

import uuid
from pathlib import Path
from urllib.parse import urlsplit

import pytest


@pytest.fixture
def migration_conn(test_url):
    import psycopg
    from alembic import command
    from alembic.config import Config
    from psycopg import sql

    name = "tracklens_schema_" + uuid.uuid4().hex
    target = urlsplit(test_url)._replace(path=f"/{name}").geturl()
    root = Path(__file__).resolve().parents[4]
    with psycopg.connect(test_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            config = Config(str(root / "alembic.ini"))
            config.set_main_option("sqlalchemy.url", target.replace("%", "%%"))
            command.upgrade(config, "head")
            with psycopg.connect(target, autocommit=True) as conn:
                yield conn
        finally:
            # This name was generated and created by this fixture only.
            admin.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
            )
