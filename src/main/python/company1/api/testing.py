"""Operator operations for shared Testing runs."""

import csv
import io
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from company1.api import iso
from company1.store.db import FEED_CURSOR
from company1.store.load import HOURLY

router = APIRouter(prefix="/test-sessions")

# Under ADR 0007 the loader commits in sequence order. The statement snapshot
# sees the same committed boundary as the feed, even during a loader write.
START = f"""
INSERT INTO test_session (start_seq) VALUES (({FEED_CURSOR}))
RETURNING *
"""
END = f"""
UPDATE test_session SET end_seq = ({FEED_CURSOR}), ended_at = statement_timestamp()
WHERE id = %s AND end_seq IS NULL
RETURNING *
"""
DELETE_SESSION = """
WITH removed AS (
    DELETE FROM test_session WHERE id = %(id)s AND end_seq IS NOT NULL
    RETURNING id
)
SELECT EXISTS (SELECT 1 FROM removed) AS removed,
       EXISTS (SELECT 1 FROM test_session WHERE id = %(id)s AND end_seq IS NULL) AS active
"""

# Share the membership and visibility rule across counts, details and CSV.
MEMBERSHIP = "e.seq > s.start_seq AND e.seq <= s.end_seq AND e.deleted_at IS NULL"
SESSIONS = f"""
SELECT s.*, (
    SELECT count(*) FROM micro_event AS e WHERE {MEMBERSHIP}
) AS detection_count
FROM test_session AS s
ORDER BY s.id DESC
"""
DETECTIONS = f"""
SELECT s.*, e.event_id, e.event_time, e.event_type, e.camera_id, e.source_file,
       e.detector, e.clip_status, e.clip_path, to_jsonb(e)->>'incident_id' AS incident_id
FROM test_session AS s
LEFT JOIN micro_event AS e ON {MEMBERSHIP}
WHERE s.id = %s AND s.end_seq IS NOT NULL
ORDER BY e.seq
"""

# Producer filenames from ADR 0023 and data model 01, section 9.4.
FRAME_FILES = {
    "bag_handover.rule.jsonl",
    "dead_zone.statistical.jsonl",
    "forbidden_zone.rule.jsonl",
    "gathering_frames.statistical.jsonl",
    "high_speed.rule.jsonl",
    "long_dwell.rule.jsonl",
    "man_down.rule.jsonl",
    "overcrowding.statistical.jsonl",
    "vehicle_entry.rule.jsonl",
    "vehicle_exit.rule.jsonl",
}
TRACK_FILES = {
    "gathering.statistical.jsonl",
    "high_speed.statistical.jsonl",
    "long_dwell.statistical.jsonl",
    "proximity.statistical.jsonl",
    "sudden_scatter.statistical.jsonl",
    "tailgating.rule.jsonl",
    "wrong_direction.rule.jsonl",
    "wrong_direction.statistical.jsonl",
}
METHODS = {"rule": "rule-based", "statistical": "statistical"}


class Session(BaseModel):
    id: int
    started_at: str
    ended_at: str | None
    start_seq: int
    end_seq: int | None


class CompletedSession(Session):
    detection_count: int


class Sessions(BaseModel):
    active: Session | None
    completed: list[CompletedSession]


class Detection(BaseModel):
    event_id: str
    event_time: str
    event_type: str
    camera_id: int
    detection_topic: Literal["frame", "track"] | None
    detection_method: Literal["rule-based", "statistical"] | None
    incident_id: str | None


class RunDetails(BaseModel):
    session: CompletedSession
    events: list[Detection]


def session_fields(row):
    return {
        "id": row["id"],
        "started_at": iso(row["started_at"]),
        "ended_at": iso(row["ended_at"]),
        "start_seq": row["start_seq"],
        "end_seq": row["end_seq"],
    }


def detection_topic(source_file):
    if source_file in FRAME_FILES:
        return "frame"
    if source_file in TRACK_FILES or (source_file and HOURLY.fullmatch(source_file)):
        return "track"
    return None


def detection(row):
    return Detection(
        event_id=row["event_id"],
        event_time=iso(row["event_time"]),
        event_type=row["event_type"],
        camera_id=row["camera_id"],
        detection_topic=detection_topic(row["source_file"]),
        detection_method=METHODS.get(row["detector"]),
        incident_id=row["incident_id"],
    )


@router.get("", response_model=Sessions)
def sessions(request: Request):
    with request.app.state.pool.connection() as conn:
        rows = conn.execute(SESSIONS).fetchall()
    active = None
    completed = []
    for row in rows:
        fields = session_fields(row)
        if row["end_seq"] is None:
            active = fields
        else:
            completed.append({**fields, "detection_count": row["detection_count"]})
    return {"active": active, "completed": completed}


@router.post("", response_model=Session)
def start_session(request: Request):
    with request.app.state.pool.connection() as conn, conn.transaction():
        # Serialize the session transitions without locking the event writer.
        conn.execute("LOCK TABLE test_session IN SHARE ROW EXCLUSIVE MODE")
        row = conn.execute(
            "SELECT * FROM test_session WHERE end_seq IS NULL"
        ).fetchone()
        if row is None:
            row = conn.execute(START).fetchone()
    return session_fields(row)


@router.post("/{session_id}/end", response_model=Session)
def end_session(session_id: int, request: Request):
    with request.app.state.pool.connection() as conn, conn.transaction():
        conn.execute("LOCK TABLE test_session IN SHARE ROW EXCLUSIVE MODE")
        row = conn.execute(END, (session_id,)).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT * FROM test_session WHERE id = %s", (session_id,)
            ).fetchone()
        if row is None:
            raise HTTPException(404, f"no test session {session_id}")
    return session_fields(row)


def completed_detections(request, session_id):
    with request.app.state.pool.connection() as conn:
        rows = conn.execute(DETECTIONS, (session_id,)).fetchall()
    if not rows:
        raise HTTPException(404, f"no completed test session {session_id}")
    if rows[0]["event_id"] is None:
        return rows[0], []
    return rows[0], rows


@router.get("/{session_id}", response_model=RunDetails)
def details(session_id: int, request: Request):
    session, rows = completed_detections(request, session_id)
    return {
        "session": {**session_fields(session), "detection_count": len(rows)},
        "events": [detection(row) for row in rows],
    }


@router.delete("/{session_id}", status_code=204, response_class=Response)
def delete_session(session_id: int, request: Request):
    with request.app.state.pool.connection() as conn:
        result = conn.execute(DELETE_SESSION, {"id": session_id}).fetchone()
    if result["active"]:
        raise HTTPException(409, f"Test {session_id} is still active")
    if not result["removed"]:
        raise HTTPException(404, f"no test session {session_id}")


@router.get("/{session_id}/export.csv")
def export(session_id: int, request: Request):
    _, rows = completed_detections(request, session_id)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=[*Detection.model_fields, "clip_url"])
    writer.writeheader()
    for row in rows:
        path = row["clip_path"]
        url = (
            f"{request.base_url}{path}"
            if path and row["clip_status"] in ("ready", "partial")
            else None
        )
        writer.writerow({**detection(row).model_dump(), "clip_url": url})
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="test-{session_id}.csv"'
        },
    )
