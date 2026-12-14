# 0020. The lab computer uploads its camera data to staging

**Status:** Accepted, 2026-11-16, as agreed with the infrastructure owner in
#710 and #711. The receiver (#710) is Ready for dev, and its deployment (#711)
is open. The size of the `data` volume was decided on 2026-12-03 (decision 8).
**Deciders:** Prithvi Raj A (Architect), Isak Mattsson (infrastructure owner)
**Extends:** ADR 0011, ADR 0018, ADR 0009, AD-16 and AD-20 (Architecture
Notebook)
**Requirements:** FR-183, IF-008, SC-011, SC-012, FR-140, FR-049, FR-141

## Context

The cluster never connects to a camera (#316). Staging therefore runs the
pipeline from the records follower on, with no input, and the frame-based
detectors cannot run there at all, because frames exist only on the lab
computer (ADR 0018).

FR-183 (GitLab, 13 November 2026) asks the system to deliver the lab cameras'
metadata and frames to the deployed system within 1 second, and their video
within 3 seconds, of the lab computer receiving them. After a lost connection,
the lab computer sends all missed metadata in order, and the frames and video
of the last 600 seconds. IF-008 adds that the lab computer always opens the
connection, with a password of its own, and that the deployed system never
connects to the lab computer or a camera. Both IF-008 and SC-011 were changed
in !449. SC-011 keeps frames only in
rolling buffers on both computers, each frame for at most FR-140's limit,
counted from when the lab computer received it.

Staging is one app pod (ADR 0011, AD-16). Its `data` volume holds 1Gi and its
video emptyDir 2Gi. The namespace's memory limits add up to about 3.06 GiB of
its 4 GiB quota today, and #711's three new containers add 0.75 GiB, a 256Mi
limit each. CT1's draft of 10 November 2026 (Gustav Kölerud) proposed
that each location sends its raw store, frames and clips to the cluster over
HTTPS. The review asked for the requirement first, which is now FR-183, and a
smaller scope.

## Decision

1. **The lab computer pushes files over HTTPS, and staging stores them as they
   are.** A receiver, `python -m company1.ingestion.receiver`, listens on
   127.0.0.1, port `RECEIVER_PORT` (8001), behind the proxy location
   `/uplink/` with its own password (#710, #711). It is the only process on
   staging that writes these files.

2. **What is sent:**

   | Kind | Path after `/uplink/` | How it is written |
   |---|---|---|
   | Raw | `raw/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl` | Appended |
   | Frames | `frames/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl` | Appended |
   | Segment | `video/<camera_id>/<run>-<NNNNNN>.ts` | Whole file, once |
   | Video index | `video/<camera_id>/<run>.csv` | Whole file, replaced |
   | Status | `status/<camera_id>.json`, `status/<camera_id>.frames.json` | Whole file, replaced |

   - The frame topic is never accepted under `raw/` (SC-011).
   - The video index is replaced because the lab's ffmpeg rewrites it every
     second to keep its last 605 lines.
   - A segment is sent before the index that lists it.
   - The status files let staging show a camera that is not delivering (FR-049,
     FR-141), as IF-008 asks.

3. **The receiver's size is the sender's cursor.**
   - `GET` answers the file's size.
   - `PUT ?offset=<n>` appends only when n equals that size, and otherwise
     answers 409 with the size.
   - An append must end with a newline, or it is refused with 422.
   - Whole files are written to a temporary file and renamed into place,
     carrying the lab file's modification time in `X-Mtime`.
   - Every 200 comes after fsync.
   - A full volume answers 507 and removes what the request wrote.
   - A request is at most 8 MB.

   A lost response, a repeated request or a restart on either side therefore
   never loses, doubles or rewrites bytes.

4. **600 s counted from lab receipt, on staging too.** Every second the
   receiver deletes frame files older than 590 s by their names, and video
   older than 590 s by its modification time, which is the lab's. An upload
   past those ages is refused with 422 `expired`. Pruning reuses
   `frame_buffer.prune` and `video.buffer.prune`.
   - **Clocks.** Both computers use network time. The receiver refuses with
     422 `clock`, and logs the difference, any upload whose file name or
     `X-Mtime` is more than 5 s ahead of its own clock. A staging clock that is
     ahead is harmless, because staging then deletes earlier.
   - **The margin.** A frame file is named by its first frame, and a segment's
     modification time is its end, at most 1 s after its first frame. So the
     oldest frame is deleted within 590 + 1 + 5 = 596 s and the oldest video
     within 590 + 1 + 1 + 5 = 597 s, under SC-011's and SC-012's 600 s. The
     10 s prune interval and 600 s video age agreed in #710 first gave up to
     about 611 s for video. Johan Löttiger's review found this on
     16 November 2026, and #710 changes to these values.

5. **Staging runs the pipeline on the uploads as the lab computer does.**
   - The records follower normalises the uploaded raw store, and the watcher,
     the statistical run, the loader and the clip service run as now.
   - Man down and the frame rules run on the uploaded frames, in containers of
     their own (#711), and read staging's own configurations in `RULES_DIR`.
   - Staging still never runs capture or the video buffer, and `deploy.sh`
     refuses them.

6. **The sender** runs on the lab computer. Its issue is the architect's and
   is not created yet. It follows the folders that capture writes. For each
   file it asks the receiver for its size once, then sends complete lines from
   there. After an outage it sends the missed raw metadata in order, and only
   the frames and video still younger than 600 s. Older ones are refused as
   expired and skipped. Its password is in the lab computer's `.env`, never in
   the repository.

7. **Staging seals an hour of records only after the lab has uploaded it.**
   Staging's records writer seals an hour by its own `caught_up_at` (ADR 0009),
   and a record that arrives more than 10 minutes late can still land in an
   hour that is already sealed (`ingestion/records.py`, the writer's note). An
   upload delayed by an outage does exactly that, so a batch job such as the
   baseline builder could miss it. The sender will write a progress file
   through the receiver, and staging will seal an hour only once the lab has
   uploaded it. A later issue adds this file to the receiver's table, as #710
   says.

8. **The size of staging's `data` volume.** Decided on 3 December 2026: 5Gi
   (update of 2026-12-03). Isak Mattsson decides it from the storage estimate
   per day (#711). Known figures:
   - Video is about 1.2 Mbps per camera (camera 2, measured with the live
     cameras by Gustav Kölerud on 16 November 2026), so the video buffer holds
     about 90 MB per camera, well inside the 2Gi emptyDir.
   - A clip is cut from 5 s before to 5 s after the event, at most about 11 s,
     so about 1.6 MB per event, on the `data` volume (`video/clips.py`).
   - No code deletes clips yet.

## Consequences

- Staging shows events from the lab's cameras, frame-based ones included,
  within FR-183's seconds.
- Frame-based detectors run where frames are: on the lab computer, and on
  staging from uploaded frames. AD-20's "never on the cluster" changes.
- The lab computer and staging each derive their own events and baselines from
  the same data, with their own configurations. Rule events, and events from
  detectors that learn from completed tracks, get the same ids on both from the
  same data and configuration. Events of detectors that learn from frames do
  not: `baseline_id` is part of the id, and each computer learns its own
  baseline (ADR 0021, decision 6). The resets after gaps also differ, because
  upload outages happen only on staging.
- Staging gets a fourth Secret, the `/uplink/` location and explicit
  ephemeral-storage limits (#711, ADR 0011, update of 2026-11-16).
- Until decision 7's issue is built, a batch job on staging can miss tracks
  uploaded more than 10 minutes late.
- The `data` volume fills with clips over time; it is 5Gi from 3 December
  2026, and nothing deletes old data yet.

## Alternatives considered

- **Copying the raw store into the pod with kubectl,** the architect's first
  plan on 10 November 2026. It needs `user_access` and a person to run it,
  brings no frames within 600 s, and is not continuous.
- **Staging connecting to the lab computer or a camera.** IF-008 forbids it,
  and the cluster never connects to a camera (#316).
- **Each location sending its raw store, frames and clips** (CT1's draft of
  10 November 2026, in five slices). This ADR keeps its direction, HTTPS
  opened by the lab computer, but sends video instead of clips, so staging cuts
  the clips for its own events, and keeps to what FR-183 asks.
- **A message broker.** Decision 0002 keeps the stages broker-free, and a
  receiver that stores files is enough.

## Update 2026-11-16, requirements on GitLab

Recorded for #828. FR-249 (CT1, GitLab, 16 November 2026) asks the deployed
system to keep its events, clips, images, review marks, configurations and
baselines when it is redeployed or restarted, and to resume the lab computer's
uploads from where they stopped. Decision 3 gives the resume, because the
receiver's file size is the sender's cursor. The `data` volume keeps the rest,
and its size is still open (decision 8).

## Update 2026-11-17, the sender (#724)

Recorded for #724. The sender of decision 6 is #724, built in MR !516. Gustav
Kölerud (CT1) took it over from the architect on 17 November 2026. Where this
section and decision 6 differ, this section applies.

- **590 s, as the receiver.** The sender skips frame files older than 590 s by
  their names and video older than 590 s by its modification time, the
  receiver's limits in decision 4, so it never sends a file only to have it
  refused as `expired`. Decision 6 says 600 s.
- **Raw history starts at `UPLINK_RAW_SINCE`.** This required setting in the
  lab computer's `.env` is the first raw hour sent, in UTC (`YYYY-MM-DDTHH`).
  Older raw hours are never sent, so a first start does not fill the `data`
  volume (decision 8) with the whole raw store.
- **The proxy keeps the `/uplink/` prefix.** nginx forwards `/uplink/` with
  `proxy_pass http://127.0.0.1:8001;`, with no URI part, as `/` forwards to
  port 8000. The receiver answers only under `/uplink/<kind>/...`, as #710
  says. Decided on #710 and #711 on 17 November 2026.
- The sender's start command and settings are in `docs/deployment/README.md`,
  "Sending lab data to staging (#724)".

## Update 2026-12-03, the `data` volume is 5Gi (#1262)

Decision 8 is decided by the infrastructure owner, Isak Mattsson, in #1262.

- **What happened.** The 1Gi `data` volume filled on 1 December 2026. The
  `records` and `statistical` containers exited with `OSError: [Errno 122]
  Disk quota exceeded`, the pod was not ready, and staging answered 503.
- **Why it could not grow.** The claim has no StorageClass, so the cluster
  refuses to resize it.
- **The decision.** `data` becomes 5Gi under the same claim name,
  `data-staging-app-0`. The data is copied inside the cluster and checked with
  SHA-256 checksums of every file before the old claim is deleted. Staging then
  uses 6Gi of the namespace's 10Gi storage quota, with PostgreSQL's 1Gi.
- **How long it lasts.** Isak's estimate before measuring is about 75 MiB per
  day: the receiver was added on 18 November 2026 (#710), and 1Gi was full on
  1 December. At that rate 5Gi lasts about two months. #1262 records the
  measured growth per folder.
- **Still open.** Nothing deletes old data on the volume: raw files, records
  and clips only grow. Whether data is deleted before the project ends is the
  team's decision F-06 under SC-013, and Isak's retention proposal is in #1262.
  If retention is built, the receiver refuses an expired raw hour with 422,
  because the receiver's file size is the sender's cursor (decision 3), and
  `read_records` must continue past a deleted records file. This record and
  data model 02, which keeps records "indefinitely", are then updated.
