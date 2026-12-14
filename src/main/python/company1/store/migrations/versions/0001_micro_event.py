"""micro_event table and loader progress

Revision ID: 0001
Revises:
Create Date: 2026-09-24

Columns follow section 4.2 of the data model.
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE micro_event (
        event_id         text PRIMARY KEY,
        camera_id        integer NOT NULL,
        object_track_id  uuid NOT NULL,
        event_type       text NOT NULL,
        event_time       timestamptz NOT NULL,
        bounding_box     jsonb NOT NULL,
        class_type       text,
        zone_id          text,
        related_track_id uuid,
        attributes       jsonb NOT NULL DEFAULT '{}',
        clip_path        text,
        clip_start_time  timestamptz,
        config_version   text NOT NULL,
        loaded_at        timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX micro_event_camera_time ON micro_event (camera_id, event_time);
    CREATE INDEX micro_event_track ON micro_event (object_track_id);

    CREATE TABLE load_progress (
        path        text PRIMARY KEY,
        byte_offset bigint NOT NULL,
        updated_at  timestamptz NOT NULL DEFAULT now()
    );
    """)


def downgrade():
    op.execute("""
    DROP TABLE load_progress;
    DROP TABLE micro_event;
    """)
