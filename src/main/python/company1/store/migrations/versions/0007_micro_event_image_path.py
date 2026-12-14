"""micro_event remembers the event's image, a frame of its clip (FR-052)

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-17
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE micro_event ADD COLUMN image_path text")


def downgrade():
    op.execute("ALTER TABLE micro_event DROP COLUMN image_path")
