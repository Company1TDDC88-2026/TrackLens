# Pipeline and deployment

For the independent CI dashboard, see [Development overview](deploy-status.md).

## Install Gathering and Sudden scatter per camera (#1223)

Before enabling these events, open Admin for each camera and set the sample
settings for the camera's mounted view at installation:

- Gathering: `r_gather` (Gathering radius), `t_confirm` (confirmation time)
  and `timezone` (local time zone).
- Sudden scatter: `r_origin` (origin radius), `t_window` (speed window),
  `speed_floor` (minimum speed increase, in body heights per second) and
  `timezone` (local time zone).

The defaults are generic starting values. Set these values for the camera's
view and leave them unchanged afterwards. Changing a sample setting later
starts learning again from empty for that camera; frame baselines cannot be
rebuilt from records. Shortening `learning_window_days` deletes the learned
days outside the new window. Admin asks for confirmation before saving either
change, combining both consequences in one confirmation when needed.

## Raw-store layout and migration (#154)

As decided in ADR 0009, capture appends received text to
`<RAW_DIR>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl`. `host` is exactly the
camera-config host, not a camera id or a resolved address. File hours come
from the computer's UTC arrival time. The latest existing file in each
host/topic folder is retained if the clock steps backwards, including after
a restart. Invalid JSON uses `_unparseable`; messages without a topic use
`_other`. The metadata payload is unchanged.

Before using legacy recordings:

1. Stop capture and the watcher. Confirm the actual historical host for each
   recording set; current config alone does not establish its provenance.
2. Record each file's original filename, SHA-256, byte size and line count.
   Move `<raw>/<topic>/<filename>` to `<raw>/<verified-host>/<topic>/<filename>`
   once. Refuse destination collisions. Preserve every filename and byte;
   older descriptive filenames stay descriptive. Never rename raw files later,
   since their paths and line numbers become `raw_ref` values.
3. Compare the moved files with the recorded hashes, sizes and line counts.
   Keep production data outside git. Company1 ignores `data/`.
4. Keep existing derived events unchanged. The watcher no longer reads the raw
   store (#172), so its old byte-offset `watch_state.json` is not migrated:
   run the [records follower](#records-follower-125) over the moved raw store
   and replay the watcher into a new `--out`. The event store deduplicates
   repeated event ids.

The CI smoke replay passes host and computer arrival time to the raw-store
writer. This change supports NFR-004; it does not establish the complete
ten-minute processing-capacity requirement.

### Old frame topics in the raw store (#318)

#318 removed both frame topics from capture. #595 restores `frame.v1` into
its own buffer, never the raw store; the static frame topic stays forbidden.
Nothing reads historical frame files in the raw store. To remove them:

1. Stop capture.
2. Delete `<RAW_DIR>/<host>/com.axis.scene.frame.v1/` and
   `<RAW_DIR>/<host>/com.axis.scene.frame.experimental.static.v0/` by hand.
   Leave `com.axis.scene.object_track.v1/` untouched: its paths and line
   numbers are `raw_ref` values. No code deletes raw data.

Staging never runs capture, so this applies only where capture runs.

### Frame capture on the lab computer (#595)

Frame capture includes retention cleanup (#596): capture deletes expired
frame files once at startup, before writing its first frame, and every 10 s
while running. It also cleans up files left on disk while capture was stopped.

Run capture and frame-based detectors directly on the lab computer as
separate processes. They share a normal folder, with no new container or
cluster capture process. `FRAMES_DIR` defaults to `data/live/frames`, relative
to each process's working directory. For processes started from different
directories, export the same absolute path in each terminal, for example
from the repository root:

```sh
export FRAMES_DIR="$PWD/data/live/frames"
mkdir -p "$FRAMES_DIR"
# With AXIS_USER and AXIS_PASSWORD already set:
.venv/bin/python -m company1.ingestion.capture
```

The detector terminal must use the identical absolute `FRAMES_DIR` and the
same camera configs in `CAMERA_CONFIG`. Capture needs write access; detectors
need read access. The Man down runtime and its start command are in
[Man down runtime](#man-down-runtime-553); #595 only implements capture. The local `.env.example` lists `FRAMES_DIR`;
processes need that setting exported, as with the other directory settings.

Both committed camera configs enable frames. To enable frames for a camera,
include `com.axis.scene.frame.v1` in its `capture_topics` alongside
`com.axis.scene.object_track.v1`; to disable them, remove only the frame topic.
Restart capture after either change. Capture writes frames automatically
once running and connected, regardless of whether Man down is enabled.
Disabling the subscription does not immediately delete existing frame files;
they expire through capture's regular cleanup. Never list
`com.axis.scene.frame.experimental.static.v0`: config loading rejects it.

Frame messages go unchanged to
`<FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl`. File names use the
capture computer's UTC time, with a new file after 10 s; if its clock steps
back, capture keeps the newest file. The track raw-store layout is unchanged.
Cleanup uses the start time in each filename, not its modification time, and
deletes a file once it is more than 590 s old. The 10 s margin between cleanups
enforces the fixed 600 s maximum per frame (FR-140, SC-011); this is not a
setting. Only matching frame filenames in camera folders are deleted. Cleanup
never waits for readers with a file open, so detectors must keep up with the
rolling buffer. Metadata inside the files is not validated by cleanup.
Each subscription obtains its own token and reconnects independently, and the
camera's clock is set once before either connection starts. Only the track
connection updates `<STATUS_DIR>/<camera_id>.json`. The frame connection
updates `<STATUS_DIR>/<camera_id>.frames.json` and reconnects after 5 s without
a message, reporting `frame_timeout` during the retry delay (#600). Both status
files refresh every 2 s and become `stopped` on Ctrl-C. Track capture continues
through a frame timeout.

### Replay frame metadata without a camera (#599)

The replay command writes recorded or synthetic `frame.v1` messages into the
same buffer layout that capture uses. Development and test data must be
synthetic (R3, #467). The existing fictional camera 9 has an image size and
does not subscribe to the frame topic. From the repository root:

```sh
CAMERA_CONFIG=tests/data/samples_data/ct1/frames/camera.json \
FRAMES_DIR=data/replay/frames \
  .venv/bin/python -m company1.ingestion.frame_buffer replay \
  tests/data/samples_data/ct1/frames/frames.jsonl --camera 9
```

The camera must be listed in `CAMERA_CONFIG` and must not subscribe to
`com.axis.scene.frame.v1`, so capture and replay never write the same camera
folder. Use a separate `FRAMES_DIR` for replay and point the frame-based
detector at that same folder and camera config.

Every line is checked before any file is written. A camera configured for
live frames, invalid JSON or a message whose `params.topic` is not
`com.axis.scene.frame.v1` is refused; the command exits with code 2. Other
frame-content checks belong to the shared normaliser when the buffer is read.
Lines are appended unchanged and in input order, as fast as possible.
Filenames use the computer's current UTC time, while timestamps inside the
messages remain unchanged: detectors time by `frame_time`, so replay needs
no delays. Replayed events are not marked specially.

Readers use `read_frames(frames_dir, camera)` as for live capture. Replayed
files are subject to the same `prune` rule as captured files. Replay is a
one-shot writer and does not run a cleanup timer; capture's cleanup applies
when capture runs against that `FRAMES_DIR`, including at its next startup.

## Configuration defaults (#523)

`DEFAULTS_DIR` selects the directory containing `<type>.json` for
`ConfigurationStore` and the API's startup checks. It defaults to
`config/defaults` and is read whenever defaults are loaded. A relative value
is resolved from that process's current working directory; an absolute value
can be shared by processes started in different directories. There is no
fallback to the source tree or installed package. A missing defaults file
stops API startup with an error naming the file. Set this variable before
starting each process; `.env.example` includes the default value.

## Several cameras (#317)

`CAMERA_CONFIG` lists one or more camera config files separated by commas,
for example `config/camera_1.json,config/camera_2.json` (AD-19). `.env.example`
and the base ConfigMap list both committed cameras: camera 1 at `192.168.0.95`
and camera 2 at `192.168.0.93`, both on channel 1 (#323). Every process
reads it the same way. Start-up stops with an error naming both files when two
files have the same `camera_id` or `host`, and a missing field names its file.
All cameras use the same `AXIS_USER` and `AXIS_PASSWORD`.

- Capture holds a track connection per camera and, when configured, a second
  connection for `frame.v1` (#595). Frames go only to `<FRAMES_DIR>/<camera_id>/`;
  other messages go to `<RAW_DIR>/<host>/`. It sets each camera's clock once
  before either connection starts. A clock failure is logged with its
  `camera_id`. Each connection reconnects independently while the others keep
  writing.
- `python -m company1.video.clock` prints the offset of every listed camera
  and fails if any is over 0.5 s.
- The records follower writes every listed camera's records under its own
  `<RECORDS_DIR>/<camera_id>/`.
- The video buffer runs one ffmpeg per listed camera and writes each one's
  segments and index to `<VIDEO_BUFFER_DIR>/<camera_id>/` (#320). Each camera
  restarts and prunes on its own; a failing stream is logged with its
  `camera_id` and retried, and the others keep recording. `VIDEO_SOURCE`, when
  set, replaces the URL of every camera.
- The clip service cuts each event's clip from the folder of the event's
  `camera_id`, and then saves the event's image, `<CLIPS_DIR>/<event_id>.jpg`
  (FR-052, #328): the clip's frame where the person is seen best, with their
  box drawn on it. It finds that moment in the event's track under
  `RECORDS_DIR`, so it runs next to the records follower. Rule and
  Gathering events use their own moment and box instead (#635, #888). Events that already have
  a clip get their image on the first pass after the upgrade (migration
  `0007`). `GET /health/video` is ok only when every listed camera has
  fresh video, and its 503 names each camera without it. Every listed camera
  has a still image.
- Capture writes each listed camera's connection state to
  `<STATUS_DIR>/<camera_id>.json` (default `data/live/status`), and
  `GET /health/cameras` reports per camera whether its metadata, frames and video
  are delivering (#324, #600, data model 01, section 8). `frames` is null for
  cameras without the frame topic. The UI reports a stopped frame stream as
  "no frames for 5 s" and "Man down does not run on this camera". The API reads
  that folder and the video buffer, so it runs next to capture on the lab computer. On
  staging, which never connects to a camera, every camera reports `no_status`.
- The watcher follows every listed camera's records, each with its own cursor,
  and writes every camera's rule events into the same event files (#321).
  List the second camera on a running system only through #323.

### Video buffer per camera (#320)

The buffer no longer reads or prunes segments in the root of
`VIDEO_BUFFER_DIR`. When upgrading a computer that ran the buffer before #320:

1. Stop the video buffer and the clip service.
2. Delete the old `*.ts` and `*.csv` files in the root of `VIDEO_BUFFER_DIR`
   by hand. Leave the camera folders alone.
3. Start both again.

Events still pending at the upgrade whose video is only in the root settle as
`unavailable`.

## Receiving lab uploads (#710)

The receiver implements the file protocol in [ADR 0020](../decisions/0020-lab-uplink-to-staging.md)
for FR-183 and IF-008. Run it with the same camera configuration and directory
layout as the other processes:

```sh
CAMERA_CONFIG=config/camera_1.json,config/camera_2.json \
  .venv/bin/python -m company1.ingestion.receiver
```

It listens only on `127.0.0.1`, using `RECEIVER_PORT` (default `8001`). It
loads neither camera credentials nor a database connection. Its dependencies
are already part of the project's `api` extra. The proxy authenticates uploads
with a password separate from the UI's and forwards the `/uplink/` prefix
unchanged. Container and proxy wiring is described under
[Deployment to the course cluster](#deployment-to-the-course-cluster-186)
(#711); starting this process alone does not expose an HTTPS upload endpoint.

| Upload path, after `/uplink/` | Directory setting | Write |
| --- | --- | --- |
| `raw/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl` | `RAW_DIR` | Append |
| `frames/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl` | `FRAMES_DIR` | Append |
| `video/<camera_id>/<run>-<NNNNNN>.ts` | `VIDEO_BUFFER_DIR` | Whole file, once |
| `video/<camera_id>/<run>.csv` | `VIDEO_BUFFER_DIR` | Whole file, replaced |
| `status/<camera_id>.json`, `status/<camera_id>.frames.json` | `STATUS_DIR` | Whole file, replaced |

Directory defaults come from `company1.config.load_settings`. Hosts and camera
ids must occur in `CAMERA_CONFIG`; raw topics must belong to that host's
`capture_topics`, or be `_other` or `_unparseable`. The frame topic is always
refused under `raw/`. Unknown paths, traversal and paths escaping their storage
root through a symlink answer `404 {"error":"unknown_path"}` without writing.

`GET /uplink/<path>` answers `200 {"size":<bytes>}`, with zero for a missing
file. For an append, send `PUT /uplink/<path>?offset=<bytes>` with complete
newline-terminated lines. A successful append returns the new size. An offset
mismatch returns `409 {"error":"offset_mismatch","size":<current bytes>}`;
an unfinished final line returns `422 {"error":"incomplete_line"}`. The size
is the sender's only cursor, including after a lost response or restart.

Whole-file uploads use `PUT /uplink/<path>` and require `X-Mtime` in UTC epoch
seconds. Index and status files are replaced atomically; an existing segment
is kept and its existing size returned. The sender sends segments before the
index listing them. The receiver preserves the lab modification time, syncs
the file, and syncs its directory after publication before returning 200.

Bodies are limited to **8 MiB**, matching nginx's `8m` limit and the sender.
The complete body is received before stored files change. Interrupted uploads
leave existing files untouched. A partial write or failed sync on a full
volume is rolled back and returns `507 {"error":"full"}`; the sender retains
the lab data and retries. Staging's claim reports a full volume as `EDQUOT`
(errno 122) rather than `ENOSPC`, so both answer 507 (#1262). Incomplete temporary whole files and backup links
left by a killed process are removed at receiver startup. Malformed offsets
or modification-time headers answer 400; oversized bodies answer 413.

At startup and every **one second**, the receiver prunes frame files older
than **590 seconds by filename** and video segments/indexes older than
**590 seconds by lab modification time**. It reuses `frame_buffer.prune`
(already 590 s) and `video.buffer.prune` with `keep_s=590`. Raw metadata and
status files are not age-pruned. Uploads of expired frames or segments return
`422 {"error":"expired"}`. A frame filename or any supplied `X-Mtime` more
than **five seconds ahead** of the receiver clock returns
`422 {"error":"clock"}` and logs the difference. Raw hour-file timestamps
are not clock-checked. Both computers must use network time; these margins
keep frames and buffered video below the 600 s limits of SC-011/SC-012.

Each refused request logs one line with its status, reason and path. Bodies,
Authorization headers and passwords are never logged. Pruning runs separately
from body reception, and commits and pruning share a lock so concurrent
requests cannot append at the same offset or race a deletion.

To verify locally, run `python -m pytest tests/python --issue 710`. The two
level-2 tests using `/proc/self/fd` (46-587 and 46-590) require Linux and skip
on macOS; CI runs them. Additional level-2 tests exercise partial writes and
sync failures without that shim; level 1 checks concurrent appends without
the HTTP dependencies. Sender compatibility can be checked on
!516's branch with `python -m pytest tests/python/level2/ct1/test_ct1_sender.py --runxfail`
once this receiver is available there; #724 owns those tests' markers.

## Sending lab data to staging (#724)

The sender runs on the lab computer next to capture and the video buffer, never
on staging (ADR 0020, IF-008). It uploads the raw store, frames, video and
camera status to staging's receiver (#710) over HTTPS. FR-183 asks for metadata
and frames within 1 s and video within 3 s. The sender only reads the lab's
folders, so the lab computer runs the whole system the same with or without it.

```sh
set -a; . ./.env; set +a
.venv/bin/python -m company1.ingestion.sender
```

It reads `CAMERA_CONFIG`, `RAW_DIR`, `FRAMES_DIR`, `VIDEO_BUFFER_DIR` and
`STATUS_DIR` as capture does, and four variables of its own from the lab
computer's `.env`. It does not start without them.

| Variable | Value |
|---|---|
| `UPLINK_URL` | Staging's upload address, ending in `/uplink/`. Must be `https://`; the certificate is checked. |
| `UPLINK_USER`, `UPLINK_PASSWORD` | The upload password of #711, not the UI's. Only in the lab computer's `.env`. |
| `UPLINK_RAW_SINCE` | The first raw hour to send, in UTC, as `YYYY-MM-DDTHH`. Older hours are never sent, so staging's `data` volume does not fill with history. |

- **No cursor file.** For each file it asks the receiver for its size once,
  then sends the complete lines after it, at most 8 MB per request. A restart
  of either side resumes where the receiver's file ends.
- **After an outage** it sends the missed raw metadata in order, and only the
  frames and video still younger than 590 s (SC-011, SC-012).
- **Errors.** A refused file (404 or 422) is logged with its path and code and
  skipped. A full volume (507), a wrong password and network errors are
  retried with a pause that grows to 30 s. The log never holds the password or
  file contents.

## Records follower (#125)

The records follower runs the normaliser over the raw store and writes
`track_completed` records and rejections to `RECORDS_DIR` (ADR 0009). It runs
next to capture as its own process, starts at the beginning of the raw store,
and keeps following it every 0.1 s:

```sh
.venv/bin/python -m company1.ingestion.records --raw data/real/raw \
  --records data/real/records
```

`--config`, `--raw` and `--records` fall back to `CAMERA_CONFIG`, `RAW_DIR`
and `RECORDS_DIR`. `--once` is the replay: it catches up, then exits.

- Run one follower for every listed camera. Per schema version it holds
  `<RECORDS_DIR>/<camera_id>/v<version>.lock` for each camera (or
  `unknown/<host>/`) with `flock`, and a second follower exits with an error. `flock` does not work across
  machines, so on a shared volume run one replica.
- Its raw-store position (lines read per raw file) and `caught_up_at` are in
  `v<version>.state.json` next to the lock. A restart resumes from there. A
  crash can re-append the lines read since the last save; consumers drop them
  by id.
- To rebuild the records, replay into a new, empty `RECORDS_DIR`. Never edit
  or delete files in a records directory that consumers are reading.

## Live watcher (#172)

One watcher follows the records of every camera in `CAMERA_CONFIG`,
`<RECORDS_DIR>/<camera_id>/track_completed/v1/`, with `read_records`, and runs
each record's own camera's saved forbidden movement rule (#101) on it (#321).
It never reads the raw store, so the records follower must run next to it.
Every camera's events go to one snapshot per rule type,
`<DERIVED_DIR>/micro_event/<event_type>.rule.jsonl`, replaced whole on each
publish, which the loader follows.

```sh
.venv/bin/python -m company1.ingestion.records
.venv/bin/python -m company1.derivation.watch
```

`--config`, `--records`, `--out` and `--interval` fall back to
`CAMERA_CONFIG`, `RECORDS_DIR`, `DERIVED_DIR` and `WATCH_INTERVAL_S`; the rule
is read from `RULES_DIR`. Set the same absolute `RULES_DIR` for the Query API
and watcher so an Admin save replaces the file the watcher reads for the next
record. Both use the `default` namespace; the default location is
`data/real/rules/default/<camera_id>/<type>.json`, one file per rule type
(ADR 0016). `--once` exits after catching up.

- A camera without a saved rule produces no events. The watcher never creates
  a default rule, including after a restart or a deletion. Save rules through
  Admin before using a camera in a demo. A rule saved in Admin is never
  replaced by the watcher. Rules are local files under `RULES_DIR`
  (`data/real/rules`, ignored by git).
- **Upgrading from one rule file per camera (#279, #315):** the old
  `<RULES_DIR>/default/<camera_id>.json` files are not read. Until each
  camera's rules are saved again in Admin, the watcher finds no rule and
  produces no rule events, without an error. Note each camera's grid and cells
  from the old file before the deploy, and save them in Admin right after it.
  The same grid and cells give the same `version`, so event ids do not change.
- `<out>/watch_state.json` holds, per `camera_id`, the watcher's own records
  cursor and the record ids of the last two records files. A restart resumes
  from it, and a repeated `record_id` is dropped. A camera added to the list
  later starts from its first record. The records follower's state is not
  touched.
- Tailgating is no longer evaluated by the watcher: it runs on frames in the
  frame rules process (#1239, see "Tailgating on frames" below). A
  `watch_state.json` saved before #1239 still holds `window_from`, the
  tailgating window's position. It loads without a migration; the key is
  ignored and left out when the camera's state is saved again.
  `<out>/micro_event/tailgating.rule.jsonl` keeps the events already
  published from completed tracks and is no longer written.
- An error in one camera is logged with its `camera_id`; the other cameras
  keep being evaluated, and the failing camera is retried on the next check.
  That includes a failed publish: the snapshot and the camera's progress stay
  as they were. A snapshot that cannot be read whole (an unfinished line, bad
  JSON or a repeated id) is never replaced, and the error repeats until it is
  repaired.
  A record whose rule evaluation fails is logged with its `camera_id` and
  `record_id` and skipped, so the camera moves on and no event is written
  twice.
- A `watch_state.json` from before #321 (one `cursor` without a `camera_id`)
  is taken as the cursor of the one listed camera. With more than one camera
  listed, it is refused: use a new `--out` and replay.
- A `watch_state.json` from the raw-store watcher (`host`, `file`, `offset`)
  is refused. Use a new `--out` and replay; the event store deduplicates
  repeated event ids.
- Replay: run the follower with `--once`, then the watcher with
  `--once --out <new directory>`.

## Forbidden zone and manual Long dwell on frames (#640)

Run this process beside frame capture on the lab computer, where `FRAMES_DIR`
is available. Do not run it on staging: staging has no frames. Wrong way
continues in the completed-track watcher; statistical detectors,
including statistical Long dwell, are unchanged.

```sh
.venv/bin/python -m company1.derivation.frame_rules \
  --config config/camera_1.json \
  --frames data/live/frames --out data/real/derived --interval 0.1
```

Use the actual lab camera configuration with a verified `image` size. A camera
without `image` is logged and skipped. Flags fall back to `CAMERA_CONFIG`,
`FRAMES_DIR`, `DERIVED_DIR`, `WATCH_INTERVAL_S`; `--once` catches up then exits.
Set the same absolute `RULES_DIR` as the API. Each check reads the saved
`forbidden_zone.json` and `long_dwell.json`; unsaved rules and empty Forbidden
Cells disable detection. A saved version applies to the next frame.
`DEFAULTS_DIR/long_dwell.json` supplies backend-only `max_gap_seconds`, default
2 seconds, never saved per camera. Lab calibration may adjust this default.

**Cutover:** stop the old watcher before installing the new code, then start
the updated watcher (Wrong way only since #1239) and this frame runtime. Old
and new producers must never write the same rule snapshots concurrently.
Retain `micro_event/forbidden_zone.rule.jsonl` and `long_dwell.rule.jsonl`:
existing lines stay unchanged and their camera/frame-track identities prevent
repeat events. Retain `forbidden_zone_state.json` and `long_dwell_state.json`
on persistent storage too. Each holds independent per-camera cursor, version
and last reset cursor; restart rebuilds from that reset cursor. A missing frame
file or backwards camera time clears state. Long dwell also restarts elapsed
time after an observation gap above the backend limit or a saved version change.
The frame buffer expires after 600 seconds; completed-track replay cannot
rebuild these events, and a stay or passage during missing frames can be missed.
The existing loader, API, UI and rule-event image service consume these events
without requiring a completed-track record.

Manual lab verification (live observation only, never commit recordings):

1. Save a Forbidden zone and short manual Long dwell limit; verify notifications
   while the person remains visible, before the track completes.
2. Start a new track inside a Forbidden Cell; verify one event at that
   observation's time and box.
3. Leave and re-enter the zone on that same frame track; verify no second event.
4. Exceed the dwell limit and enter a Forbidden Cell on one frame track; verify
   both independent notifications. Record results in the MR's how-to-test section.

### Local camera verification of Bag handover (#1227)

Bag handover uses Human score 0.65, two bag reports within 4 s, a 60 s
handover window and a 60 s track-gap tolerance. Meeting margin remains 0.5,
no-bag time 2 s and minimum observed history 1 s. The per-camera Enabled
switch remains off until saved. The 60 s settings are deadlines/tolerances,
not minimum meeting durations. People may remain close after the transfer.
Camera TrackEnded still ends a track immediately.

A brief post-meeting bag report on the giver restarts its loss interval
instead of discarding the meeting. Early bag observations on a track are
retained and become usable once that same track qualifies as Human; a track
that never qualifies cannot produce a handover. Checkpoints preserve both
bag and no-bag history and emitted-event deduplication.

Run capture, frame rules, loader, API, video buffer and clip service with the
same camera configuration and separate local data directories and database.
Apply the existing database migrations first. Set `PYTHONPATH` to the issue
branch's absolute `src/main/python` when reusing a virtual environment from
another checkout. The frame runtime and API must share `RULES_DIR`; set
`UI_DIR` to a frontend build whose API URL points to this test API. Video
stays in its separate buffer and clip service; clip duration is unchanged.

1. Check `/health/cameras` for healthy metadata, frames and video on camera 2.
2. Enable Bag handover in local Admin and save. Confirm
   `/cameras/2/rules/bag_handover` reports `enabled: true` and `saved: true`.
3. Start apart with only the giver carrying a bag. Approach and transfer it,
   then remain visible, including while standing together and talking.
4. Check for exactly one event per receiver and bag gain. Verify camera,
   receiver, giver, event time, image and clip. Record the attempt time,
   deployed revision and settings. Repeat with a delayed transfer.
5. Approach without transferring the bag: no handover should appear.

Local camera trials on 27 November 2026 produced live events and available
clips with earlier versions of the calibration. Replay with retained early
history also recovered the missed 12:13:52 attempt. These observations are
not staging verification or a complete live acceptance test of the final
code. On 29 November the operator also confirmed a physical no-transfer
control produced no event; its exact time and revision were not supplied.
Repeat positive and negative tests on staging with its deployed revision.
Keep camera observations, recordings and credentials outside Git.

Known limitation: the 12:07:52 attempt started with only 0.2 s of history for
one person and no confirmed giver at the first proximity frame. That candidate
is still discarded; continued proximity does not automatically retry it.
Changing that behavior needs a separate approved plan. With the developer's
explicit approval on 29 November, the defaults tests use the calibrated
expected-values file, while historical timelines retain their explicit old
thresholds. The short-occlusion expectation is `pending` at 5.5 s and still
`none` once the window expires, without emitting an occlusion handover.

### Tailgating on frames (#1239)

Tailgating is the frame adapter `frame_detectors/tailgating.py` (ADR 0021,
update of 2026-11-30). It reads the camera's saved `tailgating.json` under
`RULES_DIR`, unchanged from the completed-track version; a new version applies
from the next frame and clears the camera's Tailgating state. A file saved
before A, B, `min_delta` and `max_delta` existed gives no events (FR-285): the
adapter logs a warning once per camera that it must be saved again, and
`GET /cameras/{camera_id}/rules/tailgating` answers 404, so Admin opens an
empty configuration. A disabled file gives no events either.

A frame track passes at its first frame as a person with its box centre in a B
cell, after an earlier frame with its centre in an A cell; a person classified
only after leaving A still passes, and each frame track passes at most once.
At the follower's passage the leader is the latest earlier passage of another
frame track of the camera, more than 0 s and from `min_delta` to `max_delta`
before it. Passages in the same frame are never paired. The event is written
to `<DERIVED_DIR>/micro_event/tailgating_frames.rule.jsonl`, a few seconds
after the follower's passage, so its clip is still in the video buffer.
`tailgating.rule.jsonl` keeps the events published from completed tracks.

The state (each frame track's A visit, person latch and passage, and the
passages of the last `max_delta` seconds) is saved in
`frame_detectors/tailgating.json` with the cursor. A missing frame file or a
step back in camera time clears it, and so does a new configuration version.
A camera split of a track between A and B, or a pause in frames, loses that
passage (the accepted risk in ADR 0021).

**Cutover:** stop the old watcher and the frame rules process, install the
new code, and start both again. Do it when nobody is in view, since a passage
in the seconds around the restart can be missed. The old `watch_state.json`
loads as it is, and both Tailgating event files are kept.

## Team-owned frame adapters (#832, #833, #834)

The same `company1.derivation.frame_rules` process discovers modules in
`company1.derivation.frame_detectors` with `pkgutil.iter_modules`, ordered by
module name. Names starting with `_` are helpers and are ignored. Each team
adds its own module with these declarations and factory.

```python
NAME = "vehicle_exit_entry"
EVENT_FILES = ("vehicle_exit.rule.jsonl", "vehicle_entry.rule.jsonl")


def create():
    ...  # returns the team's detector instance
```

`NAME` is a unique nonempty filename component, and `EVENT_FILES` is a tuple
of filenames ending in `.jsonl`, owned under `<DERIVED_DIR>/micro_event/`.
The first successfully registered module keeps each name and file. A later
conflict logs an ERROR and disables that adapter. `forbidden_zone` and
`long_dwell` and their `.rule.jsonl` files are reserved for the existing rules.
An import, construction or restore failure logs an ERROR and disables only
that adapter for this runtime instance. A later process start retries loading.

The instance implements the confirmed #832 interface.

| Method | Contract |
| --- | --- |
| `configuration(camera_id, store) -> dict \| None` | Returns adapter-owned configuration with a `"version"` key. `None` disables processing for that camera. The adapter can load defaults without a saved camera rule. |
| `process(frame, configuration) -> list[event]` | Receives the complete normalised frame directly from `read_frames`, in capture order, with every class, empty detections and ended track IDs. Builds its own event payloads and repeat-prevention semantics. |
| `rejected(camera_id, rejection) -> None` | Receives the reader's normalisation rejection dictionary unchanged while enabled. |
| `reset(camera_id, cause) -> None` | Receives `"config_version"`, `"backwards_time"` or `"missing_buffer"` before the triggering frame is processed. The adapter owns the meaning of its reset and any observation-gap tolerance. |
| `export_state() -> dict` | Returns JSON-serializable detector state for the runtime to save. |
| `restore_state(state) -> None` | Restores exactly the previously exported detector state. |

Each adapter and camera has its own cursor, configuration version and last
frame time. Disabled cameras advance their cursors without processing frames.
Rejections retain their position in the stream. A missing-buffer gap calls
`reset` without synthesizing an observation. Processing and configuration
errors are logged per detector and camera, allowing the others to progress.
Delivery-health windows, the 5-second health threshold, and detector-specific
gap tolerances are adapter responsibilities.

The runtime saves `<DERIVED_DIR>/frame_detectors/<NAME>.json`, containing
`state` from `export_state()` and a `cameras` list with each `camera_id`,
`cursor`, `version` and `latest` frame time, plus the exact `pending` event
payloads. Each checkpoint covers the whole detector and every committed camera
position together. The file is authoritative under persistent `DERIVED_DIR`.
Baseline copies for external readers are never restored from.

Each camera attempt follows the checkpoint protocol.

1. Process frames after the committed camera cursor and export detector state.
2. Serialize state, camera positions and pending events into one checkpoint.
   Reuse the snapshot writer to fsync a temporary file, replace the checkpoint
   with `os.replace`, and fsync its directory before publication.
3. Publish the checkpoint's pending payloads through the owned-file routing below.
4. Clear pending events in a separate synced atomic checkpoint replacement.
   An attempt producing no pending events needs no publication acknowledgement.

Startup restores the detector and publishes pending events unchanged before
processing its new frames. Reading resumes after the committed cursors. A
configuration version changed during a stop resets that camera before its next
frame. Older #832 checkpoints with no `pending` field load with an empty list.
Any events lost before the durable protocol was installed cannot be recovered
from those older checkpoints.

After a recoverable processing, export, checkpoint, publication or acknowledgement
error, the runtime reloads the final checkpoint from disk and restores its state
and matching camera positions. This also handles an exception raised after
`os.replace` completed. An attempt without a first checkpoint restores its initial
state. A failed camera's uncommitted mutations are discarded, and another camera's
committed progress is retained. Pending events stay until publication and its
acknowledgement succeed. A partially published batch can be retried through ID
deduplication. Checkpoints and output files are synced again when recovery finds
a replacement that might have preceded a failed directory sync.

A restore failure logs an ERROR and disables that detector until a later runtime
start, preserving its checkpoint and event files. Each adapter/camera start and
reset is logged with detector, camera and reset cause. Runtime resets call only
the adapter's `reset`; the adapter owns its temporary state, baseline compatibility
and persistent emitted-event history. Adapters also own defaults validation and
version calculation, including CT3's `checked_rule` validation and sorted defaults
JSON hash for `vehicle_exit_entry`.

`FrameRulesRuntime.step()` returns a dictionary mapping adapter names to their
new event payloads, unchanged, and publishes them through the existing snapshot
publisher. By default, an event goes to
`<DERIVED_DIR>/micro_event/<event_type>.<detector>.jsonl`, using its own fields.
A module can override destinations by event type with `EVENT_FILE_BY_TYPE`.
Frame Gathering uses the following declarations, retaining `event_type: gathering`.

```python
NAME = "gathering"
EVENT_FILES = ("gathering_frames.statistical.jsonl",)
EVENT_FILE_BY_TYPE = {"gathering": "gathering_frames.statistical.jsonl"}
```

The real adapter is `company1.derivation.frame_detectors.gathering` (#874).
It reads the camera's saved Gathering configuration, running while
`enabled` or `learning_enabled` is true (#1014); with learning disabled its
frame baseline is frozen. Its checkpoint is
`<DERIVED_DIR>/frame_detectors/gathering.json`. Human eligibility, first
positions, fixed confirmation centres and intervals survive an ordinary
restart. It scores each confirmed group against its frame baseline before learning
it, and publishes at most once per episode when the percentile reaches
`gathering_percentile` and the camera/hour baseline is ready. No saved check
is needed (#1214).
See data model 02, section 12.8 for its confirmation and reset contract.

Sudden scatter's adapter is
`company1.derivation.frame_detectors.sudden_scatter` (#1220). It runs with
saved camera settings or defaults and learns even while `enabled` is false.
A ready camera/hour baseline and a qualifying, non-repeated candidate give
one canonical `sudden_scatter` / `statistical` event, naming frame tracks,
in `<DERIVED_DIR>/micro_event/sudden_scatter_frames.statistical.jsonl`.
The checkpoint `<DERIVED_DIR>/frame_detectors/sudden_scatter.json` keeps
reported origins and exact pending payloads with the frame cursor and baseline.
Restarting retries publication without learning the candidate again. The
loader accepts the file and the API serves its evidence, clip and image.
Keep video covering event time -5 s through +5 s for a ready clip; its image
uses the origin moment and accelerating members' group box. Sudden scatter
runs only in the frame rules process (#1221); the statistical run no longer
learns, rebuilds or publishes it. It ignores legacy `scatter_pending` and
`scatter_reported` cursor fields. Existing `sudden_scatter.statistical.jsonl`
lines and event-store rows remain intact. Leave the old track baseline files
and manifests under `<BASELINE_DIR>/<camera_id>/sudden_scatter/` and their
history/settings files on disk. The API's baseline status reads only the
verified `frame.json` and `frame.manifest.json` copy (#1222), owned by the
frame adapter. Its current local hour counts candidates with at least the
saved `n_min_scatter` members against `n_min_baseline`; Admin shows detection
as not yet active while that baseline is insufficient or absent.

Sudden scatter scores speed in body heights per second (#1231). After
deploying it, every camera's Sudden scatter frame baseline starts again from
empty, because `speed_floor` replaced `a_min` among the sample settings. A
camera settings file saved with `a_min` is read with the default
`speed_floor` (0.2) until it is saved again in Admin: check `speed_floor`
for each camera at that time.

CT5's live High speed rule is `company1.derivation.frame_detectors.high_speed`
(#918), declaring `NAME = "high_speed"` and
`EVENT_FILES = ("high_speed.rule.jsonl",)`. It reads the camera's saved
`high_speed.json` and runs only when `rule_enabled` is true for `Vehicle` or
`Human`; a disabled class is skipped. Each track keeps its first reported
class. Each new observation gives one segment speed in box heights per second
from the shared calculation (#916, #1246), and a run strictly above the
class's `speed_limit` for at
least `t_speed` seconds confirms the first and only rule event for that
camera and track ID (#1015). Before confirmation, a valid speed at or below
the limit, a gap over 5 seconds, a step back in time, a rejected frame or a
runtime reset interrupts the pending interval. After confirmation, the pair
stays suppressed through stops, resets and restarts. The checkpoint is
`<DERIVED_DIR>/frame_detectors/high_speed.json`. A newly saved version applies
from the camera's next frame (#902) and clears pending confirmation for
classes whose `rule_enabled`, `speed_limit` or `t_speed` changed. Confirmed
tracks stay suppressed under the new version. The rule and statistical methods
publish independently.

High speed measures speed in box heights per second (#1246): the distance
moved divided by the mean height of the object's two boxes, so one limit means
the same real speed anywhere in the view. After deploying it:

- A `high_speed.json` saved before #1246 has no `speed_unit`. Its
  `speed_limit`, in image units per second, is read as cleared and the rule
  as off for both classes, until a new limit is saved in Admin. The file and
  its statistical settings are kept. Admin says so at the empty field: set a
  new threshold for each camera.
- `METRIC_VERSION` is 2, so a High speed baseline built before is
  incompatible: the statistical run reports "rebuild needed" until the
  baseline is built again from completed tracks.

In **Admin**, select the camera, **High speed**, and **Rule-based**. Enter
the **High speed threshold (box heights/s)** in the **Human** or **Vehicle**
section; a saved 0.8 is shown as 0.8. The hint underneath explains the unit:
at 1 box height/s, an object moves the height of its own bounding box in one
second.

Use the P95 of sustained track speeds below the threshold, for example
"P95: 1.2 box heights/s", to compare with recorded movement. The reference
identifies the camera, class, and hour in the baseline's local time zone. It
opens on the current local hour. Use **Hour** to compare a different hour.
While the baseline is insufficient or incompatible, for example after #1246
started it again, it reads "P95: collecting data". You can still set and save
a manual threshold while the reference is loading or the baseline is
unavailable or collecting data.

CT2's Overcrowding is `company1.derivation.frame_detectors.overcrowding`
(#848), declaring `NAME = "overcrowding"` and
`EVENT_FILES = ("overcrowding.statistical.jsonl",)`. Its logic is
`company1.statistics.overcrowding` (#838 to #846). It runs on every camera of
the camera config (FR-048) from `config/defaults/overcrowding.json`:
`interval_seconds` 10, `percentile` 95, `min_samples` 30 and `timezone`
Europe/Stockholm. These settings have no saved rule file, API route or UI
control (ADR 0016, update of 2026-11-16). Only the camera's events are
switched per camera (#1146, ADR 0016, update of 2026-11-25): Admin's Enabled
checkbox saves `<RULES_DIR>/<namespace>/<camera_id>/overcrowding.json` with
only `enabled`, through `/cameras/{camera_id}/rules/overcrowding`, and
without the file the events are on. The adapter reads the switch at every
configuration call, so a change applies from the camera's next frame
without a restart. Switching keeps the version, so the runtime resets
nothing and keeps processing the camera's frames: while events are off,
every frame is still counted, evaluated and learned, the events decided are
dropped and never published later, and events already pending are
published as before. The file is checked with `checked_rule` on every
configuration call; a missing, unreadable or invalid file logs an ERROR
naming the file or the value and disables Overcrowding alone, so the other
detectors keep running. Its version is the first 16 hex characters of the
SHA-256 of the defaults as JSON with sorted keys, and is the events'
`config_version`. A rejected frame adds nothing, and a runtime reset clears
the camera's detection state and keeps its baseline. Until #847, its
exported state is empty: a restart, or a recovered error on any camera,
starts the detector with empty baselines while the camera cursors keep their
committed positions.

CT5's statistical High speed runs in the completed-track statistical run,
`python -m company1.statistics.run run` (#929). For a camera with a saved
`high_speed.json` whose `statistical_enabled` is true for the track's class,
each completed `Human` or `Vehicle` track is scored against the last baseline
saved in `<BASELINE_DIR>/<camera_id>/high_speed/` by
`baseline --event-type high_speed` (#928), using the camera config's `image`.
A highest speed held for `t_speed` strictly above the threshold of the class
and local hour gives one event in `<out>/micro_event/high_speed.statistical.jsonl`;
an hour with fewer than `n_min` baseline tracks gives none. A camera with
statistical High speed on and no baseline logs a warning naming its
`camera_id`. Records of a class that is off are consumed and not scored later.
A baseline is used only for the classes whose samples still match the saved
`high_speed.json` (#902): a changed speed definition, `timezone`, class
`t_speed` or vehicle class grouping in `vehicle_exit_entry.json` stops that
class's statistical events and warns until `baseline --event-type high_speed`
rebuilds the baseline from completed tracks. A changed `percentile` reuses the
stored samples, saved with new thresholds under a new id next to the old file,
and a changed `n_min` only changes which hours are ready; a camera with no
ready hour logs an insufficient-baseline warning. Rule detection continues
meanwhile.
A restart publishes no event twice, and rule events are never read.

The resolved filename must belong to that adapter's registered `EVENT_FILES`
and end in the event's `.rule.jsonl` or `.statistical.jsonl` kind. An unauthorized
file or wrong kind logs an ERROR naming the adapter and filename. Other valid
events continue to publication. Gathering writes only
`gathering_frames.statistical.jsonl` (#1214). Its completed-track producer and
baseline command are removed. Old track-baseline and check-history files in
`BASELINE_DIR/<camera_id>/gathering/` stay on disk and are no longer read.
Older frame checkpoints keep their baseline; obsolete comparison fields are
ignored. Existing `gathering.statistical.jsonl` files and stored events remain
intact, with no new writes to that file.

Publication preserves adapter-built payloads and IDs. A snapshot retains its
existing lines byte for byte and appends the first payload of each new
`event_id`. Repeating an ID with a changed payload keeps the published payload.
`high_speed.rule.jsonl` also suppresses new candidates for a camera and track
pair already in the snapshot, including during replay from older checkpoints.
Vehicle exit and entry can both publish for the same person. A snapshot with
new events is replaced through the existing synced atomic replacement. With no new IDs,
the file is left untouched. An incompletely readable snapshot is refused and
logged per adapter and file, allowing its other output files to progress.
The loader already accepts both rule and statistical snapshots, including the
current and historical Gathering filenames.

Existing `watch.publish(events_dir, events)` callers keep their
`<event_type>.rule.jsonl` destinations. The frame runtime calls
`watch.publish(events_dir, events, filename=validated_filename)` after validating
ownership and kind.

Forbidden zone and Long dwell retain their existing event identities, files,
saved-state format and replay from the last reset. Man down runs in its own
process. Verify adapters with synthetic frames and the focused #832/#833/#834
tests. #835's integrated load and memory measurement remains a separate check
before staging readiness is assessed.

### Camera obstruction observation windows (#1164)

Set `CAMERA_OBSTRUCTION_WINDOW_SECONDS` to a positive whole number in the
frame rules process to enable window counting. The adapter uses that duration
for a camera without saved settings, and then learns no baseline. Save a
camera's settings with `PUT /cameras/{camera_id}/rules/camera_obstruction`
(#1170, data model 01, Camera obstruction). Set
`FRAME_UPLOAD_GAPS=1` in the staging receiver when running the adapter on
staging. For a frame upload refused as expired, ahead of the receiver clock,
or incomplete, the receiver stores an empty gap marker alongside the rolling
frame files. It prunes the marker after 590 seconds. The adapter sees the
marker through the reader's missing-buffer callback when it can advance to
a later frame file. Refusals for files already behind the committed cursor
leave closed windows as recorded.

Each camera counts distinct track IDs across classes in consecutive UTC
windows aligned to the Unix epoch. The first frame at or after the end closes
a window and belongs to its own window. Adjacent covering frames can be up
to five seconds apart, including the frames that cover either boundary.
Healthy empty windows count as zero. A rejected frame, a reader gap, or
incomplete coverage makes the affected window unavailable. Unavailable
windows supply no score or sample. A restart restores the open window from
the committed cursor, and missing time supplies no synthetic windows.
The adapter exposes the latest closed window's readiness and publishes one
camera-level event per confirmed episode (#1165).

With a saved `camera_obstruction.json` the adapter also learns the camera's
hourly activity baseline while it is enabled (#1169, data model 02, section
12.24). The baseline is part of the adapter's checkpoint under
`DERIVED_DIR/frame_detectors/`, survives a restart and a runtime reset, and is
copied for readers to `<BASELINE_DIR>/<camera_id>/camera_obstruction/baseline.json`.
Checkpoints written before #1169 have another format: replay into a new
output directory instead of restoring them.

### Reviewing suspected camera obstruction (#1168)

The operator UI shows **Suspected camera obstruction** in notifications,
Events and Timeline. Notifications show the camera and source event time.
In Events, combine the event type with the Statistical detector, camera
and source-time filters. Each episode has its own review state.

The details show the source time, later confirmation time, observed counts,
expected lower-percentile activity and the observation period. They also
show the percentile when supplied by the event. These camera-level events
show **No track**. Review and event metadata remain available while media
is pending, incomplete or unavailable. The clip window is based on source
time and can leave the 600-second buffer before the episode is confirmed.

### Reviewing Blocked camera view (#1289)

Open a **Blocked camera view** notification to review that episode, or find
it in Timeline or by selecting **Blocked camera view** in the Events type
filter. The event is **Rule-based** and shows **No track**. A simultaneous
**Suspected camera obstruction** is listed separately as a Statistical event
with its own review status.

The details show the camera, the time of the first blocked observation, the
confirmation time and configured duration, and how many usable regions
changed. Region losses show the percentage of lost reference edges for each
usable region in the confirming sample. Available clips and whole-image
stills use the first blocked observation. You can still read and review the
event if media is unavailable. Camera recovery preserves the episode in
history under its original label.

## Man down runtime (#553)

Man down runs as an adapter in `company1.derivation.frame_rules` (#1265,
ADR 0018). The existing frame rules start step also starts Man down; no
separate Man down process is needed. Use the same absolute `FRAMES_DIR` and
`CAMERA_CONFIG` as capture (see
[Frame capture on the lab computer](#frame-capture-on-the-lab-computer-595)).

`--config`, `--frames`, `--out` and `--interval` fall back to
`CAMERA_CONFIG`, `FRAMES_DIR`, `DERIVED_DIR` and `WATCH_INTERVAL_S`. `--once`
exits after catching up. Events go to
`<DERIVED_DIR>/micro_event/man_down.rule.jsonl`, which the loader follows like
the watcher's files. The loader, the Query API and the runtime must share
`DERIVED_DIR`, and the API and the runtime must share `RULES_DIR`.

| Boundary | Owner | Used by the runtime |
| --- | --- | --- |
| Frame buffer, `read_frames` and `normalise_frame` (#597, #598) | CT1 | Reads `<FRAMES_DIR>/<camera_id>/` with its own cursor; rejected lines are logged and never evaluated |
| Configuration store and defaults (#551) | CT3 / CT4 | `man_down_configuration`: the saved settings and version, or the defaults with version `null`; `max_gap_seconds` (G_max) only from `<DEFAULTS_DIR>/man_down.json` |
| Detector and event conversion (#549, #552) | CT4 | `company1.derivation.man_down`, wrapped by `frame_detectors/man_down.py` in the shared frame runtime (#1265) |
| Loader, event store and feed | CT1 / CT3 | Unchanged |

- Every camera needs `image` (its width and height in pixels) in its camera
  config. Without it, the camera is logged and skipped at start and the others
  run. Both committed `config/camera_*.json` have it (2688 × 1512, #605).
- A camera without a saved Man down configuration uses the defaults, which
  have `enabled: false`, so it publishes nothing. Enable it in Admin.
- A saved configuration takes effect from the next check; it clears the
  camera's confirmed and pending state. A GET, a rejected save or a stale save
  changes nothing.
- A frame file deleted before the runtime finished it (more than 600 s
  behind) is logged as a gap. That camera's state is cleared and it goes on
  from the oldest file.
- `<DERIVED_DIR>/frame_detectors/man_down.json` holds confirmation state,
  camera cursors, configuration versions and pending events together. A
  restart restores that checkpoint and retries pending publication before
  reading more frames. Existing event lines and IDs are preserved.
- An error in one camera is logged with its `camera_id`; other cameras go
  on, and the affected adapter restores its last committed checkpoint.
- A crash of the frame rules process stops Man down and the other frame
  detectors together (ADR 0018; decision recorded in !817).

### Cutover from the standalone Man down process (#1265)

On the lab computer, stop both the old Man down process and frame rules
before installing the new code, then start frame rules once. Keep the same
`DERIVED_DIR`, `FRAMES_DIR`, `RULES_DIR`, defaults and camera configuration.
Retain `man_down_state.json`, the frame buffer and
`micro_event/man_down.rule.jsonl`. Do this within the 600-second buffer
retention so pending confirmation can be rebuilt.

When no shared Man down checkpoint exists, the adapter rebuilds the old
committed confirmation state from each camera's last-reset position up to
its saved cursor, without republishing those frames. It then reads subsequent
frames normally. If the saved configuration version changed while stopped,
it starts empty at the old cursor. An existing shared checkpoint takes
precedence over the old file on subsequent restarts. Never delete or rewrite
the published event file during cutover. The old standalone command exits
with a message directing operators to frame rules.

On staging, deploy the adapter and the StatefulSet container removal in the
same image/manifest rollout. The single-replica StatefulSet terminates the
old pod before starting its replacement, so its old `man-down` container
cannot write concurrently with the new adapter. Keep the data PVC and
configuration. The frame buffer is an `emptyDir` and can be lost when the
pod is replaced; state resets on a missing-buffer gap as before. Pending
confirmation survives a restart with retained frames/checkpoints; a pod
replacement cannot recover camera observations absent from that buffer.
Verify `staging-app-0` is `9/9` ready, its container list has `frame-rules`
and no `man-down`, and frame adapter `man_down` appears in the frame rules
startup logs. With Man down enabled, use qualifying metadata and verify the
loader/API expose the resulting event once.

Demo with fictional metadata (camera 1 of the #553 tests, 100 × 100 pixels). A
person stands for 4 s and lies from 09:00:04; with the default T_upright 2 s
and T_lying 5 s, one event is published with `event_time`
`2026-11-10T09:00:04.000000Z`:

```sh
export DEMO="$(mktemp -d)" CAMERA_CONFIG=tests/data/samples_data/ct4/cameras/camera_1.json
export FRAMES_DIR="$DEMO/frames" RULES_DIR="$DEMO/rules" DERIVED_DIR="$DEMO/derived"
.venv/bin/python - <<'EOF'
import json, os
from pathlib import Path
from company1.rules.config import ConfigurationStore, load_defaults

defaults = {k: v["default"] for k, v in load_defaults("man_down").items()}
del defaults["max_gap_seconds"]
ConfigurationStore().save(1, "man_down", defaults | {"enabled": True})

upright = {"left": 0.45, "top": 0.2, "right": 0.55, "bottom": 0.8}
lying = {"left": 0.3, "top": 0.6, "right": 0.7, "bottom": 0.7}
path = Path(os.environ["FRAMES_DIR"], "1", "20261110T090000.000000Z.jsonl")
path.parent.mkdir(parents=True)
with path.open("w") as f:
    for t in range(11):  # upright 0-3 s, lying from 4 s
        time = f"2026-11-10T09:00:{t:02d}.000000Z"
        box = upright if t < 4 else lying
        detection = {"object_track_id": "demo-1", "bounding_box": box,
                     "class": {"type": "Human", "score": 0.9}}
        f.write(json.dumps({"jsonrpc": "2.0", "method": "data-hub_v1:topicSample",
            "params": {"data": {"channel_id": 1, "timestamp": time,
                                "detections": [detection]},
                       "instance": {"channel_id": 1}, "isHistorical": False,
                       "subscriptionId": "subscription0", "timestamp": time,
                       "topic": "com.axis.scene.frame.v1"}}) + "\n")
EOF
.venv/bin/python -m company1.derivation.frame_rules --once
cat "$DERIVED_DIR/micro_event/man_down.rule.jsonl"
```

To see it in the feed, run `.venv/bin/python -m company1.store.load --once`
with the same `DERIVED_DIR` against a local event store (`docker compose up -d`),
then GET `/events/feed` from the Query API. `tests/python/level2/ct4/test_ct4_man_down_runtime.py`
runs the same path automatically (W-T 46-226..46-234).

The root [`.gitlab-ci.yml`](../../.gitlab-ci.yml) controls pipeline creation,
container builds, secret detection, the manifest render check and an optional
Kubernetes diagnostic. It includes
[`scripts/test.yml`](../../scripts/test.yml), which remains owned by the testing
team and defines the stages, test jobs, `deploy-staging` and shared templates.
The root file does not override those definitions; `deploy-staging` extends the
root file's `.deploy` template (see
[Deployment to the course cluster](#deployment-to-the-course-cluster-186)).

The image runs every process, the migrations and the operator UI (#185), see
[Container image](#container-image). Every `main` pipeline deploys it to
staging, the only environment (#316).

## Legacy cutover (#278)

A one-time cleanup of what the hourly watcher left behind, done by hand on each
store after the demo (data model 01, section 9.8). Until then old rows stay, the
loader still reads the old hourly files, new tracks go to the snapshot files,
and no event is in both. **The cutover removes the old events, their clips and
their images from the store for good, and reviewed marks with them.**

Do it on one computer before the next, and not just before a demo.

1. On a store with real camera events, back up first: a database dump, the clips
   folder and `rules/`, as in [Backup and restore](#backup-and-restore). Staging
   and other stores with only test or replay data need no copy.
2. Stop everything that writes: the watcher, the loader, the clip service and the
   statistical run.
3. Clear the rows, in the event store: `TRUNCATE micro_event, load_progress`.
4. Delete the hourly files `<DERIVED_DIR>/micro_event/YYYY-MM-DDTHH.jsonl`, the
   old rule files `<RULES_DIR>/<namespace>/<camera_id>.json`, and the clips and
   images of the cleared events in `CLIPS_DIR`.

   **Keep** `<DERIVED_DIR>/watch_state.json`, the `*.jsonl` snapshots and every
   per-type rule, `<RULES_DIR>/<namespace>/<camera_id>/<type>.json`. Deleting
   `watch_state.json` replays old tracks with today's rules. The raw store and
   the records are not touched.
5. Start everything again. The loader reloads the snapshots, so statistical events
   return, mostly with clip status `unavailable`.
6. Check each camera's `wrong_direction.json`. A rule left column to right column
   on a 3 x 4 grid that nobody drew is a default from before #280: save the real
   rule or delete it in Admin.

When every store has been through these steps, the loader's hourly path and
W-T 41-36 and 41-41 are removed in their own MR.

## Statistical baseline (#177)

CT3 builds a camera's direction baseline from the records files of chosen
storage hours, half-open `[from, to)`:

```sh
.venv/bin/python -m company1.derivation.statistical baseline \
  --records data/real/records --camera 1 \
  --from 2026-10-01T08 --to 2026-10-01T11 \
  --dataset <id> --out <baseline file>
```

The command reads the camera's saved statistics settings, as the run does
(`statistics.json` in the camera's rule folder, or the older
`<DETECTOR_CONFIG_DIR>/<camera_id>.json`), and uses the defaults in
`config/defaults/statistics.json` for a camera without a saved file (#525).
Save the settings before building. There is no `--config` option: the command
stops with an error when it is given.

Every option is required. Every hour must be sealed (a later hour's file
exists, or the follower caught up more than 10 min after the hour); a sealed
hour without a file counts as zero records. The command writes the baseline
and `<out stem>.manifest.json` next to it, or nothing when an input check fails.
The settings and baseline locations for camera 1 are described below (#200).

A camera's Long dwell baseline (#297) uses the same command and hours, with
`--event-type long_dwell`. The time zone in the camera's saved settings
decides each stay's hour of day. `--out` is
`<BASELINE_DIR>/<camera_id>/track_duration_s.hourly.json`:

```sh
.venv/bin/python -m company1.derivation.statistical baseline \
  --records data/real/records --camera 1 \
  --from 2026-10-01T08 --to 2026-10-01T11 \
  --dataset <id> \
  --out data/real/baselines/1/track_duration_s.hourly.json \
  --event-type long_dwell
```

The same records and settings give the same bytes, because the build time is
the `end_time` of the latest track used. The command logs how many tracks it
skipped per reason. The baseline needs at least `n_min` tracks over the whole
day. Hours with fewer than `n_min` tracks in their pool are scored against the
whole day.

### Camera 1 direction baseline (#200)

CT3 agreed on 4 November 2026 to use synthetic data for the system
demonstration. #200 therefore delivers the initial demo direction baseline for
camera 1. Automatic learning and the run's container (#201) are separate work.
Long dwell has its own baseline and build command above; a direction baseline
does not enable statistical Long dwell. The file layout follows ADR 0014,
ADR 0015 and Architecture Notebook
AD-16 to AD-18.

#### Storage and settings

The application pod sets these absolute paths on the shared `data` volume, in
the ConfigMap `app-env` (#201). The Query API and statistical run use the same
settings directory. The image contains the defaults, not a real baseline.

| Item | Location in the pod |
| --- | --- |
| Camera 1 saved settings | `/data/statistics/1.json`, with `DETECTOR_CONFIG_DIR=/data/statistics` |
| Current direction baseline | `/data/baselines/1/direction.json`, with `BASELINE_DIR=/data/baselines` |
| Its manifest | `/data/baselines/1/direction.manifest.json` |
| Archived settings, baselines and activation history | `/data/baselines/1/settings/`, `/data/baselines/1/direction/`, `/data/baselines/1/history.json` |
| Training records | `/data/records/1/track_completed/v1/`, with `RECORDS_DIR=/data/records` |

On the lab computer, use absolute persistent paths for `RECORDS_DIR`,
`DETECTOR_CONFIG_DIR` and `BASELINE_DIR`; their defaults are under
`data/real/`, which Git ignores. The isolated demo baseline and event output
are under `data/demo-right-to-left/`, also ignored. Staging never
captures camera data (#316); files there have to be supplied explicitly.
Never combine cameras in one baseline or assume an old baseline fits a changed
camera position or image angle.

Create the saved settings through Admin or the statistics API at
`/cameras/1/statistics` (`GET` followed by `PUT`), as ADR 0014 requires.
GET supplies `file_version`;
PUT sends that version, both sensitivity levels and the complete `statistics`
object. Preserve unrelated settings when saving. A listed camera without a
file uses defaults, in the run and in the baseline command.

The initial direction profile retains the values in
`config/defaults/statistics.json`:

| Setting | Initial value | Reason |
| --- | --- | --- |
| `k` | 8 | Eight 45-degree bins give a coarse direction distribution without splitting the small sample into more bins. |
| `alpha` | 0.02 (`rare`) | Retain the existing sensitivity level: flag a bin only when its observed fraction is strictly below 2%. This is not a measured false-positive rate. |
| `d_min` | 0.1 | Require endpoint displacement of at least one tenth of a normalized image unit, using the existing movement filter to leave out small movements. |
| `n_min` | 50 | Retain the existing minimum-sample guard rather than lower it to make a demonstration produce events. It is a configurable guard, not proof of representativeness. |

These values are an initial profile for CT3 review, not a calibration for a
new camera location. Check the saved file before building; never silently
replace settings already chosen for the camera. A save reaches the run through
the shared volume on its next poll, without rebuilding the image or restarting
the pod (#293). A change of `k` or `d_min` starts the background direction
rebuild described in [Statistical run](#statistical-run-178-322).

#### Synthetic right-to-left demo

The agreed synthetic camera 1 baseline is the reference for the demo.
Its reproducible source and complete Linux build/run commands are in
[`right-to-left-demo/README.md`](../../tests/data/simulations_data/ct3/right-to-left-demo/README.md).
Its generator reads only the checked-in parameter defaults and uses no real
recordings.

| Part | Selection |
| --- | --- |
| Training records | `tests/data/simulations_data/ct3/right-to-left-demo/records/1/track_completed/v1/2026-11-04T08.jsonl` |
| Training interval | `[2026-11-04T08, 2026-11-04T09)` UTC storage hours |
| Training distribution | 100 distinct Human tracks: 99 right to left, one left to right |
| Normal left-going directions | Bins 3 and 4, with 49 and 50 tracks; small vertical variations cover both sides of horizontal left-going movement |
| Rare right-going direction | Bin 0, with one track: probability 0.01, below `alpha=0.02` |
| Evaluation records | Two new tracks in `2026-11-04T09.jsonl`, one in each direction; this file also seals hour 08 |
| Settings fixture | `tests/data/simulations_data/ct3/right-to-left-demo/settings/1.json` |
| Generated runtime baseline and manifest | `data/demo-right-to-left/baselines/1/direction.json` and `direction.manifest.json` |
| Isolated event output | `data/demo-right-to-left/derived/micro_event/wrong_direction.statistical.jsonl` |

100 training tracks permit a single rare-direction example at 1%, while
retaining `n_min=50`. With only 50 tracks that example would have probability
2% and would not pass the strictly-below-alpha test. The settings use the
direction profile above and disable Long dwell for this isolated demonstration.
The fixture is simulation input; actual camera settings are saved through the
Admin/API as described above.

This training selection deliberately defines right-to-left walking as the
common reference behaviour and left-to-right walking as rare. Its expected
counts are `[1, 0, 0, 49, 50, 0, 0, 0]`. It demonstrates frequency-based
anomaly detection, not a configured forbidden-direction rule. The input is
entirely synthetic and is not evidence of actual traffic frequency or accuracy.
These fictional records, settings and independent expected results can be
committed; generated runtime output stays in ignored `data/`.

Build from hour 08 only. The run excludes its 100 training record ids and
evaluates the separate hour-09 tracks: the horizontal right-to-left probe has
bin probability 0.50 and gives no event; the left-to-right probe has probability
0.01 and gives exactly one event. A repeat run must not duplicate it. Keep this
demo's output and history separate from any other data or baseline history.

For a live passage, movement must map to the intended bins in this camera view;
the left-going training bins cover headings `[135, 225)` degrees. The runner
scores completed tracks, so wait until the camera has ended the track. No
baseline is learned automatically from that passage. This is the controlled
demo reference agreed by CT3, not a claim about measured normal traffic at a
new deployment location.

#### Build, validate and install

CT3 runs the build with the agreed synthetic training selection and settings.
The pipeline owner installs the files on the shared volume for #201. The
fictional input and settings are versioned; generated baselines, manifests and
event output stay in ignored `data/` locally or on the deployment's persistent
volume. No real camera data or video is used for this demo.

#200 requires that the config and baseline exist at their documented locations
and that the manifest validates against the config. A local file/runner check
is separate from installing the files on the deployment's shared volume.
Starting the statistical container and proving the loader/API round-trip are
#201's acceptance criteria; #200 does not require setting up that entire stack
again. The pipeline owner still confirms the handover and the deployment file
locations before they are described as installed there.

Run the commands on Linux, with the project environment installed. Set
`RECORDS_DIR`, `DETECTOR_CONFIG_DIR` and `BASELINE_DIR` to the agreed absolute
paths. For a build in the pod these are the `/data` paths above. Set
`TRAIN_FROM=2026-11-04T08`, `TRAIN_TO=2026-11-04T09` and
`DATASET_ID=camera-1-right-to-left-demo-v1` for this demo. The fixture README
above provides complete commands for an isolated local run. Build a replacement
into a new candidate directory, leaving any current baseline untouched:

```sh
mkdir -p "$BASELINE_DIR/1/candidates/$DATASET_ID"
python -m company1.derivation.statistical baseline \
  --records "$RECORDS_DIR" --camera 1 \
  --from "$TRAIN_FROM" --to "$TRAIN_TO" --dataset "$DATASET_ID" \
  --out "$BASELINE_DIR/1/candidates/$DATASET_ID/direction.json"
```

The build uses camera 1's saved settings, the same ones the run evaluates
with. The demo settings fixture reproduces the baseline, but installation must
be checked against the camera's actual saved settings.
Validate with the run's existing checks before publishing:

```sh
python - "$BASELINE_DIR/1/candidates/$DATASET_ID/direction.json" <<'PY'
import sys
from company1.statistics.baseline import (
    checked_baseline,
    checked_manifest,
    saved_settings,
)
from company1.statistics.settings import config_version

path = sys.argv[1]
config = saved_settings(1)
baseline, training_ids = checked_baseline(path, 1, config)
manifest = checked_manifest(path)
assert manifest["config_version"] == config_version(config)
print(f"baseline={baseline.id} N={baseline.n} N_min={config.n_min}")
print(f"training records={len(training_ids)} counts={baseline.counts}")
if baseline.n < config.n_min:
    print("INSUFFICIENT: report the shortfall; statistical direction stays silent")
PY
```

Record the baseline id, checksum, config fingerprint, selected hours and N in
a build record kept outside Git. A successful build with `N < N_min` is still
insufficient for detection (FR-017); #200 allows reporting the shortfall.

After validation, place `direction.json` and `direction.manifest.json`
together in `<BASELINE_DIR>/1/`. For a replacement, stop the statistical
process while installing both files so it cannot read a mixed pair. Preserve
the records, output cursor, existing events and all baseline history, then
resume. The loader, API and run must share the intended output directory;
verify the deployed route through `GET /events` in #201. Local baseline
validation alone does not establish that deployment works.

Evaluate with new tracks, separate from training: the run excludes the
manifest's training record ids. Check an ordinary passage and a passage whose
direction is actually below the chosen `alpha` in the built counts. A prepared
one-way demonstration needs an explicitly selected one-way training scenario;
it must not be described as measured normal traffic for another location.

#### Rebuilding and existing events

CT3 requests a manual rebuild when the selected training data needs to change;
no scheduled learning is implemented. Record the new selection and dataset
id, build and validate another candidate, then install it as above. Keep the
training records available for automatic rebuilds after `k` or `d_min` saves.

Under ADR 0015 and #348, a replacement baseline applies to records read after
activation. Earlier published lines, ids and clips stay unchanged, and past
tracks are not rescored. The run archives each used baseline and its manifest
by id with the activation position. A new baseline id affects later events'
identities; it does not replace every past event or require #190/#191 to
transfer their clips. Keep `BASELINE_DIR` history even when replaying into an
empty output folder.

### Camera 1 Long dwell demo (#418)

#418 delivers a reproducible, fictional camera 1 baseline for statistical Long
dwell, beside the #200 direction demo. It reuses the #297 build command and the
statistical run unchanged; nothing builds it during normal startup. The
pipeline owner remains responsible for the deployed process (#201) and CT4 for
the UI. The complete local build, validation and replay commands are in
[`long-dwell-demo/README.md`](../../tests/data/simulations_data/ct3/long-dwell-demo/README.md).

| Part | Selection |
| --- | --- |
| Training records | `tests/data/simulations_data/ct3/long-dwell-demo/records/1/track_completed/v1/2026-11-01T23.jsonl` to `2026-11-02T22.jsonl` |
| Training interval | `[2026-11-01T23, 2026-11-02T23)` UTC storage hours: local day 2026-11-02 in `Europe/Stockholm` |
| Training distribution | 2,400 Human tracks, 100 per local hour, lasting 1.00, 1.05, ..., 5.95 s in every hour |
| Evaluation records | `2026-11-03T13.jsonl` and `2026-11-03T23.jsonl`: 3.5, 5.85 and 10 s stays at local 14:10–14:30 and 00:10–00:30. They also seal the training hours |
| Live stays (tests) | `live/`: a 5.85 s and two 10 s stays, appended to `2026-11-03T23.jsonl` |
| Settings fixture | `tests/data/simulations_data/ct3/long-dwell-demo/settings/1.json`: defaults, `direction_enabled=false` |
| Dataset id | `camera-1-long-dwell-demo-v1` |
| Generated runtime baseline and manifest | `data/demo-long-dwell/baselines/1/track_duration_s.hourly.json` and `track_duration_s.hourly.manifest.json` |
| Isolated event output | `data/demo-long-dwell/derived/micro_event/long_dwell.statistical.jsonl` |
| Independent expected results | `tests/data/expected_results/ct3/long-dwell-demo.json` |

Every local start hour, including midnight, pools 300 stays (its own hour and
one neighbour on each side) with median 3.475 s, so no all-day fallback is used.
At `dwell_percentile=0.98` only the 10 s stays (rank 1.0) give events; the
3.5 s (0.505) and 5.85 s (0.975) stays do not. At 0.95 the 5.85 s stay is also
flagged. The 10 s case is a comparison with this synthetic baseline, not a
fixed duration rule. The distribution is intentional for the demo and is not
evidence about real traffic, accuracy or a staging deployment.

The local build on 5 November 2026 gave baseline id `9dd25461fc65de93`,
`N=2400`, 100 stays in every hour and two events. Rebuilding from the same
files gives identical baseline and manifest bytes; a different time zone
needs a rebuilt baseline.

#### Install the Long dwell pair

1. Build and validate the pair as in the fixture README, into a candidate
   folder or `data/demo-long-dwell/baselines/1/`. Keep the matching training
   records with it, so that the build can be reproduced.
2. Save the camera's settings through Admin (Statistical settings) or `PUT
   /cameras/1/statistics`. For a dwell-only demo: `dwell_enabled=true`,
   `direction_enabled=false`, `learning_enabled=false`,
   `dwell_percentile=0.98`, `dwell_neighbour_hours=1`, `n_min=50`,
   `timezone=Europe/Stockholm`. Never copy the fixture over an installed
   `<DETECTOR_CONFIG_DIR>/1.json`; the API and the statistical process share
   that directory.
3. Stop the statistical process. Back up any existing
   `track_duration_s.hourly.json` and its manifest in `<BASELINE_DIR>/1/`. Copy
   the new pair there together, then start the process again. Leave the
   direction files, the event output, the cursors and
   `<BASELINE_DIR>/1/history.json` and its archives as they are.

```sh
cp "$BASELINE_DIR/1/track_duration_s.hourly.json" \
   "$BASELINE_DIR/1/track_duration_s.hourly.manifest.json" <backup folder>/  # if present
cp data/demo-long-dwell/baselines/1/track_duration_s.hourly.json \
   data/demo-long-dwell/baselines/1/track_duration_s.hourly.manifest.json \
   "$BASELINE_DIR/1/"
```

The new baseline applies to tracks read after it is activated (ADR 0015);
published events are not rescored.

#### Combined direction and Long dwell installation

To demonstrate both detectors on camera 1:

1. Keep the #200 `direction.json` and `direction.manifest.json` in
   `<BASELINE_DIR>/1/`.
2. Install the dwell pair beside them as above. Neither pair changes the other.
3. Save one settings file through Admin/API with both detectors on and learning
   off. The two fixtures differ only in their switches: #200's settings with
   `dwell_enabled=true` equal this demo's settings with `direction_enabled=true`.
4. Check that the saved "Direction version" that Admin shows (the direction
   `config_version`) is the same with dwell off and on. Switching dwell on must
   not change the direction detector's configuration.

The automated test 45-42 covers this in a temporary folder. It does not
install anything on a deployment.

#### Camera and UI checklist

Execution belongs to the installation/integration verification with #201, on
the demo/lab system with access to camera 1. It needs the whole chain:
capture, records, the statistical process, the loader, the API and the UI. A
run on the lab system is not a staging acceptance.

1. In Admin, open camera 1's Statistical settings. Save the settings above
   (dwell on, percentile 0.98), and note the saved Direction and Long dwell
   versions.
2. On Events, filter Camera 1, a From/To interval around the test, Event type
   "Long dwell" and Detector "Statistical".
3. Make one short passage of about 3.5 s, and leave the frame. Then make one
   stay of about 10 s, and leave the frame. The camera scores a track only
   after it has ended, and it may split one stay into several tracks. Wait for
   the completed tracks.
4. Check each track's actual recorded duration (`end_time - start_time`) in the
   completed metadata. Judge it by its actual duration and its rank, not the
   intended time. A completed track longer than about 5.95 s at any hour is
   above every training stay and is expected to be flagged; about 3.5 s is not.
5. For an event, compare the duration and reason in the UI with the event from
   `GET /events?camera_id=1&event_type=long_dwell&detector=statistical`.
6. Switch `dwell_enabled` off and save. A new long stay must give no event.
   Switch it on again and save. A later long stay is flagged, and the stay
   made while dwell was off stays unflagged. No restart is needed.
7. Lower `dwell_percentile` from 0.98 to 0.95 and save. Only tracks completed
   after the save use the new threshold; earlier events and the baseline id
   stay the same. The exact 5.85 s check of this step is automated (45-40);
   human-timed stays are not that precise.

If an expected event is missing, check in this order:

1. The completed track in the metadata (`track_completed` records).
2. `micro_event/long_dwell.statistical.jsonl` in the run's output.
3. The loader and `GET /events`.
4. The UI filters.

Record as evidence: the environment, the source commit, the saved settings
versions, the baseline id, the track ids, the actual durations, and what you
observed. Keep this live camera/UI evidence apart from the synthetic replay
results above. Neither establishes the staging deployment or real-world
accuracy.

## Demo baselines for both cameras

The #200 direction and #418 Long dwell fixtures also cover camera 2. Their
generators accept `--cameras 1 2` (the CLI default), `--cameras 2` to regenerate
one camera, and `--output <folder>`. Each camera has its own records, settings,
baseline and manifest. Regenerating one camera leaves the other camera intact.
Both fictional cameras use the same distributions; the shared direction
profile must be checked against each real camera's image axes before live use.

The individual fixture READMEs give isolated two-camera commands for
[direction](../../tests/data/simulations_data/ct3/right-to-left-demo/README.md#build-and-run-both-cameras)
and [Long dwell](../../tests/data/simulations_data/ct3/long-dwell-demo/README.md#build-and-run-both-cameras).
For a combined synthetic check, use the existing Linux/Python environment,
start from the repository root and choose a fresh `data/demo-two-cameras/`:

```sh
DIRECTION="$PWD/tests/data/simulations_data/ct3/right-to-left-demo"
DWELL="$PWD/tests/data/simulations_data/ct3/long-dwell-demo"
DEMO="$PWD/data/demo-two-cameras"
export CAMERA_CONFIG="$PWD/config/camera_1.json,$PWD/config/camera_2.json"
export DETECTOR_CONFIG_DIR="$DEMO/statistics"
export RULES_DIR="$DEMO/rules"
export BASELINE_DIR="$DEMO/baselines"
mkdir -p "$DETECTOR_CONFIG_DIR"
python - "$DIRECTION/settings" "$DETECTOR_CONFIG_DIR" <<'PY'
import json, sys
from pathlib import Path
for camera in (1, 2):
    settings = json.loads((Path(sys.argv[1]) / f"{camera}.json").read_text())
    settings["dwell_enabled"] = True
    (Path(sys.argv[2]) / f"{camera}.json").write_text(json.dumps(settings) + "\n")
PY
for camera in 1 2; do
  mkdir -p "$BASELINE_DIR/$camera"
  python -m company1.statistics.run baseline \
    --records "$DIRECTION/records" --camera "$camera" \
    --from 2026-11-04T08 --to 2026-11-04T09 \
    --dataset "camera-$camera-right-to-left-demo-v1" \
    --out "$BASELINE_DIR/$camera/direction.json"
  python -m company1.statistics.run baseline \
    --records "$DWELL/records" --camera "$camera" \
    --from 2026-11-01T23 --to 2026-11-02T23 \
    --dataset "camera-$camera-long-dwell-demo-v1" \
    --out "$BASELINE_DIR/$camera/track_duration_s.hourly.json" \
    --event-type long_dwell
done
python - "$BASELINE_DIR" "$DETECTOR_CONFIG_DIR" <<'PY'
import sys
from pathlib import Path
from company1.statistics.settings import load_statistics_settings
from company1.statistics.baseline import checked_baseline, checked_dwell_baseline
for camera in (1, 2):
    settings = load_statistics_settings(Path(sys.argv[2]) / f"{camera}.json")
    for name, check in (("direction.json", checked_baseline),
                        ("track_duration_s.hourly.json", checked_dwell_baseline)):
        baseline, training = check(Path(sys.argv[1]) / str(camera) / name, camera, settings)
        print(camera, name, baseline.id, baseline.n, len(training))
PY
for camera in 1 2; do
  records="$DEMO/records/$camera/track_completed/v1"
  mkdir -p "$records"
  cp "$DIRECTION/records/$camera/track_completed/v1/2026-11-04T09.jsonl" "$records/"
  cp "$DWELL/records/$camera/track_completed/v1/2026-11-03T13.jsonl" "$records/"
  cp "$DWELL/records/$camera/track_completed/v1/2026-11-03T23.jsonl" "$records/"
done
python -m company1.statistics.run run \
  --records "$DEMO/records" --out "$DEMO/derived" --once
```

Validation reports 100 direction samples and 2,400 dwell samples for each
camera, with distinct baseline identities. The run scores only the separate
evaluation records, giving one Wrong direction event and four Long dwell
events per camera. The two moving direction probes last 7 and 8 s, so they
also exceed the dwell distribution; the other two dwell events are the
10 s stays. Repeating the run adds no duplicates. Keep the training fixtures
available for a later rebuild; do not combine their training records into
the evaluation directory, since each detector excludes only its own training
IDs and may legitimately flag the other detector's training tracks.

For an installation, the layout is:

| Camera | Baselines (each with its adjacent `.manifest.json`) | Settings |
| --- | --- | --- |
| 1 | `<BASELINE_DIR>/1/direction.json`, `<BASELINE_DIR>/1/track_duration_s.hourly.json` | `<DETECTOR_CONFIG_DIR>/1.json` |
| 2 | `<BASELINE_DIR>/2/direction.json`, `<BASELINE_DIR>/2/track_duration_s.hourly.json` | `<DETECTOR_CONFIG_DIR>/2.json` |

Follow the existing baseline-pair installation procedure: stop the statistical
writer while replacing pairs, back up existing files and preserve history and
published events. Save compatible settings for each camera through Admin/API,
with both detectors enabled and learning disabled. The files above under
`data/demo-two-cameras/` are isolated demo artifacts, not settings to overwrite
a live camera with. Never copy camera 1's baseline pair to camera 2: both the
baseline and manifest are checked against the camera ID. For the camera/UI
checklist above, repeat it for cameras 1 and 2 and use the selected camera ID
in Events filters and API requests. This preparation does not install files
on the lab computer or staging.

## Statistical run (#178, #322)

One process follows every camera in `CAMERA_CONFIG`, using the same list as
capture and the Query API:

```sh
.venv/bin/python -m company1.derivation.statistical run \
  --records data/real/records --out data/real/derived
```

Both options are required; `--once` catches up, publishes and exits. Otherwise
the run polls every 0.1 s. `--camera` and `--baseline` are no longer run options.
The baseline build command stays per camera: build each current direction
baseline with `--out <BASELINE_DIR>/<camera_id>/direction.json`, keeping its
manifest beside it, and each Long dwell baseline as in the section above.
Create the camera's baseline directory before building.

Set the same absolute `DETECTOR_CONFIG_DIR` for the Query API and the run
(default `data/real/statistics`). A camera's saved settings are
`<DETECTOR_CONFIG_DIR>/<camera_id>.json`; a listed camera without a file uses
the defaults without creating one. Admin saves the file through
`GET`/`PUT /cameras/{camera_id}/statistics` (#292). The run checks the file on
every poll, so a save needs no restart: it applies from the next record read
(#293). After a change of `k` or `d_min` the run rebuilds the direction
baseline in the background from the records listed in its manifest, and keeps
scoring with the previous settings until the rebuild is ready. Those records
must therefore still be in the records folder. The rebuilt baseline is stored
under `<BASELINE_DIR>/<camera_id>/direction/<id>.json`, and the hand-built
`direction.json` stays as it is. A failed rebuild logs an error naming
`camera_id`, and the previous settings stay in use until the next change of
`k` or `d_min`, or a restart. An invalid settings file also logs an error and
leaves the settings in use unchanged.

The run checks a current baseline before each new record: manifest, checksum,
build parameters (`k`, `d_min`), camera, schema version and bin count. It also
checks that the counts are nonnegative integers, that there are exactly `k`
of them, and that their sum equals the integer sample count. A baseline
built by hand takes effect at the next record read, without restarting. A
missing or insufficient baseline logs a warning; a failed check logs an error,
always naming `camera_id`. The same check runs once at start, so a run without
records logs a missing baseline too (#201). That camera's cursor still advances,
so those tracks are never scored later. Other cameras keep scoring and all
earlier events stay.

Each of the two baselines is checked on its own, so a camera without a usable
Long dwell baseline still gets direction events, and the other way round. The
Long dwell check covers the manifest, checksum, camera, schema version, hour
counts and time zone. After a change of the camera's `timezone`, rebuild the
Long dwell baseline: until then the check fails and the camera gets no Long
dwell events. A change of any other setting keeps it. `dwell_enabled` is not
applied yet (#349).

Every camera shares `<out>/micro_event/wrong_direction.statistical.jsonl` and
`long_dwell.statistical.jsonl`, written in that order and both with the rules
below. The loader reads them when `--out` is its `--derived`. Every published line keeps
its bytes, id and order. One lock permits one run per output folder. The output
folder can hold every camera's events. Its
`wrong_direction.statistical.state.json` saves each camera's cursor and seen
record ids under `cameras`. An old single-camera cursor is migrated using its
camera binding, which is removed after the new state is saved. An old cursor
without a binding can only be migrated with one camera listed.

Statistical Tailgating (statistical proximity) was removed with US-021
(#1292). The run pairs no tracks and no longer opens or writes
`proximity.statistical.jsonl`; the events already in it stay, and the loader
and the event API still serve them. Saved `proximity.json` files and the
folders `<BASELINE_DIR>/<camera_id>/proximity/` and `proximity_settings/` are
left in place and are no longer read; nothing fails because they exist. The
proximity ids in an older `history.json` are ignored, and an older state's
`window_from` is left out when the state is saved again.

Set `BASELINE_DIR` to persistent storage (default `data/real/baselines`). Each
camera's folder keeps immutable `settings/<id>.json`,
`direction/<baseline_id>.json` and `dwell/<baseline_id>.json` with their
manifests, and `history.json` recording
record-boundary transitions, periods without a usable baseline, and event
publication order across cameras. History is synced before publishing and the
output state afterwards. To replay, use `--once --out <empty directory>` over
the same records with the same `CAMERA_CONFIG` and `BASELINE_DIR`; it reproduces
the event files' bytes. Failed snapshot writes are reconciled against the
published prefix, so temporarily removing and restoring a camera during
recovery does not change replay order. Keep history when clearing output. For a
manifest from before #348 without build `parameters`, run once with its original settings
before changing `alpha` or `n_min`; the archived settings resolve the original
build parameters on subsequent runs.

In the application pod the run is the container `statistical`, and its `--out`
is the loader's `DERIVED_DIR` (#201). The image smoke check covers the way from
the run to `GET /events`; staging needs its files supplied, see
[Statistical detector on staging](#statistical-detector-on-staging-201).

### Statistical memory verification (#1244)

The statistical run reads published event payloads incrementally, copies the
published prefix into the next snapshot with bounded buffers, and retains only
its currently selected baseline context per camera. Historical contexts remain
on disk for replay. Learning makes a streaming pass per feature; a settings
rebuild keeps selected record positions rather than full track paths. Exact
dwell samples and manifest record IDs remain proportional to the learning
window. The records reader keeps its existing line-count cursors while reading
complete lines incrementally.

Each configured camera now keeps `seen` as file-name buckets for only its last
two records files, dropping older buckets during catch-up. A repeated ID is
also remembered in the file it repeated into. The follower checkpoints each
raw hour file after writing it, and output hours never move backwards. Under
the normal timestamp/capture contract, replay of the uncheckpointed raw hour
therefore repeats into the current or following records hour, as in the watcher.
The regression injects failure before that checkpoint across the hour boundary.
Manual replay into an existing live store or a clock outside the agreed
alignment is not evidence for this two-file assumption.

An old flat `seen` list is migrated by streaming retained records through the
saved cursor and keeping only the last two buckets. This one-time scan does
not create another lifetime ID set; the new state is saved after publication.
Cursors, published event-ID checks and replay-order maps stay in force. A poll
with no new records does not repeatedly sort or rewrite the seen-ID state.

Snapshots still use file sync, atomic replacement and directory sync. Copying
verifies the published prefix's hash and stops if that prefix changed or
disappeared. The loader validates a complete snapshot before issuing writes,
then reads bounded row batches through the same open file handle in one
database transaction.
Rows and progress commit together, including if the path is replaced between
the validation and insertion passes. The inspection helper `read_snapshot`
still returns a materialized list; the running loader uses the streaming path.

Run the reproducible component profile with the installed project environment:

```sh
.venv/bin/python tests/data/simulations_data/ct3/memory/profile.py /tmp/tracklens-1244-profile
```

It generates fictional histories in temporary directories, tests 1,000 and
10,000 events in separate processes, and writes JSON measurements with source
hashes. See the fixture's README for its scope and baseline comparison.

On 1 December 2026, comparing the original sources at `e2bf8361` with this
change on macOS, the 10,000-event component case (29,950,000 event-file bytes,
two cameras, 2,048 padding bytes per synthetic payload) measured these Python
allocations with `tracemalloc`:

| Component measurement | Before (MiB) | After (MiB) |
| --- | ---: | ---: |
| Event-file load peak | 57.52 | 1.87 |
| Extra allocation while publishing | 29.33 | 2.01 |
| Reader peak before yielding its first record | 84.72 | 0.02 |
| Learning rebuild peak | 93.54 | 2.32 |

These are component measurements, not container acceptance or a full runtime
soak. The architect's 1 December decision keeps event IDs, order maps and High
speed episodes in memory under #1244 and measures their growth; no SQLite or
other index is implemented under this issue, and none is built before
10 December 2026. Historical event payloads and old baseline contexts do not
remain cached. Pending publication batches during catch-up still depend on the
backlog and must be included in the peak measurement.

The additional metadata case restores persisted order maps for two cameras,
loads all four active statistical event files with equal counts, and seeds
High speed suppression with distinct track IDs. On Python 3.12.15, macOS arm64,
the 1,000-to-10,000-event slope measured approximately:

| Retained collection | Incremental Python bytes |
| --- | ---: |
| Published event-ID sets | 111.6 per event |
| Published-order maps | 48.1 per event |
| Archived per-camera order maps loaded in RAM | 105.1 per event |
| High speed episode keys | 116.2 per High speed event |

Shared objects are attributed once in the collection-size breakdown. The
combined `tracemalloc` slope is 264.8 bytes per event plus 116.2 bytes per High
speed event: about 293.9 bytes/event for the equal mix, or 381.0 bytes/new event
when applying the model to an all-High-speed increment. Allocator capacity
steps, fragmentation, the active baselines and operating system affect actual
container memory; these slopes are estimates, not a hard RSS bound. The profile
writes the measured values to `per-event.json`.

Staging's events/day and projected days to 768Mi are **not yet measured**.
Local user access to the agent is unavailable, and the deploy/status artifacts
do not include these readings. The report leaves both values unknown rather
than extrapolating from a synthetic rate. Collect two or more timestamped sets
of cumulative line counts for `wrong_direction`, `long_dwell` and `high_speed`
statistical files, plus container current/peak memory, pod UID,
image and restart count. Compare only stable, nondecreasing counts from the
same pod/revision; a quiet short interval does not establish a safe daily rate.

For elapsed seconds `dt`, use `R_total = 86400 * delta_total / dt` and
`R_speed = 86400 * delta_high_speed / dt`. With observed post-change peak memory
`M_peak` in bytes, the provisional linear model is:

```text
growth_bytes_per_day = 264.8 * R_total + 116.2 * R_speed
days_to_limit = (768 * 1024 * 1024 - M_peak) / growth_bytes_per_day
```

Use the unrounded JSON slopes in calculations. A nonpositive headroom means
the limit is already reached; zero observed event growth leaves the forecast
unknown. Include rebuild/catch-up peaks in `M_peak`, calibrate against actual
container growth, and record the measurement window and confidence. The
namespace quota counts memory requests (1168Mi of 4Gi), and the configured
limits total 4160Mi; neither figure is **actual pod usage**.
If the measured projection reaches 768Mi before 10 December, propose a separate
resource issue with measured peaks and headroom for every proposed donor
container; change no limits as part of #1244.

Measure startup, steady processing, catch-up, repeated learning and settings
rebuilds with both cameras and a prefilled seven-day learning window. Record
container memory as well as the Python heap, rebuild timings, input rates and
backlog progress.
Retain at least 72 hours of staging observations, distinguishing deployment
restarts from OOM failures, and verify 9/9 readiness and authenticated HTTP
200 from the page and `/health`. The 768Mi limit (#1261) stays in force pending that
evidence. The existing paced replay exercises the watcher; also verify the
statistical Wrong-direction notification path while learning runs. Event and
baseline files continue to grow on disk; this change introduces no deletion.

#### Follow-up proposal after #1244

No index code or schema is part of this proposal. After 10 December, a separate
approved scope and ADR can compare two approaches:

- A deletable lookup cache for event IDs, publication order and High speed
  episode keys. Published event files and everything under `BASELINE_DIR`,
  including the order maps in history, remain the source of truth. A missing,
  stale or interrupted cache must be discardable and rebuilt from those files
  without changing an event, its position or a settings/baseline boundary.
  The design must account for startup cost, bounded cache memory, disk space,
  failure injection and rollout compatibility. SQLite is one candidate for
  that later review, not an accepted decision.
- Per-camera publication order without a cross-camera event-order map. This
  can remove the global mapping only if publication/replay have an approved
  per-camera file or comparison contract. Today's shared files reproduce the
  live interleaving byte for byte; per-camera order alone cannot reconstruct
  an arbitrary live interleaving. The architect must decide the file layout,
  loader/notification implications and any replay-contract revision before
  implementing that alternative. Existing order maps stay unchanged now.

### Evaluating against a frozen snapshot (#531)

With learning on, a camera's baselines change every update interval. To keep
an evaluation's results reproducible, save a frozen, labelled snapshot of the
baselines in use and score the evaluation records only against it (FR-077):

```sh
.venv/bin/python -m company1.derivation.statistical snapshot \
  --camera 1 --label eval-2026-11-12
.venv/bin/python -m company1.derivation.statistical run \
  --records <evaluation records> --out <new folder> --once \
  --snapshot eval-2026-11-12
```

`snapshot` uses the same `BASELINE_DIR` and `DETECTOR_CONFIG_DIR` as the live
run. It keeps each baseline in use by id under `direction/` or `dwell/` and
writes `<BASELINE_DIR>/<camera_id>/snapshots/<label>.json`. A label uses
letters, digits, `.`, `_` and `-`, and cannot be saved twice. Never delete a
kept baseline: snapshots refer to them by id. The evaluation run may run
beside the live run. It reads the snapshot's baselines and the settings saved
at its start, and writes nothing under `BASELINE_DIR`: no history, no learned
baselines. Give it its own `--out` folder: an output folder
holds the events of one snapshot or of the live run, and any other run into it
is refused. Cameras in `CAMERA_CONFIG` without the snapshot are skipped with a
warning.

## Camera still image (#173)

The Configuration UI shows a still of the camera under the grid. The user takes
it with the Admin page's "Take new still" button, which sends
`POST /cameras/{camera_id}/snapshot` and saves the first frame of
the newest buffered video segment as `<SNAPSHOT_DIR>/<camera_id>.jpg`
(default `data/snapshots/`, `/data/snapshots` on the cluster).
`GET /cameras/{camera_id}/snapshot` serves it. Every camera in `CAMERA_CONFIG`
has a still, taken from its own `<VIDEO_BUFFER_DIR>/<camera_id>/`, and a camera
that is not listed answers 404. Taking one needs fresh video from that camera,
so the API must run on the video buffer's machine.

A still can show people. Take it while nobody is in view. The API keeps one
still per camera and no history: retaking it replaces the file, and deleting
`<SNAPSHOT_DIR>/<camera_id>.jpg` deletes it. Clip cleanup never touches the
folder.

## When pipelines run

| Event | Behavior |
| --- | --- |
| Push to a branch other than `main` | No pipeline, with or without an open merge request. The MR pipeline verifies the branch: open a (draft) MR, or use *Run pipeline*, for earlier feedback. |
| Push to `main` | Push pipeline runs. |
| Merge request event | MR pipeline runs. |
| Branch pipeline started through the UI, schedule, API, or trigger | Runs on any branch, also with an open MR. |
| Other branch pipeline sources | Allowed when `CI_COMMIT_BRANCH` is set. |
| Schedule or UI run with `NIGHTLY=true` | Only the nightly quality report runs (`nightly`, `nightly-report`); only the default-branch schedule also publishes it to the status page. Push and MR pipelines with this variable are not created. |
| Tag pipeline | Not created. |

The active test jobs run before `build`. Their commands and rules are described
in [Run the tests locally](../../tests/README.md#run-the-tests-locally). Disabled test
placeholders remain disabled. The mocked browser jobs use the
[frontend test selection rules](../../scripts/README.md#frontend-test-selection).
Detached MR pipelines can run a subset. Default-branch pipelines run the full
Playwright suite when browser inputs change. `integration-test` (Level 3) runs in
MR pipelines targeting `main` and again in push pipelines on `main`, so the
merged commit has passed Level 3 before any deployment. `deploy-staging` runs
only in push pipelines on `main`. The `status` diagnostic is available only in
default-branch pipelines and must be started manually.

## Secret detection

The root file includes GitLab's `Jobs/Secret-Detection.gitlab-ci.yml` template.
Its `secret_detection` job runs in stage `level-1-fast` in branch and MR
pipelines; `AST_ENABLE_MR_PIPELINES` is set because the template otherwise skips
MR pipelines. The job only reports: the template sets `allow_failure: true`, so a
finding does not stop the pipeline. On GitLab Free there is no MR widget; read the
`gl-secret-detection-report.json` job artifact. If it reports a secret, stop and
tell the infrastructure owner; rotate the credential, since removing it from git
does not remove it from history.

## Container build

The `build` job uses rootless BuildKit and is marked `interruptible`, allowing
GitLab to cancel it when the project's pipeline cancellation policy permits.
It authenticates to the project container registry with the job's registry
credentials and publishes one image under two tags:

```text
$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA
$CI_REGISTRY_IMAGE:pipeline-$CI_PIPELINE_ID
```

Default-branch builds also push `$CI_REGISTRY_IMAGE:main-$CI_COMMIT_SHA`, so a
registry cleanup policy can keep the images that may be deployed.

The full commit SHA replaces the previous short-SHA tag. Any external consumer
of the old tag format must update its image reference. Another pipeline for the
same commit, such as one started from the UI, pushes the commit tag again and
can move it; only this pipeline's `build` pushes the pipeline tag.

The job retains `build-metadata.json`, including the image digest, as an
artifact for one year, and exports the digest as
`IMAGE_REF=$CI_REGISTRY_IMAGE@sha256:…` in a dotenv report. Jobs in later
stages get `IMAGE_REF` in their scripts; the deploy job uses it to run exactly
the image that was built and checked, and fails once the artifact has expired,
so rollback retries need it kept that long. GitLab does not
document dotenv variables in `image:`, so `image-smoke` uses the pipeline tag
instead.

## Container image

The [Dockerfile](../../Dockerfile) has two stages:

- `ui`: Node 24 runs `npm ci` and `npm run build` in `src/frontend` with an
  empty `VITE_API_URL`, so the UI calls the API on its own origin.
- The runtime stage: Python 3.12 with FFmpeg, the package with its `capture`,
  `store` and `api` extras, `alembic.ini`, `config/` (the camera config) and the
  UI build in `/app/ui`. `UI_DIR=/app/ui` makes the Query API serve the UI at
  `/`, after its own routes and `/clips`. It runs as a non-root user in `/app`.
  `/data`, `/video` and `/frames` belong to that user, so a new Docker volume
  mounted there is writable; Kubernetes mounts over them.

The default command starts the Query API. Every process runs from the same
image with its own command, so there is no `company1/__main__.py`:

| Process | Command | Needs |
| --- | --- | --- |
| Migrations, before the others | `alembic upgrade head` | PostgreSQL |
| Query API and UI (default) | `python -m company1.api.app` | PostgreSQL; `API_HOST=0.0.0.0` to be reachable from outside the container |
| Records follower | `python -m company1.ingestion.records` | Raw store |
| Upload receiver | `python -m company1.ingestion.receiver` | Shared raw, frames, video and status folders; `CAMERA_CONFIG` |
| Watcher | `python -m company1.derivation.watch` | Raw store |
| Frame-rule runtime, including Man down | `python -m company1.derivation.frame_rules` | Frame buffer, `RULES_DIR`, cameras with `image` |
| Loader | `python -m company1.store.load` | PostgreSQL |
| Clip service | `python -m company1.video.clips` | PostgreSQL, video buffer |
| Capture | `python -m company1.ingestion.capture` | The camera, `AXIS_USER`, `AXIS_PASSWORD` |
| Video buffer | `python -m company1.video.buffer` | The camera, or `VIDEO_SOURCE` |

Settings and directories come from the environment, as in
[`.env.example`](../../.env.example). The image is about 0.9 GB, mostly FFmpeg
and its libraries. Debian packages are installed without version pins; the base
images are pinned by digest. The test jobs still install the package
themselves.

[`.dockerignore`](../../.dockerignore) allows only the Dockerfile, `pyproject.toml`,
`alembic.ini`, `config/`, `src/main/python/` and `src/frontend/` (without
`node_modules` and `dist`) into the build context. If future builds require
resources elsewhere, review and extend that allowlist alongside the Dockerfile.

## Run everything with Docker Compose

[`docker-compose.yml`](../../docker-compose.yml) runs the whole system from
the image on one computer next to the cameras, as in the README's quick
start. Its app services are behind profile `app`, so plain
`docker compose up -d` still starts only PostgreSQL for development and the
tests:

```sh
cp .env.example .env    # set AXIS_USER and AXIS_PASSWORD
docker compose --profile app up -d --build
```

| Service | Runs | Notes |
| --- | --- | --- |
| `postgres` | PostgreSQL 17.11 | Not in the profile. Published on `127.0.0.1:${POSTGRES_PORT}` only. |
| `migrate` | `alembic upgrade head` | Runs once `postgres` is healthy. Every other app service starts only after it exits 0. |
| `capture` | `python -m company1.ingestion.capture` | Needs the cameras. |
| `video-buffer` | `python -m company1.video.buffer` | Needs the cameras. |
| `blocked-view` | `python -m company1.video.blocked_view` | |
| `records` | `python -m company1.ingestion.records` | |
| `watch` | `python -m company1.derivation.watch` | |
| `frame-rules` | `python -m company1.derivation.frame_rules` | Every frame detector, Man down included. |
| `statistical` | `python -m company1.statistics.run run --records /data/records --out /data/derived` | |
| `loader` | `python -m company1.store.load` | |
| `clips` | `python -m company1.video.clips` | |
| `api` | `python -m company1.api.app` | The Query API and the UI. Published on `127.0.0.1:8000` only, because the UI has no login. Its healthcheck calls `/health`. |

These are the staging pod's processes (`deployment/k8s/base/app-statefulset.yaml`)
plus capture and the video buffer. The staging-only receiver, password proxy
and uplink sender are left out. `tests/python/level1/deployment/test_compose_delivery.py`
keeps the two lists, and the folder settings below, in step.

**Settings.** Compose does not pass `.env` into the containers. It reads only
`AXIS_USER`, `AXIS_PASSWORD`, `CAMERA_CONFIG` and `POSTGRES_USER`,
`POSTGRES_PASSWORD`, `POSTGRES_DB` and `POSTGRES_PORT` from it to fill in
`docker-compose.yml`. The other values in `.env.example` are for running
without Docker. The folders are those of staging's `app-env` ConfigMap:

| Setting | Folder | Volume |
| --- | --- | --- |
| `RAW_DIR`, `RECORDS_DIR`, `DERIVED_DIR`, `RULES_DIR`, `DETECTOR_CONFIG_DIR`, `BASELINE_DIR`, `CLIPS_DIR`, `SNAPSHOT_DIR`, `STATUS_DIR` | `/data/raw`, `/data/records`, `/data/derived`, `/data/rules`, `/data/statistics`, `/data/baselines`, `/data/clips`, `/data/snapshots`, `/data/status` | `data` |
| `VIDEO_BUFFER_DIR` | `/video` | `video` |
| `FRAMES_DIR` | `/frames` | `frames` |

The database password goes in `PGPASSWORD`, not in `DATABASE_URL`, as on
staging, so it needs no URL escaping. Any other setting keeps the code's
default. To change one, such as `VIDEO_KEEP_S` or `CLIP_PRE_S`, add it under
`x-app` → `environment` in `docker-compose.yml`. `./config` is mounted read-only
at `/app/config`, so a changed camera config needs only
`docker compose --profile app restart`, not a new build.

**Running.** Every app service has `restart: unless-stopped` and `init: true`,
so `docker compose --profile app down` stops each process with SIGTERM at once.
On staging, the pod's shared process namespace does the same.
Without a reachable camera, `capture` and `video-buffer` log a connection
error and retry. The other services keep running, and `/health` answers 200.
All app services build the same image, `company1:local`; BuildKit runs each
build step once. `docker compose --profile app down -v` deletes every volume,
the event store included.

The Docker setup was tested without a camera (December 2026). It has not run
against a camera.

## Image smoke check

`image-smoke` runs after `build` in every branch and MR pipeline, on the
pipeline tag, with a PostgreSQL service. It runs
[`tests/ci/image_smoke.py`](../../tests/ci/image_smoke.py) inside the image:

1. It migrates an empty database and runs `ffmpeg` and `ffprobe`.
2. It imports capture and the video buffer; they need the camera, so they are
   not started.
3. It puts camera 1 of the #200 right-to-left demo in the new data
   directories: the settings fixture, a direction baseline built with the
   image's `statistical baseline` command, and the demo records.
4. It starts the records follower, watcher, statistical run (with the pod's
   arguments), loader, clip service and API. It fails if `/health` does not
   answer 200 or any of them exits within 10 s.
5. It checks that `/` serves the UI, that every UI script is served and has no
   fixed API address, that `/clips` serves a clip, and that `/openapi.json` is
   the API's.
6. It checks that `GET /cameras/1/statistics` returns the saved settings, so
   the API and the run share `DETECTOR_CONFIG_DIR`. It also checks that the
   run's one event reaches `GET /events?camera_id=1&detector=statistical`, with
   the published `event_id` and `anomaly` (#201).
7. It sends SIGTERM and fails if a process still runs 10 s later.

On failure it prints each process's log. If you retry `build`, retry
`image-smoke` too: a retried build replaces the image and `IMAGE_REF`.

To build and check the image locally, with the Compose PostgreSQL running and
a `.env` copied from [`.env.example`](../../.env.example), which holds the
`POSTGRES_*` settings Compose uses:

```sh
set -a; . ./.env; set +a
docker build --tag company1:local .
docker compose exec -T postgres createdb -U "$POSTGRES_USER" tracklens_smoke
docker run --rm --network company1_default -v "$PWD:/src:ro" -w /src \
  -e DATABASE_URL="postgresql://$POSTGRES_USER:$POSTGRES_PASSWORD@postgres:5432/tracklens_smoke" \
  company1:local python -m tests.ci.image_smoke
docker compose exec -T postgres dropdb -U "$POSTGRES_USER" tracklens_smoke
```

The check migrates whatever database `DATABASE_URL` names, so never point it at
real data. `company1_default` is the Compose network of a checkout in a folder
named `company1`. To open the UI from the image, migrate a database with
`docker run … company1:local alembic upgrade head`, then run
`docker run --rm -p 8000:8000 --network company1_default -e API_HOST=0.0.0.0
-e DATABASE_URL=… company1:local` and browse to <http://localhost:8000/>.

## Cache and image maintenance

Registry cache tags are separate from application image tags:

- Default-branch builds read and write `cache-default`.
- Other branches and MR builds read `cache-default` and
  `cache-ref-$CI_COMMIT_REF_SLUG`, and write only their own ref cache.
- The cache exporter uses `mode=max` to retain intermediate build layers.

An absent cache on the first build is expected; BuildKit builds the missing
layers normally. Registry authentication or export failures still need
investigation. Concurrent builds of the same ref can replace that ref's cache;
cache contents are an optimization, not a release artifact. Ref names that
produce the same GitLab slug also share a ref cache. Configure registry cleanup
to retain useful caches and remove obsolete branch caches as appropriate.

BuildKit, kubectl, Dockerfile and test images are pinned by digest. Updating a
tag alone does not update the pinned image. Review the upstream release,
replace the version and digest together, and rerun the relevant validation.
To find the digest of a tag, run `docker buildx imagetools inspect <image>:<tag>`.
The testing team's images (`TEST_IMAGE`, `UI_TEST_IMAGE`, PostgreSQL) remain
managed in `scripts/test.yml`; `TEST_IMAGE` uses the same Python digest as the
Dockerfile, so bump both together. `image-smoke` uses the same PostgreSQL digest
as `scripts/test.yml`; bump both together too. The Dockerfile's `node:24-slim`
is pinned the same way.

Test jobs cache downloads, not installed packages: pip in `.cache/pip` keyed on
`pyproject.toml`, and npm in `.npm` keyed on the two `package-lock.json` files.
A changed dependency file starts a new cache. A missing cache only makes the job
slower.

## Kubernetes diagnostic

Cluster jobs extend the hidden `.kubectl` template in the root file, which sets
the pinned kubectl image and `KUBE_CONTEXT`. `manifests-render` and the `.deploy`
template of `deploy-staging` extend it too.

The optional `status` job shows, through the existing GitLab agent context, the
namespace's pods, StatefulSets, Services, Ingresses, NetworkPolicies and
volume claims, its ResourceQuotas and LimitRanges, and what the job may do
(`auth can-i --list`):

- `KUBE_CONTEXT`: `tddc88-2026/infrastructure:tddc88-2026`
- `POD_NAMESPACE`: `tddc88-2026-company1`

It needs no other job, so on `main` it can be started as soon as the pipeline
begins, to check access, capacity and old objects before `deploy-staging` runs.
Every cluster request specifies the context and namespace explicitly and has a
30-second request timeout. Each command runs even if another fails, and the
job fails if any did. `allow_failure: true` makes this diagnostic
nonblocking. It neither deploys resources nor prints kubeconfig or secrets.
Normal build and test jobs do not require cluster access.

The former `retrieve kubeconfig` job was removed because it printed a service
account token. If that job was ever used, the infrastructure owner should check
who could access its historical logs and arrange credential rotation where
needed. Do not copy credentials into issues, documentation, or review comments.

## Deployment to the course cluster (#186)

Every push pipeline on `main` deploys the image it built to **staging**, the
only environment (#316). The Kustomize manifests are in
[`deployment/k8s/`](../../deployment/k8s) ([ADR 0012]), and
[`scripts/deploy.sh`](../../scripts/deploy.sh) applies them. Why the
system runs this way is in [ADR 0011].

[ADR 0011]: ../decisions/0011-deployment-topology-and-environments.md
[ADR 0012]: ../decisions/0012-kustomize-for-kubernetes-manifests.md

### Environment

| | Staging |
| --- | --- |
| Namespace | `tddc88-2026-company1` |
| Names | `staging-…` |
| Label | `app.kubernetes.io/instance=company1-staging` |
| Address | `https://tddc88-company1-ht26-staging.kubernetes-public.it.liu.se` |
| Deployed by | `deploy-staging`, automatically in every push pipeline on `main` |
| Access | HTTPS with a password, asked by the proxy in the pod; HTTP redirects to HTTPS (#332) |
| Camera | Never |
| Volumes | `data` 5Gi (1Gi until #1262), `pgdata` 1Gi |

Staging runs in the one namespace the course provides (#202). There is no
production environment: Axis runs the system on their own machines (#316).
`deploy.sh` starts every object's name with `staging-` and adds the label
above to every object and selector. Staging keeps both from when it shared the
namespace with production, because they cannot change in place (see
[Limits](#limits)). The overlay `deployment/k8s/overlays/staging/` holds the
namespace and host; nothing else sets them. The address in `deploy-staging`'s
`environment:url` repeats the host.

The staging overlay sets `TESTING_PAGE_ENABLED` to `"1"` on the `api`
container. The Query API reads it at startup. After rollout, sign in to the
staging home page and confirm `GET /features/testing` on the same origin
returns `{"enabled":true}`. Select **Testing** in the navigation and check
that the test-session page loads at `/#/testing` (#1335).

The commands below use `ns=tddc88-2026-company1`.

### What runs

- StatefulSet `staging-app`, one pod `staging-app-0`:
  - init container `migrate` (`alembic upgrade head`), then `records`, `watch`,
    `statistical`, `loader`, `clips`, `api`, `proxy`, `receiver` and
    `frame-rules` and `blocked-view`. Capture and the video buffer run on the
    lab computer, which uploads its data over HTTPS; staging never connects to a camera.
  - `receiver` (#710, #711) runs `python -m company1.ingestion.receiver` on
    `127.0.0.1:8001` (`RECEIVER_PORT`), reached only through `/uplink/` on the
    proxy. It mounts `data`, `video` and `frames`, stores uploaded metadata,
    frames, video and camera status, and prunes the rolling buffers every
    second ([Receiving lab uploads](#receiving-lab-uploads-710)).
  - `frame-rules` (#711, #1265) runs
    `python -m company1.derivation.frame_rules`, including the Man down
    adapter. It mounts `data` and `frames`, reads `FRAMES_DIR=/frames` and
    staging's own `RULES_DIR`, and writes events to `DERIVED_DIR` for the
    loader. The frame rules also include Forbidden zone and manual Long
    dwell. Both this container and `receiver` request 20m CPU and 96Mi
    memory, with a 256Mi memory limit.
  - `blocked-view` (#1290) runs `python -m company1.video.blocked_view` once
    for all cameras in `CAMERA_CONFIG`. It uses the app image's ffmpeg to
    decode single frames in memory from the receiver's read-only `/video`
    mount. The receiver prunes the buffer at 590 seconds. On the `/data`
    claim, the worker reads the API's rule and calibration request files
    under `/data/rules`, and writes calibration status under `/data/status`.
    `/data/derived/blocked_view_state.json` survives a restart and the loader
    reads `/data/derived/micro_event/blocked_view.rule.jsonl`. The worker
    requests 100m CPU and 128Mi memory and limits them to 500m and 256Mi.
  - `statistical` (#201) runs `python -m company1.derivation.statistical run
    --records $(RECORDS_DIR) --out $(DERIVED_DIR)` for every camera in
    `CAMERA_CONFIG`; the loader reads its event files. Its settings are in
    `DETECTOR_CONFIG_DIR=/data/statistics`, which the API saves, and its
    baselines in `BASELINE_DIR=/data/baselines`. It has no probe. A camera
    without a usable baseline is logged with its `camera_id` (`kubectl logs
    -c statistical`), and that camera's records are read but not scored. A
    container that is not ready would make the whole pod not ready, which
    takes the API off the Service and fails `deploy.sh`'s rollout. Fatal
    errors stop the process, and Kubernetes restarts the container.
  - `proxy` (#332) is the only way to the API, which listens only on
    `127.0.0.1:8000` (`API_HOST`). It is nginx (`nginxinc/nginx-unprivileged:1.30-alpine`,
    pinned by digest, from Docker Hub until #333) with
    [`base/proxy/default.conf`](../../deployment/k8s/base/proxy/default.conf):
    it redirects plain HTTP to HTTPS before it asks for a password, checks basic
    auth against the Secret `staging-ui-basic-auth-<hash>`, and forwards to the
    API without the password. The kubelet checks the proxy on its own port 8081
    (`/healthz`) and the API with a command inside the `api` container, so
    `/health` is never opened to the outside.
    `/uplink/` has its own password file, mounted from
    `staging-uplink-basic-auth-<hash>`. It redirects HTTP before asking for a
    password, accepts request bodies up to `8m`, and forwards to
    `127.0.0.1:8001` with the `/uplink/` prefix kept. The `/` location keeps
    nginx's default body limit. Both backends receive no Authorization header.
  - Kubernetes never creates a second `staging-app-0` while one exists, so no writer
    (the records follower, the statistical run, the loader) runs twice.
  - Volume `data` (claim `data-staging-app-0`) at `/data` holds the raw store, records,
    derived events, rules, statistics settings and baselines, clips and camera stills.
    The rolling video buffer is an `emptyDir` at `/video`, deleted with the pod: only
    clips are stored (SC-012). Its size limit is 2Gi. A second `emptyDir`,
    `frames` at `/frames`, has a 512Mi size limit and is deleted with the pod
    too (SC-011). Camera status is stored at `STATUS_DIR=/data/status`.
- StatefulSet `staging-postgres`, one pod `staging-postgres-0`, volume claim
  `pgdata-staging-postgres-0`.
- Service `staging-app` (port 80 to the proxy's 8080), the headless Service
  `staging-postgres`, and Ingress `staging-app` with the class `nginx-public`,
  which the cluster's Traefik serves.
- NetworkPolicies are enforced since LiU IT's cluster fix on 2 November 2026
  (#405), superseding the earlier probe (#331). The app admits all sources on
  the proxy's port 8080 because the cluster's Traefik ingress is not a pod;
  the proxy requires a password. The `postgres` policy permits only the app
  pod to reach PostgreSQL, with its password as an extra safeguard ([ADR 0011]).
- Settings are in the ConfigMap `app-env` in
  [`base/kustomization.yaml`](../../deployment/k8s/base/kustomization.yaml).
  `DATABASE_URL` has no password; libpq reads `PGPASSWORD` from the `postgres`
  Secret. `deploy.sh` sets its host to `staging-postgres`.

Every container, including `migrate` and PostgreSQL, sets explicit
`ephemeral-storage` requests and limits (#711). The receiver requests and
limits 3Gi: the two buffers' 2.5Gi plus 512Mi of headroom. Each other
container requests 64Mi and limits 256Mi for its writable layer, logs and,
for nginx, temporary request bodies. The running app containers together
request 3648Mi and limit 5376Mi (5.25Gi), leaving 2816Mi above the buffers'
size limits. Including PostgreSQL, the requests total 3712Mi and the limits
5632Mi. `migrate` runs before the app containers and fits within that budget.

A disk-backed `emptyDir` that exceeds its own `sizeLimit` can still cause
pod eviction. The receiver's pruning at 590 s must keep both rolling
buffers within their limits; these budgets remove the undersized pod limit
inherited from the LimitRange, but do not impose a filesystem quota that
would make a full `emptyDir` return ENOSPC. The receiver's 507 response
applies when the filesystem itself refuses a write for lack of space.

### Verify Blocked camera view on staging (#1290)

After the reviewed change reaches `main`, wait for its `deploy-staging` job.
Use a staging Kubernetes context with pod exec access for the commands below.
The GitLab agent proxy can report rollout status but rejects exec. Run
`kubectl auth can-i create pods/exec` on your staging context and verify exec
with the ffmpeg command below before starting the observation.

```sh
: "${KUBE_CONTEXT:?Set KUBE_CONTEXT to your exec-capable staging context}"
ns=tddc88-2026-company1
pod=staging-app-0
k() { kubectl --context "$KUBE_CONTEXT" --namespace "$ns" "$@"; }
d() { k exec "$pod" -c blocked-view "$@"; }
k rollout status statefulset/staging-app --timeout=5m
k get pod "$pod" -o 'jsonpath={.metadata.uid}{"\n"}{range .spec.containers[?(@.name=="blocked-view")]}{.image}{" "}{.resources}{" "}{.volumeMounts}{"\n"}{end}'
d -- ffmpeg -version
d -- awk '$5 == "/video" || $5 == "/data" {print $5, $6}' /proc/self/mountinfo
```

In staging Admin, record each camera's existing Blocked camera view settings.
With clear views, enable monitoring for every camera. Use **Capture new
reference** as needed and wait for **Reference ready** on each camera. Use a
short confirmation duration on the test camera and complete calibration after
the settings save. Record the test camera ID and UTC start of the episode
test. Keep the receiver, loader, clip service and lab capture running.

Start this 12-minute observation. It reports checkpoint sample timestamps,
the latest index row, a retention probe and raw metadata file progress per
configured camera. It records file names, timestamps and sizes only.

```sh
k exec -i "$pod" -c receiver -- python -u - <<'PY' | tee blocked-view-load.jsonl
import json
import os
import time
from pathlib import Path

from company1.config import load_cameras
from company1.video.segments import read

cameras = load_cameras(os.environ["CAMERA_CONFIG"])
state = Path(os.environ["DERIVED_DIR"]) / "blocked_view_state.json"
video = Path(os.environ["VIDEO_BUFFER_DIR"])
raw = Path(os.environ["RAW_DIR"])
retention = {}
deadline = time.monotonic() + 720
while time.monotonic() < deadline:
    now = time.time()
    by_camera = json.loads(state.read_text())["cameras"]
    row = {"observed_at": now, "camera_count": len(cameras), "cameras": {}}
    for camera in cameras:
        key = str(camera.camera_id)
        saved = by_camera[key]
        latest = max(
            read(video / key, include_missing=True),
            key=lambda segment: segment.end,
            default=None,
        )
        index = None
        if latest and latest.path.is_file():
            index = [latest.path.name, latest.start, latest.end]
            try:
                retention.setdefault(key, (latest.path, latest.path.stat().st_mtime))
            except FileNotFoundError:
                pass
        probe = retention.get(key)
        files = []
        for path in (raw / camera.host).glob("*/*.jsonl"):
            try:
                info = path.stat()
            except FileNotFoundError:
                continue
            files.append((info.st_mtime, info.st_size))
        row["cameras"][key] = {
            "last_valid_sample": saved["check"]["last_valid_sample"],
            "last_segment": saved["check"]["last_segment_name"],
            "indexed_segment": index,
            "raw_latest_mtime_and_bytes": max(files, default=None),
            "retention_probe": (
                [probe[0].name, probe[1], probe[0].exists()] if probe else None
            ),
            "first_blocked_start": saved["episode"]["blocked_since"],
            "open_event_id": saved["episode"]["open_event_id"],
        }
    print(json.dumps(row))
    time.sleep(1)
PY
```

In a second terminal using the same `k` helper, collect resource samples
during that interval. This command requires the cluster's Metrics API.

```sh
for sample in $(seq 1 48); do
  date -u '+%Y-%m-%dT%H:%M:%SZ'
  k top pod "$pod" --containers | awk 'NR == 1 || $2 == "blocked-view"'
  sleep 15
done | tee blocked-view-resources.txt
```

During observation, briefly cover the test camera with a removable cover and
leave it covered through the restart below. Record the first non-null
`first_blocked_start` for that episode and its matching CSV time. Compare
consecutive distinct successful sample timestamps across every camera for
the two-second cadence and report any gaps. Record each camera's latest raw
write and index progress throughout the interval. Each retention probe should
disappear around 590 seconds after its recorded modification time while new
segments continue to arrive.

In the terminal with `k` and `d`, set `camera` to the test camera ID and
`since` to the recorded UTC start (for example `2026-12-08T12:00:00Z`).
Wait for the event to load and its clip status to settle. Use this snapshot
before and after restarting the worker:

```sh
snapshot() {
  d -i -- python - "$camera" "$since" <<'PY'
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

camera, since = sys.argv[1:]
cutoff = datetime.fromisoformat(since)
out = Path(os.environ["DERIVED_DIR"])
state = json.loads((out / "blocked_view_state.json").read_text())
saved = state["cameras"][camera]
reference = saved["check"]["reference"]
assert reference is not None
assert all(len(edge) == 2 and all(type(n) is int for n in edge)
           for region in reference for edge in region)
print("reference_hash", hashlib.sha256(json.dumps(reference).encode()).hexdigest())
print("open_event_id", saved["episode"]["open_event_id"])
events = out / "micro_event" / "blocked_view.rule.jsonl"
for line in events.read_text().splitlines():
    event = json.loads(line)
    event_time = datetime.fromisoformat(event["event_time"])
    if str(event["camera_id"]) == camera and event_time >= cutoff:
        print("published", event["event_id"], event["event_time"],
              event["attributes"]["confirmation_time"])
PY
  k exec -i "$pod" -c api -- python - "$camera" "$since" <<'PY'
import json
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

camera, since = sys.argv[1:]
query = urlencode(dict(camera_id=camera, start=since, event_type="blocked_view",
                       detector="rule", limit=1000))
with urlopen("http://127.0.0.1:8000/events?" + query, timeout=5) as response:
    for event in json.load(response)["events"]:
        print("stored", event["event_id"], event["event_time"], event["detector"],
              event["attributes"]["confirmation_time"], event["clip"])
PY
}
snapshot | tee blocked-view-before.txt
d -- find /app /tmp /data/derived /data/rules /data/status -type f -mmin -20 -print
```

Confirm one published and one stored record with the same event ID. The
record's `event_time` must equal the first blocked index start. In Events,
play the ready clip at `event_time - clip.start_time` seconds into the clip
and confirm it shows the first blocked segment. The clip has pre-roll, so
its start time can precede the event time.

To match the first blocked timestamp against the CSV, set `first` to the
`first_blocked_start` epoch value from the observation and run this while
the segment is still in the rolling buffer:

```sh
d -i -- sh -s -- "$first" "$camera" <<'SH'
awk -F, -v first="$1" '$2 + 0 == first + 0' "/video/$2/"*.csv
SH
```

Restart only the detector. The pod shares a process namespace, so the command
checks the exact module command line and limits the match to the detector's
mount namespace before sending SIGTERM.

```sh
identity() {
  k get pod "$pod" -o 'jsonpath={.metadata.uid}{" "}{.status.containerStatuses[?(@.name=="blocked-view")].restartCount}{"\n"}'
}
identity
k exec -i "$pod" -c blocked-view -- python - <<'PY'
import os
import signal
from pathlib import Path

namespace = os.readlink("/proc/self/ns/mnt")
matches = []
for process in Path("/proc").iterdir():
    if not process.name.isdecimal():
        continue
    try:
        args = (process / "cmdline").read_bytes().split(b"\0")[:-1]
        if args == [b"python", b"-m", b"company1.video.blocked_view"]:
            if os.readlink(process / "ns/mnt") == namespace:
                matches.append(int(process.name))
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        continue
[pid] = matches
os.kill(pid, signal.SIGTERM)
PY
```

Run `identity` until the same pod UID shows a restart count higher by one.
While the cover is still in place, wait for the detector to process several
fresh segments, then run:

```sh
snapshot | tee blocked-view-after.txt
diff -u blocked-view-before.txt blocked-view-after.txt
d -- find /app /tmp /data/derived /data/rules /data/status -type f -mmin -20 -print
```

Compare the reference hash, open episode ID and both publication and store
counts across restart. Inspect the detector's writes in its working and
temporary directories and the detector-owned rule, status, state and event
files on `/data`. Check for decoded pixels, sampled frames or calibration
images. The reference consists of numeric edge pairs, and the detector
decoder pipes a single frame to memory. Clips and their preview images are
produced separately by the clip service. Uncover the lens, verify sampling
and recovery, and restore the settings changed for the test. Record the
results alongside the deployed digest, resource limits and evidence in the
MR or its follow-up verification record.

### Pipeline

1. In branch and MR pipelines that change `deployment/`, `scripts/deploy.sh` or
   the CI files, `manifests-render` (Level 1) renders staging with fictional
   values. The Level 1 tests in `tests/python/level1/deployment/` check
   `deploy.sh` with stubs for kubectl, curl and openssl. No branch or MR
   pipeline deploys.
2. In the push pipeline on `main`, after Levels 1–3, `build` and
   `image-smoke`, `deploy-staging` runs `sh scripts/deploy.sh apply staging`
   with that pipeline's `IMAGE_REF`.

`deploy.sh apply`:

1. Checks the CI variables and that `IMAGE_REF` is this project's image pinned
   by digest. `POSTGRES_PASSWORD` must have at least 32 characters, and every
   line of `UI_BASIC_AUTH_B64` and `UPLINK_BASIC_AUTH_B64` a salted hash
   (bcrypt, SHA-crypt or apr1).
   Nothing touches the cluster if a check fails.
2. Writes a temporary parent kustomization (`deployment/k8s/.deploy.*`,
   removed on exit). It pins `IMAGE_REF`, adds staging's name prefix and
   label, sets `DATABASE_URL`'s host and creates the Secrets from the CI
   variables. Every Secret (`staging-postgres`, `staging-registry-pull`,
   `staging-ui-basic-auth`, `staging-uplink-basic-auth`) gets a hashed name,
   so a new value restarts the pods that use it. Only the UI's password file
   gets a user `deploy-check` with a new random password for step 8.
3. Renders and checks the result: one namespace, every object named for
   staging, every selector and pod label limited to it, `DATABASE_URL` naming
   its PostgreSQL, every image pinned by digest, no unhashed Secret reference,
   neither capture nor the video buffer, one Ingress host, and exactly the
   four current hashed Secrets. An incomplete Secret list stops the deploy
   before it reads or changes the cluster.
4. Refuses to deploy while the namespace has objects from the #186 layout, see
   [Moving from the #186 layout](#moving-from-the-186-layout).
5. Deletes stale Secrets with the label
   `app.kubernetes.io/instance=company1-staging` (#371). It keeps the names in
   the new render and every Secret referenced by live StatefulSets or Pods in
   the namespace. A Pod may still mount an older Secret while its StatefulSet
   already has a newer template, so both are read. This pass frees quota before
   the dry run, including the initial recovery from the full 20-Secret quota.
   An unsuccessful reference or Secret inventory read stops the cleanup before
   it deletes anything; a deletion failure fails the job.
6. Runs a server-side dry run, which checks the objects against RBAC and
   admission, then a server-side apply, and waits for both StatefulSets. The
   dry run creates no pods or volumes, so failures that depend on their creation
   can still appear during the rollout, in the events the job prints.
7. After both rollouts succeed, deletes staging-labelled Secrets absent from
   the new render. This leaves the current `postgres`, `registry-pull`,
   `ui-basic-auth` and `uplink-basic-auth` Secrets, each with its current hash.
   If apply or either rollout fails, this second pass does not run. The first
   pass may already have deleted unused Secrets; references needed by the running workloads
   are preserved. Unlabelled Secrets and other applications' Secrets are never
   selected for deletion.
8. Checks the address as a browser sees it, with curl (#332):
   `https://<host>/` without a password must answer 401 (it waits up to 90 s
   for the ingress controller), `http://<host>/` must redirect to
   `https://<host>/`, and `https://<host>/health` with the `deploy-check`
   password must answer 200. `/uplink/` must answer 401 both without a password
   and with that UI user, proving the two password files are separate (#711).
   The password reaches curl only in a netrc file in the temporary directory.
   A failed check fails the job after the deploy is applied; roll back as in
   [Rollback](#rollback) if needed.
9. Reports how full the `data` volume is, from `GET /health/storage` with the
   same password (#1262): `the data volume is 20.3% full, and the database
   uses 45 MiB`. From 80%, or without an answer, it prints a warning instead.
   It never fails the job, so a deploy can still bring a fix. See
   [Limits](#limits).

**Output policy.** A deploy job shows its own messages, kubectl's apply and
rollout lines, the check's status codes, the storage numbers and, on failure,
staging's StatefulSet, pod and volume tables, each container's restart count,
last termination reason and exit code (for example `records restarts=13
last=Error exit=1`, #1262), and the namespace's events. Cleanup prints
Secret names only. It never shows
container logs, Secret data, passwords, `describe` or `-o yaml` output, or the
rendered manifests. Read logs with your own
`kubectl`.

### Recovering from Secret quota exhaustion (#371)

Retry the latest `deploy-staging` job containing the #371 cleanup. It reads
current live references before deleting unused staging-labelled Secrets, so
no local cluster access is needed for the initial cleanup. This also recovers
unused Secrets left by a failed or interrupted apply. A retry of an older job
runs that older commit's script and may not contain the cleanup.

After a failed apply or rollout, keep the referenced Secrets and resolve the
rollout failure before retrying. If the job cannot read references or delete
Secrets, the infrastructure owner must resolve the reported access or cluster
error. If quota is still full because every Secret is retained or belongs to
another application, the owner must investigate the quota; do not delete a
referenced or unlabelled Secret to make room.

After the change reaches `main`, run its deploy job twice, including the public
HTTP checks. With cluster access, record the following after each run:

```sh
kubectl -n "$ns" get secrets -l app.kubernetes.io/instance=company1-staging -o name
kubectl -n "$ns" get secrets -o name | wc -l
```

The labelled list must contain only the four current hashed Secrets, and the
namespace's total Secret count must remain stable. These checks print names
and a count, never Secret data. Mock tests cannot establish this live result.

### One-time setup

**Course infrastructure.** The rows that give a date were checked then; the
others are assumptions until the infrastructure owner confirms them. Replace them in the overlay, `base/ingress.yaml`,
`base/network-policies.yaml` and `deploy-staging`'s address before the first
deployment:

| Item | Assumption |
| --- | --- |
| Staging | The only environment in the namespace. The host is one DNS label under `kubernetes-public.it.liu.se`, so a wildcard certificate fits. It resolves and accepts HTTPS (checked 2026-10-09). |
| Ingress | Traefik serves the class `nginx-public`; the class `traefik` is not served (probe, #331, 2026-10-14). It ignores ingress-nginx annotations, so the proxy in the pod asks for the password and redirects HTTP. `deploy.sh` checks for 401 after every deploy. |
| TLS | The cluster's wildcard certificate for `*.kubernetes-public.it.liu.se` (confirmed by the course, 2026-10-14), so `tls` has no `secretName`. |
| Storage | ReadWriteOnce volumes with POSIX permissions and `flock`, not NFS. The claims have no StorageClass, so they cannot be expanded: a server-side dry run of a resize was refused on 2026-12-03 (#1262). See [Resizing volumes](#resizing-volumes). |
| Quota | The app and PostgreSQL manifests request 430m CPU and 1296Mi memory. The 4Gi memory quota counts requests, not limits. Memory limits total 4416Mi. Limits above requests are not reserved on the node, so a container above its request can still be killed under node memory pressure (#1261). The two persistent volumes total 6Gi (`data` 5Gi, `pgdata` 1Gi) of the namespace's 10Gi storage quota. The video and frames `emptyDir` limits are 2Gi and 512Mi. Ephemeral-storage requests total 3712Mi, with limits of 5632Mi. Blocked camera view sets a 500m CPU limit. Use the `status` job to check live quota use and LimitRange defaults. |
| Pod Security | The manifests meet `restricted`. |
| NetworkPolicy | **Enforced** since LiU IT's cluster fix on 2026-11-02 (#405), superseding the probe in #331. The app permits all sources on port 8080 because Traefik is not a pod; the proxy requires a password. The `postgres` policy permits only the app pod to reach the database; its password is an extra safeguard. |
| Image pulls | The cluster can pull from the gitlab.liu.se registry and from Docker Hub (`postgres`, `nginx-unprivileged`); mirroring both into our registry is #333. |
| Agent access | The agent's `ci_access` covers this project's protected branches and lets the deploy job manage StatefulSets, Services, Ingresses, NetworkPolicies, ConfigMaps, Secrets and PVCs, and read pods and events, in `tddc88-2026-company1`. CI can patch StatefulSets there (checked 2026-10-09); the `status` job lists the rest (`auth can-i --list`). |
| Operator access | The agent's `user_access` lets `kubectl` reach the namespace. The commands below need it. Since 2026-12-03 the infrastructure owner has it (#1262). `glab cluster agent update-kubeconfig` answers 404, because the agent's project is not visible to us, so the kubeconfig is written by hand: server `https://gitlab.liu.se/-/kubernetes-agent/k8s-proxy/`, with an exec that runs `glab cluster agent get-token --agent 23`. `kubectl exec` and `kubectl cp` do not work through the agent ("Upgrade request required"), so a volume is inspected by a pod whose output is read with `kubectl logs`. |

**A Maintainer sets up, once:**

- A deploy token named exactly `gitlab-deploy-token` with the scope
  `read_registry`, expiring when the course ends. GitLab then provides
  `CI_DEPLOY_USER` and `CI_DEPLOY_PASSWORD` to the deploy job.
- CI/CD variables. Give each one the environment scope `staging`, **never
  "All"**: a project variable overrides the YAML variables of the same name, so
  an unscoped `POSTGRES_PASSWORD` would replace the test jobs' fictional one on
  `main`. Make them protected, masked and hidden, and turn off "Expand variable
  reference".

  | Variable | Scope | Value |
  | --- | --- | --- |
  | `POSTGRES_PASSWORD` | `staging` | `openssl rand -hex 24`: at least 32 characters, since only it protects PostgreSQL |
  | `UI_BASIC_AUTH_B64` | `staging` | htpasswd lines with salted hashes, base64-encoded, see below |
  | `UPLINK_BASIC_AUTH_B64` | `staging` | A separate htpasswd file for the lab uploads, with salted hashes, base64-encoded |

  For `UI_BASIC_AUTH_B64`, this asks for the operator's password and makes a
  bcrypt line (`htpasswd` is on macOS, and in `apache2-utils` on Linux):

  ```sh
  htpasswd -nB operator | base64 | tr -d '\n'
  ```

  For `UPLINK_BASIC_AUTH_B64`, choose a separate lab user and password:

  ```sh
  htpasswd -nB lab-uplink | base64 | tr -d '\n'
  ```

  Use the lab credentials in the sender's `UPLINK_USER` and `UPLINK_PASSWORD`
  settings. Set the new CI variable before deploying #711; `apply` refuses
  to proceed without it. It has the same `staging` scope and protected,
  masked, hidden settings as the other variables.

  `deploy.sh` refuses lines without a salted hash (bcrypt `$2y$`, SHA-crypt
  `$5$`/`$6$` or apr1), and the user name `deploy-check` in either input file.
  It adds that user only to the UI's file.

- A registry cleanup policy that keeps tags matching `main-.*` and
  `cache-default`. A deployed image whose tags are all removed is
  garbage-collected, and its pods can then no longer start on another node.
- Optionally, the process mode `oldest_first` for the resource group `staging`:
  `glab api --method PUT projects/:id/resource_groups/staging -f process_mode=oldest_first`.
  Otherwise, when two merges land close together, GitLab fails the older
  staging deployment as outdated.

"Prevent outdated deployment jobs" and rollback retries are already on.

### Moving from the #186 layout

The #186 layout named its objects without a prefix (`app`, `postgres`), and
their selectors match staging's pods. `deploy.sh apply` therefore refuses to
deploy while the namespace has any of the StatefulSets, Services and
NetworkPolicies `app` and `postgres`, the Ingress `app`, or the volume claims
`data-app-0` and `pgdata-postgres-0`, and lists the ones it found.

The old objects have the label `app.kubernetes.io/part-of=company1` but not
`app.kubernetes.io/instance`. List them:

```sh
old='app.kubernetes.io/part-of=company1,!app.kubernetes.io/instance'
kubectl -n "$ns" get statefulset,service,ingress,networkpolicy,configmap,secret,pvc -l "$old"
```

The new names get new, empty volumes: Kubernetes never moves data between
claims. If the old claims hold data that must be kept, back it up from `app-0`
and `postgres-0` as in [Backup and restore](#backup-and-restore), and restore
it into staging after its first deployment. Then delete the old objects and
retry the deploy job:

```sh
kubectl -n "$ns" delete statefulset,service,ingress,networkpolicy,configmap,secret -l "$old"
kubectl -n "$ns" delete pvc -l "$old"
```

### Verify a deployment

Set `ns=tddc88-2026-company1` and
`host=tddc88-company1-ht26-staging.kubernetes-public.it.liu.se`, then:

```sh
curl -sS -o /dev/null -w '%{http_code}\n' "https://$host/"        # 401
curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' "http://$host/"   # 308 to https
curl -sS -u operator "https://$host/health"                        # {"status":"ok"}
curl -sS -u operator "https://$host/health/storage"                # "status":"ok" below 80%
curl -sS -u operator "https://$host/" | grep -c '<div id="root">'  # 1
kubectl -n "$ns" get statefulset staging-app -o jsonpath='{.spec.template.spec.containers[0].image}'
```

The image must be the pipeline's `IMAGE_REF`. To check clips, make a fictional
one, play it, and delete it:

```sh
kubectl -n "$ns" exec staging-app-0 -c api -- ffmpeg -loglevel error -f lavfi \
  -i testsrc2=size=320x180:rate=15 -t 2 -c:v libx264 /data/clips/deploy-check.mp4
curl -sS -u operator -o /dev/null -w '%{http_code} %{content_type}\n' \
  "https://$host/clips/deploy-check.mp4"                         # 200 video/mp4
kubectl -n "$ns" exec staging-app-0 -c api -- rm /data/clips/deploy-check.mp4
```

`/health/video` always answers 503 on staging, which has no camera.

`/health/storage` (#1262) answers the `data` volume's `used_bytes`,
`total_bytes` and `percent`, measured at `CLIPS_DIR`, and `database_bytes`,
the database's size on its own 1Gi volume. It answers 503 with
`"status":"full"` from 80%. The readiness probe calls only `/health`, so a
warning never takes the UI down.

The statistical run logs a missing or unusable baseline with its `camera_id`
at start and when the problem changes:

```sh
kubectl -n "$ns" logs staging-app-0 -c statistical --tail=20
curl -sS -u operator "https://$host/events?detector=statistical&limit=5" | jq '.events | length'
```

### Statistical detector on staging (#201)

Staging has no camera (#316), so the statistical run scores nothing until its
files are supplied. This uses camera 1 of the fictional #200 right-to-left
demo ([Synthetic right-to-left demo](#synthetic-right-to-left-demo)). The run
reads every record once, with or without a baseline, and never scores it
again. The order therefore matters: settings, then baseline, then records.

1. After the deploy, the `statistical` log shows `camera_id 1: no baseline:
   /data/baselines/1/direction.json`. Camera 2 is listed too, and it logs the
   same until its baselines exist (#421) or its detectors are switched off.
2. Save camera 1's settings with Long dwell off, in Admin (Statistical
   settings) or through the API (ADR 0014). The pod is ready, so the proxy
   reaches the API:

```sh
curl -sS -u operator "https://$host/cameras/1/statistics" \
  | jq '{file_version, direction_sensitivity_level, dwell_sensitivity_level,
         statistics: (.statistics + {dwell_enabled: false})}' >statistics-1.json
curl -sS -u operator -X PUT -H 'Content-Type: application/json' \
  -d @statistics-1.json "https://$host/cameras/1/statistics"
```

3. Copy the demo records to a folder **outside** `RECORDS_DIR`. Build the
   baseline there, with the saved settings, into a candidate folder:

```sh
kubectl -n "$ns" exec staging-app-0 -c statistical -- mkdir -p /data/demo-right-to-left
kubectl -n "$ns" cp tests/data/simulations_data/ct3/right-to-left-demo/records \
  staging-app-0:/data/demo-right-to-left/records -c statistical
kubectl -n "$ns" exec staging-app-0 -c statistical -- sh -c '
  set -e
  out=/data/baselines/1/candidates/camera-1-right-to-left-demo-v1
  mkdir -p "$out"
  python -m company1.derivation.statistical baseline \
    --records /data/demo-right-to-left/records --camera 1 \
    --from 2026-11-04T08 --to 2026-11-04T09 \
    --dataset camera-1-right-to-left-demo-v1 --out "$out/direction.json"'
```

4. Check it with the run's own checks. Expect `n` 100, counts
   `[1, 0, 0, 49, 50, 0, 0, 0]` and 100 training records:

```sh
kubectl -n "$ns" exec -i staging-app-0 -c statistical -- python - <<'PY'
from company1.statistics.baseline import checked_baseline, saved_settings

config = saved_settings(1)
path = "/data/baselines/1/candidates/camera-1-right-to-left-demo-v1/direction.json"
built, training = checked_baseline(path, 1, config)
print(built.id, built.n, built.counts, len(training))
PY
```

5. Install the pair. This is a first install, before any camera 1 record; for
   a replacement, follow [Build, validate and install](#build-validate-and-install).

```sh
kubectl -n "$ns" exec staging-app-0 -c statistical -- sh -c '
  cd /data/baselines/1/candidates/camera-1-right-to-left-demo-v1
  cp direction.json direction.manifest.json /data/baselines/1/'
```

6. Only then copy both hours into `RECORDS_DIR`. Hour 08 is the training data,
   and the run skips its record ids; hour 09 holds the two probes. Keep these
   files there, because a later rebuild after a `k` or `d_min` save reads
   them. The watcher reads them too, against camera 1's rules.

```sh
kubectl -n "$ns" exec staging-app-0 -c statistical -- sh -c '
  set -e
  mkdir -p /data/records/1/track_completed/v1
  cp /data/demo-right-to-left/records/1/track_completed/v1/*.jsonl \
    /data/records/1/track_completed/v1/
  rm -r /data/demo-right-to-left'
```

7. Check that the left-to-right probe (track id ending in `0102`) is the only
   statistical event, with its `anomaly`: `score` 0.01 (`bin_probability`),
   below the `threshold` 0.02. Then restart the pod normally (never `--force`)
   and check again. There must still be one event, and the `statistical` log
   must have no error.

```sh
curl -sS -u operator "https://$host/events?camera_id=1&detector=statistical" \
  | jq '.events[] | {object_track_id, detector, anomaly}'
kubectl -n "$ns" delete pod staging-app-0
kubectl -n "$ns" rollout status statefulset/staging-app --timeout=10m
```

### Rollback

Retry an earlier successful deploy job under **Operate > Environments**. A
retry runs its own pipeline's commit, manifests and `IMAGE_REF` with today's CI
variables.

Roll back only to an image with the same Alembic head as the database: the
`migrate` init container of an older image fails on a revision it does not
know. If the migrations differ,
`git diff --stat <old>..<new> -- src/main/python/company1/store/migrations/versions`
lists them. Then either run `alembic downgrade <revision>` with the newer image
first (`kubectl -n "$ns" exec staging-app-0 -c api -- alembic downgrade <revision>`,
after checking what the downgrade drops), or restore a backup taken before the
upgrade.

If `staging-app-0` is still on a broken revision after the rollback, for example
because it never became ready, delete it normally:
`kubectl -n "$ns" delete pod staging-app-0`. The StatefulSet recreates it from the
current template. Never use `--force` or `--grace-period=0`: Kubernetes could
then start the new pod while the old one still runs.

### Backup and restore

The PostgreSQL dump holds the event store only. Back up the rules from `/data`
separately. Records and derived events can be rebuilt by replay from the raw
store (see [Records follower](#records-follower-125)). The raw store, clips and
event images are personal data: back them up only if the team agrees. The
images sit next to the clips in `CLIPS_DIR`; delete them together with the
clips. Keep every backup
encrypted, never in git, and delete them when the project ends (SC-013).

```sh
stamp=$(date -u +%Y%m%dT%H%M)
kubectl -n "$ns" exec staging-postgres-0 -- pg_dump -Fc -U tracklens tracklens > "tracklens-$stamp.dump"
kubectl -n "$ns" exec staging-app-0 -c api -- tar -C /data -czf - rules > "rules-$stamp.tgz"
```

To restore, stop the app so nothing writes, restore, and start it again. Do
not merge to `main` meanwhile, because `deploy-staging` would start the app:

```sh
kubectl -n "$ns" scale statefulset staging-app --replicas=0
kubectl -n "$ns" wait --for=delete pod/staging-app-0 --timeout=2m
kubectl -n "$ns" exec -i staging-postgres-0 -- pg_restore --clean --if-exists -U tracklens -d tracklens < tracklens-<stamp>.dump
kubectl -n "$ns" scale statefulset staging-app --replicas=1
kubectl -n "$ns" exec -i staging-app-0 -c api -- tar -C /data -xzf - < rules-<stamp>.tgz
```

To test a backup without touching data, restore it into a scratch database
(`createdb` and `pg_restore -d` in `staging-postgres-0`), compare
`SELECT count(*) FROM micro_event`, then drop the scratch database.

### Credential rotation

Change the CI variable, then retry the latest `deploy-staging` job:

- **PostgreSQL:** `POSTGRES_PASSWORD` only applies when the volume is first
  initialised. First change the password in the database:
  `kubectl -n "$ns" exec -it staging-postgres-0 -- psql -U tracklens -d tracklens -c '\password tracklens'`.
  Then update the variable and redeploy. The new Secret name restarts both pods.
  Keep it long and random: only it protects PostgreSQL (see [Limits](#limits)).
- **Basic auth:** update `UI_BASIC_AUTH_B64` for the UI or
  `UPLINK_BASIC_AUTH_B64` for uploads (salted lines, see
  [One-time setup](#one-time-setup)) and redeploy. The Secret gets a new name,
  so the app pod restarts with the new file. The old credentials then get 401.
- **Deploy token:** create a new `gitlab-deploy-token`, revoke the old one, and
  redeploy. The app restarts and pulls with the new token, which proves it.

The deploy removes unused staging-labelled Secrets before apply and removes
the previous versions after both rollouts succeed (#371). To inspect live
references without printing Secret data, run:

```sh
kubectl -n "$ns" get statefulsets,pods \
  -o jsonpath='{..secretName} {..secretKeyRef.name} {..secretRef.name} {..imagePullSecrets[*].name}'
kubectl -n "$ns" get secrets -l app.kubernetes.io/instance=company1-staging -o name
```

The old unhashed `staging-ui-basic-auth` from before #332 is eligible for
cleanup when labelled for staging and no longer referenced. For failed
deployments, use [the recovery procedure](#recovering-from-secret-quota-exhaustion-371).

### Resizing volumes

Claim templates cannot change on an existing StatefulSet, and staging's claims
have no StorageClass, so they cannot be expanded in place (a dry run of
`kubectl patch pvc` was refused on 2026-12-03, #1262). To give a claim more
space, copy its data into a new, larger claim with the same name, inside the
cluster. #1262 did this for `data` (1Gi to 5Gi):

1. Pause merges to `main`, since every merge deploys and starts the app again.
2. `kubectl -n "$ns" scale statefulset staging-app --replicas=0`, and wait
   until `staging-app-0` is gone.
3. Create a temporary claim, without a StorageClass and large enough for the
   data; CephFS provisions such a claim within seconds (checked 2026-12-03).
   Run a copy pod from the old claim (read-only) to it. The agent
   has no `kubectl exec`, so the pod runs the script below and its result is
   read with `kubectl logs`. The pod uses the app's image, pull secret and
   security context, and the labels `app.kubernetes.io/instance` and
   `app.kubernetes.io/part-of`, but not `app.kubernetes.io/name=app`, so the
   Service never selects it. It mounts `from`, `to` and an `emptyDir` at `/work`.
4. When the log ends with `COPY_OK`, delete the copy pod and the old claim.
   Create the new claim with the same name, the new size, no StorageClass and
   the old claim's three labels, and copy back from the temporary claim the
   same way. Both runs must report the same number of files.
5. `kubectl -n "$ns" delete statefulset staging-app --cascade=orphan`. It has
   no pod, and `Retain` keeps the claims. Change the size in the claim
   template in `deployment/k8s/base/` and merge. `deploy-staging` creates the
   StatefulSet, which adopts the existing claim.
6. After checking the app, delete the copy pod and the temporary claim, and
   resume merges.

The storage quota must fit the old, temporary and new claims at the same time.
The copy user may not change the new claim's top folder, which root owns, so
the script copies the top-level entries rather than `.`:

```sh
set -eu; export TMPDIR=/work
[ -z "$(ls -A /to | grep -vx lost+found)" ] || { echo "target not empty"; exit 1; }
(cd /from && ls -A | grep -vx lost+found | tr '\n' '\0' | xargs -0 tar -cf -) | tar -C /to -xpf -
for d in from to; do (cd /$d && find . -path ./lost+found -prune -o -type f -print0 \
  | sort -z | xargs -0 -r sha256sum) > /work/$d.sum; done
cmp /work/from.sum /work/to.sum
echo "files: $(wc -l < /work/from.sum)"; du -sk /from /to; echo COPY_OK
```

### Growth of the data volume (#1262)

Nothing on the `data` volume is deleted except frames and video. Everything
else stays until SC-013 deletes it at the end of the project. Measured by the
copy pod on 2026-12-03, when the 1Gi volume was full:

| Folder | Size | Written in the last 7 days |
| --- | --- | --- |
| `clips/` (event clips and images) | 601 MiB | 601 MiB |
| `raw/` | 255 MiB | 104 MiB |
| `records/` | 166 MiB | 76 MiB |
| `baselines/`, `derived/`, `snapshots/`, `rules/`, `status/` | 1.6 MiB | 1.4 MiB |

The volume was full for the last two of those seven days, so the lab adds
about 110–150 MiB a day, three quarters of it clips: up to 6.7 MB per event,
about four times the estimate in ADR 0020. At that rate the 5Gi volume, with
1.0 GiB in use after the move, passes 80% between 24 and 31 December 2026 and
is full between 30 December 2026 and 9 January 2027. Fewer events, for
example over the holidays, make it later.

When `deploy.sh` warns, or `/health/storage` answers 503, check the numbers
with `curl -sS -u operator "https://$host/health/storage"`. Then free space
(deleting events in the UI also deletes their clips and images, SC-013) or
enlarge the volume as in [Resizing volumes](#resizing-volumes), within the
namespace's 10Gi storage quota.

If staging must run into January, build retention. The team has a proposal,
not a decision (F-06 under SC-013):

| Folder | Kept for | Reason |
| --- | --- | --- |
| `raw/` | 8 days | The lab computer keeps the full raw store for replay (SC-009, SC-011) |
| `records/` | 8 days | FR-081: the learning window, at most 7 days, plus one day |
| `clips/` | N days, decided by the team | FR-013; GDPR minimisation (SC-012) |
| `derived/`, events in PostgreSQL | Kept | FR-076; small |
| `baselines/`, `status/`, `rules/`, `snapshots/` | Kept | Small or replaced in place |

Retention changes code that every detector depends on. The receiver must
refuse expired raw hours with 422, since the sender's only cursor is the
receiver's file size, and `read_records` must continue past a deleted cursor
file. The architects update ADR 0020 and data model 02 (records kept
"indefinitely") once it is decided.

### Teardown

This deletes staging's data, including all stored video (SC-013). Select by
the label `app.kubernetes.io/instance=company1-staging`:

```sh
kubectl -n "$ns" delete statefulset,service,ingress,networkpolicy,configmap,secret \
  -l app.kubernetes.io/instance=company1-staging
kubectl -n "$ns" delete pvc -l app.kubernetes.io/instance=company1-staging
```

Then:

1. Ask the infrastructure owner to delete any retained volumes (reclaim policy `Retain`).
2. Stop the environment under **Operate > Environments**.
3. Delete the `staging` CI variables.
4. Revoke `gitlab-deploy-token` and delete the backups.

### Limits

- One pod: during a rollout or restart, the app is down until the new pod is
  ready, which takes seconds plus any migrations.
- `shareProcessNamespace` lets every container in `staging-app-0` read the other
  processes' environment and command line. That includes the database
  password ([ADR 0011]).
- The enforced NetworkPolicies (#405) allow all sources to reach the app's
  password proxy on port 8080 so the cluster's Traefik ingress, which is not a
  pod, can connect. The `postgres` policy allows only the app pod to reach
  PostgreSQL. `POSTGRES_PASSWORD` is an extra safeguard, and `deploy.sh` still
  requires at least 32 characters.
- Staging deploys only from `main`, so it cannot test a merge request before the
  merge.
- The name prefix `staging-` and the label `company1-staging` are part of the
  object names, the claim names and the StatefulSets' selectors, which cannot
  change. Renaming them means deleting the StatefulSets with `--cascade=orphan`
  first, as in [Resizing volumes](#resizing-volumes), and new names start on
  new, empty volumes.
- The `data` volume only grows, about 110–150 MiB a day, and 5Gi is full
  around the turn of the year 2026/2027. See
  [Growth of the data volume](#growth-of-the-data-volume-1262).

## Validation and follow-up work

Local YAML and shell checks cannot establish runner compatibility, registry
permissions, or GitLab agent authorization; `image-smoke` checks image execution
in the pipeline. Confirm the behavior in a branch pipeline and an MR pipeline
before merging. Nothing is deployed before the merge, so the first deployment
is staging's after it: check it as in
[Verify a deployment](#verify-a-deployment). The pinned kubectl (v1.37.0, with
Kustomize v5.8.1) runs `deploy.sh`; its compatibility with the course cluster is
checked by the first deployment.

Follow-up work belongs with the existing owners:

- Testing team: maintain the test stages and implement the disabled checks when
  their prerequisites exist.
- Infrastructure owner: confirm the assumptions in
  [One-time setup](#one-time-setup), in particular the agent's permissions in
  the namespace and its quota. NetworkPolicies are now enforced following
  LiU IT's cluster fix on 2 November 2026 (#405; supersedes #331).
- Architecture owners: the notebook's "Running and deployment" section still
  says that no deployment target is decided.
- Repository owners: agree on ownership for the Dockerfile, `.dockerignore`,
  Python package configuration, test include, lint tooling, and CI documentation. The
  current CODEOWNERS mappings have not been changed by this work.
