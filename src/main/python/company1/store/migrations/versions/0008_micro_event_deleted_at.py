"""micro_event remembers when the operator deleted it (SC-013); the row stays,
so a reload of the event files does not bring the event back

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-20
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE micro_event ADD COLUMN deleted_at timestamptz")


def downgrade():
    op.execute("ALTER TABLE micro_event DROP COLUMN deleted_at")
