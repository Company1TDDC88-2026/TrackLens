"""micro_event.clip_status tells pending clips from ones that never come

Revision ID: 0004
Revises: 0003
Create Date: 2026-09-25

pending      the clip service has not settled this event yet
ready        clip covers event_time -5 s to +5 s
partial      clip exists but part of the window has no video (FR-010)
unavailable  no video for the window: before the buffer started, aged out, or
             the stream was down

Existing rows start as pending; the clip service settles them.
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    ALTER TABLE micro_event ADD COLUMN clip_status text NOT NULL DEFAULT 'pending'
        CHECK (clip_status IN ('pending', 'ready', 'partial', 'unavailable'));
    CREATE INDEX micro_event_clip_pending ON micro_event (seq)
        WHERE clip_status = 'pending';
    """)


def downgrade():
    op.execute("""
    ALTER TABLE micro_event DROP COLUMN clip_status;
    """)
