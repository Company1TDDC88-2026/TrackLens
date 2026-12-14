"""micro_event.object_track_id becomes nullable, for a camera-level event
with no track (FR-212, ADR 0022 decision 5)

Revision ID: 0009
Revises: 0008
Create Date: 2026-11-26
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE micro_event ALTER COLUMN object_track_id DROP NOT NULL")


def downgrade():
    op.execute("ALTER TABLE micro_event ALTER COLUMN object_track_id SET NOT NULL")
