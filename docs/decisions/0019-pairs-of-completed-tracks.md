# 0019. Two-track events pair completed tracks in a window inside each detector

**Status:** Retired, 2026-12-07, when statistical proximity was removed (#1292,
update of that date). Accepted, 2026-11-10; tailgating's parts withdrawn on
2026-11-30, when tailgating moved to frames (update of that date)
**Deciders:** Prithvi Raj A (Architect), with CT2 and CT3 (Melker Kimby)
**Extends:** ADR 0015, ADR 0016, data model 01 (section 4.2)
**Requirements:** FR-124 to FR-131, FR-143, FR-182

## Context

Tailgating (FR-124 to FR-126, a rule) and statistical proximity (FR-127 to
FR-131, statistical) judge two tracks together. FR-124 and FR-127 both ask for
"two completed person tracks from the same camera" with "temporally
overlapping observations". Until now every detector has judged one completed
track at a time: the watcher and the statistical run each follow the records
with a cursor per camera (AD-04, ADR 0015).

A pair needs a second track that may arrive later. Human tracks arrive about
20 s after they end, not in the order in which they ended, and the camera
splits a track after 600 s (ADR 0016, section 4).

CT2 builds the calculations as pure functions that take two completed tracks
(#538 to #545, `company1.statistics.proximity`). Nothing forms pairs in the
running system yet.

## Decision

*Changed on 2026-11-30 (update below): tailgating moves to frames, so only
proximity pairs completed tracks as decided here.*

1. **Pairs are formed inside each detector that needs them.** Tailgating, a
   rule, runs in the watcher, and proximity, which is statistical, runs in
   the statistical run. Both keep reading the records as they do now. One
   shared module, for example `company1/derivation/pairs.py`, holds the
   pairing window, and each process keeps a window of its own. CT2's pure
   functions stay as they are. No process, file format or cursor is added.

2. **The window holds 720 s of tracks per camera.** Its anchor is the
   largest end time among the camera's Human tracks seen so far, so it never
   moves back. The window keeps every completed Human track of the camera
   that ended at most 720 s before the anchor: the 600 s split plus 120 s for
   late and out-of-order arrival. When a Human track arrives, the detector
   takes these steps in order:
   1. It raises the anchor to the track's end, if that is later.
   2. It drops every held track that ended more than 720 s before the
      anchor.
   3. It pairs the new track with each held track of the same camera whose
      time, from start to end, overlaps its own, and evaluates each pair.
   4. It adds the new track to the window.

   Only the tracks' own times are used, never the wall clock, so a replay
   forms the same pairs.

3. **Each pair is evaluated once,** when the later of its two tracks arrives,
   whatever the order. The event id already sorts the two track ids (data
   model 01, section 4.2), so either order gives the same event.

4. **A restart refills the window.** Beside its cursor, the detector saves
   the earliest records position among the tracks it still holds. Tracks
   arrive out of order, so this is not always the position of the track that
   ended first. On start it reads from that position up to the cursor with
   the steps of decision 2 but evaluates nothing, and then continues as
   before. This rebuilds the same window and anchor: every held track lies at
   or after that position, and the track that set the anchor is always held.
   An event already published is dropped by its `event_id`, as now. The saved
   state of the watcher and of the statistical run therefore holds a second
   position.

5. **A split track is a new track.** Pieces are not stitched together, as for
   Long dwell. Two people together for more than 600 s can give one event for
   each pair of pieces. Tailgating takes seconds, so this is rare.

6. **A pair uses the configuration in force when its later track arrives,**
   so a change affects only later tracks (ADR 0016). For tailgating this
   works as for every rule: rule events are not rebuilt, so no history of
   versions is kept. Proximity is part of the statistical run, so the run
   keeps every version of `proximity.json` it has used, with the position of
   the first record it applied to, as it keeps the statistics settings and
   the baselines (ADR 0015, decision 2). A replay from an empty output folder
   then gives the same events and bytes.

7. **A track more than 120 s late is a known limitation.** A track is late
   when it ended more than 120 s before the anchor at its arrival. Its
   partners may then have left the window, and those pairs are never
   evaluated. A track that is not late always finds its partners: each
   partner ended at most 600 s before that track's end, so at most 720 s
   before the anchor, and is still held. A late track goes through the steps
   of decision 2 like any other, with no special case. The detector logs and
   counts late tracks per camera, so the margin can be raised if they occur.
   Lateness is measured in track times, in file order, so a stopped records
   follower or detector that catches up never causes it.

8. **What a pair evaluation uses,** as confirmed with CT2 on
   10 November 2026:
   - Matched timestamps (FR-124) are path points whose timestamps are exactly
     equal in both tracks. CT2's recorded sample matched about half the
     points of an overlap, 20 of 38.
   - A pair with no equal timestamp, or for tailgating none with both
     centres inside the zone, gives no observation: no event, and for
     proximity no baseline sample. CT2's functions return no result then
     (#538, `pair_minimum_distance`).
   - When several distances are equally small, the earliest timestamp is
     used.
   - Proximity's `percentile_rank` is the share of baseline values at or
     below the measured distance, from 0 to 1 (FR-129). Long dwell counts
     equal values as half (data model 02, open question 12). Distances are
     measured values, so equal values are rare and the two agree in practice.
   - A pair is flagged at or below its threshold: tailgating's maximum
     distance (FR-125), and proximity's `percentile` (FR-130).

## Consequences

- An event appears when the later track arrives, about 20 s after the later
  person leaves the view, like every other event.
- Each process holds at most 720 s of Human tracks per camera.
- The second saved position changes the statistical run's saved state, and
  learning depends on the run's replay giving identical bytes. CT3 (Kasper
  Andreasson) checks the window against that.
- CT2 builds the window, its use in the watcher and in the statistical run,
  and proximity's baseline with the existing baseline command and the event
  type `proximity` (FR-182). CT3 reviews the changes to the statistical run
  and to the baseline command, which it maintains.
- Proximity's and tailgating's configuration files and routes are in ADR 0016,
  update of 2026-11-10. Proximity baselines are not listed in
  `GET /cameras/{camera_id}/baselines` this sprint.
- AD-04 in the Architecture Notebook points to this decision.

## Alternatives considered

- **A separate pairing stage** that writes pair records for the detectors to
  read. It adds a process, a file format and a cursor, for the same result.
- **A fixed wait on the wall clock** before a track is evaluated. The result
  would depend on when the detector runs, so a replay or a catch-up after a
  stop could form different pairs.
- **Pairs from frames** (ADR 0018). Both people of a frame share one frame
  time, so every timestamp matches, and an event could appear within about
  1 s. The frame buffer is not built yet, and FR-124 and FR-127 ask for
  completed tracks. Moving tailgating to frames is a question for sprint 4
  planning: it changes FR-124 and FR-127 and the events' track ids, not their
  other fields.

## Update 2026-11-16

*Withdrawn on 2026-11-30 (update below): tailgating moves to frames.
Proximity's lines stand.*

Decided by the architect on 16 November 2026, on CT2's draft sprint 4
requirements. They revise FR-122, FR-124 to FR-126, FR-132, FR-133 and FR-136,
which are on GitLab with their sprint 3 text of 8 November 2026, and their
revised texts replace those when they reach GitLab. Tailgating changes from two people close
together in a zone to a passage from source cells (A) to destination cells
(B). It stays on completed tracks. Proximity does not change.

- **A track's passage.** A camera has one set of source cells (A) and one set
  of destination cells (B) (draft FR-122). A track's passage time is the
  earliest time its box centre is in B after it has been in A (draft FR-124).
- **The pair test.** For tailgating, step 3 of decision 2 changes. The
  arriving track is paired with each held track of the same camera whose
  passage is at least `min_delta` and at most `max_delta` before or after its
  own. The later passage is the follower. The tracks do not have to overlap.
  Proximity keeps the overlap test.
- **One event per follower passage.** The event names the follower in
  `object_track_id`, with `attributes.leader_track_id` and
  `attributes.time_difference_s`, and its `event_time` and `bounding_box` are
  the follower's at its passage (ADR 0022). The event id therefore depends on
  the follower and its passage, so a second leader within the limits gives the
  same id and is dropped. When tracks arrive out of order, the leader named is
  the first one found, which may not be the immediately preceding passage.
  Draft FR-125's "immediately preceding passage" would need every passage to
  wait until the window is 720 s past it, and the event would then come about
  12 minutes late. CT2 (Ture) confirmed on 16 November 2026 that FR-125
  becomes: any earlier passage by a different track on the same camera
  qualifies when the time difference is above 0 and within `min_delta` and
  `max_delta`, both included, with one event per follower passage even if
  several leaders qualify. `min_delta` may be 0. Two passages at exactly the
  same time are never paired, because neither is the follower.
- **Which leader is named.** The latest earlier passage known when the event
  is published. A closer leader that arrives later does not change the
  published event. The lab computer and staging can therefore name different
  leaders for the same event id. This is a known limitation. CT2 also confirmed the
  event fields of FR-126.
- **How long tailgating holds a track.** Tailgating holds tracks for 720 s
  plus `max_delta`. A leader whose track ended right after its passage is then
  still held when a follower arrives that stayed in view for up to 600 s after
  its own passage. Proximity keeps 720 s.
- **Decision 3** no longer applies to tailgating: its ids are not sorted.
  **Decision 8** applies to proximity only.
- **Pairs from frames** (last alternative): sprint 4 keeps tailgating on
  completed tracks, because the draft FR-124 asks for them.
- **Built since 10 November 2026:** the window in the watcher and the
  statistical run (#589 to #592) and the frame buffer (#595 to #600). The
  context's "Nothing forms pairs in the running system yet" and the last
  alternative's "The frame buffer is not built yet" describe the time of the
  decision.
- CT2 builds the change in `derivation/pairs.py` and the watcher. The new
  configuration keys, and what happens to tailgating files saved before them,
  are in ADR 0016, update of 2026-11-16.

## Update 2026-11-16, requirements on GitLab

Recorded for #828. CT2's revised FR-122, FR-124 to FR-126, FR-132, FR-133 and
FR-136 replaced their sprint 3 texts on GitLab on 16 November 2026. FR-285 is
new: a tailgating configuration saved before A, B, `min_delta` and `max_delta`
existed counts as unconfigured.

## Update 2026-11-30, tailgating moves to frames

Decided by the architect on 30 November 2026 with CT2 (Ture Franzén) and the
product manager (Lilly Eriksson) (ADR 0021, update of 2026-11-30). Tailgating
finds each person's passage on frames and decides its event at the follower's
passage, in the frame rules process. This ADR then applies to proximity only.

- **Withdrawn for tailgating:** decision 1's "Tailgating, a rule, runs in the
  watcher", what decisions 2 to 8 say about tailgating, and the update of
  2026-11-16, with its known limitation on which leader is named.
- **Pairs from frames**, the last alternative, is chosen for tailgating. Its
  events name frame tracks, with the same other fields, as that alternative
  said.
- **Proximity is unchanged.** `PairingWindow` stays in the statistical run.
  CT2 removes `TailgatingWindow` and the watcher's window with the change.

## Update 2026-12-07, retired

Statistical proximity was removed in #1292 (CT2), because its user story,
US-021, was retired. FR-127 to FR-131, FR-135, FR-137 and FR-182 were archived
on GitLab the same day. Tailgating has run on frames since 2026-11-30, so
nothing pairs completed tracks any more, and this decision is retired.

- **Removed:** `derivation/pairs.py` with `PairingWindow`,
  `statistics/proximity.py`, the baseline command's `--event-type proximity`,
  which built the proximity baseline, the `proximity` configuration type with
  `config/defaults/proximity.json`, and Admin's proximity settings and chart.
- **Kept:** the proximity events already published stay in
  `proximity.statistical.jsonl` and in the event store, and the UI still shows
  them. Saved `proximity.json` files and proximity baselines stay on disk,
  unread.
- **Routes:** `/cameras/{camera_id}/rules/proximity` answers 404
  `unknown_rule_type`, and the proximity baseline chart answers 404
  `unknown_feature`.
- **State:** the statistical run ignores the proximity ids of an older
  history, and leaves an older state's `window_from` out when it saves the
  state again.
- **`related_track_id`** stays in the event store and in `event_id` for the
  events already stored; no detector writes it now.
