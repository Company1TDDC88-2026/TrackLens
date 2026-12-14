"""Store shared Testing runs as event-feed intervals.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-25
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    # The prototype used 0009 for test_session. Those stores skipped main's
    # nullable track ID migration and may already contain testing sessions.
    op.execute("ALTER TABLE micro_event ALTER COLUMN object_track_id DROP NOT NULL")
    op.execute("""
        CREATE TABLE IF NOT EXISTS test_session (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            started_at timestamptz NOT NULL DEFAULT statement_timestamp(),
            ended_at timestamptz,
            start_seq bigint NOT NULL CHECK (start_seq >= 0),
            end_seq bigint CHECK (end_seq >= start_seq),
            CHECK ((ended_at IS NULL) = (end_seq IS NULL))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS test_session_one_active
        ON test_session ((1)) WHERE end_seq IS NULL
    """)


def downgrade():
    op.execute("DROP TABLE test_session")
