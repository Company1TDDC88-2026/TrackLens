"""micro_event remembers when the operator first marked it reviewed

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-15
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE micro_event ADD COLUMN reviewed_at timestamptz")


def downgrade():
    op.execute("ALTER TABLE micro_event DROP COLUMN reviewed_at")
