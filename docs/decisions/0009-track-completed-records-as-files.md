# 0009. track_completed records handed to Derivation as files

**Status:** Accepted, 2026-10-07
**Deciders:** Prithvi Raj A (Architect)
**Requirements:** NFR-001, NFR-003, NFR-004

## Context

The normaliser (#114) turns every `object_track.v1` message into one
`track_completed` record or one rejection
(`docs/design/02-data-model-statistics.md`). Derivation reads only these
records. Open question 4 of that document asks how they are handed over:
as files or as a table in the event store.

Derivation must be able to rely on at-least-once delivery, follow records in
arrival order with a cursor, and replay from the raw store (data model 5.3).
Today there is one camera and a few tracks a minute. The raw store and the
watcher's derived output are already JSON Lines files, and the baselines are
JSON files.

## Decision

Records and rejections are written as append-only JSON Lines files, one
folder per camera, kind and schema version, and one file per hour of
`published_at` (UTC):

```
<records>/<camera_id>/track_completed/v<schema_version>/<YYYY-MM-DDTHH>.jsonl
<records>/<camera_id>/rejections/v<schema_version>/<YYYY-MM-DDTHH>.jsonl
<records>/unknown/<host>/rejections/v<schema_version>/<YYYY-MM-DDTHH>.jsonl   # unknown_camera
```

Rejections for a host without a camera config go under that host, so each
unknown host also has exactly one writer.

Files are never rewritten or renamed. Deleting an old version means deleting
its folders.

**Versions.** Every record and rejection carries `schema_version`. Any change
to what the normaliser writes bumps it: a new, removed or renamed field, a
changed type, or a fix to how a field is derived. Within a version, the output
for a given input and camera config never changes. A consumer reads exactly
one version, because reading two would count every track twice. Consumers
still ignore fields they do not know. This replaces a separate normaliser
version (data model open question 7).

**Ids.** Ids are deterministic, so a replay under the same version gives the
same ids, and consumers drop repeats by id. Ids are never random.

- `record_id`: first 16 hex characters of
  sha256(`track_completed|<schema_version>|<camera_id>|<track_id>`).
- `rejection_id`: first 16 hex characters of
  sha256(`rejection|<schema_version>|<host>|<raw_ref>|<sha256 of the raw line>`),
  where `raw_ref` is `<file>:<line>`, with the file's path inside the raw
  store (see Raw store below), and the raw line is the
  raw-store line without its trailing newline. A rejected message may have no
  parseable camera or track id, so the id is built from where the message came
  from and what it said. The host and the raw-store position are in the hash
  so that identical messages, from one host or several, each give their own
  rejection. Without them the completeness count (data model 5.1) would come
  up short.

`schema_version` is in both hashes for the same reason it will be in
`event_id`: ids never collide across versions.

**Cursor.** A consumer's cursor is a file name and the number of complete
lines read from it, and the consumer keeps it. Resuming skips that many lines.
The cursor is not a byte offset: a regenerated file can keep its size while
its content changes, and an offset would then point into the middle of
another record. If the cursor is behind, the consumer reads a few lines again
and drops them by id. Resuming early is safe; resuming late loses records.
Files are never rewritten, so a file shorter than its cursor is an error, not
something to skip past.

**Sealed hours.** An hour is sealed once a later hour's file exists. Once the
writer has caught up with the raw store, an hour is also sealed when the
computer's clock is more than 10 minutes past the end of that hour, so a quiet
period does not leave it open. Batch jobs such as the baseline builder read
only sealed hours.

The writer never appends to a sealed hour or to an hour before its current
file, and it never opens an hour that starts more than 10 minutes after the
computer's clock. A record that would land in one of those hours goes into
the current hour's file instead. That covers capture stepping the camera's
clock backwards and a camera whose clock runs ahead (its NTP is off). A file
name is therefore the hour the file was opened, not a guarantee about the
`published_at` of every record in it. The normaliser does not look at the
clock; it stays a pure function of its input. Once capture stores when it
received each message (data model open question 2), the check for timestamps
that run ahead can compare against that time and become deterministic.

**One writer.** Exactly one writer runs per camera and version. It holds an
`flock` on a lock file in `<records>/<camera_id>/` (or
`<records>/unknown/<host>/`) for its version while it
runs and exits with an error if the lock is taken. As with ADR 0007, the OS
releases the lock when the process exits or crashes. `flock` is not reliable
across machines, so on a shared volume this also requires one replica per
camera.

**Raw store.** Capture writes every message to

```
<raw>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl
```

The hour is taken from the computer's clock (UTC) when the message arrives,
not from the camera's timestamp. Like the records writer, capture never
appends to an hour before its current file. Files are therefore in arrival
order, and a follower that reads them in name order never misses a message
(data model 5.3). The normaliser reads the raw store, not the connection, so
it takes the host from the path, both for the `camera_id` lookup and for
`rejection_id`. Raw files are never renamed: `raw_ref` is part of
`rejection_id`, so renaming a file would change ids. Recordings are
described by their host and hour instead.

A line that is not JSON is still stored, under `<raw>/<host>/_unparseable/`, and
capture keeps running. The normaliser reads that folder as well as the
`object_track` topic, so such a line becomes an `unparseable_json` rejection
and the completeness count (data model 5.1) includes it.

**Live writer and replay are the same process.** The normaliser follows the
raw store the way `derivation/watch.py` does, polling every 0.1 s, since every
polling step adds to NFR-001's latency. A new version is rolled out like this:
the v2 normaliser starts at the beginning of the raw store, catches up, and
keeps running as the live writer. Then v1 is stopped. Records that both
versions wrote during the overlap are told apart by version folder, and
repeats within v2 are dropped by id. Because v2 never hands over to anything,
no messages are lost in between.

## Consequences

- No database between Ingestion and Derivation. The statistics team can work,
  and tests can run, from files alone, and records can be committed as golden
  test data.
- Fan-out is free. Derivation, the statistics and an evaluation harness read
  the same records at their own pace, each with its own cursor, with no
  coordination between them and nothing to set up when a consumer is added.
- Same kind of storage as the raw store and the watcher's output: append-only
  JSON Lines files, one per hour. The lock file, sealed hours and the
  line-count cursor are new.
- Durability: the writer flushes after every record, and readers leave a
  half-written last line for later, as `derivation/watch.py` and
  `store/load.py` already do. Together with deduplication by id, that gives
  at-least-once delivery across crashes.
- Files are named by the hour of `published_at`, and the writer's clock rules
  can put a record in a later hour's file. Baselines key on the hour a track
  happened, and a track ending at 03:59 can publish at 04:00. A query for one
  hour must therefore also read the next hour's file, once it is sealed, and
  filter on the track's own time.
- Each consumer deduplicates by id itself, within the one version it reads,
  since files cannot enforce a unique key.
- Querying across records, for example counting rejections per camera or
  selecting tracks by hour, means scanning files.
- Ordering needs one writer per camera and version, the same kind of rule as
  ADR 0007's single loader for the event store.
- Retention: the files of the version in use are kept for the duration of the
  project. Revisit if storage becomes a constraint. Consumers read through the
  shared reader and do not assume JSON Lines, but converting sealed hours to
  Parquet would need a new decision, because files are never rewritten and the
  cursor counts lines.
- Correcting the normaliser means a version bump and a replay into a new
  version folder. Old and new records coexist until consumers move to the new
  version. Deleting the old version's folders is then a separate, deliberate
  step.
- A replay can file a record in a different hour than the live writer did,
  because the clock rules depend on when the writer runs. The records and
  their ids are the same; only the file they sit in can differ.
- Every rejection has a `raw_ref`, because `rejection_id` depends on it.
- Raw recordings are no longer renamed, which settles data model open
  question 6. Existing recordings are moved into a host folder once, before
  any records are written from them.
- `raw_store.py` and capture change to arrival-hour files, a host folder
  and storing lines that are not JSON. That change gets its own Ingestion
  issue.

## Alternatives considered

- **A table in the event store.** Gives a unique key on `record_id`, a `seq`
  cursor per consumer and SQL queries over records and rejections. Rejected for
  now: it adds Postgres as a dependency between Ingestion and Derivation and
  a migration per schema version, for a volume files handle easily. Revisit
  when several cameras are added, or following files becomes fragile.
- **A message queue.** Gives fan-out too, but adds a broker to run and does
  not keep a replayable archive by itself.

## Update 2026-10-09

The decision is built: the normaliser (#114), the raw store (#154), the
records writer and reader in `company1.ingestion.records` (#125), the watcher
on records (#172) and the statistical commands on records (#177, #178).

The code settles five points that the text above leaves open or states
differently:

- **A rejection without a `published_at`** is filed under the hour of the
  writer's clock, because it has no camera time to file it under.
- **Sealing by time uses the writer's time, not the reader's.** The writer
  saves `caught_up_at` whenever it has caught up with the raw store, at most
  every 5 seconds, in `v<schema_version>.state.json` next to its lock file.
  An hour is sealed once a later hour's file exists, or once `caught_up_at`
  is more than 10 minutes after the end of the hour. A stopped writer
  therefore never seals an hour by time.
- **The writer does not check hours sealed only by time.** It never appends
  before its current file, but a message that arrives more than 10 minutes
  after its `published_at` can still go into an hour that was sealed by time.
  That needs a camera clock more than 10 minutes behind, which NFR-003 rules
  out (data model 02, section 5.3).
- **The writer's position is a line count per raw file**, kept in the same
  state file. A crash before it is saved appends those records again, and
  consumers drop them by id.
- **The baseline command selects storage hours**, the hours in the file
  names, not track times, and refuses an hour that is not sealed
  (data model 02, section 2.6). It therefore does not read "the next hour's
  file" as the Consequences describe. That consequence applies to a baseline
  keyed on the hour a track happened, which is not built.

`derivation/watch.py` no longer follows the raw store. The Decision mentions
it only to say how the normaliser polls.

## Update 2026-10-14

Decided by the architect for #205; implemented on 2026-10-15.
The three writers share an append-only final-byte check; `read_records()`
logs and skips malformed JSON while retaining physical line numbers.
W-T 42-115 through 42-118 verify the recovery behavior.

A write that stops partway through a line leaves an unfinished last line. A
writer that appends after it joins the next record to it, and a reader then
fails on the joined line every time it starts.

- A writer that finds the last line of an appended file unfinished ends it
  with a newline before it appends. This holds for the raw store, the records
  files and the watcher's hourly event files. It adds one byte and rewrites
  nothing, so the files stay append-only.
- A reader still leaves a half-written last line for later, because the
  writer may still be writing it.
- A reader logs a complete line that is not valid, with its file and line
  number, and skips it. The line still counts in the cursor, so line numbers
  and cursors stay as they are. The loader already does this for hourly event
  files, and the normaliser turns such a line in the raw store into an
  `unparseable_json` rejection.
- Nothing else changes. The records follower and the watcher save their
  position only after writing, so a record whose write was interrupted is
  written again in full on the next start.
