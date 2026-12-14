"""micro_event keeps what the detector wrote and which file it came from

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-08

detector        rule (CT2) or statistical (CT3)
anomaly         why a statistical event was flagged; null for rule events
schema_version  version of the record the event was built from (ADR 0009)
source_file     the detector file the row was loaded from; the loader's only

Data model 01, section 9.2. Existing rows keep null in all four until the
legacy cutover (section 9.8) rebuilds them; nothing is backfilled.
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    ALTER TABLE micro_event
        ADD COLUMN detector text,
        ADD COLUMN anomaly jsonb,
        ADD COLUMN schema_version integer,
        ADD COLUMN source_file text;
    """)


def downgrade():
    op.execute("""
    ALTER TABLE micro_event
        DROP COLUMN detector,
        DROP COLUMN anomaly,
        DROP COLUMN schema_version,
        DROP COLUMN source_file;
    """)
