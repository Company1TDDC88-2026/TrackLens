# 0021. A statistical detector learns from what one sample is

**Status:** Accepted, 2026-11-16, after CT1 (Gustav Kölerud's conditions and
Johan Larsson's runtime review), CT2 and CT5 confirmed it. CT4's hybrid was
agreed on 15 November 2026. Proposed on 16 November 2026.
**Deciders:** Prithvi Raj A (Architect). Consulted: CT2, CT3 (Melker Kimby),
CT4 (Victor Kallenberg), CT5 (Hanna Hennung), and CT1 (Johan Larsson) for the
frame rules process
**Extends:** ADR 0018 (decisions 4 and 6), ADR 0015, ADR 0016
**Requirements:** FR-140, SC-011, and the draft sprint 4 requirements of
16 November 2026 in the internal requirements list: Gathering (CT4, FR-218 to
FR-248), Overcrowding (CT2, FR-252 to FR-260), and CT5's FR-185 to FR-217,
FR-250 and FR-251: High speed (FR-185 to FR-195, FR-250, FR-251), Camera
obstruction (FR-196 to FR-207), their configuration (FR-208 to FR-211) and
their review in the UI (FR-212 to FR-217). Their numbers may change before
they reach GitLab.

## Context

ADR 0018, decision 6, ends: "Wrong way, tailgating, proximity and every
statistical detector retain completed-track inputs." The Architecture Notebook
says the same for sprint 3: "Wrong way, tailgating and every statistical
detector stay on completed tracks." On 13 November 2026 the architect answered
CT1's frame briefing: rules move to frames first, existing detectors move one
at a time after a parity recording, and new statistical types such as high
speed start on tracks. CT1's review the same day (Gustav Kölerud) agreed, added
that the rules need the parity numbers too, because a frame track can split
mid-pass, and asked this ADR to say that starting high speed on tracks means
building it twice.

The sprint 4 drafts bring four statistical detectors, and three of them ask for
frames:

- **Gathering** (CT4): an alert while the group is still there. On
  15 November 2026 the architect accepted a hybrid that Lilly proposed for
  the product and CT3 (Melker Kimby) passed on: a baseline from completed
  tracks, live detection on frames, behind a check.
- **Overcrowding** (CT2): the number of people in one frame every 10 s,
  against a baseline per camera and local hour.
- **Camera obstruction** (CT5): no activity for some windows in a row while
  the camera still delivers, against a baseline of activity per window.
- **High speed** (CT5): a rule and a statistical detector, both live in CT5's
  draft.

Facts that decide where each one learns:

- A frame track is a piece of a completed track. The camera merges pieces into
  one track and lists them in `parts[]`, kept as `frame_track_ids` (data model
  01, section 3.1). A feature measured on frame tracks can therefore differ
  from the same feature on completed tracks.
- Frames are kept for at most 600 s (FR-140, SC-011), and tests may use only
  synthetic frames (R3, #467). The raw store keeps every completed track and
  replays it (AD-02).
- The camera sends frames 10 times a second while anything is in view, and
  one empty message every 2 s otherwise (data model 01, section 3.2). The track
  topic is silent when nobody walks past (ADR 0018, decision 8).
- A completed track arrives about 20 s after it ends, and the pairing window
  waits up to 720 s for the tracks around a moment (ADR 0019).
- After #711, staging uses about 3.06 GiB plus 0.75 GiB of its 4 GiB memory
  quota.

## Decision

1. **What a statistical detector learns from depends on what one sample is.**
   - **A sample that is one track or one group** (Gathering, High speed):
     learn from completed tracks. Such samples are few per hour, the raw store
     already holds their history, so the baseline is ready from the start, it
     can be rebuilt after a settings change (ADR 0015), and it can be tested
     on recorded tracks.
   - **A sample taken on a clock from what the camera sees now**
     (Overcrowding every 10 s, Camera obstruction every window): learn from
     frames. A camera gives many such samples per hour, so the baseline fills
     within hours. Completed tracks give the sample only about 12 minutes
     later, and obstruction needs the empty frames that show the camera is
     still delivering.
   - A detector detects on the input it learns from, except under decision 2.

2. **Live detection with a baseline from tracks needs a check of its own.**
   *Withdrawn on 2026-11-26 (update of that date): Gathering learns and
   detects on frames only.*
   This is Gathering's hybrid, as agreed on 15 November 2026. The baseline is
   built from completed tracks. During the sprint a second baseline is learned
   from frames, for the same cameras and hours, and the two thresholds at the
   configured percentile are compared per hour. Group sizes are whole numbers,
   so the check is whether they are equal. If they are, Gathering detects live
   on frames, once a group has stayed for a minimum time. If not, it detects on
   completed tracks this sprint, about 12 minutes after the moment. No offset
   is added to make them match.

   The check is per camera and hour, and only one path publishes for each:
   - **The track path runs in the statistical run.** It judges groups of
     completed tracks with the pairing window (ADR 0019), keeps the track
     baseline under `<BASELINE_DIR>/<camera_id>/gathering/`, compares the two
     thresholds, and records each result in that baseline's manifest.
   - **The frame path runs in the frame rules process.** It judges a group
     against its own frame baseline. From the statistical run it reads only
     the check results. The statistical run reads the copy of the frame
     baseline. These are the only channels between the two paths.
   - **A result applies from the next local hour.** Each result records the
     hour it applies from, and both paths use the result in force for the hour
     of a group's moment. A gathering at 10:55 that the track path judges at
     11:07 therefore uses hour 10's result, the same one the frame path used,
     so one hour never has two paths publishing.
   - **Until a camera and hour have a result, the track path publishes.** That
     includes the time before the frame baseline has enough samples. If the
     check never passes, Gathering stays on completed tracks, about 12 minutes
     after the moment.
   - For an hour that passes, the track path still judges groups and adds them
     to the track baseline, but publishes nothing. Otherwise one gathering
     would give two events with different ids, because a frame event names
     frame tracks and a track event names completed tracks. A change to what a group is (`r_gather`, `t_confirm`,
   `n_min_group`) rebuilds the track baseline from the records, as the
   statistical run does for its other baselines (ADR 0015). It also restarts
   the frame baseline from empty (decision 6), so live detection waits for
   the check again.

3. **Sprint 4, per detector:**

   | Detector | Learns from | Detects on | The event appears |
   |---|---|---|---|
   | Gathering (CT4) | Completed tracks | Frames, behind decision 2's check | While the group is there, or about 12 min later |
   | Overcrowding (CT2) | Frames | Frames | At the second high interval in a row |
   | Camera obstruction (CT5) | Frames | Frames | After the configured number of empty windows |
   | High speed, statistical (CT5) | Completed tracks | Completed tracks | About 20 s after the track ends |
   | High speed, rule (CT5) | (no baseline) | Frames | After the confirmation time |

   High speed's statistical sample is one per completed track: the highest
   speed the track held for the confirmation time, computed by the same
   function that the rule uses on frames (CT5's draft FR-250, not yet a
   requirement). It moves to frames only
   after a check like decision 2's. The rule gives the live alert meanwhile.

   CT5 (Hanna Hennung) confirmed this on 16 November 2026: FR-187 keeps the
   Statistical Baseline Builder, FR-188 evaluates completed tracks, the High
   speed rule stays on frames, and FR-198's component becomes the Camera
   Obstruction Detector, since obstruction learns from frame windows.

4. **The frame rules process runs the new frame-based detectors.**
   `python -m company1.derivation.frame_rules` runs every frame-based detector
   that sprint 4 adds: vehicle exit and entry (CT3), the High speed rule,
   Overcrowding, Camera obstruction and Gathering's live part. Each has its own
   cursor and state file, and an error in one is logged without stopping the
   others, as for Forbidden zone and Long dwell today (ADR 0018, update of
   2026-11-16). Each team keeps its detection logic in a module of its own,
   and the process only calls it. Man down keeps its own process.

   The process reads frames, keeps each detector's cursor and saves its state
   atomically. Each detector owns everything else:
   - it builds its own events with `event_id`, including `class_type`,
     `detector`, `bounding_box` and `anomaly` (ADR 0022);
   - its events go to `<type>.<detector>.jsonl`: the publisher takes the file
     from the event's `detector`, and existing callers keep `.rule.jsonl`;
   - it decides when it may fire again. The process only drops an event id
     that is already published. The once-per-frame-track suppression of
     Forbidden zone and Long dwell (FR-111, FR-112) stays with those two rules.

   The process's memory is measured on the lab computer with every detector
   running before it goes to staging. If it needs more than the 256Mi limit of
   #711, the limit is raised within the quota, which has about 0.19 GiB left
   after #711.

   This changes ADR 0018, decision 4, which gives each frame runtime its own
   process and container. The cost is accepted: a crash of the process stops
   every frame detector in it until it restarts, while Man down keeps running.
   Because each detector has its own cursor and state file, a reset or an
   error in one never clears another.

5. **Delivery health and windows.** For a detector that has to tell "nobody
   there" from "no data":
   - A window is healthy when no two frames in it are more than 5 s apart and
     the reader reports no gap. The 5 s is capture's `frame_timeout` (ADR 0018,
     decision 8). An unhealthy window counts neither in the baseline nor in
     detection.
   - A gap means "no data", never "empty". That holds for a gap in the
     camera's stream (28 s and 39 s gaps occur in a running stream) and for a
     gap in the upload to staging, where frames that arrive too late to be
     kept are refused (ADR 0020, decision 4). Camera obstruction never scores a
     window with a gap.
   - Windows are fixed on `frame_time`. A window closes when the first frame
     after its end arrives, never by the computer's clock. A catch-up after a
     stop or an upload outage therefore gives the same result as live, as long
     as the frames are still in the buffer with no gap. A gap, including
     frames refused as expired after an upload outage (ADR 0020, decision 4),
     is a reset (decision 7), and the result can then differ from live.

6. **Baselines learned from frames.**
   - Their keys are the camera, the class where the detector has one, and the
     local hour of `frame_time` in the detector's `timezone` setting, as for
     proximity and statistics (ADR 0016, update of 2026-11-10).
   - A baseline holds aggregates only, such as counts per value, never frames
     or copies of them, and never samples with their times (SC-011, FR-140).
   - It is kept in the detector's state file under `DERIVED_DIR` (decision 7).
     A copy for readers, such as the UI's baseline status, is written under
     `<BASELINE_DIR>/<camera_id>/<type>/`, and the detector never reads its
     own copy back. Gathering's track path reads the frame copy for the check
     (decision 2). On staging both are on the `data` volume, never on the `frames`
     emptyDir, which is emptied when the pod is replaced.
   - It cannot be rebuilt, because the frames are gone after 600 s, and the
     statistical run's learning (`statistics/learning.py`) does not apply to
     it. A lost baseline, or a change to what a sample is (the interval, the
     window length, the speed definition), starts learning again from empty
     with a new `baseline_id`. A change to the percentile or the minimum count
     reuses it.
   - Until a camera and hour have the minimum number of samples, the detector
     publishes no events for them and reports the baseline as not ready
     (CT2's draft FR-256, CT5's draft FR-201).
   - The lab computer and staging each learn their own (ADR 0020).

7. **One atomic commit per step, and a reset clears detection state only.**
   A detector that learns from frames keeps one state file, replaced
   atomically (temporary file, fsync, rename). The file holds:
   - its baseline and the frame position the baseline includes;
   - its detection state, such as an active gathering, high counts in a row,
     a suppression or a pending window;
   - the events it has decided and not yet published, each with the
     `baseline_id` it used.

   A crash therefore never splits the baseline from its position or from its
   events. After a restart the process may read frames again from the last
   reset (ADR 0018, decision 6). A frame at or before the learned position is
   never learned again, and pending events are published as they were
   decided, so a newer baseline cannot change their ids. A reset (a new
   configuration version, a step back in `frame_time`, missing frames) clears
   detection state only, never the baseline, the learned position or pending
   events. Anything missed while the detector was stopped is not found later.
   Forbidden zone and Long dwell learn nothing and keep their recovery as
   built.

## Consequences

- Two decisions of ADR 0018 change. Decision 4: the new frame detectors share
  the frame rules process (decision 4 above). Decision 6: Overcrowding and
  Camera obstruction are an exception to "every statistical detector retain
  completed-track inputs".
- Detectors that learn from frames need the recovery of decision 7, which
  the existing frame rules do not. CT1 builds it once, in the runtime, for all
  three.
- The frame rules process becomes the shared runtime for frame detectors, and
  four teams add to it. Johan Larsson (CT1) reviews changes to the runtime.
  Keeping each team's logic in its own module limits merge conflicts.
- Staging gets no container for these detectors beyond #711's `frame-rules`.
  Its 256Mi memory limit is checked when the detectors are added.
- A baseline learned from frames starts empty wherever it runs. With the draft
  values, Overcrowding (30 samples, one per 10 s) has one after 5 minutes of
  each hour, and obstruction (30 windows of 60 s) after 30 minutes.
- Frame detectors are tested with synthetic frames only (R3). Gathering's
  baseline and High speed's statistical detector can be tested on recorded
  tracks.
- No existing detector moves to frames here. Moving Wrong way, tailgating or
  the existing statistical detectors still waits for CT1's parity recording:
  frame tracks per completed track, their lengths, the 2 s gap resets, and the
  time capture received each frame. The split rate is the acceptance number
  for the rules as well.
  *Changed on 2026-11-30 (update below): Tailgating moves to frames, on
  CT1's split counts of 24 November 2026.*
- High speed is built twice if its statistical detector moves to frames: on
  completed tracks now, and on frames later. The shared speed function in
  CT5's draft FR-250 keeps the second build small.
- High speed's statistical event names the completed track, and its rule
  event names the frame track, as for rules and statistics today
  (Architecture Notebook, open decision 19).
- Who each event names, and which fields it uses, is ADR 0022. Each team
  writes its event's rows in data model 01, and its baseline in data model 02,
  in its code MR.

## Alternatives considered

- **Every new statistical type starts on completed tracks,** as ADR 0018 says
  today and as agreed with CT1 on 13 November 2026. Overcrowding would get its sample about 12 minutes late,
  and obstruction not at all, since the track topic is silent both when nobody
  is there and when the camera has stopped.
- **Every statistical detector learns from frames.** Gathering and High speed
  have few samples per hour. A baseline per camera, class and hour would take
  days to fill, could not be rebuilt after a settings change, and could not be
  tested on recordings.
- **High speed's statistical detector live on frames now,** as in CT5's draft.
  It needs the same check as Gathering, while the rule already gives a live
  alert. It can follow after a check.
- **A process per detector,** as ADR 0018, decision 4, first said. Five more
  containers do not fit staging's memory quota. One process is also enough
  for the load: ADR 0018, decision 4, records that one process parses about
  190,000 busy frame messages a second, while a camera sends 10 a second.

## Update 2026-11-16, requirements on GitLab

Recorded for #828. The requirements this ADR cites as drafts went onto
GitLab on 16 November 2026 under the same numbers, together with these:

- **Gathering:** FR-282 (409 on a stale save), FR-283 (in an hour that passes
  the check, the track path learns but publishes nothing) and FR-284 (a change
  to `r_gather`, `t_confirm` or `n_min_group` rebuilds the track baseline and
  restarts the frame baseline). FR-224 and FR-283 use the result in force for
  the hour of the group's moment, as decision 2 says.
- **Overcrowding:** FR-286 restores the high intervals in a row and the active
  event after a restart (decision 7).
- **Baseline status:** FR-084 shows the number of samples in each baseline, so
  it covers baselines learned from frames as well.

**What a restart costs Gathering's FR-221.** CT4 asked on 16 November 2026. A
plain restart costs nothing: the process reads the frames again from the
camera's last reset, as far back as the buffer reaches (ADR 0018, decision 6),
so the members' first observations are rebuilt. Only a reset (a new
configuration version, a step back in `frame_time`, frames deleted before they
were read) or a stop longer than the 600 s buffer loses them. A group that
formed before that and is confirmed after it is then not reported. How often
this happens on the lab computer is not measured yet. CT1 has been asked to
log every start and reset per camera with its cause, so CT4 can count it
during the sprint.

## Update 2026-11-16, the runtime contract

Decided by the architect on 16 November 2026, after Johan Larsson's (CT1)
review of the runtime, so that every team implements decisions 2 and 4 to 7
the same way. Where this section and the decisions above differ, this section
applies.

1. **Restart.** Every detector that sprint 4 adds to the frame rules process
   restores its last committed state (decision 7) and resumes reading after
   its committed cursor. It first publishes its saved pending events
   unchanged, then reads new frames. It does not read frames again from the
   last reset, so a restart can neither count a confirmation window twice nor
   decide an event again against a newer baseline. Forbidden zone and Long
   dwell keep their recovery as built, reading again from the last reset
   (ADR 0018, decision 6). What a stopped detector loses is only frames that
   expired: frames still in the buffer are processed after a restart. This
   also corrects the restart paragraph of the update above. A plain restart
   costs Gathering nothing, because its committed state, including the first
   observations, is restored, not because frames are read again.
2. **Delivery health across window boundaries.** Continuity is measured over
   the whole stream, not only inside a window. The time from the last frame
   before a window to its first frame, and from its last frame to the first
   frame after it, counts like any gap inside it. Any stretch of more than 5 s
   without a frame is "no data", and every window it touches is unhealthy. A
   frame that the normaliser rejects counts as no frame. A step back in
   `frame_time` is a reset: it clears pending windows and the count of windows
   in a row. The reader delivers every frame, including those with no
   detections (`detections: []`), so an empty window can be healthy.
3. **How a detector registers.** The frame rules process finds its detectors
   in one package, named by CT1, without a list that every team edits.
   - Each module there declares its name, a factory and the event files it
     owns. The process refuses a detector whose name or event file is already
     taken.
   - Each detector provides: read its configuration, process one complete
     frame, reset a camera, and save and restore its state.
   - A detector that fails to import or to restore its state is disabled
     alone, with an error in the log, while the others keep running.
   - The exact signatures are in CT1's implementation issue.
4. **Gathering's publishing handover.**
   - Each check result for a camera and hour of day is written to the track
     baseline's manifest with the start of the local hour from which it
     applies, and is never changed afterwards.
   - A group uses the latest result that applies at its moment. Both paths
     read the same history, also after a restart and while they process
     delayed frames or tracks. A later check therefore cannot change the
     path of a moment that one path has already published.
   - Each path writes its own event file, so no file has two writers. The
     statistical run writes `gathering.statistical.jsonl`, and the frame rules
     process writes `gathering_frames.statistical.jsonl`. Both carry
     `event_type` `gathering`, and the loader accepts any
     `<name>.statistical.jsonl`.
5. **Baseline compatibility.** A change of `timezone`, or of how classes are
   grouped, also starts a new baseline with a new `baseline_id`, because the
   hourly aggregates cannot be moved to other hours or classes.
6. **Tests and memory.** CT1's issues include three checks:
   - today's Forbidden zone and Long dwell state files load unchanged;
   - failure-injection tests stop the process between writing the state,
     publishing and moving the cursor;
   - the memory measurement of decision 4 includes catching up a backlog and
     a long event history, not only the start.

## Update 2026-11-19, bag handover (CT3)

CT3's second sprint 4 event changed from car prowling, which the camera
cannot support, to bag handover: a person with a bag meets a person without
one, they separate, and the bag is then reported on the second person and no
longer on the first. CT3 (Melker Kimby) sent its draft requirements and three
questions on 18 November 2026, and they were agreed on 19 November 2026. The
requirements are not on GitLab yet.

- **A rule in the frame rules process.** Decision 4's list gains bag
  handover, with no baseline. Its events go to `bag_handover.rule.jsonl` with
  `event_type` `bag_handover` and `detector` `rule`. They name the receiver in
  `object_track_id`, and keep the giver in `attributes.giver_track_id` and the
  meeting time in `attributes.meeting_time` (ADR 0022, decision 3).
- **A defaults file only.** Its settings are in
  `config/defaults/bag_handover.json`, checked with `checked_rule`, with no
  saved rule, API route or UI, as for vehicle exit and entry (ADR 0016).
  *Changed on 2026-11-23 (ADR 0016, update of 2026-11-23): `enabled` is
  saved per camera, off by default (FR-364). The other settings stay in the
  defaults file.*
- **The frame record keeps `carries_bag`.** Each frame detection gets the
  camera's `carries_bag`, true or null when not reported, which the
  normaliser drops today (data model 02, section 12.2). The frame record stays
  at schema version 1. This is an exception to data model 02, section 2, which
  bumps `schema_version` for any new field: frames are never stored (SC-011),
  `record_id` does not depend on the fields, the added field changes no
  existing one, and a new version would change every frame `record_id` and
  the event ids of Man down, Forbidden zone, Long dwell and the High speed
  rule, which include the frame record's `schema_version`. CT3 makes
  the change and adds the field to section 12.2 in its own merge request,
  reviewed by CT1 (Johan Larsson).
- **The camera reports it.** On 18 November 2026 CT3 saw on the lab camera
  that frames carry `carries_bag` while the camera sees a bag, up to 10 times
  a second. Nothing was recorded.
- **Accepted limitations.** A bag the camera cannot see, a second bag, a bag
  put down and picked up, closeness judged in image units, a reset during a
  handover and the 600 s frame buffer can miss a handover or, rarely, report
  a false one. The hallway evaluation counts caught, missed and false events.

## Update 2026-11-24, Sudden scatter (CT4)

*Replaced on 2026-11-25 (update below): Sudden scatter moves to frames, with
a clip and an image for every event.*

CT4's Sudden scatter requirements (FR-297 to FR-333, on GitLab since
20 November 2026, and FR-365 to FR-369, since 23 November) came after
decision 3's table. Leo Fong (CT4) asked on 24 November 2026 why the detector
runs on completed tracks only.

**Completed tracks only, by decision 1.** One Sudden scatter sample is one
candidate origin, a group of person tracks, so the detector learns from
completed tracks and detects on them. Decision 2's hybrid was made for
Gathering because its requirements ask for live detection (FR-219, FR-222 to
FR-224). Sudden scatter's requirements do not. Decision 3's table gains a row:

| Detector | Learns from | Detects on | The event appears |
|---|---|---|---|
| Sudden scatter (CT4) | Completed tracks | Completed tracks | About 12 min after the origin moment, without a clip or image |

**No clip or image.** A candidate is judged once its origin moment is 720 s
old (FR-304), and video is kept for 600 s (SC-012). No Sudden scatter event
therefore has a clip or image. The event still shows its evidence (FR-330),
and CT4 accepts this in #1138. A longer video buffer would break SC-012.

**Frames only after a check like decision 2's,** as for statistical High
speed. The value is a count, so the check would test whether the two
thresholds are equal. No requirement asks for a frame path, so Sudden scatter
stays on completed tracks.

## Update 2026-11-25, Sudden scatter moves to frames (CT4)

Decided by the architect on 25 November 2026, after the product manager
(Lilly Eriksson) and CT4 (Leo Fong). It replaces the update of 2026-11-24.

**Why.** Axis's task instruction requires a video clip for every event, and
the product manager does not accept an alert about 12 minutes after the
scatter. On completed tracks a candidate is judged once its moment is 720 s
old (FR-304), while the video buffer keeps 600 s (SC-012), so no Sudden
scatter event could have a clip. Sudden scatter's requirements were written
for completed tracks, and CT4 changes them for frames.

**Frames only, an exception to decision 1.** Sudden scatter learns from frames
and detects on them, in the frame rules process, like Gathering's frame path
(#874, #877, #878), but without a completed-track path and without decision
2's check. A candidate is judged at the end of its after window, `t_window`
after the origin moment, while its video is still in the buffer. Each event
therefore gets a clip and an image (FR-008, FR-052), and the clip service does
not change. As with Gathering's frame events, its events name frame tracks
(ADR 0022). Its event file, `sudden_scatter_frames.statistical.jsonl`, is on
the `frames` topic (ADR 0023), while the completed-track file
`sudden_scatter.statistical.jsonl` keeps the `tracks` topic and its published
lines (ADR 0015). This row replaces the one of 2026-11-24 in decision 3's
table:

| Detector | Learns from | Detects on | The event appears |
|---|---|---|---|
| Sudden scatter (CT4) | Frames | Frames | About `t_window` after the origin moment, with a clip and an image |

**What frames cost.** Decision 1 kept group samples on completed tracks
because the raw store keeps their history. On frames (decision 6, and the
runtime contract, 5):

- the baseline starts from empty, and no event is published for a camera and
  hour until that hour holds `n_min_baseline` samples (FR-308);
- it cannot be rebuilt from records: a change to `r_origin`, `t_window`,
  `a_min` or `timezone` starts it again from empty (update of 2026-11-26);
  `speed_floor` replaced `a_min` when Sudden scatter moved to scoring by
  speed in body heights per second (update of 2026-12-01, #1231);
- a frame track that splits during a scatter drops that member from the
  count, so a scatter can be missed: completed tracks join the parts of a
  split track (`frame_track_ids`), and frames do not;
- tests use synthetic frames only (R3).

**The default settings would never fill a baseline.** On completed tracks
recorded on 5 to 12 November 2026, eight hours from cameras 1 and 2, CT4's
candidate code finds one group of three or more in 2 hours on camera 1 and
one in 6 hours on camera 2, but 35 and 37 groups of two or more. The defaults
need 50 samples for each camera and hour of day, within at most 7 days.
Gathering's defaults have the same problem: on the same recordings its code
finds no group of three or more in 2 hours on camera 1 and one in 6 hours on
camera 2, and on 20 November 2026 the lab's track baselines held 0 to 9
groups per hour (CT4). The defaults are generic starting values, which the
installer adjusts at installation (update of 2026-11-26).

**Not chosen,** after CT4 asked on 25 November 2026:

- **Decision 2's hybrid, as for Gathering.** In both designs the frame path
  publishes only once its own baseline holds `n_min_baseline` samples. The
  hybrid's check also waits for the track baseline and equal thresholds, and
  its result applies from the next local hour, so no event with a clip would
  come sooner. Until the check passes, the track path would publish about
  12 minutes late without a clip, as Gathering's track path does under
  FR-224. Sudden scatter has no check or choice of path, so the hybrid is
  also more to build.
- **Completed tracks only, for Sudden scatter and Gathering.** No event of
  either would have a clip, and Gathering's frame path and its events are
  built (#874, #877, #881).

**Who does what.**

- CT4 (Victor Kallenberg) changes the requirements written for completed
  tracks, with the analysts' review; the update of 2026-11-26 lists them.
- CT4 builds the frame version, with a clip and an image for each event. It
  replaces the completed-track version built since 24 November 2026, which
  publishes its events without media (#1134, #1138), and reuses what fits,
  such as `CandidateTracker`, which takes the positions at a moment. Tests
  that expect an event without media, such as 48-CT4-50, change with it.
- Johan Larsson (CT1) reviews the frame rules part against the runtime
  contract (update of 2026-11-16).

## Update 2026-11-26, Gathering moves to frames, and frame settings are set at installation (CT4)

Decided by the architect on 26 November 2026, with the product manager
(Lilly Eriksson), who proposed decision 2 and agreed to withdraw it, and CT4
(Leo Fong).

**Gathering on frames only. Decision 2's hybrid is withdrawn.** Gathering
learns and detects on frames in its frame path (#874, #877, #878, #880,
#881), and publishes once its frame baseline holds `n_min_baseline` groups
for the camera and hour (FR-232). Its completed-track path, the track
baseline and the check of decision 2 are removed. The reasons are Sudden
scatter's (update of 2026-11-25): until a camera and hour had a check result,
the track path published about 12 minutes after the moment, without a clip,
and the frame path could not publish sooner under the hybrid than without
it. The check has not run on real data: on 20 November 2026 the lab's track
baselines held 0 to 9 groups per hour (CT4). Events already published from
completed tracks are kept (ADR 0015). This row replaces Gathering's in
decision 3's table:

| Detector | Learns from | Detects on | The event appears |
|---|---|---|---|
| Gathering (CT4) | Frames | Frames | `t_confirm` after the group forms, with a clip and an image |

The costs of frames in the update of 2026-11-25 apply to Gathering too.

**Sample settings are set at installation.** A frame baseline cannot be
rebuilt (decision 6), so a change to a setting that defines a sample starts
learning again. Overcrowding and Dead Zone avoid this: their settings come
only from the defaults file, and their baselines hold counts that the
thresholds are applied to when read, so Overcrowding starts again only for a
new interval or time zone and Dead Zone only for a new time zone. For
Gathering and Sudden scatter:

- **Set at installation.** The defaults stay generic starting values. The
  sample settings depend on where the camera is mounted, so the installer
  sets them at installation and then leaves them, as the help texts and an
  installation step in the deployment guide say.
- **A warning, not a lock.** Changing a sample setting asks for confirmation
  and warns that learning starts again from empty: `r_gather`, `t_confirm`
  and `timezone` for Gathering, and `r_origin`, `t_window`, `speed_floor`
  (`a_min` before #1231) and `timezone` for Sudden scatter. Shrinking `learning_window_days` has its own
  warning, because it deletes learned days. The percentile, `n_min_baseline`,
  `enabled`, Gathering's `t_gap` and `learning_enabled`, and the minimum
  group size change freely and keep the baseline.
- **Learned from groups of two.** Both learn every group of two or more. The
  minimum group size (`n_min_group`, `n_min_scatter`) applies only when
  scoring: ranking and readiness count only groups at or above it. A group
  below it only adds to the baseline: it publishes nothing, and for
  Gathering it neither starts nor continues an episode. Sudden scatter keeps
  its counts per candidate size and value.
- **No versioned baselines.** Keeping a baseline per version of the settings
  would help only when returning to an earlier value, and a new value still
  starts empty.

**Who does what.**

- CT4 (Victor Kallenberg) changes, with the analysts' review, the
  requirements that describe completed tracks, the check or a group minimum
  while learning:
  - for Sudden scatter FR-298 to FR-300, FR-304 to FR-306, FR-308, FR-313
    to FR-316, FR-324, FR-333, FR-367 and FR-368;
  - for Gathering FR-218, FR-220, FR-222 to FR-230, FR-232, FR-236 to
    FR-238, FR-283, FR-284 and FR-287.

  Whether each is withdrawn, replaced or reworded, and any new numbers, is
  decided in that review.
- CT4 removes Gathering's completed-track path, its track baseline and the
  check, adds the warnings to the Admin editors and the help texts to the
  defaults, and writes the installation step in the deployment guide.
- Johan Larsson (CT1) reviews the frame rules part against the runtime
  contract (update of 2026-11-16).

## Update 2026-11-30, Tailgating moves to frames (CT2)

Decided by the architect on 30 November 2026 with CT2 (Ture Franzén) and
the product manager (Lilly Eriksson), who both accepted the risk below. Ture
had changed FR-124 and FR-125 from completed tracks to person tracks on
27 November 2026. CT2 (Isak Gunnarsson) builds it.

**Why.** On completed tracks the event waits for both people's tracks, which
arrive about 20 s after each person leaves the view. Isak Gunnarsson's four
test events of 27 November 2026 reached the event store 32 to 93 s after the
follower's passage. If either person stays in view for about 10 minutes, the
event comes after the 600 s video buffer (SC-012) and has no clip. On frames
the event comes a few seconds after the follower's passage, with its clip and
image.

**A rule in the frame rules process.** Decision 4's list gains Tailgating.
This changes ADR 0018, decision 6, which kept tailgating on completed tracks,
and withdraws ADR 0019 for tailgating. Proximity stays on pairs of completed
tracks.

- **Configuration.** The saved `tailgating.json` and its checks stay as they
  are (ADR 0016), and so does FR-285. The detector reads the saved
  configuration for each frame, as Forbidden zone does: a new version applies
  from the next frame and clears the camera's Tailgating state.
- **A passage per frame track** (FR-124). A track's positions count from its
  first observation, and it is a person from its first `Human` observation on
  (ADR 0018, decision 6). Its passage is the first frame in which it is a
  person and its box centre is in a destination cell (B), after an earlier
  frame with its centre in a source cell (A). A person classified only after
  leaving A therefore still passes, as on completed tracks today, and as bag
  handover keeps observations from before its latch (#1227). Each frame track
  passes at most once.
- **The event is decided at the follower's passage** (FR-125, FR-126). The
  leader is the latest earlier passage of another frame track of the camera,
  more than 0 s before it and from `min_delta` to `max_delta` before it, both
  included. Frames arrive in time order, so every earlier passage is already
  known when the follower passes. Two passages in the same frame are never
  paired. The event names the follower's frame track in `object_track_id`
  and the leader's in `attributes.leader_track_id`, with
  `attributes.time_difference_s`, and its `event_time` and `bounding_box` are
  the follower's at its passage (ADR 0022). Its id leaves out the leader, as
  now.
- **Event file.** Events go to `tailgating_frames.rule.jsonl`, with
  `event_type` `tailgating` and `detector` `rule`. `tailgating.rule.jsonl`
  keeps the events already published from completed tracks (ADR 0015).
- **State.** For each camera the detector keeps each frame track's A visit
  and person latch, and the passages of the last `max_delta` seconds. A
  restart restores them and loses nothing still in the frame buffer (update
  of 2026-11-16, the runtime contract). A reset clears them: a new
  configuration version, frames deleted before they were read, or a step back
  in `frame_time`. A passage that spans a reset, or a follower whose leader
  passed before it, is then missed.
- **Cutover.** The same merge request removes Tailgating from the watcher:
  the completed-track passage, `TailgatingWindow` and the watcher's Tailgating
  code go, and proximity's window stays. An old saved watcher state that still
  holds the window's position loads. A passage in the seconds around the
  deployment can be missed, so it is deployed when nobody is in view.
- **Tests** use synthetic frames only (R3).

**The accepted risk: split tracks.** The camera sometimes loses a person for
a moment and gives them a new track id. Completed tracks join the pieces
(`frame_track_ids`) and frames do not, so a split between A and B loses that
person's passage, and with it the event. On 24 November 2026 Gustav Kölerud
(CT1) counted splits in the raw recordings of 8 October to 23 November 2026:
30 of 697 Human tracks on camera 1, 35 of 896 on camera 2, and 5 of 31 Wrong
way tracks on camera 2. An event needs both people's passages, so about 8 in
100 events would be missed at camera 1's rate, and about 3 in 10 at the Wrong
way rate. Both are upper estimates, because a split anywhere in the view was
counted. Isak Gunnarsson's four test events had no split in their 8 tracks,
too few to give a rate. Pauses in the frame stream and resets add to the
loss, and are not counted.

**Who does what.**

- CT2 (Isak Gunnarsson) builds the adapter in `derivation/frame_detectors/`,
  removes the watcher's Tailgating, and updates data model 01's Tailgating
  parts, in one merge request.
- Johan Larsson (CT1) reviews the adapter against the runtime contract
  (update of 2026-11-16).
