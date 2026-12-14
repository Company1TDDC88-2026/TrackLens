# 0018. Frame-by-frame metadata through a rolling buffer, outside the raw store

**Status:** Accepted, 2026-11-10, after the requirements owners decided R1
(#463: the frame topic is allowed, only in this buffer; SC-005, IF-001 and
SC-011 amended in !334) and R2 (#465: 600 s, a strict maximum per frame).
Proposed on 2026-11-09.
**Deciders:** Prithvi Raj A (Architect), Gustav Kölerud (CT1)
**Extends:** decision 0004 and AD-02 (Architecture Notebook), ADR 0009
**Requirements:** FR-138 to FR-143, FR-162, FR-169, FR-171, FR-181, SC-005,
SC-011, IF-001

## Context

Until now the system has read only `com.axis.scene.object_track.v1`, one
message per completed track (decision 0004). Sprint 3 brings detectors that
need the camera's frame-by-frame topic `com.axis.scene.frame.v1`. Man down
(FR-162 to FR-181) judges a person's posture frame by frame, and FR-138 to
FR-142 ask for the frames to reach the detectors within 1 s (FR-139).

The specification forbids this today. SC-005 and IF-001 allow only the track
topic, and SC-011 says "The system shall not persist the frame-by-frame
metadata stream". FR-140 asks to keep frame data "only as long as the event
detectors need it". CT1 has asked the requirements owners to decide R1 (allow
the topic, and amend SC-005, IF-001 and SC-011) and R2 (a limit in seconds for
FR-140; CT1 proposes 600 s, the same as the video buffer and the camera's
longest track).

The requirements owners decided both on 9 November 2026. R1: the system may
subscribe to `com.axis.scene.frame.v1`, not to the static frame topic, and
frames go only into this buffer. R2: each frame is kept for at most 600 s
after it is received, measured while capture runs; frames left on disk while
capture is stopped are deleted as soon as it restarts.

What the frame topic looks like, from camera 1's recordings of 7 to
11 October 2026 (data model 02, section 12.5):

- 10 messages a second while anything is in view, and an empty message every
  2 s otherwise. A busy line is about 1 KB.
- Each detection has only `object_track_id`, `bounding_box` and `class`, and
  `class` can be missing.
- The camera's clock can step back, because capture sets it at every start
  (ADR 0008, `video/clock.py`). Gaps of 28 s and 39 s occur in a running
  stream.
- Boxes are fractions of the image, 0 to 1, and no topic gives the image's
  size.

The raw store cannot hold frames within such a limit. Its files are whole
hours and are never rewritten (AD-02, ADR 0009), so the earliest a frame hour
could be deleted is after it is sealed: frames would live for up to about
70 minutes. Kept in the raw store, frames would also take about 0.5 GB per
camera per day.

## Decision

1. **Capture writes frames unchanged to a rolling buffer, never to the raw
   store.** As R1 allows (#463), a camera config lists
   `com.axis.scene.frame.v1` in `capture_topics`. Capture writes each frame
   message unchanged, as it writes the raw store, but to

       <FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl

   with a new file about every 10 s. The name is the file's start time on the
   capture computer's UTC clock, never the camera's, so it does not repeat
   when the camera's clock steps back. The names have a fixed width and no
   colons, so their order is time order. A new file's name is always later
   than the newest existing one: while the capture computer's clock is behind
   that name, for example after an NTP correction, capture keeps appending to
   the newest file, as the raw store does (`raw_store.hour_file`). That file is
   then aged from its earlier start time, so it is deleted early, never late.
   Capture does not parse frames. The raw store and the track topic are
   unchanged.

2. **No frame is kept longer than the R2 limit of 600 s.** The limit applies
   to each frame, not to a file. Capture measures a file's age from the start
   time in its name, which is the time of its oldest frame, not from the
   file's last modification, which is up to 10 s later. It deletes a file once
   that start time is older than the limit minus the interval between prunes,
   so the oldest frame never outlives the limit. `prune()` in
   `video/buffer.py` gets a file pattern and this age rule, and is reused.
   Capture also prunes once when it starts, before it writes, so frames left
   on disk while it was stopped are deleted as soon as it restarts (R2). The
   video buffer prunes only after its first interval, so this call is new.
   Deleting never waits for a reader.
   This is the one place where code deletes metadata. 600 s of busy frames is
   about 6 MB per camera.

3. **Readers use one shared reader and normaliser.** A frame-based detector
   reads the buffer with `read_frames(frames_dir, camera, cursor)` in
   `company1.ingestion`, beside `normalise_frame`, as `read_records` serves
   the track records. It handles the cursor, file order, a half-written last
   line and a file deleted before it was read, and passes each line to
   `normalise_frame` in `company1.ingestion.normaliser`, which returns one
   frame record (data model 02, section 12) or one rejection. It gives the
   caller each record with its cursor, and tells it about rejections and gaps,
   so the detector can clear its state (decision 5). No detector writes its
   own reading of the files. CT1 builds both, and the mapping and its checks
   live in one place and share the track normaliser's box, score and
   timestamp checks. The replay of FR-142
   writes recorded or synthetic lines into the same folder, under the same
   naming rules: files are named by the capture computer's current time, not
   by the recording's, so they are not deleted at once. It writes only to a
   camera folder that capture is not writing. Detectors never
   read the camera's format directly.

4. **Independent runtime processes, no threads.** Each frame-based runtime runs
   as its own process, in its own container, like the watcher and the
   statistical run. It follows its camera folders with its own cursor, a file
   name and a count of complete lines, as in AD-04, and shares nothing with
   other processes but files. A crash in a detector never stops capture, and
   each process restarts on its own. All detector state is per camera and
   track, so cameras can be split across processes without coordination.
   One process is enough for now: it parses about 190,000 busy frame
   messages a second, and a camera sends 10. A reader must run on the
   machine that holds `FRAMES_DIR`.

5. **Continuity.** Records arrive in the order capture received them
   (FR-139), and a reader never reorders them by `frame_time`. A step back in
   `frame_time` is a continuity break (FR-169), like a gap; the frames are
   not rejected. A frame record's id comes from its place in the buffer, not
   from `frame_time` (data model 02, section 12.2), so a repeated `frame_time`
   after a step back is a new frame, not a duplicate. A reader that falls
   further behind than the R2 limit finds
   its file deleted. It logs the gap, continues from the oldest file, and
   clears that camera's state, as for any other break.

6. **Frame-rule events are kept, not rebuilt.** Man down publishes
   `man_down.rule.jsonl`. Since #640, Forbidden zone and manual Long dwell
   also consume frames and publish `forbidden_zone.rule.jsonl` and
   `long_dwell.rule.jsonl` (data model 01, sections 4.2 and 9.4).
   Each file keeps every published line on the persistent volume. After the
   600 s limit the source frames are gone; neither historical completed-track
   replay nor frame replay can rebuild these expired observations.

   Forbidden zone and Long dwell run together in `company1.derivation.frame_rules`
   beside capture on the lab computer, with independent rule/camera cursors
   in `forbidden_zone_state.json` and `long_dwell_state.json`. A restart
   rebuilds from each camera's last reset cursor. A saved version, missing
   frames or backwards `frame_time` clears that rule's camera state. Each
   snapshot supplies already-emitted camera/frame-track identities so a
   restart or reset never emits that rule twice for the same track.
   Human classification latches from the first Human observation until a
   camera reset; Long dwell's observation gap restarts elapsed time only.
   A stay or passage during missing frames can be missed. These runtimes do
   not run on staging, which has no frame buffer. Wrong way, tailgating,
   proximity and every statistical detector retain completed-track inputs.

7. **The image's aspect ratio comes from the camera config.** The camera
   config gets an optional `image`, `{"width": ..., "height": ...}`: the size
   of the image the camera's metadata refers to, verified at the lab before
   it is set (data model 01, section 5). Boxes stay 0 to 1. A detector that
   compares a box's height with its width corrects for the image's shape:

       ratio = (bottom - top) / (right - left) × height / width

   Only the ratio of width to height is used. A camera without `image` cannot
   normalise frames: `normalise_frame` raises, because that is a setup error,
   not bad data. Rules that stay on one axis or use grid cells need no change.

8. **Frames have a connection of their own, and a silent stream is
   detected.** Capture subscribes to `frame.v1` on its own websocket
   connection, separate from the track topic's, so nothing on the frame side
   closes the track connection. The empty message every 2 s means a running
   stream is never quiet. Capture reads the frame connection with a 5 s
   timeout: a timeout sets the frame connection's status reason
   `frame_timeout` (R4, FR-141) and reconnects only that connection. The
   frame connection has a status file of its own and its own `frames` entry
   in `GET /health/cameras`, beside `metadata` and `video` (data model 01,
   section 8). The track connection's status and its `metadata` entry are
   unchanged, so a frame timeout never tells the operator that the camera's
   events have stopped, and a change of the track status never clears it.
   CT1 adds the `frames` entry to data model 01, section 8, with the code.
   Gaps of 28 s and 39 s occur in a running stream (data model 02,
   section 12.5). On one shared connection, each would reconnect the track
   topic too, and tracks that end meanwhile would be lost. The track topic
   cannot use such a timeout, because it is legitimately silent when nobody
   walks past.

## Consequences

- Frames never enter the raw store. On disk there are at most the R2 limit's
  worth of frame files per camera, about 6 MB.
- Capture stays a receiver: it writes and deletes files, and parses nothing.
- One mapping serves the live path and the replay of FR-142, and readers get
  validated records.
- A detector cannot replay further back than the R2 limit. Man down, Forbidden
  zone and manual Long dwell events are kept as published and cannot be rebuilt
  (decision 6).
- "No code deletes data" gets its one exception: frame files, after the R2
  limit.
- Every frame reader normalises for itself. This costs little (decision 4),
  but a rejection is counted by each reader, not once at ingestion.
- FR-139's 1 s cannot be measured from the frame data yet: lines are stored
  unchanged, without the time capture received them. Where the 1 s is
  measured is CT1's open question R5 (data model 02, open question 2).
- Frame-based detectors run where capture runs, because the buffer is a local
  folder.
- Real frame recordings were deleted on 9 November 2026 (SC-011). Three
  remaining copies of camera 1's frames, from 5 and 7 October, were found on a
  team member's laptop on 10 November 2026. CT1 counted their structure for
  data model 02, section 12.5, and deleted them the same day. Nothing from them
  is in the repo or in test data. Tests use synthetic frames (R3, #467).
- AD-02 in the Architecture Notebook says that frames reach frame-based
  detectors through this buffer, and decision 0004 holds for everything else.

## Alternatives considered

- **Frames in the raw store, normalised by the records follower** (CT1,
  9 November 2026). This reuses the follower's locks, cursors, deduplication
  and rejections, and replays like the track topic. It breaks SC-011 and
  FR-140: hour files cannot be deleted within a 600 s limit, and the raw store
  would grow by about 0.5 GB per camera per day. R2 set 600 s. If a later
  decision keeps frames for hours, this becomes the better option, and this
  ADR is revised.
- **Capture normalises and writes frame records** (the architect's first
  answer to CT1, 9 November 2026). Readers would get records directly, but
  capture would parse every frame, and a fault in the frame mapping could stop
  the capture of tracks as well.
- **One connection for both topics, with the timeout only setting a status**
  (CT1's review, 10 November 2026). It keeps the track topic safe, but a
  frame subscription that really stalled would never recover.
- **Threads in one process.** Python threads do not run CPU work in parallel,
  and one crash would stop every detector in the process.
- **A message broker** (Redis Streams, NATS). Needed only if a reader must run
  on another machine than the files. Decision 0002 keeps the stages
  broker-free, and nothing here requires a broker yet.

## Update 2026-11-12

Recorded on 16 November 2026 (#723). #640 (merged on 12 November 2026) edited
two decisions in place:

- **Decision 4** was "One process per detector, no threads" and became
  "Independent runtime processes, no threads": Forbidden zone and manual Long
  dwell share one runtime, `company1.derivation.frame_rules`, each with its own
  cursor and state file.
- **Decision 6** was "Man down events are kept, not rebuilt" and became
  "Frame-rule events are kept, not rebuilt", covering the two frame rules as
  well, with their state files, resets and Human latch.

## Update 2026-11-16

Decided by the architect on 16 November 2026, for sprint 4. Gustav Kölerud
(CT1) gave his OK the same day, with four conditions that ADR 0021 applies.

- **Decision 4: one process for the new frame-based detectors.** The frame
  rules process, `python -m company1.derivation.frame_rules`, runs every
  frame-based detector that sprint 4 adds: vehicle exit and entry (CT3), the
  High speed rule (CT5), Overcrowding (CT2), Camera obstruction (CT5) and
  Gathering's live part (CT4). Each has its own cursor and state file, as
  Forbidden zone and Long dwell have since #640. Man down keeps its own
  process. Staging's memory quota has no room for a container per detector
  (ADR 0021, decision 4). The cost is accepted: a crash of the process stops
  every frame detector in it until it restarts, and a reset in one detector
  never clears another.
- **Decision 6: statistical detectors.** The last sentence, "every
  statistical detector retain completed-track inputs", gets an exception in
  ADR 0021.
  Overcrowding and Camera obstruction learn and detect on frames. Gathering
  learns from completed tracks and detects on frames behind a check. High
  speed's statistical detector stays on completed tracks. Their frame-based
  events are kept as published and cannot be rebuilt, like the frame rules'.
- **Where frame-based detectors run.** The consequence "Frame-based detectors
  run where capture runs" now reads: on the lab computer, and on staging from
  the frames the lab computer uploads (ADR 0020, #711). A frame on staging is
  kept for at most 600 s from when the lab computer received it (SC-011).
- **R5 is answered.** The consequence that FR-139's 1 s "cannot be measured
  from the frame data yet" and waits for CT1's open question R5 is settled:
  CT1 answered on 13 November 2026 (#464) that the 1 s is measured on the
  deployed system, from when it receives a frame to when the frame is written
  to its frame buffer. The delay from the lab computer is FR-183's. A
  detector's read of the buffer comes after that 1 s, and counts towards
  NFR-001.

## Update 2026-11-30

Decided by the architect on 30 November 2026 with CT2 (Ture Franzén) and the
product manager (Lilly Eriksson) (ADR 0021, update of 2026-11-30).

- **Decision 6: tailgating moves to frames.** It runs in the frame rules
  process, and its events are kept as published and cannot be rebuilt, like
  the frame rules'. Wrong way and proximity keep completed-track inputs.

## Update 2026-12-03, Man down moves into the frame rules process (#1265)

Proposed by the architect and accepted by CT4 (Jonathan Blomqvist) on
3 December 2026. CT4 built it in #1265 (!818), with its tests in #1282
(!816); both merged on 3 December 2026.

- **Decision 4: Man down joins the frame rules process.** Man down kept its
  own process only because it was built first (#548 and #553, 10 November
  2026), before the frame rules process (#640, 12 November). It becomes an
  adapter, `frame_detectors/man_down.py`, with its detector and configuration
  unchanged.
- **The same event file.** Man down keeps `man_down.rule.jsonl`. Both runtimes
  publish through `derivation.watch.publish`, which keeps every line already
  published and drops a repeated event id, so the cutover neither loses nor
  repeats an event. 49-CT4-10 tests the cutover, both while a confirmation is
  pending and after publication, and 49-CT4-11 a publication retried after a
  crash (#1282).
- **One runtime fewer.** The same MR removes the standalone Man down runtime
  from the deployment, the `man-down` container on staging, so the two never
  write the file at the same time.
- **The accepted cost of decision 4 now covers Man down:** a crash of the frame
  rules process stops Man down until the process restarts.
