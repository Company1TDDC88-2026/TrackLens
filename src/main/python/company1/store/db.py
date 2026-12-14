"""Connection to the event store (PostgreSQL).

DATABASE_URL, for example postgresql://tracklens:tracklens@localhost:5432/tracklens.
The default matches docker-compose.yml.
"""

import os

import psycopg

FEED_CURSOR = "SELECT coalesce(max(seq), 0) AS seq FROM micro_event"
DEFAULT_URL = "postgresql://tracklens:tracklens@localhost:5432/tracklens"


def url():
    return os.environ.get("DATABASE_URL", DEFAULT_URL)


def connect(dsn=None, **kwargs):
    return psycopg.connect(dsn or url(), **kwargs)
