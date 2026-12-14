# 0015. The statistical run keeps what it has published

**Status:** Accepted, 2026-10-12; decision 3 revised the same day, so that no record waits for a rebuild; decision 8 replaced on 2026-11-08
**Deciders:** Prithvi Raj A (Architect), on the proposals in CT3's sprint 2
notes of 12 October 2026
**Requirements:** FR-048, FR-069, FR-070, FR-075, FR-076, FR-077, FR-094, NFR-001

## Context

Each start of the statistical run rebuilds its event file from all the
camera's records, with the settings and the baseline it was started with
(data model 02, section 2.8). An event's id contains its `config_version` and
its baseline id (data model 01, section 9.3). After any change of settings or
baseline, a rebuild therefore gives every past flagged track a new id. The
loader stores those as new rows, and they reach the operator as new
notifications.

That was acceptable while settings and baselines changed only by hand.
Sprint 2 makes both change during normal operation: settings are saved from
the UI and take effect without a restart (ADR 0014), and learning rebuilds
the baselines from the camera's own tracks (CT3's draft of 12 October 2026,
since deferred to the next sprint).

## Decision

1. **A published line never changes.** When a baseline is rebuilt, the
   settings change or the run restarts, the run keeps every line already in
   its event files as it is. It does not score past tracks again, and it
   continues from a saved cursor.
2. **Settings and baselines are kept by id, with the record they began at.**
   Every version of a camera's settings and every baseline the run has used
   stays stored under its id, under `BASELINE_DIR`. With each one the run
   stores the position of the first record it was applied to: the records
   file name and line count of ADR 0009. A change of settings or baseline
   therefore happens at a record, never at a clock time. A run from an empty
   output folder applies each stored version from its stored record, and so
   produces the same bytes again from the same records and the same history.
3. **Baselines live under `BASELINE_DIR`.** A baseline is a file with a
   manifest next to it, as today. A rebuild gives a new baseline id and a new
   manifest and never replaces an earlier baseline. The record that brings
   the record time to the next full interval starts the rebuild (decision 6).
   The rebuild does not hold up scoring. That record, and every record
   received while the rebuild runs, is scored with the baseline in use. The
   rebuilt baseline applies from the first record the run reads after the
   rebuild has finished, and the run stores that record's position with it
   (decision 2).
4. **A learned baseline keeps its tracks' events.** The run skips the records
   named in the manifest of a baseline built from a dataset (data model 02,
   section 2.8). For a learned baseline the manifest is for checks only, so a
   track that went into it keeps the events it already has.
5. **Learning history is the records.** A learned baseline is rebuilt from the
   camera's `track_completed` records of the learning window, and each
   track's duration and direction are computed again. No store of feature
   rows is kept. The records files are kept for at least the learning window
   plus one day.
6. **Periodic work follows record time.** The update interval and the settling
   delay of learning are measured on the `end_time` of the tracks received,
   not on the computer's clock. A rebuild happens when the records reach the
   next full interval.
7. **No line is dropped in sprint 2.** The event file repeats every past
   line. Under data model 01, section 9.5, a line that is missing from a new
   version of the file withdraws its event, so removing old lines would mark
   valid events as withdrawn. Expiry of old lines needs a rule of its own
   before anything is removed, and that rule belongs to the withdrawals work
   (#190).
8. **Learning reads rule violations from the event files.** A learned
   baseline leaves out a track that has a statistical event or a rule
   violation. The run knows its own events from the lines it has published.
   It takes the rule violations from the rule detectors' files in the same
   `micro_event` folder: `<event_type>.rule.jsonl` and, until the cutover of
   data model 01, section 9.8, the watcher's hourly files. A track is left
   out when a line there carries its `object_track_id`. The run does not ask
   the Query API or the event store. A detector may read another detector's
   event files, and never writes them. The rule results of a track are taken
   as complete once the settling delay has passed.

   *Replaced on 2026-11-08 (update below): learning uses every scored track,
   and there is no settling delay.*

The run publishes `long_dwell.statistical.jsonl` beside
`wrong_direction.statistical.jsonl`, under the same rules (data model 01,
section 9.4).

## Consequences

- Goal 4 of the Architecture Notebook holds in a wider form. The event file is
  no longer a function of the records and the current settings. It is a
  function of the records, the history of settings and the history of
  baselines, and all three are stored.
- A settings change or a baseline rebuild no longer changes the id of a stored
  statistical event. The clip transfer of data model 01, section 9.6, is then
  not needed for statistical events. It stays for a detector that regenerates
  its file.
- The run keeps more state. Its cursor is a file next to the output. The
  settings and baselines by id, with the record each began at, are files
  under `BASELINE_DIR`, so they survive an emptied output folder. The
  deployment needs no new store.
- The statistical run still needs no database and no Query API. Its inputs
  are the records, its settings, its baselines and the rule detectors' event
  files. A replay therefore runs the rule detectors first and the statistical
  run after them.
- CT3's first proposal of a Query API route that returns the rule violations
  of a camera and interval is not needed for learning, and no such route is
  added. CT3 withdrew it on 12 October 2026.
- No record waits for a rebuild. The notification budget of one second
  (Architecture Notebook, AD-13; NFR-001) therefore also holds while a
  baseline is rebuilt, for every event type and detector. How long a rebuild
  takes decides only how soon its baseline is used.
- Which record a rebuilt baseline starts at depends on how long the rebuild
  took. The position is stored (decision 2), so a run with the stored history
  starts each baseline at the same record. A run without that history can
  start one at another record.
- The first version of this record said only that a rebuild has to stay
  inside "the latency bound". CT3 read that as a 5-second limit in its drafts
  and asked a rebuild to finish within 3 seconds. Neither limit went onto
  GitLab. No track waits now, so a rebuild only has to finish before the next
  one is due.
- Timing by record time makes a replay rebuild its baselines at the same
  records as the live run did, whatever the speed of the replay.
- The records follower must not remove records files younger than the
  learning window plus one day. Nothing removes records files today.
- The event file grows by one line per flagged track and is never shortened in
  sprint 2. With one camera this is small. It is to be revisited with #190.
- Until this is built, each start still rebuilds the file from the records.
- CT3 deferred learning to the next sprint (CT3's interface notes of
  12 October 2026). Decisions 4, 5, 6 and 8, and the timing of a rebuild in
  decision 3, apply once it is built. The rest applies in sprint 2.

## Alternatives considered

- **Keep rebuilding from all records with the current settings.** Rejected:
  every save from the UI and every learned baseline would give past events
  new ids and notify the operator again.
- **Rebuild, and let withdrawals and clip transfer tidy up (#190, #191).**
  Rejected: the operator would see past events replaced after every change,
  and the store would no longer show what was flagged at the time.
- **Time learning by the computer's clock.** Rejected: a replay would rebuild
  at other records than the live run and give other results.
- **Get the rule violations from the Query API** (CT3's first proposal,
  withdrawn since). Rejected: the run would depend on the API and the
  database, which no detector does today, and a replay would get whatever the
  database holds at that moment instead of what the rule detectors compute
  from the records.
- **Let the record that starts a rebuild wait for it** (the first version of
  decision 3). Rejected on 12 October 2026: that track, and the ones behind
  it, would reach the operator later than the one second of NFR-001.
- **Drop event-file lines older than the learning window plus one day.**
  Deferred, not rejected: it needs the loader to tell an expired line from a
  withdrawn one (#190).

## Update 2026-10-14

**Several cameras** (Architecture Notebook, AD-19, #322). Decided by the
architect for FR-048. One run handles every camera in `CAMERA_CONFIG`, and
the decisions above hold per camera:

- Each camera's settings history and baselines are kept in
  `<BASELINE_DIR>/<camera_id>/`, and the run keeps a cursor and a history
  per camera (decisions 1 to 3).
- A baseline built by hand becomes current at the first record the run reads
  after it appears, and the run stores that position (decision 2).
- A camera without a usable baseline gets no statistical events. The run still
  reads that camera's records and moves its cursor on, so those tracks are not
  scored later (decision 1).
- Decision 8: an event file holds the events of every camera, so a track is
  left out only when a rule line has the same `camera_id` and
  `object_track_id`.

**Rule detectors.** ADR 0016 decides for the rule detectors what decision 1
decides here: a published rule event is never withdrawn.

## Update 2026-11-08

**Learning uses every scored track** (FR-070). Decided by the architect on
CT3's proposal of 8 November 2026, for learning in sprint 3 (US-014).
Decision 8 is replaced by:

8. **Learning uses every scored track.** A learned baseline is rebuilt from
   every track the detector scores whose `end_time` lies in the learning
   window, whether or not it produced an event. A scored track is a completed
   `Human` track with at least two path positions. For the direction baseline
   its first and last positions must also lie at least `d_min` apart (data
   model 02, sections 2.2 and 2.9). The run reads no other detector's event
   files.

Leaving flagged tracks out moves a baseline away from what the camera sees:

- **Long dwell.** Each rebuild leaves out the stays above the cut, so the next
  cut is lower. With a `dwell_percentile` of 0.98, and a window filled with
  tracks scored against the previous baseline, the cut after ten rebuilds lies
  at about the 82nd percentile of the real stays (0.98^10 ≈ 0.82). Ever more
  ordinary stays are then flagged.
- **Direction.** A direction below `alpha` is always flagged, so its tracks
  never enter the baseline and its share never grows. A route that people
  start to use for good stays flagged.

What changes with it:

- Decision 6 has no settling delay any more. Only the update interval is
  measured in record time, and `learning_settling_minutes` leaves the settings
  (ADR 0014, update of 2026-11-08).
- The statistical run's inputs are the records, its settings and its
  baselines. It no longer reads the rule detectors' event files, so a replay
  needs no order between the rule detectors and the statistical run. The
  consequence that a replay runs the rule detectors first lapses, and so does
  the point on decision 8 in the update of 2026-10-14.
- No requirement asks for a settling delay: FR-071 is withdrawn and FR-082 is
  archived.

The trade-off is accepted: behaviour that repeats within the learning window
becomes normal and is no longer flagged, a repeated threat included. The
safeguards are:

- Learning is switched on per camera with `learning_enabled`, which is off by
  default. While it is off, the camera's baselines do not change (FR-075), so
  an admin leaves it off for a camera whose baseline must stay fixed.
- An evaluation scores against a frozen snapshot of the baselines (FR-077).
- The help text of `learning_enabled` on the settings screen names the
  trade-off (data model 02, section 2.9).
- The rules still flag their tracks, whatever the baselines have learned.

Decisions 4, 5 and 6 and the new decision 8 apply once CT3 has built
learning.

## Update 2026-11-16

Recorded for #723. Learning, which the context calls "since deferred to the
next sprint", is built: the statistical run rebuilds its baselines from the
tracks it has scored (#528 to #530, Architecture Notebook AD-18). Decisions 4,
5, 6 and 8, which applied "once CT3 has built learning", therefore apply now.
