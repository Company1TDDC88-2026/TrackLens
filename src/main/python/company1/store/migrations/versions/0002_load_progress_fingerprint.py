"""load_progress remembers mtime and a hash of what was read

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-25

Size alone missed a file regenerated at the same length. Existing rows get
defaults that never match, so their files are read once more from the start;
event_id keeps that from duplicating anything.
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    ALTER TABLE load_progress
        ADD COLUMN mtime_ns    bigint NOT NULL DEFAULT 0,
        ADD COLUMN read_sha256 text   NOT NULL DEFAULT '';
    """)


def downgrade():
    op.execute("""
    ALTER TABLE load_progress
        DROP COLUMN read_sha256,
        DROP COLUMN mtime_ns;
    """)
