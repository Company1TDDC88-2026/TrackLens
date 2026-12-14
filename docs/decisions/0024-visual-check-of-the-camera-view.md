# 0024. A visual check of the camera view reads the video buffer and keeps only numbers

**Status:** Accepted, 2026-12-06. The customer's approval is on GitLab (#1264,
note 737857), and Lilly Eriksson has confirmed it. CT5 changed SC-006, IF-003,
SC-001 and SC-012 and wrote FR-400 to FR-414 (#1264). Proposed on 2026-12-03;
manual calibration (FR-408, FR-410, decision 8) was added when it was accepted.
**Deciders:** Prithvi Raj A (Architect). Consulted: Johan Larsson (CT1).
Confirmed by: CT5 (Hanna Hennung, FR-400 to FR-414) and Lilly Eriksson (the
customer's approval). Staging: Isak Mattsson (#1290)
**Extends:** AD-01, ADR 0016, ADR 0020 (decision 4), ADR 0022 (decision 5)
**Requirements:** SC-006, SC-001, IF-003 and SC-012, as CT5 changed them
(#1264); FR-400 to FR-414 (US-046); FR-199 to FR-204 (Camera obstruction),
which stay as they are.

## Context

Video never enters the metadata pipeline (AD-01). SC-006 says "The system
shall not analyse video", IF-003 says "Video is never analysed", and SC-001
says events are "derived from scene metadata". The rolling buffer is read only
to cut clips and images (FR-052) and the camera still (AD-15), and nothing
analyses their pixels.

Camera obstruction (`camera_obstruction`, CT5, #1165) works on metadata. It
fires when a camera that is usually busy sees no tracks for K complete windows
(FR-199). Its episode ends at the first healthy window with a track, which is
not proof that the lens is clear (FR-203). It cannot tell a covered lens from
an empty scene.

On 27 November 2026 Hanna Hennung (CT5) and Johan Larsson (CT1) asked for a
visual check; the architect's position then was no, because of SC-006.
Johan's branch `snapshot-obstruction-prototype` (4 commits, 26 November 2026,
no MR) shows how it works:

- `scripts/snapshot_obstruction.py` reads the newest completed segment through
  the buffer's `.csv` index and decodes its first frame in memory with ffmpeg,
  as a 64 × 36 greyscale image.
- In each of 4 × 3 regions it counts neighbouring pixel pairs that form an
  edge. The pairs that are edges in at least 12 of the first 15 clear samples
  are the reference.
- A sample is possibly blocked when at least two thirds of the usable regions
  have lost more than half of their reference pairs. The third blocked sample
  in a row opens an episode. All thresholds are starting values.
- The branch also adds the route `/prototype/snapshot-obstruction/events`, with
  episodes kept as JSON files outside the event store, a `--replay-buffer`
  import of saved segments, and UI changes that show the episodes as
  "Suspected camera obstruction" events that change to "Recovered".

On 3 December 2026 Johan wrote that the customer has approved the visual
camera check, and asked for the decisions that let him build it in line with
the architecture.

CT5's FRs of the same day (FR-400 to FR-414) add a Capture new reference
action: the operator asks for a new reference while the view is clear
(FR-410), and a successful one ends an open episode (FR-408).

## Decision

1. **Only this check reads video, and it keeps only numbers.**
   - It decodes single frames from completed segments of the rolling buffer,
     in memory. It keeps derived numbers only: no pixel values, no stills and
     no calibration images, on disk or in the event store.
   - It reads live segments only. Replay of saved video, such as the
     prototype's `--replay-buffer` import, is not part of it.
   - It runs on the lab computer and on staging. Staging's receiver already
     writes the uploaded segments and their `.csv` index and deletes them at
     590 s (ADR 0020, decision 4), so the check reads the same layout there.

2. **It has its own event type.**
   - `event_type` is `blocked_view` and `detector` is `rule`: it compares with
     saved settings, not a learned baseline. The loader accepts only `rule`
     and `statistical` file names (`store/load.py`), and the Query API's
     detector filter only those two values (data model 01, section 8).
   - Events go to `<DERIVED_DIR>/micro_event/blocked_view.rule.jsonl`, which the
     loader loads with no change.
   - `camera_obstruction` stays as it is. Each check has its own switch and its
     own episode, and neither suppresses the other: a covered lens in a busy
     hour can give both notifications.
   - CT5's FR names the event for the operator. Suggested: "Blocked camera
     view", so it cannot be mistaken for "Suspected camera obstruction".

3. **One process per host checks every camera.**
   - It checks every camera in `CAMERA_CONFIG`, as the other processes do
     (AD-19). It is a process of its own, apart from the frame rules process
     and the clip service, so the processes that handle metadata stay free of
     video.
   - It only reads the buffer's `.csv` index and `.ts` segments. The video
     buffer (lab computer) and the receiver (staging) still delete them.
   - On staging it is one more container in the pod, which Isak Mattsson adds
     (`/deployment/`), with its own CPU and memory limits.

4. **Its settings are one file per camera, edited on the Admin page.**
   - `<RULES_DIR>/<namespace>/<camera_id>/blocked_view.json` holds `version`,
     `camera_id`, `enabled` and the check's settings, including how long the
     view must look blocked before an event (ADR 0016). Defaults, limits,
     labels and help come from `config/defaults/blocked_view.json`.
   - The Query API serves it as
     `GET`/`PUT /cameras/{camera_id}/rules/blocked_view`, like
     `camera_obstruction`, and the Admin page gets its own component
     (`AGENTS.md`, section 12).
   - CT5's FR sets the default and range of that duration. The maximum is at
     most 540 s, the cap of `camera_obstruction` (`max_confirmation_seconds`),
     so the first blocked moment is still in the 590 s of video when the event
     is published and gets its clip (ADR 0020, decision 4; SC-012).

5. **It keeps its state in one file and survives a restart.**
   - The reference numbers, the open episode, the last segment read, the
     published events and the last calibration request handled (decision 8)
     are one state file per host, replaced atomically.
   - A new reference is taken automatically only when a camera has none, or
     after a save that changes the check's settings, and never on restart or
     over time, so a cover cannot become the reference. If an episode is open,
     the new reference waits until it ends, and the old one is kept for
     recovery (FR-415). A successful manual calibration (decision 8) counts as
     that new reference. The Admin help says to capture or save while the view
     is clear.
   - A missing, unreadable or stale segment is no observation. It ends a
     pending streak, and an open episode stays open, as Camera obstruction
     treats a gap in the frames.

6. **The event is a camera-level event (ADR 0022, decision 5).**
   - `event_id` comes from the shared `company1.store.event_id.event_id` with
     no `object_track_id`, so it is stable for one episode and its
     configuration version. No other id is used.
   - `event_time` is the start, on the buffer's index, of the segment that
     gave the first blocked sample. That is the timeline the clip service cuts
     on (ADR 0008), so the clip shows the moment the view was blocked.
   - `bounding_box` is the whole image, `{"left": 0, "top": 0, "right": 1,
     "bottom": 1}`. `object_track_id`, `class_type`, `zone_id`,
     `related_track_id` and `anomaly` are null.
   - `attributes` holds `confirmation_time` and the measurements. Johan's code
     MR names them in data model 01, section 4.2.
   - The event file keeps every line it has published, as the frame rules
     process does.

7. **Recovery re-arms the check and leaves the event as it is.** An episode
   ends after three clear samples in a row (FR-408) or after a successful
   manual calibration (FR-410, decision 8); a failed calibration leaves it
   open. The stored event is never changed: the loader inserts with
   `ON CONFLICT (event_id) DO NOTHING` (AD-07). The prototype's "Recovered"
   state on the event is not carried over.

8. **An operator can ask for a new reference (FR-410).**
   - Admin's Capture new reference button calls
     `POST /cameras/{camera_id}/rules/blocked_view/calibration` after the
     operator confirms that the view is clear. The Query API writes the
     request, with a new id, to
     `<RULES_DIR>/<namespace>/<camera_id>/blocked_view.calibration.json`. It
     is a request, not a configuration: it has no version, and
     `blocked_view.json` and its version stay as they are.
   - The check reads the request at its next sample, whether the check is
     enabled or not, and handles each id once (decision 5). It then takes 15
     new valid samples, each from a different segment read after the request,
     and applies FR-401's criteria. Until the result is known, it publishes no
     new event, resets both streaks and counts none of these samples towards
     them, and keeps the old reference and any open episode.
   - A ready reference replaces the old one in the state file and ends any
     open episode (decision 7). Otherwise the old reference and any open
     episode stay. Either way, monitoring resumes with fresh streaks, as the
     saved Enabled switch says. A newer request starts the 15 samples again,
     and so does a restart, because the request is not yet handled.
   - The check writes each camera's state, `no_reference`, `calibrating`,
     `insufficient_reference` or `ready`, with the time, to
     `<STATUS_DIR>/<camera_id>.blocked_view.json` through a temporary file and
     a rename, as capture does. `GET` on the same route returns it to Admin.
     The sender uploads only `<camera_id>.json` and `<camera_id>.frames.json`
     (`ingestion/sender.py`), so on staging the file stays staging's own.
   - The Query API and the check meet only in these two files and in
     `blocked_view.json`. The check listens on no port and does not use the
     database.

## Consequences

- CT5 changed SC-006, IF-003, SC-001 and SC-012, and wrote FR-400 to FR-414
  (#1264), so this record is Accepted.
- AD-01 and the video line in `AGENTS.md` (section 1) were updated when this
  record was accepted: both name this check as the one exception.
- Frames with people in them are decoded in memory, which is new processing of
  personal data. Only numbers are kept, and the reference holds only edges that
  stay put over its samples, so a person walking through is not in it.
- Staging runs one more container, which decodes one frame per sample per
  camera.
- The prototype's route, its JSON files, its review markers and its replay
  import are not merged. The code starts on new branches from `main`, under
  #1285 to #1290.

## Alternatives considered

- **The camera's own AXIS Image Health Analytics.** It reports a blocked or
  redirected image as a camera event, with no video analysis on our side. It is
  still possible, and would be its own event.
- **Running the check inside the frame rules process or the clip service.**
  Rejected: it would put video into a metadata process, or tie the check to
  clip cutting, and a slow decode would delay the other detectors or clips.
- **Keeping `camera_obstruction` with a new detector value.** Rejected: the
  loader and the API accept only `rule` and `statistical`, and one type with
  two checks would need two switches in one file (ADR 0016 keeps one file per
  camera and type).
- **The prototype's own route and files.** Rejected: events reach the operator
  only through the event store and its single loader (ADR 0007, AD-07).

## Traceability update 2026-12-07

Inspection #1312, F-05 splits the former compound FR-410 without changing this decision. FR-410 retains the operator's Capture new reference action. FR-415 specifies automatic reference handling, FR-416 calibration in progress, FR-417 successful calibration, FR-418 failed calibration and retry, and FR-419 Admin help. FR-408 refers to FR-417 for the successful-calibration recovery exception. The original requirement range in the acceptance history above records the numbering at acceptance; these new IDs refine the same approved behaviour.
