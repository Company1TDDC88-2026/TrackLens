"""micro_event.seq numbers rows in the order they were inserted

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-25

The notification feed pages on seq, not event_time: a Human track arrives about
20 s after its Head track but carries an earlier event_time, so a cursor on
event_time would skip it. Existing rows get numbers in no particular order.
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    ALTER TABLE micro_event ADD COLUMN seq bigint GENERATED ALWAYS AS IDENTITY;
    CREATE UNIQUE INDEX micro_event_seq ON micro_event (seq);
    """)


def downgrade():
    op.execute("""
    ALTER TABLE micro_event DROP COLUMN seq;
    """)
