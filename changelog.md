# Changelog

All notable changes to the project will be documented in this file.

## Unreleased

### Added
- Bag handover defaults file `config/defaults/bag_handover.json`, checked with
  `checked_rule`; a missing file, missing setting or out-of-range value stops
  the rule and logs the reason (#1008).
- Bag handover frame adapter in the frame rules dispatcher, with the defaults'
  version, per-camera reset that keeps emitted-event history, and state
  export and restore over a restart (#1011).
- Track qualified people and bag possession, gain and loss from frame metadata;
  expose ordered pair results with the first bag report time and box (#1009).
- Turn vehicle exit and entry detection on or off per camera in Admin, saved
  in `vehicle_exit_entry.json` on `/cameras/{id}/rules/vehicle_exit_entry`;
  off without a saved file, so no camera raises vehicle events until it is
  enabled (#1110).
- Publish the completed track's ordered frame-track IDs on statistical Long
  dwell detections for FR-348 without changing their event IDs (#1091).
- Gathering's per-camera Enable learning setting: disabling it freezes the
  frame and track baselines while detection continues against them, locks the
  settings that would rebuild them in the editor and the API, and shows a
  frozen or insufficient baseline in the status (#1014).
- Overcrowding restores its state after a restart: per camera the open
  interval, the tracks seen as Human, the high intervals in a row with the
  first high observation, whether an event is active, and the baseline with
  its learned position. Its `baseline_id` now comes from the camera,
  `interval_seconds`, `timezone` and the interval the baseline starts at, so
  the same frames give the same event ids with or without a restart (FR-286,
  #847).
- Detect meetings and qualifying bag handovers from frame metadata (#1010).
- Publish bag handover events to `bag_handover.rule.jsonl`, with the receiver
  in `object_track_id` and the giver and meeting time in `attributes`, at
  most once per receiver and bag gain, also after a reset or restart (#1013).
- Dead Zone learns in the frame rules process with a `baseline_id` per
  camera, writes its baseline copy under `<BASELINE_DIR>/<camera_id>/dead_zone/`
  and is listed in `GET /cameras/{camera_id}/baselines` with its observed
  prior dates for the current local hour, `n_min` and `active` (FR-290,
  #1077).
- Delete all events of every camera at once from the Events page, with their
  clips and images, through `DELETE /events`; the rows stay marked deleted, so
  a reload or replay does not bring them back (SC-013, #1118).
- Publish the completed track's frame-track IDs on statistical High speed
  detections for FR-348 while preserving their event IDs (#1092).
- Sudden scatter completed-track input reuses the pairing window for
  overlapping Human tracks per camera and holds the last recorded position
  through internal path gaps, only between the path endpoints (#1128).
- Show and filter Bag handover events, and enable or disable detection per
  camera in Admin; save only the Enabled switch, disabled by default, and
  include it in rule states and Clear all rules (#1012).
- Sudden scatter configuration type `sudden_scatter`, saved per camera in its
  own file, with defaults, levels and metadata in
  `config/defaults/sudden_scatter.json`; a named sensitivity level sets
  `scatter_percentile` (#1141).
- Select events on the Events page, one by one or all listed events at once,
  and delete the selection with its clips and images through
  `POST /events/delete`; it replaces the "Delete all events" button, and the
  five filters sit on one row at desktop width (#1160).
- Sudden scatter settings route `GET`/`PUT /cameras/{id}/rules/sudden_scatter`:
  the defaults with `saved: false` before a save, parameter metadata and
  levels; a PUT needs `version` (409 when stale) and rejects every invalid
  field with its allowed values (422); a named level ignores the sent
  percentile (#1142).
- Dead Zone decides its event on the first frame that shows a new Human
  track in a ready hour whose Human-presence share is at most
  `max_presence_share`, one per visit; publication follows in #1081 (#1078).
- Sudden scatter settings editor in Admin: Enabled, named or custom
  sensitivity, and under Advanced settings the radius, speed window, speed
  increase in image units/s, scatter size, baseline settings and time zone,
  all from the API; saves every setting with the loaded version, shows 422
  and 409 feedback, and has Delete settings and a place in Clear all rules
  (#1143).
- Learn Sudden scatter baselines per camera and local origin hour from every
  judged candidate, including zero values and overlapping groups while events
  are disabled; keep immutable samples and manifests with restart-safe learning
  before the statistical run's cursor advances (#1131).
- Verify Scatter records survive frame/video buffer cleanup beyond the learning
  window plus one day, and rebuild baselines from retained per-camera completed
  tracks using the live detector and learning-window selection (FR-315, #1135).
- Sudden scatter baseline readiness: `GET /cameras/{id}/baselines` lists a
  `scatter_size` entry with its samples in the current local hour against
  `n_min_baseline`, and the Admin Sudden scatter editor says while detection is
  not yet active, refreshed every minute (FR-309, FR-326, #1137).
- Overcrowding events can be switched off and on per camera: Admin's
  Overcrowding Enabled checkbox saves only `enabled` through
  `/cameras/{id}/rules/overcrowding`, on without a saved file. While off, no
  events are published but the baseline keeps learning, and switching resets
  neither the baseline nor the detector state (FR-260, #1146).
- Dead Zone adds no coverage for an interval touched by a stretch of more
  than 5 s without a valid frame, also across an interval boundary; a gap
  keeps an active visit and the Human-presence flags (#1079).
- Dead Zone gives one event per visit: a visit ends only when a healthy
  10-second interval with an empty occupancy sample closes, checked before
  the closing frame is evaluated (FR-293, #1080).
- Sudden scatter scores each judged candidate against its camera and origin
  hour baseline before learning it: it qualifies at `n_min_scatter` members
  and a midrank at `scatter_percentile`, never when disabled or with fewer than
  `n_min_baseline` samples (FR-306, FR-307, FR-308, FR-310, #1132).
- Sudden scatter reports no candidate again whose origin is within `r_origin`
  and `t_window` of a scatter already reported at the same camera; the reported
  scatters are saved with the statistical run's cursor and restored on start
  (FR-311, FR-316, #1133).
- Publish canonical `sudden_scatter` events to
  `sudden_scatter.statistical.jsonl`, about the members accelerating away, with
  the origin, their bounding box and the `scatter_size` evidence, append-only
  and identical on replay (FR-312 to FR-314, #1134).
- Verify that stored `sudden_scatter` events reach the event API and feed with
  their group, origin and anomaly evidence, without media, and that groups
  sharing their smallest member stay separate events (FR-327, #1138).
- Show Sudden scatter as a group in notifications, Home, Events and Timeline,
  with its group size, percentile rank, baseline, member IDs and origin in the
  detail, and list it in the event-type filter before one arrives (FR-328 to
  FR-332, #1139).
- How to Test Metrics 1.0 (`docs/how-to-test-metrics/`): step-by-step
  instructions for the live test of the events with two cameras and real
  people (#1174).
- Publish Dead Zone events to `dead_zone.statistical.jsonl` in the shared
  format: every Human track of the triggering frame in `attributes.track_ids`,
  the smallest as `object_track_id`, the box around them, and an `anomaly`
  with `feature_name` `human_presence_share`, the share and the maximum as
  fractions, `baseline_sample_count`, `baseline_id` and `local_hour` (FR-294,
  #1081).
- Add a default-off Testing prototype for QAT with shared event-store runs,
  current detections across all cameras, and per-run CSV export
  (#1180, #1182, #1096, #1107).
- Allow testers to delete a completed run and its CSV download while keeping
  its detections and clips available in Events (#1180, #1096).
- Dead Zone restores its whole committed state after a restart (interval in
  progress, last frame time, open date-hour, active visit and tracks already
  seen), so it decides as a run without the restart, and a camera reset
  clears only that camera's visit and seen tracks. Its `baseline_id` is now
  derived from the camera, timezone and first interval instead of random
  (FR-293, #1082).
- Count distinct tracks per camera in healthy, epoch-aligned frame windows
  and expose Data unavailable for interrupted or incomplete windows (#1164).
- Learn Camera obstruction's hourly activity baselines while enabled, with
  Insufficient baseline and Low expected activity readiness, a reader copy
  under `BASELINE_DIR` and an `activity_count` entry in
  `GET /cameras/{camera_id}/baselines` (FR-198, FR-201, #1169).
- Save validated Camera obstruction settings per camera through
  `/cameras/{camera_id}/rules/camera_obstruction`, with defaults, limits and
  the window × K cap in `config/defaults/camera_obstruction.json` (FR-208,
  FR-209, #1170).
- Dead Zone events can be switched on and off per camera: Admin's Dead Zone
  Enabled checkbox saves only `enabled` through `/cameras/{id}/rules/dead_zone`.
  While off, no events are published but the baseline keeps learning, and
  switching resets neither the baseline nor the detector state (FR-294, #1181).
- Configure Camera obstruction per camera in Admin: Enabled and K, W,
  A_min, lower percentile and N_activity under Advanced settings, the
  baseline readiness, Reset baseline and save feedback with conflict reload.
  GET and PUT of the camera_obstruction rule now answer the screen's
  `parameters` table (FR-205 to FR-207, FR-211, #1166).
- Verify Overcrowding end to end: synthetic frames for two cameras go through
  the frame rules process, the loader and `GET /events`, with and without a
  restart mid-scenario (47-CT2-104 to 47-CT2-106). The manual hour on the lab
  computer with the real camera was dropped with the team's approval
  (FR-252, FR-258 to FR-260, FR-286, #849).

- Show High speed baseline speed histograms per class and local hour in Admin,
  with saved or previewed percentile thresholds and compatibility checks (#1102).
- Show each nightly NFR's requirement statement from the system specification
  behind an (i) button in its row header on the status page (#1191).
- Show Statistical Tailgating's fixed proximity baseline status and hourly
  distance histogram, with the detector's cut-off and unsaved percentile
  previews (#1104).
- Add labelled sample-count y-axes to all five Admin baseline histograms:
  Tracks for Wrong way, Long dwell and High speed, Groups for Gathering and
  Pairs for statistical Tailgating; integer ticks share the bars' linear count
  scale, including the Wrong way alpha annotation (#1177).
- Sudden scatter frame adapter `sudden_scatter` in the frame rules process:
  candidate origins of two or more Human-latched tracks on frames, judged
  once `t_window` after the origin moment with each member's before and
  after speed and the number accelerating away. It runs for every camera,
  also while disabled, and publishes no events yet (#1218).
- Suspected camera obstruction events: K healthy zero-activity windows in a
  row, while enabled and Ready, publish one camera-level `camera_obstruction`
  event to `camera_obstruction.statistical.jsonl`. The episode stays active
  across resets, restarts, disabling and new settings versions until a
  healthy window with a track re-arms it (FR-199, FR-202 to FR-204, FR-210,
  #1165).
- Sudden scatter frame baseline: every judged frame candidate is scored
  among candidates of at least `n_min_scatter` members and then learned once,
  counted per size and value in local date/hour buckets in the adapter's
  committed state, with a copy `frame.json` and `frame.manifest.json` under
  `BASELINE_DIR/<camera_id>/sudden_scatter/`. A new `r_origin`, `t_window`,
  `a_min` or `timezone` starts it empty (#1219).

- Publish canonical Sudden scatter frame events with restart-safe repeat
  suppression and pending payloads in `sudden_scatter_frames.statistical.jsonl`;
  clips and images use the origin moment and accelerating members' group box
  (#1220).
- Show suspected camera obstruction in notifications, Events and Timeline,
  with source-time filters, activity evidence, media states and per-episode
  review (#1168).
- Show Overcrowding's baseline status and a chart of an hour's people counts
  with the flagged counts and threshold in Admin, from a baseline copy the
  frame runtime publishes, an `overcrowding` entry in `GET /baselines` and
  `GET /baselines/overcrowding/distribution` (#1229).
- Vehicle exit and entry events store the matched vehicle's box in
  `attributes.vehicle_bounding_box`, and the event image draws it in blue
  next to the person's red box whenever the attribute is present (#1188).
- Serve Sudden scatter size and speed, Overcrowding occupancy and Camera obstruction activity distributions per camera/local hour, with detector conditions, units, readiness and distinct missing-data/retrieval errors (#1257).
- Show separate Sudden scatter size and speed-increase baseline histograms in Admin, with camera/local-hour selection, member-minimum previews, detector value conditions and inactive/loading/missing/error states (#1258).
- Show Camera obstruction's hourly distinct-track baseline histogram in Admin,
  with genuine zero windows, W/K confirmation conditions, expected activity and
  inactive/loading/missing/error states (#1260).
- ADR 0024 (Proposed) records a visual check of the camera view, `blocked_view`:
  one process per host decodes single frames from the video buffer in memory,
  keeps only numbers and publishes a camera-level rule event. It waits for the
  customer's written approval and CT5's change of SC-006, IF-003 and SC-001.
  AD-01 and both decision indexes point to it; the DEC index also lists ADR
  0023 (#1263).
- Load options `--tracks-per-s`, `--cameras` and `--run-s` for the nightly
  ten-minute hallway generator, and a `nightly-checks` job that runs its Level 1
  checks every night (#1193).
- A seeded synthetic site generator for the nightly tests: frames and tracks of
  simulated people from known distributions, with labelled injected anomalies
  (#1196).
- `REPLAY_ALL_DETECTORS=1` makes the replay also start the frame rules, Man
  down and the statistical run, fed with synthetic site frames and a baseline
  built by the test, and a nightly `detectors` suite that reports each
  detector's stored events (#1194).
- A nightly `stress` suite and `nightly-stress` job that ramp replay speed,
  cameras, tracks per second, frames per second and UI users one at a time
  until a step drops updates, notifies or clips too slowly or falls behind,
  and report the highest level each held; the replay takes several cameras
  (`REPLAY_CAMERAS`) and polling UI users (`REPLAY_UI_USERS`) (#1195).
- Nightly `detection` suite: runs the rule and frame detectors offline on the
  labelled scenarios and on the seeded synthetic site (a normal day, then
  every anomaly at size 2.0) and reports per detector hits, false alarms,
  misses, precision and recall (#1197).
- Status page: a "Stress (NFR-004)" group in Nightly quality with one row
  per stress load dimension, its limit as headline, an (i) button saying what
  it measures and a chart of the highest level held per night; stress is no
  longer listed in the NFR-004 row (#1303).
- Nightly `statistical` suite: per seed of the synthetic site, trains every
  statistical detector on 7 normal days and reports its false alarms on a
  held-out day with a true and a learned baseline (checks A, B and C), recall
  at sizes 1.5, 2.0 and 3.0 and the likely cause; seeds 1–3 run as a CI
  matrix (#1198).
- Status page: a "Detection quality" section in Nightly quality with one row
  per detector (false alarms, misses, recall and a chart per night) and one
  per statistical detector (checks A, B and C and the likely cause); a
  section without measurements shows "No measurements yet". Detection
  measurement names now start with their detector (#1199).
- Dead Zone's Admin view shows its baseline as a 24-hour chart of the share
  of observed prior dates with Human presence, with the 5 % maximum, current
  hour, readiness and event publication, and the exact values in a table,
  from the new read-only `GET /cameras/{id}/baselines/dead_zone/distribution`
  (#1284).
- Add the Blocked camera view sampler and classifier for the fixed 2-second
  cadence, with in-memory frame decoding and a numeric clear-view reference
  (#1285).
- Configure Blocked camera view per camera in Admin, with an Enabled switch,
  a whole-second confirmation duration, and versioned saves (#1286).
- Publish and re-arm Blocked camera view episodes from one visual detector
  process per buffer host, with restart-safe state and shared event IDs
  (#1287).
- Capture a new Blocked camera view reference from Admin after clear-view
  confirmation, with per-camera status and retry after an insufficient
  reference (#1288).
- Show Blocked camera view in notifications, Events and Timeline, with an
  event-type filter, visual evidence and media anchored to the first blocked
  observation (#1289).
- Run the Blocked camera view worker on staging with read-only access to the
  receiver's video buffer and durable detector state shared with the app (#1290).
- Prepare the delivery to Axis: an MIT licence and a NOTICE of third-party
  licences, one `docker compose --profile app up -d --build` that starts the
  whole system next to the cameras, and a README quick start with cameras and
  known limitations (#1338).

### Changed
- On Admin, Wrong way / Statistical shows the flagged directions over the
  camera still as faint red arrows repeating over the whole image, one
  pattern per run of neighbouring flagged bins pointing at the run's middle
  heading, and a small dial in
  the bottom-right corner with all k bins, the flagged ones hatched red,
  instead of wedges from the middle of the image, so a heading no longer reads
  as an area of the scene (FR-097, #1162).
- Form fixed-origin, fixed-member Sudden scatter candidates from completed
  tracks, require the minimum intact duration and judge each candidate once
  720 s after its last intact moment in camera record time (#1129).
- Gathering settings on Admin: the activation checkbox is labelled Enable,
  the (i) beside Gathering sensitivity explains it in operator terms, Custom
  can be chosen again after a level, and editing Gathering radius under
  Advanced settings draws the draft radius over the camera still, or says the
  preview is unavailable without a still (FR-244, #1005).
- Measure Sudden scatter before/after speeds with High speed's shared
  calculation, clipped windows and zero movement over gaps longer than 5 s;
  count distinct members accelerating outward with at least 0.5 s of
  after-window presence (#1130).
- Apply saved Sudden scatter settings at the next observed record, retain
  configuration activation history for recovery/replay, and rebuild changed
  sample definitions and timezones from records per camera (#1136).
- Give the Testing page and its run panels more room around their content (#1096).
- Require a slow start and minimum travel for late vehicle entries, and lower the default next-to margin to 0.4 (#1178).
- ADR 0021 records that Sudden scatter moves to frames, learning and
  detecting on them, so each event comes seconds after the scatter with its
  clip and image. This replaces its update of 24 November 2026 (completed
  tracks only, no clip), and it records why neither decision 2's hybrid nor
  completed tracks only was chosen. An update of 26 November 2026 moves
  Gathering to frames too, withdrawing decision 2. It also has both
  detectors' sample settings set at installation and changed only after a
  warning, and has both learn every group of two or more. The data models
  mark their completed-track Sudden scatter and Gathering parts as replaced,
  and the Architecture Notebook and its sprint 4 view follow. ADR 0023's topic
  table lists the event files built since and Sudden scatter's frame file,
  and the decisions index lists ADR 0023 (#1173).
- Dead Zone events are off until enabled per camera in Admin; cameras
  without a saved setting publish no `dead_zone` events (FR-294, #1181).
- Replace High speed and statistical Tailgating's hourly baseline tables with
  the selected hour's sample count and readiness beside their histograms (#1177).
- Gathering now learns and publishes only from frames, without a baseline
  comparison or completed-track producer; historical events and baseline
  files remain intact, and Admin shows frame baseline readiness (#1214).
- Learn Gathering groups from two people, score and maintain episodes only from
  `n_min_group`, and preserve compatible baselines when that minimum changes,
  including while learning is frozen (#1215).
- Hold a Gathering member missing from frames at its last position and box
  until its track ends or the camera resets, so a flickering detection no
  longer restarts `t_confirm` (#1217).
- Read Sudden scatter readiness from its verified frame baseline copy and
  count only candidates with at least the saved `n_min_scatter` members in
  the current local hour; retain Admin readiness and frame event media
  review (FR-309, FR-326, FR-330, #1222).
- Remove Sudden scatter's completed-track detector, learning, baseline rebuild
  and statistical-run wiring; only its frame adapter publishes. Old cursor
  fields are ignored, published events and track baseline files are preserved,
  and the API's legacy baseline reader remains until #1222 (#1221).
- Confirm Gathering and Sudden scatter changes that restart learning or delete learned
  days; expose Gathering's time zone and document installation settings (#1223).
- Remove the remaining Sudden scatter completed-track baseline readers;
  legacy artifacts stay on disk and baseline status uses frames only (#1222).
- ADR 0021 records that Tailgating moves to frames: the event is decided at
  the follower's passage, seconds after it, with its clip; a split frame
  track loses its passage, which CT2 and the product manager accepted. ADR
  0019's Tailgating parts are withdrawn, ADRs 0016, 0018, 0022 and 0023 and
  data model 01 point to the change, the Architecture Notebook and its
  sprint 4 view follow, and ADR 0022 also names #1188's vehicle box (#1238).
- Tailgating runs on frames: a frame rules adapter decides each event at the
  follower's passage and writes it to `tailgating_frames.rule.jsonl`, seconds
  after the passage instead of 30 to 90 s, so its clip is still in the video
  buffer. The watcher evaluates only Wrong way; its tailgating window and
  completed-track passage are removed, `tailgating.rule.jsonl` keeps its
  events, and an old `watch_state.json` loads as it is (#1239).
- Sudden scatter scores speed in body heights per second: a group is flagged
  when the speed-up of its members moving away, or their number, is unusual
  for the camera and hour. `speed_floor` replaces `a_min` in the settings and
  Admin, and each camera's Sudden scatter baseline starts again from empty
  (#1231).
- Admin's Gathering Advanced settings show the minimum baseline samples
  (`n_min_baseline`), as Sudden scatter does, so a quiet camera can need fewer
  groups per hour before Gathering is active (#1245).
- The Architecture Notebook describes `main` of 1 December 2026 for its
  formal inspection: every sprint 4 detector is built, Dead Zone and ADR 0023
  (proposed incidents) are added, staging runs the receiver and the frame
  detectors, the event files, configuration types, routes, requirements and
  user stories follow GitLab, and the logical, cluster and sprint 4 diagrams
  are drawn again (#1242).
- A Sudden scatter notification, event row and detail say what flagged it:
  "Fast run-off: 2.5 body heights/s" or "Unusual group size: Group of 5"
  (#1231).
- Complete Overcrowding’s baseline chart with detector conditions, disabled and
  missing-data states, non-colour value markers and camera/hour isolation (#1259).
- High speed measures speed in box heights per second, for the rule and the
  statistical baseline, so the same real speed gives the same value near and
  far from the camera. `METRIC_VERSION` is 2, so baselines start again from
  empty; a `speed_limit` saved in image units per second is read as cleared
  with the rule off until a new limit is saved. Admin shows the High speed
  threshold in box heights/s as saved, explains the unit, says when a
  threshold was cleared, and shows the P95 reference in the same unit or
  "collecting data" (#1246).
- ADR 0020 and the Architecture Notebook record that staging's `data` volume
  is 5Gi, decided on 3 December 2026 in #1262 after the 1Gi volume filled.
  Deleting old data is still the team's decision F-06 under SC-013.
- Run Man down as a frame rules adapter with checkpointed confirmation and
  standalone-progress migration; remove its separate staging container and
  lab start step while retaining the event filename and detector settings (#1265).

- ADR 0018 records that Man down moves into the frame rules process as an
  adapter, keeping `man_down.rule.jsonl`, built by CT4 in #1265; AD-20 points
  to it (#1283).
- The Architecture Notebook and its `logical-view`, `course-cluster` and
  `direction-sprint-4` diagrams show Man down inside the frame rules process,
  as built in #1265 (#1294).
- The architecture diagrams use the ELK layout with straight arrows and a
  neutral theme, with fewer crossings, and the course-cluster diagram also shows
  the lab computer; the Architecture Notebook describes `main` of 3 December
  2026, with the Testing sessions, `/health/storage`, the new baseline charts
  and the nightly pipeline (#1295).
- Test Plan 2.5 describes the W-TEAM-T test IDs and the nightly quality
  measurements, defines a critical bug, drops the AI schema review and fixes
  the language; the test report's tests written with their code have the
  status `xpassed`, and Week 48 is one table (#1296).
- The test ID check `test_wt_ids.py` also checks `<week>-CT<team>-<number>`
  and `<week>-QA-<number>` IDs; the duplicates it found are renumbered:
  #862's 47-CT3-81 to 91 are now 47-CT3-141 to 151, #1262's 49-CT1-1 to 6
  are now 49-CT1-22 to 27, and the Gathering delivery spec's 47-CT4-155 is
  now 47-CT4-198 (#1297).
- The nightly stress suite reports only each load dimension's limit, named
  after the dimension so the history can follow each one: e.g. "Cameras:
  highest level held", "Cameras: first level broken" (replacing "Broken at
  next level by: <checks>"; its explanation names the checks) and "Cameras:
  first level not run (time budget)". Each step's latencies stay in the job's artifacts
  under `reports/stress/`, so the nightly report stays under its 200
  measurements (#1302).
- Accept ADR 0024 (the Blocked camera view check) and add manual calibration
  to it: Admin's Capture new reference request reaches the check through a
  file next to its settings, the check's state comes back through
  `STATUS_DIR`, and a successful calibration ends an open episode without
  changing the published event (FR-408, FR-410). AD-01 and `AGENTS.md` name
  the check as the one exception to video never entering the metadata
  pipeline (#1306).
- The nightly statistical seed jobs write their seed file after every phase
  and log each phase's time; no check starts after `STATISTICAL_BUDGET_S`
  (100 min in CI), so a seed that runs short of time keeps what it finished.
  The pool records every row even when a seed or part is missing, and names
  what is missing and why (#1308).
- Each nightly stress ramp starts next to the limit of earlier nights, read
  from the status page's published nightly history: one unit below the median
  first level broken of the last 3 nights, at most 3 load steps after a 30 s
  base-level check, stepping down when the start breaks. Without a usable
  night it uses the fixed levels and says so (#1304).
- The nightly report allows 300 measurements instead of 200, and a suite that
  would take a night over the limit is left out and shown as "Too many
  measurements" on the status page, instead of the whole night's report
  failing (#1307).
- Statistical Tailgating (statistical proximity) is removed, as US-021 was
  retired. The statistical run no longer pairs tracks, `--event-type
  proximity` and the `/rules/proximity` and proximity baseline routes are
  gone (404), and Admin's Tailgating is rule-based only. Proximity events
  already published stay readable, and saved `proximity.json` files and
  proximity baselines stay on disk unread (#1292).
- Dead Zone's Admin chart keeps only the chart and a one-line summary in view:
  the hour table is in a closed "Exact values per hour" dropdown, as
  Overcrowding's counts, and the baseline ID, reference date and explanations
  in a closed "Baseline details" dropdown (#1327).
- The Architecture Notebook describes `main` of 7 December 2026: statistical
  proximity is removed (AD-21 and ADR 0019 retired), goal 5 names the Blocked
  camera view check that SC-006 now allows, the requirement lists and the use
  case view follow GitLab of that day (US-045, US-046, archived and restored
  FRs), and the logical-view and sprint 4 diagrams no longer show proximity
  (#1329).
- The Architecture Notebook is released as version 2.0 after the formal
  inspection, and its AI usage statement covers 2.0 (#1243).
- Test report version 3.0, the final version before VSSE (#1339).

- Mark the 15 requested active user stories Verified, retain US-044 as Retired, remove US-016 and its camera-disconnection scope, hide individual US entries from the contents like FR entries, and standardise FR keywords to uppercase without bold emphasis. Leave the US-042 acceptance-criteria wording for QAT's agreed synchronisation.

- Restore active FR-050/051/065 to the System Specification, map FR-050's merged story IDs to US-009/011, synchronise FR-222/244/323/325/347 with GitLab, and update story links and acceptance criteria while retaining the agreed FR style and story statuses.

- Prepare System Specification 3.1, align detector-filter criteria with the QAT decision, qualify FR-138 by camera topic support, correct story and test traceability, and update the status legend and AI usage statement; retain unconfirmed quality targets, security status and retention decisions for owner review.

- Align System Specification 3.1 with GitLab after the code check of 9 December 2026: FR-092, FR-189, FR-295 and FR-394 now describe what is built, FR-049 is linked to US-017 and FR-067 to US-042, FR-015 is linked to US-014, and keyword capitals in the middle of sentences are lowercase as in GitLab FR-004, FR-016 and FR-018 are only linked to US-006 as in GitLab, FR-295 says how the track identifier is shortened, and US-026 has a criterion for the Admin view in FR-189 (#1312).

### Fixed
- Address system specification inspection #427: terminology, story traceability, historical requirement replacements and atomic subrequirements; revise US-013 to editor selection, leave US-001/US-005 unchanged, and retain open inspection points F-06, F-09 and F-10.
- Frame recovery tests scope checkpoint fault accounting to their selected
  adapters, so discovering Gathering does not misidentify publication retries
  as acknowledgements (#874).

- Verify #862 track classification and lifetimes with component tests and retain
  the original event scenarios as Level 2 #864 integration tests.
- Sender test 47-CT1-79 also checks that the sender's log names
  UPLINK_RAW_SINCE, so a missing sender module no longer passes it (#906).
- The High speed event detail shows one Detector row instead of two (#972).
- Gathering track baselines and manifests use `input="track"` as agreed in
  #959, preserving a caller's `source` provenance instead of overwriting it
  with the input type (#876).
- Run the six Gathering settings cases covered by frame-baseline learning
  as regular regression tests (#877, #885).
- Overcrowding Level 1 tests have an issue marker only for an issue they
  are xfail for, so `python-issue-test` no longer runs 47-CT2-5 for #838 or
  any test for #840 and #842 before the later issues they need (#978).
- Run the second-entry-path guard cases under #867 and keep them xfailed
  until that path is implemented. Run the ordinary guard cases under #866.
- Apply saved Gathering settings without restart, replace incompatible
  baselines and require a new frame comparison; preserve compatible samples,
  recovery versions and pending events while other cameras progress (#885).
- Gathering event images show the group's moment and whole-group box
  instead of the representative member's best-seen frame (#888).
- Frame stream tests 46-347 and 46-348 run 2.5 times slower with the same
  interval-to-timeout ratio, so a busy CI runner no longer times their frame
  stream out (#1030).
- Run the Admin fixed-position layout checks on the desktop viewport (#919).
- Preserve the camera's bag observation on frame detections at schema version 1 (#1007).
- Publish the live High speed rule event once per camera and track ID, on the
  first qualifying interval, including across restarts and replays (#1015).
- Confirm bag loss only through observed track time, preventing gap expiry
  from revoking a previously reported loss (#1009).
- Bound bag handover history to recent meetings and their required bag reports,
  retaining active track identity while removing expired tracks (#1009).
- Skip Scatter with an informational log for legacy cameras without image
  dimensions or saved Scatter settings; keep reporting missing dimensions as
  an error for explicitly configured Scatter cameras (#1131).
- Reject vehicle exit and entry defaults outside FR-280's ranges and empty
  or duplicate vehicle class names, stopping the rule with a field-specific
  error log while retaining the shipped default values (#937).
- Use nonempty thin direction and Long dwell learning baselines until the
  baseline in use reaches `n_min`, so baseline status and charts show learning
  progress before statistical detection becomes active (#1120).
- Keep direction and Long dwell baselines when their detectors are disabled
  while a learning rebuild is pending, preserving full baselines on re-enable
  (#1120).
- Hide stale High speed charts while the percentile is empty or unreadable,
  including after changing the hour (#1102).
- Show High speed limits as a percentage of image width per second, with a
  live crossing-time hint and the camera's observed 95th percentile by class
  and local hour (#1189).
- Keep bag handover candidates pending during brief post-meeting possession,
  confirming loss from the subsequent uninterrupted no-bag observations within
  a 60-second handover window; tolerate tracking gaps up to 60 seconds during
  brief occlusion, with a 0.65 Human score and three bag reports for sparse
  camera metadata, calibrated against local camera-2 tests; retain early bag
  observations until the same track qualifies as Human (#1227).


- Keep Statistical Tailgating histogram bins unflagged when every baseline
  distance equals the cut-off (#1104).
- Keep the statistical-run reference event file on LF across checkouts, so
  exact-byte regression tests also pass from Windows workspaces (#1221).
- Count Gathering readiness and chart thresholds only from groups of at
  least the saved `n_min_group`, while the chart still shows learned pairs
  (#1216).
- Isolate the Dead Zone readiness regression from other frame detectors so
  Sudden scatter learning cannot add unrelated baseline entries (#1222).
- Preserve existing Testing sessions when upgrading from either version of
  database revision 0009 (#1180).
- Raise the staging `statistical` container's memory limit to 448Mi to address OOM restarts (#1241).
- Reduce statistical payload and rebuild allocations with streamed records,
  atomic snapshot copies, releasable baseline contexts and a batched loader;
  add synthetic memory regressions and profiling. Lifetime ID/order indexing
  and staging soak verification remain pending under #1244.
- Limit statistical seen-record IDs to the last two records files, migrate
  old lifetime lists without changing cursors or event/replay checks, and
  measure retained per-event metadata under the architect's no-index decision
  for #1244; staging rate and memory-horizon observations remain pending.
- Store GitLab Pages report history as compact JSON to reclaim space under the
  retention limits while preserving all recorded observations.
- Raise the staging `statistical` container's memory limit to 768Mi after OOM
  restarts at 448Mi, and check memory requests, as the namespace quota counts
  them, in 47-CT1-138 (#1261).
- Preserve Scatter checkpoint export before speed observations existed, and distinguish missing detector defaults from missing baseline copies in distribution API errors (#1257).
- Distinguish missing and unreadable Sudden scatter baselines even without a readiness entry, and explain the minimum group duration beside its histograms (#1258).
- Preserve Overcrowding’s selected hour across clock changes, use the
  distribution’s timezone, and report invalid bins as load failures (#1259).
- Hold Overcrowding’s intended camera/hour reply in the late-response UI test
  so an earlier default-hour request cannot consume its delay (#1259).
- Keep Camera obstruction baseline samples visible when metadata health is
  unknown, and distinguish unavailable baseline status from missing data or
  a distribution retrieval failure (#1260).
- Enlarge staging's data volume from 1Gi to 5Gi after it filled up and stopped records and statistical (#1262).
- Report how full staging's data volume is (`GET /health/storage`, printed by every deploy), show why each container last stopped when a deploy fails, and answer 507 instead of 500 when the volume reports `EDQUOT` (#1262).
- The all-detectors replay no longer starts the old Man down process, which
  exits since Man down runs in the frame rules (#1265), so the nightly
  `detectors` replay runs again (#1195).
- The nightly all-detectors replay records "Other detectors' events stored"
  as trend-only, so `nightly-detectors` no longer fails with a TypeError (#1298).
- Address System Specification inspection #1069: synchronise the confirmed Sudden scatter revision and Draft stories, split FR-216, clarify NFR-014 against ADR 0014, correct event image provenance, restore interfaces and omit individual requirements from the table of contents.

- Align the system specification dependencies of FR-052 and FR-143 with GitLab by referencing FR-050.

- Resolve the FR-370/FR-371 numbering collision by retaining GitLab’s Gathering IDs and moving the local Draft event-image and clip requirements to FR-384/FR-385, updating their references and retaining shared user-story links without US-030.

- Synchronise active FR descriptions and explicit traceability with GitLab, mark FR-223–FR-229, FR-237, FR-283 and FR-315 as archived history, and align Gathering/Sudden scatter story timing and active links while preserving NFRs and local drafts.

- Clarify nullable camera-level event fields and detector-specific configuration activation, replace archived FR-050 dependencies, align the operator role and Sudden scatter speed-increase terminology with GitLab, consolidate the media drafts under FR-216 and correct US-036 typos.

- Correct the owning team of visual Blocked camera view requirements FR-400–FR-414 and US-046 to CT5, matching their GitLab titles and metadata (#1264).
- Mark Statistical proximity (US-021 and eight functional requirements) as retired in the system specification and remove its link from the shared event storage requirement FR-143.
- Bag handover needs two bag reports within 4 s instead of three within 2 s, so
  a camera's sparse bag reports no longer hide a handover (#1291).

- Preserve the FR-209 and FR-240 path placeholders in PDF output by marking them as inline code (F-03, #1312).

- Synchronise FR-067, FR-074 and FR-294 with current GitLab requirements and align US-002/US-014/US-036 on detector filtering, insufficient-baseline fallback and per-camera Dead Zone publication controls (F-02, #1312).

- Define lab computer and deployed system (staging) once, clarify that the visual check is specified for both hosts, and align FR-400, SC-006/011/012/013 and IF-003/008 terminology without expanding the approved environment or video-processing scope (F-06, #1312).

- Align FR-187/FR-210/FR-250 and US-026: incompatible High speed samples are not reused, but replacement baselines can be recomputed from retained completed-track records with the current metric and settings; suppress statistical events only until a sufficient compatible baseline is available (F-04, #1312).

- Split compound FR-410 into the retained manual-reference action and FR-415–FR-419 for automatic reference handling, calibration progress, success, failure/retry and help; align FR-408, US-046, IF-005 and ADR 0024 references without changing the approved workflow (F-05, #1312).

- Remove 16 archived incident/history requirements from the specification, move US-041/043/044 to Retired alongside historical US-021, and align scope and IF-006 with QAT's separate-detection decision. Synchronise active FR-387/389 and remove the obsolete incident-intersection criterion from US-042, leaving the both-method selection explicitly pending QAT clarification (F-01, #1312).
- Enable the Testing page for signed-in staging users (#1335).
- Admin's Event names no longer wrap on a wide screen, and all Event boxes have the same height.

### Added

- Overcrowding takes one observation per camera and fixed 10-second interval
  of `frame_time`: the first valid frame, an empty frame included. An interval
  closes when a frame of a later interval arrives, never by the computer's
  clock (FR-252, #838).
- Build the statistical High speed baseline from completed tracks
  (`company1.statistics.high_speed`), grouped by camera, class and local
  hour, with a nearest-rank percentile threshold per group; `python -m
  company1.statistics.run baseline --event-type high_speed` builds and
  saves it, as the proximity baseline does (#928).

- Share one versioned High speed speed calculation (`segment_speed`,
  `sustained_speed`, `frame_histories`, `track_sample`) between the live
  rule and completed-track statistical methods, with vehicle classes read
  from CT3's `vehicle_exit_entry.json` config instead of hardcoded (#916).

- Persist and validate per-camera High speed settings (rule and statistical,
  `Vehicle` and `Human`) in `high_speed.json` through `/cameras/{camera_id}/rules/high_speed`,
  with `config/defaults/high_speed.json` as the single source of classes,
  field grouping and validation ranges (#917).
- Re-arm and deduplicate High speed events: `HighSpeedEpisodes` tracks
  per-camera/track rule confirmation and episode state, and per-track/version
  statistical history, independently for both detection methods (#900).
- Detect High speed live from frames: CT5's `high_speed` frame adapter
  confirms a run strictly above the speed limit for `t_speed` per camera,
  track and retained class, and publishes rule events to
  `high_speed.rule.jsonl` (#918).

- ADR 0021 records the frame runtime contract from CT1's review: restart from
  committed state, delivery health across window boundaries, detector
  registration, Gathering's handover with one writer per event file, and
  baseline compatibility. ADR 0022 states that a group's id does not include
  its members (#830).

- The Architecture Notebook is released as version 1.1: sprint 3 as built and
  the sprint 4 decisions (ADRs 0020 to 0022) with their GitLab requirements
  (#829).

- The architecture documents cite the sprint 4 requirements by their GitLab
  numbers of 16 November 2026: ADRs 0016 and 0019 to 0022 get an update
  naming them (with FR-249, FR-282 to FR-286), ADR 0021 records what a
  restart or reset costs Gathering's FR-221, and the notebook and data model
  01 (v0.20) drop "drafts" (#828).

- ADRs 0020 to 0022 and the Architecture Notebook record the
  sprint 4 decisions as agreed, not built: the lab computer uploads its
  camera data to staging (FR-183), a statistical detector learns from
  completed tracks or from frames depending on what one sample is, the frame
  rules process runs every new frame detector, and who an event is about
  (roles, groups, camera-level events). ADRs 0011, 0016, 0018 and 0019 get
  updates of 2026-11-16, data models 01 and 02 the agreed event and baseline
  rules, and the notebook a sprint 4 direction view. The same change records
  #640's in-place edits of ADRs 0016 and 0018, CT1's answer R5 for FR-139, and
  parts built since that still read "not built" (#723).

- Admin shows all five rule configurations below the camera selector, with
  enablement, saved summaries, explicit unsaved defaults and read errors,
  and keyboard access to the existing editors. The overview stays separate
  from draft changes and updates after successful saves/deletions (#664,
  FR-115).

- Forbidden zone and manual Long dwell now evaluate live frame observations
  in `company1.derivation.frame_rules`, with independent restart checkpoints,
  Human classification latching and one event per camera/frame track/rule.
  The completed-track watcher retains Wrong way and tailgating. Long dwell's
  backend observation-gap default is 2 seconds (#640, FR-109/FR-111/FR-112/FR-113).

- `statistical snapshot --camera <id> --label <label>` saves a frozen,
  labelled snapshot of the camera's baseline ids and keeps those baselines by
  id, never deleted. `statistical run --snapshot <label>` evaluates against it
  only, read-only, so a learning rebuild does not change the evaluation's
  results (#531, FR-077).
- Admin's Advanced statistical settings show every setting with the label
  from `GET /cameras/{id}/statistics` and an (i) with its help text, including
  read-only `k` and `timezone` and the editable learning settings (#510,
  FR-120).
- A proximity event's notification is titled Statistical proximity and shows
  both tracks, the minimum distance and the percentile rank as a percentage
  with one decimal (#645, FR-137).
- A tailgating event's notification is titled Potential tailgating and shows
  both tracks and the minimum distance with two decimals (#644, FR-136).
- Statistics settings expose labels and help texts, with editable learning settings and a 1–7 day learning window (#532, FR-119).
- The (i) text for Admin's Event choice also explains Tailgating, including
  the Statistical detector (#521, FR-132).
- Admin's Tailgating views show Loading… while the camera's rule or
  proximity threshold is read, and that it is not loaded if the read fails,
  with no zone or values from another camera (#521, FR-132).
- Admin's rule-based Tailgating editor has a Save rule button that sends the
  zone, grid resolution, maximum distance and Enabled choice to
  `PUT /cameras/{id}/rules/tailgating` (#638, FR-122). The editor now reads a
  saved distance from `proximity_threshold`, the API's name for it.
- Capture reconnects only the frame connection after 5 s without messages,
  reports separate frame health, and shows the operator why Man down cannot
  run on that camera (#600, FR-141). Track capture continues independently.
  The track-only replay camera no longer enables frames; its smoke check
  verifies that configured topics match the replay input.
- The statistical run publishes proximity anomalies for pairs from each
  camera's pairing window to `proximity.statistical.jsonl` (#592, FR-127,
  ADR 0019). Each pair uses the camera's `proximity.json`, or its defaults,
  saved when the later track arrives, and the camera's saved proximity
  baseline; `statistics.json` is never read for proximity. The configuration
  and baseline are kept in the run's history with their first record, so a
  replay gives identical bytes. The state keeps `window_from` beside each
  camera's cursor, and the window is refilled from there on start without
  evaluating. A camera without a usable proximity baseline gets no proximity
  events; this warns when it has a saved `proximity.json`.
- The watcher runs tailgating on pairs from each camera's pairing window
  (#591, FR-124, ADR 0019). Every completed Human track goes through its
  camera's window, and each pair is published with `publish_tailgating`,
  using the tailgating configuration saved when the later track arrives.
  `watch_state.json` keeps `window_from`, the earliest records position of
  the held tracks, beside the cursor. On start the watcher refills the window
  from there up to the cursor without evaluating. A state without
  `window_from` starts with an empty window.
- `python -m company1.statistics.run baseline --event-type proximity --records
  <records> --camera <id> --from <hour> --to <hour>` builds a camera's
  proximity baseline (#590, FR-182). It pairs the training tracks with the
  pairing window, as the live run does, and saves the baseline and its
  manifest under `<BASELINE_DIR>/<camera_id>/proximity/`. `n_min` and
  `timezone` come from the camera's `proximity.json` or the defaults, never
  from `statistics.json`. `--dataset`, `--config` and `--out` remain required
  for the other event types and are refused for proximity.
- `publish_tailgating` in `company1.derivation.configured_tailgating`: writes
  an identified tailgating event to `<derived>/micro_event/tailgating.rule.jsonl`
  in the loader's snapshot format (FR-126, #540). Existing lines are kept and
  an already-published event is not added again (AD-06).
- Admin's statistical settings view warns, per statistical detector (direction, Long dwell), when the camera's baseline doesn't yet hold enough tracks to be active, and how many more it needs (FR-085, #518). Reads `n_min` from `GET /cameras/{camera_id}/statistics` and each baseline's track count from `GET /cameras/{camera_id}/baselines` (#527); no learning, baseline-building or save logic is part of this.
- Man down runtime, `python -m company1.derivation.man_down` (FR-165, #553):
  its own process follows every camera's frame buffer with `read_frames`,
  evaluates frames with each camera's active configuration and G_max from the
  defaults file, and publishes Man down events to
  `micro_event/man_down.rule.jsonl` before the track ends. A gap clears the
  camera, a new version resets it, and a restart rebuilds the state without
  publishing again. The Man down configuration GET and the runtime read
  settings through one function, `man_down_configuration`.
- Events page's event-type filter now offers "Man down" even before any Man down event has loaded (FR-159, #516). The existing generic notification, detail view, media handling, filtering and review logic already covered Man down events without changes.
- Admin's Man down settings each have an (i) info button explaining the setting's unit and the effect of a higher or lower value, reusing the existing Info component from #424 (FR-153, #517).
- `publish_proximity_anomaly` in `company1.statistics.proximity` adds a pair's
  statistical proximity anomaly to `micro_event/proximity.statistical.jsonl`
  with sorted track ids, the minimum distance, its percentile rank and the
  baseline id (#546, FR-131). Earlier lines are kept and an event is never
  added twice. The statistical run starts calling it in #592.
- Optional `related_track_id` in the shared event ID helper for two-track
  events (#593, FR-143). Existing single-track IDs stay unchanged; empty,
  equal or reversed track pairs are rejected using lowercase-string ordering.
- Frame metadata replay through `frame_buffer.replay` and
  `python -m company1.ingestion.frame_buffer replay <file> --camera <id>`
  (#599, FR-142). The entire input is checked before writing unchanged lines
  into the rolling buffer, using current UTC file times without pacing.
  Cameras configured for live frames and non-frame messages are refused.
- `read_frames` in `company1.ingestion.frame_buffer`: frame-based detectors
  follow one camera's frame buffer as frame records, rejections and gaps,
  with a cursor to resume from (FR-139, #598).
- Frame metadata retention cleanup at capture startup, before the first frame,
  and every 10 s (#596, FR-140, SC-011). Files more than 590 s old by their
  filename start time are deleted to enforce the fixed 600 s maximum, without
  waiting for readers. Video-buffer cleanup behavior is unchanged.
- Pure potential tailgating identification at or below the configured proximity
  threshold, with sorted track ids and configuration version (FR-125, #539).
- Pure tailgating zone minimum-distance calculation for two completed Human
  tracks, using exactly matched timestamps with both centres in selected
  grid cells and the earliest timestamp for equal minima (FR-124, #538).
- `normalise_frame` turns one frame-buffer line into one `frame` record or one
  rejection for frame-based detectors (#597, FR-139), with the track
  normaliser's checks (data model 02, section 12). Camera configs get an
  optional `image`, `{"width", "height"}` in positive whole numbers; a camera
  without it cannot normalise frames.
- Frame metadata capture on a separate WebSocket per configured camera (#595,
  FR-138). `frame.v1` messages go unchanged to `FRAMES_DIR` (default
  `data/live/frames`), in files rotated every 10 s, never to the raw store.
  Track capture, status and reconnects stay independent. Both camera configs
  enable frames; the static frame topic is rejected. The lab setup uses a
  shared local folder. Deploy with #596's retention cleanup.
- `config/camera_1.json` and `config/camera_2.json` set `image` to
  2688 × 1512 after the lab check (W-T 46-354, ADR 0018 decision 7): each
  camera's boxes matched a person's pixel position in a snapshot within 5 %
  at the left and right of the view, so `normalise_frame` accepts their
  frames (FR-139, #605).
- Admin's Tailgating event has a Statistical view that edits the camera's proximity percentile threshold, a ratio above 0 and below 1, as `percentile` of `GET` and `PUT /cameras/{camera_id}/rules/proximity` with the version check and 409 of the other types (ADR 0016, update of 2026-11-10). It shows the API's defaults before a save, keeps invalid text at the field without sending it, has no zone grid and never changes the tailgating rule. Frontend only: the detector's use of the threshold is CT2's (FR-135, #520).
- Admin's statistical settings view shows the selected camera's learning/baseline status: whether learning is on, and per baseline (direction, dwell) its sample count and build time, from `GET /cameras/{camera_id}/baselines` (FR-084, #512, #527). Loading, failed and no-data states are shown distinctly. FR-085's insufficient-baseline warning is separate.
- `company1.derivation.pairs.PairingWindow` pairs each arriving completed Human track with the held tracks of the same camera that it overlaps in time, for tailgating and proximity (ADR 0019). Per camera, the window holds the tracks that ended at most 720 s before its anchor, the largest end time seen, which never moves back. Each pair is formed once, by its later-arriving track, using only track times, so a replay gives the same pairs in the same order. A track that ended more than 120 s before the anchor at its arrival is logged and counted per camera. `oldest_position` gives the earliest records position held, and `refill` rebuilds the window from there after a restart without forming pairs. Nothing uses it yet; the watcher is #591 and the statistical run #592 (FR-127, FR-124, #589).
- Learning in the statistical run (US-014, #528): while `learning_enabled` is
  on, each full `learning_update_minutes` of record time rebuilds a camera's
  direction and dwell baselines from every scored track whose `end_time` is
  in the last `learning_window_days` (`company1/statistics/learning.py`).
  Each learned baseline gets a new id and a manifest with `source: learned`
  and the window, and applies from the next record.
- A learning rebuild with fewer than `n_min` tracks keeps the previous
  baseline of that feature and logs that it was insufficient (#530, FR-074).
- A learning rebuild runs in a background thread, so the live run never
  waits for it (#529). Its baselines apply from the first record read after
  it finishes, and the history stores that record. A failed rebuild logs an
  error and keeps the previous baselines. A rebuild cut off by a stop starts
  again at the next start, and one that ends after learning was switched off
  is dropped. A `--once` catch-up waits for it, so replays give the same bytes.
- Man down event mapping and publication through the shared event identity and rule snapshot publisher, preserving each detection's first lying time, box, ratio and configuration/schema versions. Retries keep published lines unchanged; W-T 46-222–225 cover mapping, distinct transitions, configuration changes and real PostgreSQL/API/feed delivery. Documents the CT1/CT5 media and review handoff, corrects its fictional event ids and media paths to match the producer, and checks all four examples in W-T 46-222 (#552).
- On Admin, the Man down form has Save rule (FR-149 to FR-152): it sends Enabled and the four thresholds and durations of the shown camera to `PUT /cameras/{id}/rules/man_down`, an empty field as null, without checks of its own. While the save runs, Save rule is off and the status says Saving…; Rule saved. appears only after the service's success, and only if nothing was edited and the camera was not changed since. A 422 shows each message beside its field (`aria-invalid`, `aria-describedby`) and any other failure says Rule not saved; the entered values stay for a retry. Version checks (409) are not used (#514).
- Tailgating configuration type in the rule store, with grid cells,
  proximity threshold and enabled status checked by `checked_rule` against
  `config/defaults/tailgating.json`. Saves reuse the existing content hash
  and synced atomic replacement. The existing rule routes accept tailgating
  with strict request types and reuse the shared version check and error
  responses (#536).
- Activate the existing tailgating restart acceptance tests for FR-123 (#537). Delivery depends on #536 registering the tailgating configuration type in the shared store.
- `GET|PUT|DELETE /cameras/{camera_id}/rules/man_down` reads and saves a camera's Man down configuration (`enabled` and the four thresholds and durations) as `man_down.json` beside its rule files, through `ConfigurationStore` with the rule routes' version check and 409. Before a save, or after a delete, GET answers the defaults from `config/defaults/man_down.json` with `"saved": false` and `"version": null`. `checked_rule` runs #550's FR-177 checks and raises `RuleErrors`, so a 422 names every wrong field (both thresholds when `lying_ratio_threshold` is not below `upright_ratio_threshold`), and a rejected save keeps the saved file. Nothing in `statistics.json` changes, and the completed-track watcher ignores the file (FR-177 to FR-179, FR-181, #551).
- Per-camera, per-track Man down confirmation in `ManDownDetector`, using frame timestamps, inclusive posture thresholds and explicit configuration. Preserves the first lying observation for internal detections, suppresses repeats until confirmed upright, ignores replayed file/line positions with bounded per-camera bookkeeping, removes ended/stale tracks and resets evidence on clock reversal or a new configuration version (#549). Runtime and event publication remain separate.
- `company1.statistics.proximity.identify_proximity_anomaly` identifies a statistical proximity anomaly when an observation's percentile rank is at or below the threshold (a share from 0 to 1, the camera's configured `percentile`); a rank exactly equal to the threshold is an anomaly. The anomaly names both tracks (`object_track_id`, `related_track_id`) with the camera, minimum distance, its time, the rank, the threshold and the baseline id. Nothing calls it yet; publishing is #546 (FR-130, #545).
- `company1.rules.man_down.validate_configuration` checks a Man down configuration against FR-177, using the requirement names `R_lying`, `R_upright`, `T_upright` and `T_lying` (seconds). Each value must be a finite number greater than 0 (`positive_finite`), and `R_lying` must be below `R_upright` (`threshold_order`, naming both thresholds). It returns `[]` or one `{field, code, message}` per violation, with no defaults, upper limits, swapping or clamping, and it saves nothing. Data model 01, section 5, says how the configuration layer uses the result. `checked_rule` calls it for Man down saves (#551) (#550).
- `proximity` configuration type: each camera's `percentile` (FR-130's threshold), `n_min` and `timezone` are saved as `<RULES_DIR>/<namespace>/<camera_id>/proximity.json` through `PUT|GET|DELETE /cameras/{camera_id}/rules/proximity`, with the rule version check and 409 `version_conflict` (FR-117). The checks are in the shared `checked_rule`: exactly the three fields, within the limits of the new `config/defaults/proximity.json` (`percentile` default 0.02, above 0 and below 1, recommended at most 0.2; `n_min` default 50, 10 to 1000; `timezone` default `Europe/Stockholm`), and an invalid save answers 422 and keeps the saved file. Without a saved file the GET answers 200 with the defaults, `"saved": false` and `"version": null`; with one, the file and `"saved": true`. The other rule types still answer 404 `rule_not_found`. The API does not start without `proximity.json`. The detector reading the file is #592 (ADR 0016, update of 2026-11-10, #588).
- Per-camera, per-track Man down confirmation in `ManDownDetector`, using frame timestamps, inclusive posture thresholds and explicit configuration. Preserves the first lying observation for internal detections, suppresses repeats until confirmed upright, ignores replayed file/line positions with bounded per-camera bookkeeping, removes ended/stale tracks and resets evidence on clock reversal or a new configuration version (#549). Runtime and event publication remain separate.
- `company1.statistics.proximity.identify_proximity_anomaly` identifies a statistical proximity anomaly when an observation's percentile rank is at or below the threshold (a share from 0 to 1, the camera's configured `percentile`); a rank exactly equal to the threshold is an anomaly. The anomaly names both tracks (`object_track_id`, `related_track_id`) with the camera, minimum distance, its time, the rank, the threshold and the baseline id. Nothing calls it yet; publishing is #546 (FR-130, #545).
- On Admin, the Tailgating editor has a field Maximum distance between people (FR-133): the largest distance between two people's box centres, as a share of the image size from 0 to 1 (0.1 is a tenth of the image). It shows `maximum_distance` from `GET /cameras/{id}/rules/tailgating`, or stays empty, as the UI sets no default. An empty, non-numeric, zero or negative entry is marked beside the field and kept as typed; the UI sets no upper limit. Like the rest of the tailgating editor it is not saved yet: saving and range checks come with CT2's tailgating configuration (FR-122). Test 46-129 stays an expected failure until it is fixed (#629) (#519).
- `company1.rules.man_down.validate_configuration` checks a Man down configuration against FR-177, using the requirement names `R_lying`, `R_upright`, `T_upright` and `T_lying` (seconds). Each value must be a finite number greater than 0 (`positive_finite`), and `R_lying` must be below `R_upright` (`threshold_order`, naming both thresholds). It returns `[]` or one `{field, code, message}` per violation, with no defaults, upper limits, swapping or clamping, and it saves nothing. Data model 01, section 5, says how the configuration layer uses the result. Nothing calls it yet; the configuration service is #551 (#550).
- Level 1 check `tests/python/level1/verification/test_wt_ids.py`: a W-T ID is used in only one test file (Python or UI) and has at most one row in the test report (#613).
- `company1.statistics.proximity.percentile_rank` gives the percentile rank of an observed minimum distance against the selected baseline hour: the share, from 0 to 1, of that hour's distances at or below it. Distances equal to the observed one count in full, so the rank is exact and the same inputs always give the same rank. Nothing calls it yet; the anomaly decision is #545 (FR-129, #544).
- `company1.statistics.proximity.build_proximity_baseline` builds a camera's proximity baseline from #541's observations: the sorted minimum distances of each local hour 0 to 23 in the camera's time zone, with an hour usable only when it holds at least `n_min` observations. Its id is the first 16 hexadecimal characters of a SHA-256 over its other fields, so the same observations and settings give the same baseline in any order. `save_proximity_baseline` writes it to `<BASELINE_DIR>/<camera_id>/proximity/<id>.json` and never replaces a saved file, so a rebuild adds a baseline (AD-07, AD-10). Nothing calls it yet; the baseline command is #590 (FR-182, #542).
- Pure Man down observation validation and image-corrected height-to-width ratio in `company1.derivation.man_down.observation` (FR-162/168, #548). Invalid geometry and non-person detections supply no observation; track state and production frame integration remain with their callers. Activates W-T 46-100 to 46-105.
- `GET /cameras/{camera_id}/baselines` lists the run's direction and dwell baselines with saved detector settings, sample counts, UTC data periods and learned/built source; each feature uses its latest history entry containing its baseline key, ignoring later unrelated versions such as proximity. Unreadable baselines are omitted and logged (#527).
- Man down defaults file `config/defaults/man_down.json` (starting values, provisional until the camera test; G_max as the backend-only `max_gap_seconds`) and fictional configuration API examples in `tests/data/expected_results/ct4/configuration-api.json` for `/cameras/{camera_id}/rules/man_down`: defaults when nothing is saved, a save, a saved configuration, a 422 and a 409. Fictional Man down events as the Query API returns them, with clip pending or ready and reviewed or not, in `tests/data/expected_results/ct4/events-api.json`. Data model 01 records the Man down configuration, its defaults and how a saved version takes effect (section 5), and `attributes.ratio` on Man down events (section 4.2) (#547).
- `company1.statistics.proximity.select_proximity_baseline` selects the baseline an observation is compared with: the saved proximity baseline of the observation's camera, at the observation's hour in the camera's time zone. The selection holds `baseline_id`, `camera_id`, `hour` and that hour's `distances`. With no baseline for the camera, or an hour that is not usable, nothing is selected, so no anomaly can result. Nothing calls it yet; pairing tracks in the statistical run is #592 (FR-128, #543).
- Camera 2 fixtures and selectable camera IDs for the #200 direction and #418 Long dwell demo generators. Both demos retain camera 1's data, build separate baseline/manifest pairs per camera, and document isolated and combined two-camera runs. Regression checks cover reproducibility, simultaneous scoring, per-camera sensitivity changes and rejection of another camera's baseline (#421).
- `README.md` has a guide to adding a new event type, for CT2 and CT4. It covers where a rule or statistical detector goes, how to register its configuration type in `ConfigurationStore` and add `config/defaults/<type>.json`, its own `<type>.json` file (never keys in `statistics.json`), the rule route and version check, how events are published, and which tests to copy (#533).
- `company1.statistics.proximity.pair_minimum_distance` gives the minimum distance between two completed Human tracks of one camera, over the whole view and regardless of the tailgating zone: only path points with exactly the same timestamp in both tracks are compared, the distance is Euclidean between box centres in normalised image space, and equal distances give the earliest timestamp. The observation holds `camera_id`, `object_track_id` (the smaller track id, compared in lowercase), `related_track_id`, `min_distance` and `t`, as the two-track events of data model 01, section 4.2. Nothing calls it yet; the proximity baseline and detector build on it (FR-127, #541).
- ADR 0018 (proposed, #567) for frame-by-frame metadata: capture writes `frame.v1` unchanged to a rolling buffer outside the raw store and deletes it after the FR-140 limit, each frame-based detector runs as its own process and normalises the lines with `normalise_frame`, and the camera config gets the image's size for Man down's height-to-width ratio. Data model 02 (v0.15) section 12 defines the frame record and the facts about frame data, and data model 01 (v0.10) the camera config's `image`. It becomes accepted when the requirements owners decide R1 and R2 (#463, #465).
- `.env.example` sets `BASELINE_DIR=data/real/baselines` for the lab computer, beside `DETECTOR_CONFIG_DIR`, so both CT3 folders are named in one place. On staging both are on the data volume (`/data/statistics`, `/data/baselines`) since #201 (FR-095, #526).
- Report-only nightly quality pipeline on `main` (`scripts/nightly.yml`): with `NIGHTLY=true` (the 02:00 schedule, or *Run pipeline* to try it) only the `nightly` matrix job and `nightly-report` run, never as a merge gate. Nightly tests (`tests/python/nightly/`, `--run-nightly`) record values with the `nightly_metric` fixture; `scripts/nightly_report.py` writes `nightly.json` and `quality-report.md` and lists suites without results. The schedule adds the results to the status page's new "Nightly quality" section, which later publications keep. The first suite is a smoke test (W-T 45-43) (#420).
- On Admin, the event Tailgating shows a tailgating zone editor for the camera (FR-132, FR-134): click or drag over cells to add them to the zone or remove them, an Enabled checkbox that leaves the cells as they are, the grid resolution choice with its confirmation, and Clear grid. The marked cells turn orange, as in Forbidden zone, while Enabled is on, and an (i) beside Enabled explains it. It reads `GET /cameras/{id}/rules/tailgating` like the other grids, but nothing is saved: the API has no tailgating type yet (its 404 shows an empty editor), and the distance setting (FR-133) and the load and save handoff from CT2 (FR-122, FR-123) are later work. The chosen event and detector now stay when another camera is chosen (#513).
- On Admin, the event Man down shows its settings form (FR-146 to FR-148): an Enabled checkbox and the lying confirmation duration in seconds, and an Advanced settings section, open at first, with the upright ratio threshold, the lying ratio threshold and the upright confirmation duration in seconds. Closing Advanced settings keeps its values. The detector is Rule-based only. It reads `GET /cameras/{id}/rules/man_down` (ADR 0016), and a 404 shows empty fields, but nothing is saved: loading and saving through CT4's configuration contract (FR-144, FR-145, FR-149 to FR-152) and the glossary help (FR-153) are later work. Test 46-250 stays an expected failure until the tests agree on whether Advanced settings starts open (#630) (#511).
- On Admin, a Clear grid button under the camera image empties the shown Wrong way or Forbidden zone grid after a confirmation, without changing the mode, the resolution or the other grid. The cleared grid is an unsaved edit: the saved rule stays until Save rule, which then disables it (FR-105). The button is off while the grid has no marked cells (#425).
- The app pod runs the statistical detector as the container `statistical` (`python -m company1.derivation.statistical run --records $(RECORDS_DIR) --out $(DERIVED_DIR)`), so its events reach the loader and `GET /events` with `detector: statistical` and their `anomaly`. The ConfigMap sets `DETECTOR_CONFIG_DIR=/data/statistics`, shared with the Query API so statistics saves now work on staging, and `BASELINE_DIR=/data/baselines`. The container has no probe; the run now also logs each camera's missing or unusable baseline at start, not only at its first record. The image smoke check builds camera 1's #200 demo baseline in the image and checks its event through the API, and `docs/deployment/README.md` describes the first statistical setup on staging (#201).
- On Admin, an (i) button beside Event, Detector, Mark cells as, Grid resolution and the Long dwell time opens a short explanation of that setting over the settings beneath it, so nothing on the page moves. A click, a tap or Enter/Space opens it; Esc, a press outside or the (i) again closes it, and at most one is open. Opening one changes no setting and fits a phone screen (#424).
- Nightly `performance` suite and `nightly-performance` job: a generated, fictional ten-minute single-camera stream (120 tracks, 30 wrong-way events) replays once at speed 1 through the whole stack and reports supplied, processed and dropped updates, input lag, replay duration, notifications and playable clips in the nightly report. The replay runner takes its length, speed, recording and expected events from `REPLAY_*` variables; the merge replay keeps its defaults (#661, NFR-004).
- On Admin, Clear all rules in the heading deletes the selected camera's five rule configurations in one confirmed step, also Tailgating and Man down, which have no Delete rule. A type that could not be cleared is named with the API's message and keeps its saved values. Statistical settings and the proximity threshold are left alone (#671, FR-108).
- `GET /cameras/{id}/baselines/{feature}/distribution` answers a camera's Long dwell (`dwell`, for an `hour`) or Wrong way (`direction`) baseline as histogram bins, with the cut-off or the flagged directions the statistical detector applies under the saved setting or a previewed `dwell_percentile` or `alpha`. The cut-off and flags come from the functions the detectors use; below `n_min` nothing is flagged. Documented in data model 02, section 2.11 (FR-097, #675).
- On Admin, Long dwell / Statistical charts the baseline above Save settings: an hour selector (starting at the camera's current hour), a histogram of the past stays the detector compares with, a dashed cut-off line, and a sentence saying which stays are flagged, or that the whole day is used, or how many more tracks are needed. Changing the level or the typed `dwell_percentile` previews the chart, labelled "Preview, not saved", asking `GET /cameras/{id}/baselines/dwell/distribution` at most once per 300 ms (FR-097, #676).
- Nightly `performance` suite reports the notification latency p50, p95 and maximum (target <= 1 s, met only when the maximum is) and how many of the 30 events got a measured notification; an event without one counts as missing (#662, NFR-001).
- On Admin, Wrong way / Statistical charts the baseline above Save settings as a histogram: one bar per direction bin, as high as its share of tracks, with a dashed line at `alpha` and an arrow for the image direction at each multiple of 45° (0° right, 90° up), and a compass over the camera still shows the same directions, with the flagged ones shaded red. Bins are named by degree range and, on multiples of 45°, by image direction; flagged bars are hatched in the alert colour and listed in a sentence with their track counts and the rule, or the text says how many more tracks are needed. Changing the level or the typed `alpha` previews the chart, labelled "Preview, not saved", asking `GET /cameras/{id}/baselines/direction/distribution` at most once per 300 ms (FR-097, #677).
- Nightly `performance` suite reports the clip latency p50, p95 and maximum, from the later of the event's video and metadata to the clip playable in the UI (target <= 2 s, met only when the maximum is), and how many of the 30 events got a measured clip; an event without one counts as missing (#663, NFR-002).
- The frame runtime discovers team-owned adapters with isolated failures,
  complete-frame delivery, independent camera cursors and basic state restoration
  (#832). Event publication and durable recovery follow in #833 and #834.
- Add an obligatory fast frontend test job for changes to the UI and its test
  inputs. Rule, grid and statistics checks run against production React code
  and report their results to GitLab and the development overview.

- Frame adapters publish owned rule and statistical snapshots, with optional
  event-type filename overrides, ownership/kind checks and event-ID deduplication.
  Legacy publisher destinations and existing snapshot lines are preserved (#833).

- Frame adapters commit whole-detector state, camera cursors and pending events
  atomically, publish committed events before new frames, and acknowledge them
  separately. Failed attempts restore the latest checkpoint without undoing
  another camera's committed progress (#834).

- `python -m company1.ingestion.sender` uploads the lab computer's raw metadata, frames, video and camera status to staging's `/uplink/` over HTTPS, resuming from the receiver's file sizes after an outage or restart. Raw hours before `UPLINK_RAW_SINCE` are never sent, and frames and video older than 590 s are skipped (FR-183, IF-008, #724).
- `config/defaults/vehicle_exit_entry.json` holds the ten starting values of
  the vehicle exit and entry rule, checked by `checked_rule`. The new
  `frame_detectors/vehicle_exit_entry` module's `configuration()` returns them,
  or `None` with a log line naming the missing file or invalid value (#861).

- Gathering has its own defaults and parameter metadata, shared API/store
  validation and versioned atomic camera configuration, with unsaved defaults
  that create no files and leave other configuration types unchanged (#882,
  FR-240).
- `company1.statistics.gathering` holds Gathering's shared group function:
  `form_groups` returns every maximal group of at least `n_min_group` people
  within `r_gather` of the centre of their smallest enclosing circle, and
  `is_group_eligible` rejects a group whose members all started inside it
  (FR-218, FR-221). Data model 02, section 12.7 records the contract (#873).
- The statistical run judges Gathering groups of completed Human tracks: each
  track holds its last recorded position through path gaps, a group's moment
  is the first time it has stayed within `r_gather` for `t_confirm`, and it is
  judged once when the moment is 720 s old in record time (FR-225 to FR-228).
  Data model 02, section 12.9 records the contract (#875).

- Gathering's live frame adapter confirms groups around a fixed centre with
  retained Human eligibility and first positions per camera/track, uses the
  group's members and box at the confirming frame, and restores confirmation
  progress on restart. It reuses the shared runtime and group function;
  scoring and publication remain separate handoffs (#874, FR-219 to FR-221).
- Vehicle exit/entry latches vehicle and person classes per camera using the
  configured confidence threshold, starts persons at their first qualifying
  detection and ends them on TrackEnded or a gap strictly above the configured
  tolerance (FR-263, FR-264, FR-265, #862).
- `GET /cameras/{id}/rules/gathering` also answers `sensitivity_level`,
  `parameters` and `levels`. Its PUT requires `version` and
  `sensitivity_level`, and a named level sets `gathering_percentile` from the
  level table (FR-239, FR-242, #883).

- Gathering learns each judged completed-track group's size once per camera
  and local hour, independently of the statistical learning switch. Track
  baselines have manifests, window expiry, group-aware rebuilds, queued CLI
  activation and recovery history; successful insufficient rebuilds replace
  old data while failed rebuilds retain it for retry (#876, FR-229/FR-237).
- High speed rule and statistical events preserve their track references and
  speed evidence in separate atomic snapshots, with deduplication by canonical
  event ID (FR-192, #901).
- Deliver High speed events (#920): the Query API returns `loaded_at`, and
  Events lists Vehicle and Human High speed events with class, detector,
  reason, speed and threshold in image units per second, confirmation time,
  baseline and percentile for statistics, and the processing time.

- Add per-camera vehicle proximity, observed stopped-state windows and expiry
  of remembered vehicles using the vehicle exit/entry defaults (#863,
  FR-266, FR-267, FR-268).
- Tailgating's rule settings have Minimum and Maximum time between passages
  (s), with the labels and help of `config/defaults/tailgating.json`; a value
  outside 0 <= minimum <= maximum <= 60 is shown at its field and blocks Save
  rule (FR-133, #856).
- Emit `vehicle_exit` when a person track of at least the minimum length
  starts next to a stopped vehicle, and `vehicle_entry` when one ends next to
  it, with the person's first or last time and box and the nearest vehicle by
  centre distance (FR-261, FR-262, FR-271, #864).
- Build the Overcrowding event (`overcrowding_event`) for
  `overcrowding.statistical.jsonl`: the smallest counted track, every counted
  track in `attributes.track_ids`, the box around them and a `people_count`
  anomaly with its threshold and `baseline_id` (FR-260, #846).

- The lab upload receiver stores metadata, rolling frames/video and camera
  status with resumable appends, durable whole-file publication, full-volume
  rollback, one-second retention cleanup and clock checks (#710, FR-183,
  IF-008, SC-011, SC-012).
- Admin has a Gathering editor: the saved or default Enabled state and
  sensitivity level, and in Advanced settings radius, confirmation time,
  minimum group size and learning window, with the API's labels, help and
  ranges. Save settings sends the loaded version; a 409 offers to reload
  (FR-244, #886).
- Learn the frame-based Gathering baseline per camera and local hour in the
  live adapter's committed state, and publish a copy and manifest under
  `BASELINE_DIR/<camera_id>/gathering/` (#877).
- Score each judged Gathering group's size against the frame or track
  baseline of its camera and local hour before learning it: inclusive midrank
  at `gathering_percentile`, one integer group-size threshold, and no score
  for an insufficient baseline or a disabled camera. Nothing is published yet
  (#878, FR-230 to FR-233).
- Compare ready Gathering frame/track baselines with the shared integer
  threshold and persist immutable hourly checks in the track manifest. Both
  paths select publication by the group's moment, including delayed input
  and restart, while suppressed groups still learn (#879, FR-223/224/283).
- Statistical High speed: the statistical run scores each completed `Human` or `Vehicle` track whose class has statistical High speed on against its camera's High speed baseline, and publishes a statistical `high_speed` event to `high_speed.statistical.jsonl` when its highest speed held for `t_speed` is strictly above its class and local hour's threshold, with fewer than `n_min` baseline tracks giving none. W-T 47-CT5-86 to 47-CT5-98 are no longer expected failures (FR-188, #929).
- Continue Gathering episodes in both paths: a group within `r_gather` of an
  episode's fixed common point and at most `t_gap` after its last group (both
  included) refreshes it, and each path publishes at most once per episode.
  The frame adapter keeps the episodes in its committed state and the
  statistical run beside each camera's cursor, so a restart or the 600 s
  track split does not decide a gathering again. Nothing is published yet
  (#880, FR-234, FR-238).
- Overcrowding counts the people in each observation: every distinct track id
  that is Human in the frame or was Human earlier in the same track, from a
  per-camera memory that every frame updates, that drops ended tracks and
  that a camera reset clears. The observation also holds the counted
  `track_ids` and their `boxes` (FR-253, #839).
- Overcrowding treats an interval without a valid frame as a missing
  observation: it has no observation, so nothing is learned or evaluated for
  it, and a gap of more than 5 s does not make an interval with a valid frame
  missing (FR-254, #840).
- Gathering baseline readiness: `GET /cameras/{id}/baselines` lists a Gathering entry per track/frame input with its groups for the current local hour, `n_min_baseline`, `active` and `counts_by_hour`, plus the `gathering_path` that applies now; `GET /cameras/{id}/baselines/gathering/distribution` answers an hour's group sizes with the threshold and flagged sizes from the shared scoring, also for a previewed `gathering_percentile`. Admin's Gathering view shows whether Gathering is active and the group-size chart. W-T 47-CT4-136 to 47-CT4-142 are no longer expected failures (FR-245, FR-084, FR-184, #887).
- Vehicle exit and entry emit complete rule events with deterministic IDs and a defaults-derived configuration version, and retain emitted-event history when the camera's active tracks are reset (FR-272, FR-275, FR-277, #865).

- Guard vehicle exit and entry by the person's image-edge margin and keep
  independent emitted-event histories per camera and person across resets
  and JSON checkpoints (FR-269, FR-270, FR-281, #866).
- Build canonical Gathering events for both producer paths, retaining the
  confirmed group, versions and scoring evidence. Publish separate frame and
  track snapshots with canonical-ID deduplication and retry saved pending
  payloads unchanged after restart (FR-235, FR-236, FR-287, #881).
- The Events type filter always offers High speed, and an event the feed
  delivers again is notified only once (FR-213, FR-215, #904).
- Run the upload receiver, Man down and frame rules on staging, with a
  separate `/uplink/` password, four-Secret deployment checks and explicit
  ephemeral-storage budgets (FR-183, IF-008, SC-011, SC-012, #711).
- Detect vehicle entry when a newly tracked car starts near an ended person track within the configured wait and then drives off (FR-288, #867).
- Delete one event from the Events page, with its clip and image; a reload
  or replay does not bring it back (SC-013, #949).

- Present Gathering notifications, Home, Events and Timeline as groups; show
  all member IDs, group location, size, percentile rank and baseline in event
  details independently of media availability, and register its filter (#889).
- Vehicle exit and entry run in the frame rules runtime: frames publish
  `vehicle_exit` and `vehicle_entry` on the completing frame from the
  defaults file alone, and a restart restores active tracks and both emitted
  histories (FR-273, #868).
- Learn the Overcrowding baseline: each observation's count, zero included,
  is one sample per camera and local hour, learned once, with a new
  `baseline_id` when `interval_seconds` or `timezone` changes, and
  `baseline_copy` gives the content of the copy for readers (FR-255, #841).
- Add per-camera High speed settings in Admin for Human and Vehicle, with separate live rule and completed-track statistical controls, service-provided settings help, and versioned saves (FR-193 to FR-195, #919).
- Mark an Overcrowding observation `ready` only when its camera and hour had
  `min_samples` samples before it; a not-ready one has no threshold, is not
  high and is still learned (FR-256, #842).
- Classify a ready Overcrowding observation as high when its count strictly
  exceeds the nearest-rank 95th percentile of its hour's samples before it,
  with `threshold(histogram, percentile)` (FR-257, #843).
- Filter the event list by Vehicle exit or Vehicle entry and show when their detection cannot run on a camera without frames (#869).
- Show the nightly quality section as one row per NFR with Met/Missed, a trend chart of up to 60 retained nights that grows with Show details, and (i) texts from the nightly tests (#1073).
- Show High speed save feedback in Admin: saved only after the answer, a 422's messages at their class and field with the input kept, and on a 409 an explanation with Reload saved settings (FR-211, #903).
- `GET /cameras/{camera_id}/baselines` reports High speed statistical
  readiness per class and hour (sample counts and which hours have reached
  `n_min`), read live from the saved baseline and configuration like #928/#929,
  with no versioned history (FR-189, #930).
- Admin's Statistical High speed view shows that readiness as one table per
  class with a row per local hour, its track count and Active or Insufficient
  baseline, as status rather than an error (FR-189, #930).
- Apply a newly saved High speed configuration version without a restart: the rule restarts only the pending confirmations of a class whose rule settings changed, and statistical High speed scores a class only while its baseline is compatible, reusing stored samples for a percentile or `n_min` change (FR-210, #902).
- Overcrowding decides one event when two consecutive 10-second intervals are both high, with the first high observation's frame_time as event_time; a missing, not-high or not-ready interval breaks the run (FR-258, #844).
- Overcrowding suppresses further events for a camera while one is active, until a ready observation is at or below its threshold; a missing interval or a not-ready observation does not end it, and a camera reset clears it (FR-259, #845).
- Overcrowding runs in the frame rules process on every camera of the camera config, from `config/defaults/overcrowding.json` (`interval_seconds` 10, `percentile` 95, `min_samples` 30, `timezone` Europe/Stockholm) checked with `checked_rule`, and publishes to `overcrowding.statistical.jsonl`; it has no saved rule, API route or UI, and a missing or invalid defaults file disables Overcrowding alone with an ERROR log line. Its state over a restart is #847 (FR-252, FR-256, FR-257, #848).
- A saved Tailgating configuration without source cells, destination cells, `min_delta` or `max_delta` (such as a sprint 3 file) is unconfigured until saved again: its GET answers 404, the watcher identifies no Tailgating there and logs that once per camera, and the old file is kept (FR-285, #851).
- Passage-based Tailgating is verified end to end: completed tracks through the watcher, loader and GET /events give one event per follower passage (one leader, two leaders, follower first) and none below `min_delta`, above `max_delta`, at equal times, while disabled or with a sprint 3 file (FR-124 to FR-126, FR-285, #858).
- `config/defaults/dead_zone.json` holds the Dead Zone Detector's Sprint 4 settings: time zone `Europe/Stockholm`, minimum coverage 0.9, minimum observed prior dates 7 and maximum Human-presence share 0.05 (FR-296, #1075).
- Dead Zone keeps, per camera and local date-hour of `frame_time`, a Human-presence flag (any track Human under FR-253), its coverage (healthy 10-second intervals closed with an occupancy sample) and, once a frame of a later date-hour completes it, whether it is observed: flagged, or coverage at least `min_coverage` of 360 expected intervals (720 for the repeated daylight-saving hour; the skipped hour has none). All date-hours are kept, as aggregates only (FR-289, #1076).
- ADR 0023, proposed: group the detections of one person and event type into incidents for the Detection History counts, keeping one notification per detection (FR-348 to FR-361).
- System specification: import published sprint 4 requirements FR-185 to FR-288 for CT1–CT5 and synchronize revised FR-084, FR-085, FR-122, FR-124 to FR-126, FR-132, FR-133, FR-136 and FR-184 with GitLab, preserving source wording and metadata.

- System specification: add source user stories US-018 to US-035 from the internal requirements workbook, refresh requirement backlinks and align US-014 with FR-070; preserve US-001/US-005 and flag source conflicts for review.

- System specification: add requirement backlinks to US-001 and US-005 without changing their story text, acceptance criteria or open questions.
- System specification: import draft NFR-006 to NFR-015 from the internal requirements list, retaining source wording, metrics, targets, priorities and verification methods; preserve NFR-001 to NFR-005.

- Add CT4 Sudden scatter requirements FR-297 to FR-333 to the System Specification, preserving their user-story links and dependencies and marking all 37 as Draft.

- Add missing system specification stories US-036 and US-040–US-044 from the latest requirements workbook; clarify method display versus incident grouping, derive US-043 acceptance criteria from FR-348/FR-349 and include the confirmed per-camera Bag handover switch.

- Synchronise 39 missing GitLab requirements (FR-289–FR-296 and FR-334–FR-364) into the system specification with unchanged IDs and descriptions, retain explicitly stated statuses and connect them to their associated user stories.

- Import GitLab requirements FR-370–FR-383 for Gathering and Sudden scatter into the system specification and link them to US-031, US-032 and US-038.

- Add registered Draft requirements FR-386–FR-389 for US-041/US-042 method indication and Event List filtering, preserving the separate Detection History filter semantics.

- Draft US-046 and FR-400–FR-414 for the separate blocked_view visual check under proposed ADR 0024, with confirmation defaults and recovery behaviour for review; existing statistical Camera obstruction requirements remain unchanged (#1264).

### Changed

- The Admin page's rule hooks and editors are moved, unchanged, from
  `pages/Admin.jsx` into their own files under `pages/admin/`; the page
  behaves as before (#667, FR-103).
- System specification: IF-008 adds the HTTPS upload from the lab computer to the deployed system, including each camera's connection status (FR-183, #691). SC-011, SC-012 and SC-013 now cover the deployed system: frames are kept in rolling buffers on both computers for at most 600 s from when the lab computer received them, and when the project ends all video, event images, raw metadata, track records and events are deleted on both computers. NFR-001 counts from when the deployed system receives the track update.
- The Architecture Notebook describes sprint 3: frames and the frame-based
  detectors (AD-20), pairs of completed tracks (AD-21), the six configuration
  types, learning, the statistical run on staging, the five teams, and the
  requirements up to FR-182; the direction view is redrawn for sprint 3 (#660).

- `README.md` says what the system does, names its parts, gives the steps to
  run it on the lab computer and links to the deployment guide, the ADRs, the
  data models and the system specification. `docs/requirements` is removed:
  the requirements are in the system specification, and `AGENTS.md` and the
  QA plan point there. The changelog groups earlier entries under dated
  sprint headings; new entries still go under Unreleased (#534).
- Share rule validation between the API and store through `checked_rule`, reporting every invalid field (#577).
- The CT3 baseline command reads the camera's saved statistics settings, or the defaults for a camera without a saved file, for both direction and Long dwell, as the run does; `--config` is removed and is rejected with an error. `DetectorConfig`, `DETECTOR_FIELDS` and `load_detector_config` are removed; the shared settings reader now normalizes `k`, `n_min`, `alpha` and `d_min` and rejects invalid values naming them, as `load_detector_config` did (#198). `learning_settling_minutes` is removed from the statistics settings and defaults: a saved file, a save or the run's settings history that still holds it is read without it, and the next save writes the file without it. W-T 46-58 to 46-61 are no longer expected failures (#525).
- On Admin, Man down shows "Loading Man down settings…" while the selected camera's settings are read, and that they are not available when the read answers 404 or fails, without its form, instead of an empty form with Enabled off. W-T 46-360 is no longer an expected failure (FR-144, #515).
- On Admin, the Man down form's Advanced settings section is closed at first and stays open or closed when another camera is chosen; opening it shows the upright ratio threshold, the lying ratio threshold and the upright confirmation duration. The #511, #514 and #515 tests open it before using those fields, and 46-250 is no longer an expected failure (#630).
- Move statistics settings to ConfigurationStore with legacy-file fallback and preserve all statistics versions; check optional rule PUT versions atomically (#524).
- Data models 01 (v0.13) and 02 (v0.17) record the frame message as the camera sends it: an empty frame has no `detections` key, a detection's `class` can be missing, and each `track_events` entry is `{type, object_track_id}` (data model 01, section 3.2; data model 02, section 12.5). Data model 02, section 12.2, maps the camera message to the frame record field by field, with the required fields and the names their rejections use, such as `missing_field:data.timestamp` and `missing_field:detections.class.score`. ADR 0018 and section 12.5 record three remaining copies of camera 1's frames, found on a team member's laptop and deleted on 10 November 2026 (#597).
- CI uses about half the compute minutes. A push to a branch other than `main` starts no pipeline, also before the MR exists: the MR pipeline verifies the branch, and *Run pipeline* still works on any branch. `ui-level2-test` runs only when the change touches its inputs (`ui-paths` in `scripts/test.yml`: `src/frontend/`, `tests/frontend/`, `tests/data/mocks_data/ui/` and the CI files); otherwise `deploy-status` gets `UI_CHECKS=not_required` and the status page shows the shards as **Not required**. A new contract test fails if a mocked UI test reads a path outside `ui-paths`. The test plan (version 2.1), the QA plan and `AGENTS.md` describe the new rule (#583).
- System specification: SC-005, SC-011 and IF-001 allow the frame topic `com.axis.scene.frame.v1` (decision R1, #463). Its messages go only to a rolling buffer for frame-based detectors, never to the raw store, and are kept at most the FR-140 limit of 600 s (R2, #465).
- Sync and serialize rule configuration saves with per-type defaults (#523).
- ADR 0016 records the decisions of 9 November 2026: one function, `checked_rule`, checks a rule save, and both the API and the store call it, instead of validation in the API only (built in #577); `DEFAULTS_DIR` names the folder of the defaults files, `config/defaults` when not set (#578).
- ADR 0019 (accepted) pairs completed tracks for tailgating and statistical proximity: each detector that needs pairs keeps a window of the camera's completed Human tracks that ended within 720 s of the largest end time seen, inside the watcher and the statistical run; a pair is evaluated once, when its later track arrives, and a restart refills the window from the earliest records position among the held tracks. A pair without an equal timestamp gives no observation, proximity's configuration versions are kept in the run's history, and a track more than 120 s late is a known limitation. AD-04 in the Architecture Notebook points to it. ADR 0016's update of 10 November 2026: a configuration file is named after its type; `proximity.json` (`percentile`, `n_min`, `timezone`) and `tailgating.json` use `/cameras/{camera_id}/rules/{type}`; with nothing saved, `man_down` and `proximity` answer 200 with their defaults and the rules and `tailgating` 404; `checked_rule` covers every type and reports every wrong field in the 422's format; labels and help texts are required only for statistics (#578).
- ADR 0018 is accepted, after the requirements owners decided R1 (#463: the frame topic is allowed, only in the rolling buffer) and R2 (#465: 600 s, a strict maximum per frame). Capture also deletes frame files older than the limit as soon as it starts, and reads frames on a websocket connection of their own, with its own status file and `frames` entry in `GET /health/cameras`, so a quiet frame stream never reconnects the track topic or changes its status. CT1 adds a shared reader, `read_frames`, so no detector writes its own reading of the buffer. Data model 02 no longer says where the settings screen shows a setting's help text: CT5 decides (#510). Data models 01 (v0.11) and 02 (v0.16) and AD-02 in the Architecture Notebook record it; the frame buffer is not built yet (#581).
- ADR 0014, 0015 and 0016 and data models 01 (v0.9) and 02 (v0.14) record CT3's sprint 3 decisions of 8 November 2026. Learning rebuilds the baselines from every scored track, whether or not it produced an event, so it needs no settling delay and `learning_settling_minutes` goes. Each camera's statistics settings move to `statistics.json` beside its rule files, and one store saves all four files with a synced write. A rule save may send the `version` it loaded and gets 409 when that version is outdated. Each configuration type gets its own defaults file in `config/defaults/`, which holds the rule limits and the settings' labels and help texts; `config/detector_defaults.json` becomes `config/defaults/statistics.json`. A new event type gets its own configuration file and defaults file.
- Data model 01 (v0.8) defines the event types `man_down`, `tailgating` and `proximity` and their fields, adds a two-track event's `related_track_id` to its event id without changing any existing id, and records that a Man down event carries the frame detection's `object_track_id`, which the completed track lists in `frame_track_ids` (#555, FR-143). The planned `near_other_track` type and `relation` table are dropped.
- CT3 cleanup C3: the Statistical Anomaly Detector code moved, unchanged, into `company1.statistics`: `settings` (statistics settings, detector config, defaults, versions and the settings store, from `company1.config` and `company1.detector`), `direction` and `dwell` (scoring, from `company1.detector`), `baseline` and `run` (the commands, from `company1.derivation.statistical`). The rule store moved from `company1.ct2` to `company1.rules`, and `company1.derivation.wrong_way` is now `company1.derivation.geometry`. `company1.config` holds only the camera configuration. `python -m company1.derivation.statistical baseline|run` keeps working and forwards to `company1.statistics.run` until next sprint (#522).
- `Admin.jsx` lists each event on its own line in the unsaved-changes check before switching camera and in the Event (i) text, so event teams adding events in parallel do not edit the same line. Nothing on screen changes (#688).
- `AGENTS.md`: agents run only the tests that cover their change locally, and the GitLab pipeline still runs every test (testers keep the full local run). A new section 12 says how to add an event to the Admin page so parallel event teams get only trivial merge conflicts, and changelog lines go at the end of their subsection (#689).
- The README's guide to adding a new event type matches main after sprint 3's
  merges. The store example no longer passes `expected_version=None` for an
  unconditional save, which now means "nothing saved yet" and gives a 409 once
  the file exists. The guide describes `RuleErrors`, `DEFAULTS_WHEN_MISSING`,
  `None` entries in `RULE_TYPES`, and the three ways a rule detector runs: one
  track in the watcher, pairs of tracks in the watcher (ADR 0019), or frames
  in a process of its own (ADR 0018). The tests table adds the tests for
  each. Rule detectors go in `derivation/`, where they are on main, and
  `rules/` holds configuration only (#685).
- The Man down defaults come from the live camera tests of 11 and 12 November
  2026: `upright_ratio_threshold` 1.5 (was 1.8) and `lying_ratio_threshold`
  0.8 (was 0.7). Data model 01, section 5, records the evidence (#606).

- Separate Admin's saved-rule editing and new-rule creation into desktop tabs;
  creation offers only rule types not saved for the selected camera. Preserve
  rule drafts and independent statistical editing, and integrate the Admin
  module refactor from main (#664).

- Show only the selected Event's rule name, saved status and Open editor action
  beside the Admin camera heading. Remove the tabs and overview table, keep
  all Event choices in the existing panel, and preserve its selections and
  drafts when focusing the editor (#664).

- Document CT1's existing indefinite retention of completed-track records in
  Data model 02, verified by W-T 46-304 (#594, FR-081).

- Use "Wrong way" for the event name across the UI and "Rule-based" for the
  Events detector labels, keeping API identifiers unchanged (#670, FR-103).

- Keep the Admin layout stable across editors: each editor's actions and status
  are the last row of the settings panel, "Take new still" is the only button
  under the camera image, and on a wide screen the camera stays in view while
  the panel scrolls. A compact heading lets a short editor fit on the screen
  (#668, FR-103).

- System specification: the functional requirements now include the sprint 3 requirements from GitLab
  (FR-069 to FR-184), and FR-059, FR-093, FR-096, FR-097, FR-109 and FR-111 to FR-113 have their
  current GitLab text. IF-005 lets the operator see a statistical detector's baseline distribution
  and links FR-084 and FR-184 (#672, #674, #675, #709).
- Test report version 2.0, the end of sprint 3 (#721).

- Home shows the recent events and the latest event's evidence side by side
  from 1061 px wide, so the clip is in view without scrolling; the clip comes
  first in the evidence card and fills its width, and the card stays in view
  while the list scrolls and stacks under the list on narrower screens
  (#678, FR-035).

- Home shows one count line, "Today N · Yesterday N · Not reviewed N", or
  "No events today · last <time> · Not reviewed N", instead of "Available"
  above "loaded events today". Today and Yesterday count by local date, Not
  reviewed counts every loaded event without a review; Timeline keeps its
  Available line (#680, FR-035).
- Home shows each recent event's review state, "Not reviewed" or
  "✓ Reviewed", in its row, in the row's accessible name and in the evidence
  card, as the Events list does; a review made on Events shows on Home
  without a reload (#679, FR-047).

- Home rows no longer show the track id; the evidence card still shows it
  (#679).
- The developer GitLab workflow (version 1.0) follows the TDD labels
  (Ready for dev, In progress), removes `xfail` in the first commit, matches
  the current MR template, and lets the developer merge their own MR once
  the whole pipeline is green, since the tests and pipeline are the approval.

- Admin's Wrong way / Statistical and Long dwell / Statistical views each
  show only their own detector: its sensitivity levels, its own advanced
  settings next to the shared ones, its baseline status and warning, and its
  version in the saved message. Save still sends the complete settings, each
  statistics route is read once per camera, and switching between the two
  views discards unsaved edits (#672, FR-098).
- Level 4 (AI system test) is removed: test plan version 2.3, the disabled `ai-system-test` job and
  its stage, `tests/python/level4/` and the status page's Level 4 tile. The AI schema review at
  Level 3 stays. The human test (Level 5) is now Level 4, with the stage `level-4-human` (#720).

- Clicking a Home row, or pressing Enter or Space on it, selects it and shows
  its evidence in the card, titled "Event evidence", instead of opening
  Events. The newest event is selected until the operator chooses a row, the
  choice is kept when events arrive or it leaves the five rows, and "Open in
  Events" opens the selected event. Under the clip the card shows the event
  type and review state, the camera and the time, with the track id in the
  camera's hover title (#683, FR-035).
- Admin's Event choice is a compact list where each row shows the event's
  saved rule-based state for the selected camera; the heading's "Selected
  rule status" and Open editor are removed. Side by side, only the settings
  panel scrolls, so the page and the camera stay still (#697, FR-115).
- Clarify the Product Manager’s responsibility for communicating information, decisions, and action items from customer meetings to affected project members.
- Admin uses one kind of control: "Advanced settings" in Statistical and
  Man down is a button closed at first, shown as small text with a gear;
  selects, number and text inputs and checkboxes use the page's border,
  radius, height and focus ring; Detector and Mark cells as are boxes like
  the Event list, each keeping the height of its own text; action buttons
  are 6 px apart, as the boxes (#669, FR-103).
- Admin's baseline status is in plain words: the detector as the UI names
  it, active or not, the track count, the data period, whether it was
  learned or built and when, with times as "4 Nov 2026, 09:49" in the
  browser's time zone in every locale (#674, FR-084).
- The header is one row above 900 px: TrackLens, the navigation, then the
  status, which ends in "…" with its full text in a tooltip when it does not
  fit. "Live" before the status now reads "Status" ("No update for …" is
  unchanged). Each page starts directly under the header, without the grey strip
  and without the "TrackLens / …" label above its heading; Admin's heading
  has 28 px above and 20 px below it (#698, FR-020, FR-103).
- Home rows show the detector ("Rule-based" or "Statistical"), the track id
  in Events' short form (both tracks for a pair event) and the short time,
  with the full id and time in a tooltip. The evidence card shows the short
  track id too (#682, FR-035).
- Admin shows only applied settings: each editor opens with its saved
  settings, and choosing another event or detector with unsaved edits asks
  "Discard unsaved changes?" (Discard resets the editor, Cancel keeps it).
  The statistical settings and the proximity threshold show the unsaved line
  too, unsaved statistical settings ask before a camera switch, and reloading
  or closing the tab with unsaved edits warns (#673, FR-115, FR-103).
- A camera's Tailgating configuration is stored as grid resolution, source
  cells (A), destination cells (B), `min_delta`, `max_delta` (0 to 60 s,
  min at most max) and enabled; `tailgating_cells` and `proximity_threshold`
  are removed, and the defaults file holds a label and help text for both
  deltas (#850, FR-122, FR-123).
- Tailgating gives a completed person track its passage time:
  `configured_tailgating.passage` returns the earliest box in a destination
  cell (B) strictly after one in a source cell (A), or nothing while
  disabled. The sprint 3 zone distance detection (`minimum_distance`,
  `identify_potential_tailgating`, `publish_tailgating`) is removed, so the
  watcher publishes no tailgating events until passage pairing (#853, #854)
  (#852, FR-124).
- Tailgating pairs passages instead of overlapping tracks: the watcher's
  `pairs.TailgatingWindow` pairs a track's passage with another track's
  earlier passage on the same camera when the difference is above 0 and within
  `min_delta` and `max_delta`, gives one potential per follower passage naming
  the latest earlier passage known, holds tracks for 720 s plus `max_delta`,
  uses each track's configuration saved when it arrived and skips sprint 3
  configurations. Proximity keeps `PairingWindow` (#853, FR-125, FR-285).
- Admin's Tailgating marks source (A) and destination (B) cells as Wrong way
  does, with Enabled kept, in its own module `admin/Tailgating.jsx`; Save rule
  sends the cells, the loaded deltas, Enabled and the version, is off until A
  and B each have a cell and shows a 409. The Maximum distance field is
  removed (#855, FR-132).
- The revision history in the documentation PDFs shows and orders by the
  date of the tagged commit instead of the date the tag was created (#946).
- The watcher publishes a `tailgating` event per follower passage to
  `tailgating.rule.jsonl`: the follower as `object_track_id` with its passage
  time and box, `related_track_id` null, and `attributes.leader_track_id` and
  `attributes.time_difference_s`. The `event_id` leaves out the leader, so a
  second leader gives the same event (#854, FR-126).
- Events shows and filters the detector for every event type, not only Long
  dwell: the Detector filter is always shown and kept when the event type
  changes, and each row and the event detail name the detector
  (FR-067, #905).

- ADR 0020 has an update of 2026-11-17 for the sender (#724): it skips frames
  and video at 590 s, sends raw hours from `UPLINK_RAW_SINCE` on, and the
  proxy keeps the `/uplink/` prefix. Architecture Notebook AD-23 names #724.

- The Architecture Notebook describes `main` of 19 November 2026: each sprint
  4 part now says what is built, with the teams' sprint 4 requirements, the
  receiver and sender, use case rows for US-025 to US-035, and the logical and
  sprint 4 diagrams rendered again. ADR 0021 has an update of 2026-11-19 for
  bag handover (CT3), and data models 01 (v0.26) and 02 (v0.25) say what is
  built.
- Select Playwright specs for focused UI changes in merge requests and skip
  Playwright for changes isolated to the fast frontend test inputs.
- The potential tailgating notification shows the camera, the follower's
  passage time and track, and the passage interval in seconds with one decimal
  from `attributes.time_difference_s`, instead of both tracks and the minimum
  distance. An event stored before the change shows no interval (#857, FR-136).
- The header shows each camera's delivery as a quiet dot and "Camera N ·
  delivering" or "not delivering" on every page, instead of the status pill;
  every entry opens System status, which also lists the parts that deliver
  and closes on Esc or a click outside it.
  "Events in monitored areas" is gone from the page titles (#837, FR-049).
- The Statistical Wrong way and Long dwell views show their Enable and Enable
  learning checkboxes above the sensitivity levels instead of under Advanced
  settings. The help of Enable learning says it covers both detectors of the
  camera (#1111, FR-102).
- ADR 0016's update of 23 November 2026, which #1110 started, also covers
  bag handover's per-camera switch (FR-364): only `enabled` is saved, off by
  default. Switching a camera off or on resets its state and never changes an
  event id. It also records that `learning_enabled` stays one switch for
  direction and dwell, and that a detector's own learning switch goes in its
  own file. ADR 0021 records that Sudden scatter runs on completed tracks only
  (decision 1), about 12 minutes after the origin and without a clip or
  image, and points its bag handover bullet to ADR 0016. The decisions index
  lists ADRs 0020 to 0022 (#1158).
- System specification: consolidate FR-052, FR-091 and FR-103 to FR-106 under their existing FR numbers, remove subrequirement IDs and expand the internal FR-091 references without changing the obligations.
- System specification: apply analyst review statuses, remove US-030 and the Interfaces chapter, consolidate shared event-review traceability, align Tailgating/Gathering/High speed stories with existing FRs, remove source and open-question notes, complete FR dependency fields and retain all 15 internal-list NFRs.
- Document per-camera Overcrowding event publication in FR-260 and its notification criterion in US-034 (#1146).
- Align FR-124 and FR-125 with the Tailgating passage requirements by removing the completed-track and pairing-window conditions (#449, #450).
- Align the Tailgating acceptance criterion in US-020 with FR-124 and FR-125 (#449, #450).

- Shorten system specification introductions and story notes, remove editing history and repeated source comments, and compact historical labels without changing requirements, acceptance criteria or statuses.

- Remove all 26 archived or superseded FR entries from the system specification and its active story links, retaining the original numbering of the remaining requirements.

- Add concise introductions to all five system specification content chapters without changing requirements or acceptance criteria.

- Permit the narrowly approved live-buffer visual camera check in SC-001, SC-006, SC-012 and IF-003, link the written customer approval, and align the system scope without changing statistical Camera obstruction (#1264).

- Add operator-confirmed Capture new reference calibration to visual Blocked camera view, with 15 fresh samples, atomic replacement, retry after failure and explicit episode handling; align FR-400, FR-405, FR-408, FR-410 and US-046 while retaining CT5 ownership and Draft status (#1264).

- Synchronise the final active GitLab FR set, including histogram requirements FR-390–FR-399 and US-045, Sudden scatter size/speed baselines and body-height units, and revised Bag handover conditions; align affected stories, interfaces and baseline grouping while retaining manual visual calibration and explicit statuses.

- Retain archived Statistical proximity requirements FR-127–FR-131, FR-135, FR-137 and FR-182 as Retired history, align US-021 terminology and clarify continued access to previously published events.

- Review user-story priorities and evidence-based lifecycle statuses, mark US-028/US-029 Verified, expand scope to all supported stories, remove story notes and team rows, and standardise every FR/NFR to requirement text, Associated US and Direct dependencies without status or administrative metadata. Preserve numeric NFR targets in their statements and collect Retired proximity requirements in a separate historical section.

- Review all system constraints against accepted architecture decisions: accept SC-002/SC-005, retain SC-008 as Draft pending security-policy confirmation, distinguish HTTPS/WSS from RTSP, clarify frame-buffer versus raw-store persistence and numeric visual state, and align IF-001 and video-buffer wording without asserting verified compliance.

- Align High speed units and migration with #1246, preserve single box-height normalisation for Sudden scatter, correct FR-092 learning warnings to match ADR 0015/FR-070, and define inclusive Man down posture and duration boundaries from #547. Update affected High speed story acceptance criteria without changing lifecycle statuses.

- Make event images conditional on available clip frames (FR-041, FR-052, FR-278 and IF-002), specify camera-health and Tailgating acceptance criteria, qualify vehicle exit/entry scenarios, and limit US-014 to direction/Long dwell learning. Mark unsupported US-016 Draft with proposed criteria pending Product Owner scope confirmation.

- Align FR-001 and FR-109 on saved rule configuration selection at the start of evaluator processing, including queued inputs and saves during evaluation; update IF-005 consistently with the existing Wrong way dispatcher and frame-rule boundary. Leave the unconfirmed NFR-006/NFR-008 targets pending Axis agreement and an agreed labelled evaluation dataset.

- Remove duplicate and unrelated requirement dependencies, replace incident-association dependencies with shared event storage, break the vehicle-defaults/UI-switch dependency cycle, and document Blocked camera view calibration POST/GET and statuses in IF-005 from Accepted ADR 0024.

### Fixed

- The RISKPRO AI usage statement has a blank line before each heading, so the PDF shows "What we did ourselves" and "What we learned" as headings instead of running them into the text above, and "iterive" is corrected to "iterative". Version 1.1 is unchanged (#687).
- Build the Tracklens Pages forecast from the pipeline's full Git checkout.
  The forecast no longer depends on a commit list that the GitLab job token
  cannot read.
- Frame rules preserve existing snapshot events without track identifiers
  during startup and recovery instead of failing with a KeyError (#640).

- Restore the Tracklens forecast by following the verified test ID corrections
  from #613 across historical reports. New ID conflicts explain why the
  forecast is paused and point to both rows in the CI log.
- The mocked UI test 46-88 selects the threshold field's content with `ControlOrMeta+A`, so it also passes on macOS, where `Control+A` moved the cursor instead of selecting all. What the test checks is unchanged (FR-135, #655).
- Rule event images use the event's own time and stored bounding box without reading its track. Statistical and legacy events keep the seen-best frame and event fallback; images already stored are preserved (FR-052, #635).
- The replay UI test (W-T 41-32, measured by 41-30) takes a clip's `clip_available` from its video's `loadeddata` event, not from when a `readyState` poll finishes, so polling overshoot no longer counts as NFR-002 latency. The 2 s limit and the playable condition (`readyState` ≥ 2) are unchanged (#535).
- The replay integration tests (W-T 41-28–41-31) print only the values they check when they fail, such as the clip latencies for 41-30, instead of the whole metrics dict that the job log cut off. The full metrics stay in `reports/deploy-metrics.json`; assertions and limits are unchanged (#639).
- Restore Tracklens Pages after large reports by reading a compact snapshot and rebuilding the validated history from its archive.
- UI test 46-134 selects the tailgating distance with `ControlOrMeta+A`, so it also passes on macOS, where Control+A moves to the start of the line (#519).
- Duplicate W-T IDs from parallel test branches: the set that merged later is renumbered, and the first keeps its ID. Learning 46-130–134 and 46-138–140 are now 46-235–242 (#528–#530), UI baselines 46-142–146 are 46-243–247 (#512), UI Man down form 46-147–149 are 46-248–250 (#511), Man down 46-200–212 are 46-251–263 (#549). The 35 Man down rows that `a7148d0` dropped from the test report are back (46-213–234 unchanged) (#613).
- Man down keeps evaluating a track after its first valid Human observation
  when the camera later drops or changes its class, so two people lying down
  together both raise an event. Qualification is cleared with the track's
  state; never-Human tracks and invalid boxes are still excluded (#659, FR-162).

- Reassign 47-CT1-48 to #833 after basic restoration and event publication
  satisfy its four cases, removing strict expected-failure pipeline errors.

## Sprint 2 (12 October – 8 November 2026)

### Added

- On Admin, pressing a grid cell and dragging, with a mouse or a finger, changes every cell passed over, each once, for Wrong way and Forbidden zone. Wrong way gives each cell the chosen mode; in Forbidden zone the first cell decides whether the drag marks or clears. The drag ends wherever the pointer is released, and the grid neither scrolls nor selects text while dragging. A click or Enter/Space on a cell works as before.
- Requirement-focused progress scenario for the GitLab-numbered descriptions pinned in the Architecture Notebook. The chart compares history with projections for known test plans and unlimited scope. Four scoped cards, an unlimited-scope estimate, and a requirement/test trace expose the assumptions and out-of-catalog references.
- Uncapped test-based capacity through the forecast deadline, alongside the pending-scope forecast. A separate chart starts at zero at the report timestamp; both charts expose dated values with pointer, touch and keyboard controls.
- Progress & forecast in the development overview: first-parent main history of the versioned test report, unique W-T-ID throughput over two seven-day windows and a scope-capped forecast through 10 December 2026. Legacy parameter outcomes, reopenings, removals and new tests introduced complete retain separate traceable sources. Pages computes the forecast at publication; health-only runs preserve its original date and commit. Offline charts and expandable source lists use the published values.
- Visual development overview landing page with an outcome ring, clickable pending-issue blocks, evidence by test level and feature bars showing passed/selected checks including missing evidence. A compact verification summary separates selected checks, version-bound staging passes and linked pending work; accessible quick filters surface missing evidence and pending areas, preserving expanded details. Larger text, touch targets and mobile navigation improve reading. Existing report data and sources remain available; unknown pending counts stay explicit, outcome links reset filters and issue links expand their test evidence.
- Reproducible fictional camera 1 Long dwell demo under `tests/data/simulations_data/ct3/long-dwell-demo/`: 2,400 training stays (100 per local hour, 1.00–5.95 s), separate 3.5, 5.85 and 10 s evaluation stays at 14:00 and midnight, live stays and dwell-only settings. It is built with the existing `statistical baseline --event-type long_dwell` into `data/demo-long-dwell/`, and at 0.98 only the 10 s stays are flagged. The deployment guide documents the installation, the combined direction + Long dwell setup and the camera/UI checklist (#418).
- Operational and regression guidance for the overview's retained Pages history, health-only schedule and evidence limits; final keyboard/mobile/offline checks cover singular age labels and orphan-test copy.
- Decision-ordered overview with compact delivery/pending-work/next-step summaries, section navigation, keyboard-accessible details and explicit test-level/manual-check scope. Optional reviewed issue annotations record impact and next steps with separate config/evidence versions; missing or invalid planning facts remain visible without hiding tests.
- Compact source-versioned system flow with explicit records normalisation and loader, separate RTSP playback, documented team responsibility and independently sourced architecture owners; health-only publication retains the definition and its provenance.
- Timestamped read-only API/database/access/event-flow checks with bracketed runtime-image evidence, explicit unknown/stale outcomes and offline expiry; a dedicated health-only schedule preserves test provenance. Locked Pages publication restores and validates retained history automatically, rejects stale/foreign reports and unsafe artifacts, and keeps current deployment metadata separate from historical feature/test evidence.
- Sprint goal/dates and full-suite baselines with original/current scope tracking; create-only dated report history works without a sprint, deduplicates evidence and distinguishes new regressions, recoveries, removals and missing results from newly observed deployment metadata.
- Version-controlled capability register citing the Architecture Notebook's requirement numbering and source commit, with separate declared development, representative test checks and explicit historical staging verification bound to the deployed commit. Missing/invalid evidence remains visible and no completion percentage is inferred.
- The development overview groups remaining tests by issue with optional allowlisted GitLab titles/owners, unknown impact/next-step fields, expandable evidence, combined metadata search and a separate group for tests without issue references. Shared tests retain unique totals; API enrichment is bounded and failure tolerant.
- Development overview schema-1 evidence provenance and explicit unknown feature, issue metadata and history sections; test report timestamps and separate version-bound historical deployment checks retain compatibility with older reports.
- On Admin, the Wrong way, Forbidden zone and rule-based Long dwell editors have a "Delete rule" button next to "Save rule"; the Statistical settings have none. It asks "Delete rule?" first, with Cancel focused, and Cancel or Esc sends nothing. Confirming sends only `DELETE /cameras/{camera_id}/rules/{type}` for the shown camera and type, shows "Rule deleted." and empties that editor (a 6 × 8 grid with no cells, or empty Minutes and Seconds); the other types keep their saved rules. A failed delete shows "Rule not deleted: <reason>" and keeps the editor and the saved rule. The button is off while nothing is saved, while the saved rule loads or failed to load, and while a save or delete runs. Events already published stay in the Events list (FR-108, ADR 0016) (#410).
- A reproducible camera 1 direction-demo dataset for #200: 100 fictional Human tracks, 99 right to left with angle variation and one left to right, plus separate evaluation tracks. With `alpha=0.02` and `n_min=50`, the ordinary passage gives no event and the rare reverse passage gives one event at probability 0.01. Includes settings, independent expected results, generator, Linux build/run instructions and W-T 45-21/22 checks; detector code is unchanged.
- The statistical run obeys each camera's `direction_enabled` and `dwell_enabled` without a restart (FR-102, ADR 0014 decisions 1 and 6). A detector that is off adds no events for that camera from the next record read, loads and checks no baseline and logs no baseline warning for it, while the other detector keeps scoring and the cursor moves on. Tracks read while it was off get no event from it later, published lines stay, and the switches are in neither `config_version`. A change of `k` or `d_min` while direction is off applies at once, without a rebuild (#349).
- The statistical run applies saved statistics settings without a restart (FR-094, ADR 0014 decisions 5 and 6). It checks each camera's settings file on every poll, and a change applies from the next record read. After a change of `k` or `d_min`, it rebuilds the direction baseline in a background thread on the same training records, keeps scoring with the previous settings and baseline meanwhile, and switches at the first record read after the rebuild is ready. Rebuilt baselines are kept by id under `<BASELINE_DIR>/<camera_id>/direction/` and replay at the same records (#293).
- Wrong way is identified only while the rule is enabled: a saved rule with empty source and destination cells gives no events, and the sprint 1 A-then-B detection with one event per passage is unchanged (FR-110) (#284).
- Saving a manual Long dwell limit of exactly 600 seconds returns a warning that the camera splits tracks after 10 minutes, so the limit may never be exceeded. The limit is saved; smaller valid limits return no warning, and values above 600 remain rejected without changing the saved configuration (FR-068, FR-106, ADR 0016) (#287).
- Rule violations are published to the event pipeline, including `forbidden_zone.rule.jsonl` and `long_dwell.rule.jsonl`, with camera and track identifiers and the measured duration and applied limit for manual Long dwell; every rule violation on the same track is preserved (FR-113) (#282).
- The watcher evaluates each completed Human track against every enabled rule of its camera (Wrong way, Forbidden zone and manual Long dwell), each with the configuration saved when the track is received, through the new dispatcher `company1.derivation.rules.evaluate_track`. Absent rules, empty grid selections, unfinished tracks and other classes call no detector, and a track flagged by one rule is still evaluated by the others. `configured_wrong_way` now holds only its detector (FR-109) (#283).
- Tests written before development for removing the old `PUT /cameras/{camera_id}/rule` (#387, FR-103, ADR 0016): W-T 45-9 (xfail) checks that it answers 404 or 405 and saves nothing, replacing 42-136. W-T 41-272 to 41-277 and 41-284 now save through `PUT /cameras/{camera_id}/rules/wrong_direction` with fictional camera configs in `CAMERA_CONFIG`, and the Admin test mock no longer answers the old route (#395).
- Tests written before development for the CT3 detector switches (#349, FR-102): with `direction_enabled` or `dwell_enabled` false the statistical run adds no events of that detector for the camera and the other keeps scoring the same bytes; both off moves the cursor on; a switch saved while running applies from the next record, published lines stay and tracks read while off get no event later; the `config_version` is unchanged after off and on; a detector that is off logs no missing, insufficient or broken baseline warning; another camera's events are unchanged. W-T 45-2 to 45-8 (xfail), with 45-1 checking the new long-stay records 072 to 074 in `simulations_data/ct3/run/` and `expected_results/ct3/statistical-run.json` (#393).
- The Events detail view shows the event's image from `image_path`, with the person's box already drawn on it (FR-041, FR-052). While the clip is being prepared it says "Image pending"; the open event is re-fetched until its image exists, for at most 10 s after its clip is settled, and an event without video or without an image after that says "No image" (#329).
- Statistical Long dwell (#297, US-004): `statistical baseline --event-type long_dwell` builds a camera's hourly dwell baseline, and the run publishes `long_dwell.statistical.jsonl` beside `wrong_direction.statistical.jsonl`, ranking each Human track's duration against its start hour and neighbouring hours, or the whole day below `n_min`.
- Pure manual Long dwell detector for completed Human tracks, using precise timestamps, a strict camera-specific limit, and the event time and box defined by ADR 0016 (FR-112) (#286).
- Pure Forbidden zone rule detector using the saved rule's own grid, emitting at most one event per completed Human track at its first forbidden-cell position, including tracks starting inside; empty cells disable detection (FR-111, ADR 0016) (#285).
- On the Events page, choosing Long dwell as event type shows a "Detector" filter with All, Statistical and Manual. Statistical sends `detector=statistical` and Manual `detector=rule` to `GET /events` together with the other filters, and only those events are shown; All sends no detector. Changing the event type or Clear filters removes the choice (FR-067) (#268).
- The event detail on the Events page shows, for a Long dwell event, "Detector" as Statistical (`detector: statistical`) or Manual (`detector: rule`), "Duration" from `attributes.duration_s` in whole seconds ("6 min 53 s", or "38 s" under a minute) and, for a statistical event, "Reason" with `anomaly.reason`. A track flagged by both detectors shows each event with its own detector (FR-066) (#267).
- On Admin, Long dwell offers "Rule-based" besides "Statistical". Rule-based opens "Long dwell configuration" with "Minutes" and "Seconds" for the whole camera view; Save rule sends only `PUT /cameras/{camera_id}/rules/long_dwell` with `{"max_seconds": 60 × minutes + seconds}`, and reopening shows the saved time again (empty when nothing is saved). Before saving, the UI checks for whole numbers, seconds 0 to 59 and a total of 1 second to 10 minutes, with an empty field counting as 0; an invalid time, or a 422 from the API, is shown as a message at the field, the input is kept and nothing is saved. Warnings in the response, such as for exactly 10 minutes, are shown after the save. Unsaved Long dwell edits also ask "Switch camera?" (FR-103, FR-106, FR-068) (#273).
- Camera 2 is configured: `config/camera_2.json` holds `camera_id` 2 at `192.168.0.93`, channel 1, capturing `com.axis.scene.object_track.v1`. `CAMERA_CONFIG` lists both cameras in `.env.example`, which the lab computer uses, and in the base ConfigMap, so the system captures, detects, clips and shows both cameras (FR-048) (#323).
- Admin has a "Camera" choice listing every camera from `GET /health/cameras`, in order, with the first selected; the heading names the selected camera. The still, the saved rules, Save rule and the statistical settings all use the chosen camera. With unsaved Wrong way or Forbidden zone edits, choosing another camera asks "Switch camera?"; Cancel keeps the camera and the edits, "Switch camera" discards them. Without the camera list (API offline), Admin shows camera 1 with an alert (FR-115) (#347).
- On Admin, changing the grid resolution while cells are selected opens a dialog, "Change grid resolution?", naming the new size. "Change resolution" applies it and clears that editor's cells; Cancel or Esc keeps the previous resolution and the cells, and Cancel has the focus first. Without selected cells the resolution changes directly. This applies to the Wrong way and the Forbidden zone editor, and the other editor's configuration stays unchanged (FR-104) (#274).
- `PUT`, `GET` and `DELETE /cameras/{camera_id}/rules/{type}` in the Query API for `wrong_direction`, `forbidden_zone` and `long_dwell` (ADR 0016, section 4). PUT saves only that type and returns the file with its `version` and `warnings` (empty until #287), GET returns it or 404 `rule_not_found`, and DELETE answers 204 also when nothing was saved. An unknown type is 404 `unknown_rule_type`, a camera not in `CAMERA_CONFIG` is 404 `unknown_camera`, and an invalid body is 422 `{"errors": [...]}` with the saved file kept. CORS allows DELETE. Admin's saved Wrong way and Forbidden zone rules now load and save (FR-105, FR-106, FR-107, FR-108) (#315, #279).
- The event detail on the Events page has "Mark as reviewed", which sends `PUT /events/{event_id}/reviewed`. "Saving…" shows while it is pending, and the event is shown as reviewed only after the 200, from the event in the response. A failed mark keeps the event unreviewed, shows "Not saved" with the reason next to the button and can be tried again; on 404 the message says that the event no longer exists. A reviewed event shows "✓ Reviewed" with its time and has no button, since a mark cannot be undone. Each event row shows "✓ Reviewed" or "Not reviewed" as text in the Status column, formerly Video, and updates without a reload. "Not reviewed" is a yellow badge with a dot, reviewed rows have a muted title, and each row's screen-reader label ends with its state. Home and Timeline do not show the state (FR-045, FR-046, FR-047) (#265, #266).
- Admin has a Forbidden zone editor, separate from Wrong way, with no Statistical choice: the camera still with its own "Forbidden zone grid" and grid resolution, independent of the Wrong way grid. A click marks a cell forbidden (orange, with a cross) and a second click clears it; any cells can be marked, adjacent or not. Opening Admin reads the saved Forbidden zone from `GET /cameras/{id}/rules/forbidden_zone`; Save rule sends only `PUT /cameras/{id}/rules/forbidden_zone` with `grid_resolution` and the zero-based `forbidden_cells`, and an empty list saves a disabled rule. A 422 shows "Rule not saved:" with the API's messages and keeps the selection. The routes are those of ADR 0016 section 4, which CT1 adds in #315 (FR-103) (#272).
- CT3 statistics routes `GET` and `PUT /cameras/{camera_id}/statistics` in the Query API (#292), in the shape agreed with CT4 on 15 October: settings inside `statistics` both ways, both sensitivity levels worked out from the saved thresholds, a named level setting only its own threshold, the per-detector and file versions, the level table with labels and rates and the parameter ranges from `config/detector_defaults.json`, defaults with `saved: false` before a camera's first save, and CT1's errors of 16 October: 422 `{"errors": [...]}` with one entry per invalid field, 409 `version_conflict` for a save from an outdated version, 404 `unknown_camera` for a camera not in `CAMERA_CONFIG`. A save outside the recommended range of `alpha` or `dwell_percentile` succeeds with a warning; the baseline sample-count warning follows with #297.
- Save settings sends a camera's statistical settings to `PUT /cameras/{id}/statistics` on its own: every loaded key of `statistics` (`k`, `timezone` and the learning keys unchanged), both levels with `custom` for a typed threshold, and the `file_version` they were loaded with. A 200 shows the saved direction and Long dwell versions and every warning; a 422 shows each message at its field and keeps the typed value; a 409 offers to reload the saved settings; a 404 says the camera is unknown. Nothing is saved on 422, 409 or 404 (FR-100, FR-101) (#271).
- Admin offers the event (Wrong way, Long dwell) and then Rule-based or Statistical. Statistical shows the camera's saved statistical settings from `GET /cameras/{id}/statistics`: the direction and Long dwell levels (Custom with its value when no level matches) and the editable values under Advanced settings, with labels and rates from the response; a 404 says the camera is unknown (FR-097) (#269).
- The statistical settings can be edited: "Direction sensitivity" and "Long dwell sensitivity" each offer the levels from the response with their rates, plus Custom; a level fills only its own threshold (`alpha` or `dwell_percentile`), and a typed threshold that matches no level shows that detector as Custom with the value, leaving the other detector's level unchanged. Advanced settings has an editable field per editable parameter with its allowed and recommended range from `parameters`. Saving follows with #271 (FR-098, FR-099) (#270).
- Opening Admin shows the camera's saved Wrong way rule, read from `GET /cameras/{id}/rules/wrong_direction`, with its resolution and A/B cells ready to edit. Nothing saved (404) opens the default grid; a failed read shows an alert and disables Save rule, so an empty draft cannot replace the saved rule (FR-027) (#295).
- The clip service saves each event's image: once the clip is `ready` or `partial`, the clip's frame where the person is seen best, with their box drawn in red, at full resolution, as `<CLIPS_DIR>/<event_id>.jpg`, written by rename. Seen best is the largest box clear of the frame edge on the event's track (read from `RECORDS_DIR`) between the clip's start and the event; without one, it is the frame at `event_time` with the event's box. Migration `0007` adds `micro_event.image_path`, which the Query API returns on every event (null until the image exists) and serves under `/clips`. An event whose clip is `unavailable` or ends before the event gets no image; a failed image is tried again on the next pass, and making images never delays or changes a clip (FR-052) (#328).
- W-T 42-113 and 42-114 show that manual Long dwell, Forbidden zone and statistical Long dwell events are returned by `GET /events`, `/events/feed` and `/events/{event_id}` with every field the detector wrote (`attributes`, the full `anomaly` block), also after an API restart and a loader re-read, without adding rows. No code change was needed (FR-050, FR-064) (#326).
- `GET /events` and `GET /events/feed` take `detector=rule` or `detector=statistical` and return only that detector's events, combined with the other filters; any other value answers 422, and events with `detector` null are returned only without the filter (FR-065) (#327).
- Capture writes each camera's connection state to `<STATUS_DIR>/<camera_id>.json` (default `data/live/status`, in `.env.example`) on every change and at least every 2 s, by rename, with a fixed reason (`closed`, `heartbeat`, `refused` with `http_status`, `failed`, `stopped`) and never error text. `GET /health/cameras` reports per listed camera whether its metadata connection and its video are delivering, with `no_status` when capture never wrote a file and `stale` when it stopped writing for over 15 s without a clean stop. A wrong password now shows as `refused` with 401, since the token request checks its HTTP status (FR-049) (#324).
- Events overview filters with a camera dropdown, event type and local time interval, with combined API queries, clear filters and filtering of live arrivals (#294).
- Deployment overview details: deployed commit/MR links, last authenticated API/database/access verification, deployment owners, open Bug-labelled issues, test results per level, and provenance-checked line/branch coverage measured by the Python unit job. Missing measurements remain unknown; current health is not monitored.
- Independent development overview with pytest/Playwright outcomes, issue-linked expected failures, report availability, optional staging/pipeline metadata and CI artifacts. Issue reruns are excluded from totals. A version-controlled sprint baseline distinguishes resolved, new, removed, skipped and unreported tests. Optional private GitLab Pages publication rejects stale pipelines; see `docs/deployment/deploy-status.md`.
- Persistent event review marks (`reviewed_at`, migration `0006`) and `PUT /events/{event_id}/reviewed`; list, feed and detail include the nullable UTC timestamp. Repeated or concurrent marks preserve the first timestamp without advancing the feed cursor (#264, FR-051).
- A temporary manual job `ingress-probe` (`scripts/ingress-probe.sh`, `deployment/k8s/probe/`) finds the course cluster's Ingress class, whether the ingress-nginx basic-auth annotations work, what plain HTTP does and whether NetworkPolicies are enforced, with a static nginx page on hosts of its own; it deletes the probe again and never touches staging (#331).
- Proposed ADR 0016, extending ADR 0010: one rule configuration file per camera and rule type (Wrong way, Forbidden zone, manual Long dwell) with a version per file, empty cells meaning disabled and no file meaning deleted, no default rule, the routes `PUT`, `GET` and `DELETE /cameras/{camera_id}/rules/{type}` with a `warnings` list and the 600-second warning, the Forbidden zone and manual Long dwell events, published rule events never withdrawn, and the detector and dispatcher calls. Data model 01 points to it (#277).
- Per-camera statistics settings store `company1.detector.StatisticsSettingsStore` (#291): validates the 13 flat ADR 0014 keys against `config/detector_defaults.json` (defaults, allowed and recommended ranges, sensitivity levels; the non-threshold ranges are the US-015 brief's proposals), writes nothing on an error, and replaces the camera's file through a synced temporary file. `company1.config` loads the file and computes the Long dwell version (`dwell_config_version`, ADR 0014) and the file version (first 16 hex of SHA-256 of the saved bytes); the direction version is unchanged (#291).
- Tests written before development for the CT3 statistics routes `GET` and `PUT /cameras/{camera_id}/statistics` (#292): saved settings, independently inferred sensitivity levels, versions and the defaults file's level table and ranges; named levels setting only their own threshold; 422 listing every invalid field, 409 for stale saves, 404 for a camera without a settings file, recommended-range warnings, and nothing written on a rejected save, as W-T 42-24 to 42-35 (xfail). CT4 examples in `expected_results/ct3/statistics-api.json`; cases and the proposed sample-count warning policy in `samples_data/ct3/api/statistics-api-cases.json` (#302).
- Tests written before development for the CT3 statistics settings store (#291): settings file per camera, `config/detector_defaults.json`, a version per detector and a file version (SHA-256 of the saved bytes), validated atomic saves, 20 killed-save trials and the statistical run reading `DETECTOR_CONFIG_DIR` at start, as W-T 42-7 to 42-23 (xfail), with fixtures in `samples_data/ct3/config/statistics/` and pinned versions in `expected_results/ct3/statistics-versions.json` (#301).
- Generated test data for CT3 statistical Long dwell: the US-004 brief's fixture and a day profile with night hours in `tests/data/simulations_data/ct3/dwell/`, one probe track per brief acceptance test, settings `dwell-fixture.json` and expected ranks in `expected_results/ct3/long-dwell.json`, guarded by W-T 42-6 (#298, for #297).

### Changed

- The TrackLens UI uses up to 1600 px of the screen width (was 1024 px), so wide screens show less empty space on both sides.
- The Level 3 replay starts when the browser is ready (plus 2 s) and the video buffer holds the first Human clip's pre-roll, instead of a fixed 20 s after the plan is written, which saves about 15 s in every pipeline with `integration-test`. The browser reads the plan once it is ready; the 60 s load, the 24 inputs and every check are unchanged (#414).
- Document CT3's decision of 4 November 2026 to use a synthetic camera 1 demo baseline for #200, with the shared-volume paths, parameter rationale, training selection, verification and Linux build/rebuild commands that preserve published events under ADR 0015. Generated runtime artifacts stay in ignored `data/demo-right-to-left/`; the deployment container and API round-trip remain #201.
- Test Plan released as version 2.0 and Test Report as version 1.0, the first official versions after the testers' formal inspection on 2026-11-04. The Test Report has a front page with its version, authors and date, as the Test Plan has, and the Test Plan's AI usage statement also covers the test report (#409).
- Architecture Notebook released as version 1.0 with status approved after the formal inspection (#399), with an AI usage statement as its last chapter (#408).
- The test report has the columns W-T ID, Test, Issue, Requirement and Status; Description and Bugs are removed. Status is `xpassed` (implemented and tested), `xfailed` (not implemented yet) or `not implemented` (planned, removed or replaced test), and `xpassed` is defined as distinct from pytest's XPASS. Every test name has zero-width wrap points and the Test column is wider, so no cell runs into the next column in the PDF. AGENTS.md section 10 uses the new columns and values (#406).
- AGENTS.md section 6: agents raise the test plan's `version`, `subtitle` and `date` in `docs/test-plan/00-index.md` on their first test-plan edit of a branch, never change `author`, and create `tespla-v*` tags only with Erik Andreasson, Johan Hultgren or Hugo Waller as tagger name, so the revision history shows no account names (#406).
- Architecture Notebook inspection fixes (#399): NFR-002's new wording in the goals, the three diagrams as images drawn from Mermaid files in `docs/architecture/diagrams/` so they show in the PDF, the three tables whose paths overran their columns written as lists, corrected statuses, intervals, health polls, settings paths, test levels and open decisions, the passing NFR-002 check, and, in the notebook and ADR 0011, the NetworkPolicies the cluster enforces since 2 November (#405). `scripts/table-rules.lua` lets inline code break after `/`, `.`, `?`, `=` and `_` in every PDF, so a long path no longer runs over a table column or past the margin.
- Level 2 UI checks run as two mandatory Playwright shards with two workers each, balanced per test. Shards keep independent reports, traces and generated media; GitLab and the development overview retain both results without changing sprint test identities.
- Documentation-only changes now run documentation checks, secret detection and a status snapshot; application, dependency, container, deployment and CI changes retain the mandatory test/image/deployment gates, and deliberately absent application reports are shown as Not required.
- The event store loader reads `load_progress` with one query per pass instead of one per event file, so an unchanged file costs no query and a pass over 300 unchanged files sends one statement (NFR-001, AD-13) (#390).
- W-T 41-30 measures clip latency from the later of the required video and the event's completed track, as NFR-002 now states (#25), and is no longer an expected failure. In the latest replay this gives 1.30–1.44 s instead of 17.3–17.9 s (#122).
- The Admin page's statistical settings are more compact: the sensitivity levels are small cards side by side, and each advanced setting is one row with a narrow input, in two columns where they fit, so less scrolling is needed. The camera image keeps its size. Behaviour and saved values are unchanged.
- ADR 0017 (development overview) is accepted as of 2 November 2026 and records that it serves no product requirements because it is development tooling. The decisions index and README no longer mark it as proposed.
- Removed the legacy `PUT /cameras/{camera_id}/rule` and its compatibility request model (#387, ADR 0016). Wrong way saves use `/cameras/{camera_id}/rules/wrong_direction`, with the current validation, disabled rules and per-camera/type persistence unchanged. Deploy Admin with #386 before the API removal, or deploy both together. W-T 45-9 now runs without xfail and verifies that the removed endpoint cannot create or replace saved configurations.
- The Architecture Notebook describes `main` of 2 November 2026 for its 1.0 inspection: the sprint 2 decisions that have been built are marked Built, the event image is described as built, open decision 10 records the new wording of NFR-002, the legacy cutover comes after the demonstration (#391), and the references to the removed testing guide are replaced (#398).
- Test plan version 1.7: the AI usage statement is rewritten (what AI was used for, what the testers did themselves, what they learned), acceptance testing no longer cites lack of resources, and the test report deliverable is described as test status (expected fail, expected pass) (#404).
- Test plan version 1.6: adds the sprint-by-sprint rollout of test levels and schedules Level 5 around milestones, sign-offs and customer presentations, usually two days before each event.
- Test plan version 1.5: levels 1-4 must be green before a merge, level 5 runs outside the pipeline, acceptance testing runs through every level without the customer, and the test report is versioned at the end of each sprint (#396).
- Mocked Level 2 browser tests run with up to two Playwright workers in CI and four locally, calibrated against the shared runner's one-CPU limit; the Level 3 replay keeps a one-worker limit (#394).
- The watcher publishes rule events to `<DERIVED_DIR>/micro_event/<event_type>.rule.jsonl`, replaced whole in one atomic step and keeping every published line, instead of appending to hourly files. The loader still reads the old hourly files until the legacy cutover, which comes after the demo, keeps `watch_state.json` and the per-type rules, and has its steps in the deployment README (#278).
- The testing guide (`docs/testing/`, `testing.pdf`) is removed. Its commands for running the tests locally are in `tests/README.md` ("Run the tests locally"); the test plan (version 1.4) has flatter headings, Level 3 renamed to "Integration tests and AI schema review" with the replay check, and a rule for recording manual tests (#392).
- The header status shows each camera's delivery from `GET /health/cameras` instead of one "Camera" indicator from `GET /health/video`. A camera whose metadata or video has stopped is named in the status ("Camera 2 not delivering"), and "System status" lists every camera with which part stopped, why (from `metadata.reason`) and since when. While every camera delivers the status says "All systems OK"; when the API cannot be reached it says "API offline" and names no camera. The Level 3 replay writes a connected status file for its camera, since it starts no capture (FR-049) (#325).
- The watcher and the loader check for new data every 0.1 s by default (`WATCH_INTERVAL_S`, `LOAD_INTERVAL_S`, was 0.5 s and 1.0 s), in the code and in `.env.example`. With the records follower's 0.1 s and the UI's 0.5 s, the polling steps between the raw store and the screen wait at most 0.8 s instead of 2.1 s. The NFR-001 replay check (W-T 41-29) now runs with these defaults instead of its own settings. An existing `.env` with the old values must be updated by hand (NFR-001, AD-13) (#64).
- Admin saves Wrong way through `PUT /cameras/{camera_id}/rules/wrong_direction` (ADR 0016, section 4), like the other rule editors, instead of the sprint-1 `PUT /cameras/{camera_id}/rule`. Saving with no A and no B cells saves a disabled rule, which reopens with its grid resolution and no cells. A save with only A or only B cells is rejected by the API: Admin shows "Rule not saved:" with the API's message, keeps the selection, and the saved rule stays unchanged. The old route stays in the API until #387 removes it (FR-103, FR-105, FR-106) (#386).
- Every event that reaches the Operator UI gets its own notification, showing its type, `Camera <camera_id>`, the event time and the track, instead of one notification for the newest event with a "+N more" count. Notifications stack in the corner with the newest at the bottom; a later event of the same track adds a notification instead of replacing one, each disappears 6 s after it arrived, and clicking one opens its own event on the Events page and closes only that notification (FR-114) (#275).
- UI tests that are expected to fail (`missingFeature(<issue>, page)`) use a 3-second default timeout, so they fail fast instead of waiting the full 15-second action timeout; idea by Gustav Kölerud (#383).
- `missingFeature` throws a clear error when a test forgets to pass `page`, instead of the mistake being hidden as an expected failure; suggested by Gustav Kölerud in !222 (#385).
- Rules are stored one file per camera and type, `<RULES_DIR>/<namespace>/<camera_id>/<type>.json` (ADR 0016), through `ConfigurationStore.save(camera_id, type, configuration)`, `get(camera_id, type)` and `delete(camera_id, type)`. Empty Wrong way or Forbidden zone cells save a disabled rule; Long dwell takes an integer `max_seconds` from 1 to 600. The old `<camera_id>.json` files are not read: save each camera's rules again in Admin after the deploy. `PUT /cameras/{camera_id}/rule` saves the Wrong way type and keeps its sprint-1 contract (#279, #315).
- QA Plan version 1.3: fixes from the review of 1.2: the new NFR-002 wording, NFR-003 to NFR-005 with their tests, the missing quality attribute field in the issue templates, a new chapter on reviews and standards, a definition of a bug, the test levels compared with the V-model, roles in the quality work, requirements as the base for quality, quality gates, and the test tools and how test results are reported. Also the staging problem from 16 October to 3 November and the missing approval rule in GitLab (#415).
- QA Plan version 1.2: a section on why the plan exists and who uses it, a short explanation of why we work as we do in each chapter, traceability to design choices, faults and deliveries with the FR-018 example extended, a note that usability has no measurable target yet, the first Level 5 test, and simpler wording in the examples (#401).
- QA Plan version 1.1: links to related documents, measurable targets from NFR-001 to NFR-004 and which tests check each quality goal, the real status of the AI levels, the critical bug rule from the Test Plan with #205 as an example, a traceability example for FR-018, a new chapter QA status per sprint with a summary of sprint 1, and a fixed Test Plan link (#389).
- QA Plan released as version 1.0 with status approved after the formal inspection (#382, #384).
- QA Plan version 1.0 (status review): front page with version, date and author (#379).
- Statistical replay preserves publication order after a failed snapshot write and temporary camera-list changes. Invalid baseline bin arrays, bin-count types and sample counts are rejected per camera before scoring, so other cameras continue (#322).
- The statistical run follows every camera in `CAMERA_CONFIG` with per-camera settings, baselines, cursors and replay history, and publishes their events together. Missing settings use archived defaults; unusable baselines are logged per camera while records advance and other cameras keep scoring. The run drops `--camera`, `--baseline` and the output camera binding (#322).
- The statistical run keeps published event lines byte for byte, resumes from a saved cursor and deduplicates event ids after an older-cursor restart. Settings and baselines are archived by id under `BASELINE_DIR/<camera_id>/` with their record-boundary history, so replay into an empty output folder reproduces the same bytes. Baseline manifests record `k` and `d_min`, allowing `alpha` and `n_min` changes without rebuilding the baseline (FR-076, #348).
- Every change to the test plan raises its version by 0.1 in the same MR and is tagged `tespla-v<version>` after the merge; only major versions go to Teams. Written in the test plan's Version handling section and AGENTS.md; the test plan is now version 1.3 (#373).
- The test report has one table per week with a Description column, and no verification logs; the test plan no longer lists the tests and points to the report. AGENTS.md and the testing guide say that evidence goes in the merge request (#372).
- CT2 saves Wrong way, Forbidden zone and manual Long dwell configurations independently per camera and type, with individual content versions and validation before atomic replacement. Empty grid selections are stored disabled. CT2 Wrong way callers use the new interface; CT1 API integration (#315), restore/default removal (#280) and deletion per type (#281) remain separate (#279).
- The rule watcher follows every camera in `CAMERA_CONFIG` in one process instead of exiting when more than one is listed. Each camera has its own cursor in `watch_state.json`, stored with its `camera_id`; a camera added later starts from its first record. Each record is evaluated only against its own camera's rule, and every camera's events go to the same event files. An error in one camera is logged with its `camera_id` while the others go on, and a record whose rule evaluation fails is logged with its `record_id` and skipped, so no event is written twice. An old single-cursor `watch_state.json` is taken as the one listed camera's cursor and refused when several are listed. The default left-to-right rule is only saved when one camera is listed, until #280 removes it. W-T 42-91 is replaced by 42-168 to 42-173 (AD-19, FR-048) (#321).
- Admin shows the camera's saved still from the Query API (`GET /cameras/{id}/snapshot`) instead of the placeholder image, and its "Take new still" button replaces the still through `POST` and shows the new one, or the API's reason when no still could be taken (for example no fresh video). When no still exists yet or the API is offline, the placeholder image is shown with the grid, so the editor stays usable. The A/B selection is kept. The grid resolution presets are 6×8 (default), 12×16 and 24×32, replacing the provisional test-data ones, and a cell's A/B letter shrinks with the cell so dense grids keep equal cells (#106, #107).
- The video buffer records every camera in `CAMERA_CONFIG`, one ffmpeg per camera into `<VIDEO_BUFFER_DIR>/<camera_id>/`; each camera restarts and prunes on its own, a failing stream is logged with its `camera_id` and retried while the others keep recording, and `VIDEO_SOURCE` replaces every camera's URL. The clip service cuts each event's clip from its own camera's folder. `GET /health/video` is ok only when every listed camera has fresh video and its 503 names each camera without it. The still-image routes work for every listed camera and answer 404 for others, replacing the 501 of #317. Segments in the root of `VIDEO_BUFFER_DIR` are no longer read or pruned; the deployment docs describe deleting them (AD-19, FR-048) (#320).
- `CAMERA_CONFIG` takes one or more camera config files separated by commas, read by `company1.config.load_cameras`, which refuses two files with the same `camera_id` or `host`. Capture holds one connection per listed camera, sets each camera's clock and reconnects each on its own; the records follower writes every listed camera's records under its own `camera_id`; `python -m company1.video.clock` reports every camera's offset. The watcher and the video buffer exit at start, and the still-image routes answer 501, when more than one camera is listed (AD-19, FR-048) (#317).
- `AGENTS.md` points agents to the issue creation guidelines, and the guidelines forbid open questions in new issues: open points are decided with the developer and written as statements, and acceptance criteria are testable (#340).
- Staging is reachable behind a password: its Ingress uses the class `nginx-public`, and a proxy container (nginx, pinned by digest) in the app pod redirects plain HTTP to HTTPS, asks for the password and forwards to the API, which now listens only on `127.0.0.1`. The API's readiness check runs inside its container. `scripts/deploy.sh` refuses unsalted password lines and a `POSTGRES_PASSWORD` shorter than 32 characters, hashes the password Secret, and after every deploy checks HTTPS 401, the HTTP redirect and `/health` 200 behind the password. The temporary ingress probe is removed. ADR 0011 has an update of 2026-10-15; the deployment docs and the architecture notebook say that the cluster does not enforce NetworkPolicies, so only its password protects PostgreSQL (#332).
- Capture subscribes only to `com.axis.scene.object_track.v1`: `config/camera_1.json` no longer lists `com.axis.scene.frame.v1` and `com.axis.scene.frame.experimental.static.v0`, so the frame-by-frame stream is not stored (AD-02, SC-011). The deployment docs describe deleting the frame topic folders from an existing raw store by hand (#318).
- Staging is the only environment; production will never be used. The production overlay, the `deploy-production` job and the camera component are removed, `scripts/deploy.sh` accepts only `staging` and refuses a render with capture or the video buffer, and `manifests-render` renders staging only. Staging's names, label and volumes are unchanged. ADR 0011 and 0012 have an update of 2026-10-14; the deployment docs, the architecture notebook and the test plan describe one environment (#316).
- The CT3 statistical run reads the camera's saved statistics settings, `<DETECTOR_CONFIG_DIR>/<camera>.json` (ADR 0014, default `data/real/statistics`), instead of `--config`, and exits naming the file when it is missing; `run` no longer takes `--config`, the baseline command still does (#291).
- The test plan PDF has a front page with version, authors and date, and its revision history lists the 1.0 release (#210).
- The test plan describes test case design techniques, the test tools and exploratory testing at Level 5 (#210).
- The test plan describes the test environments (local, CI, staging, production, live camera) and the test data folders (#210).
- Every accepted ADR names the requirements, system constraints and interfaces it serves in a **Requirements** line, and the decisions README and index explain how to go from a requirement to its decision and where ADRs 0001 to 0006 are recorded (#397).
- Architecture Notebook (draft 0.4), data model 01 (v0.3) and data model 02 (v0.6) brought up to date with `main`: new diagrams of the system as built, the deployment and the direction for sprint 2; the architect's decisions on the legacy cutover, polling intervals, capture topics and what is stored; the direction from the Axis meeting of 9 October recorded as direction, not requirements. ADR 0010, 0011 and 0012 accepted, and ADR 0009 given an update on how it was built (#204).
- Sprint 2 decisions for the statistical detectors recorded on CT3's proposals of 12 October 2026: ADR 0014 (statistics settings in one file per camera, saved through the Query API, with one `config_version` per detector) and ADR 0015 (the statistical run keeps what it has published, baselines under `BASELINE_DIR`, learning timed by record time). Architecture Notebook (draft 0.5, new AD-17 and AD-18), data model 01 (v0.4) and data model 02 (v0.7, new section 2.9 for statistical Long dwell) updated; hour of day is now the camera's local hour of `start_time`, and statistics questions 8, 9, 12 and 13 are closed. Also decided: learning reads rule violations from the rule detectors' event files and not from the Query API, a change of settings or baseline happens at a record and not at a clock time, one notification per camera and track, and one latency budget for every detector (#204).
- The notification budget of one second also holds while a statistical baseline is rebuilt: a rebuild no longer holds up scoring, and a rebuilt baseline applies from the first record read after it is ready (ADR 0014 and 0015, notebook AD-13 and AD-18, data model 02 section 2.9). CT3's revised drafts are followed: FR-143 added, FR-098 withdrawn (#209).
- Architecture Notebook (draft 0.7), data models 01 (v0.5) and 02 (v0.9) and ADRs 0014 and 0015 cite the requirements on GitLab of 14 October 2026 instead of the list of 8 October and CT3's draft numbers; CT3's learning is recorded as deferred to the next sprint. Three decisions are recorded: the reviewed mark `reviewed_at` and `PUT /events/{event_id}/reviewed` (#264, data model 01 section 4.2), an unfinished last line in an appended file (#205, ADR 0009 update), and several cameras as one `CAMERA_CONFIG` list handled by every stage (notebook AD-19, FR-048). The grouping of notifications per track is marked as in conflict with FR-114 (#275) (#319).
- ADR 0016 accepted, with a 404 for a camera that is not in `CAMERA_CONFIG` on the rule routes; ADRs 0014 and 0015 updated for what #291 built and for several cameras (#322). Architecture Notebook (draft 0.8), data models 01 (v0.6) and 02 (v0.10) record the decisions of 14 October 2026: the rule files per type (AD-09), several cameras in detail (AD-19, #321 to #323), camera status files and `GET /health/cameras` (#324), and the event image cut from its clip (#328); withdrawals and clip transfer are deferred (#190, #191 closed); production and #203 are gone (#330).
- Architecture Notebook (draft 0.9) and data models 01 (v0.7) and 02 (v0.11) record the decisions of 15 and 16 October 2026: one notification per event under FR-114, replacing the grouping per track (#275); no database archive of rule versions in sprint 2 (#341, open decision 18); a null `image_path` on a settled clip as the "no image" record of FR-052; and CT1's error answers for the new routes, also as an update to ADR 0016 (#315). What #205, #264, #294, #317, #320 and #321 built is marked as built (#369).

### Fixed

- Preserve requirement links in historical test reports with the plural `Requirements` column header so the progress chart does not show a drop when only the heading changes.
- Progress import now verifies a report's absence in the pinned API or Git tree before recording removals, checks the last imported content against the publishing commit, and reports safe fixed error codes when history is unverified. Historical comma and semicolon parameter lists normalize strictly, including fully passed lists. Forecast windows, chart deduplication and Stockholm dates are explicit; coherent browser cases cover deadline, zero rate, short history, zero scope and clock changes.
- Pages publication resolves its exact successful predecessor through paginated pipeline jobs including retries, with strict deployment/job identity checks, instead of the incompatible singular-job lookup. Refusals report only a fixed stage/category and validated HTTP status, preserving history and keeping private error data out of CLI logs.
- Pipeline test reports count every test once: `python-level2-test` and `integration-test` no longer download earlier jobs' artifacts, which their `reports/*.xml` JUnit pattern reported again (pipeline 260216 showed 2,918 tests for about 1,250) (#414).
- Allow all sources to the app password proxy on port 8080 so Traefik ingress works with enforced NetworkPolicies; keep PostgreSQL restricted to the app pod (#405).
- Staging deployments remove unused staging-labelled Secrets before the server dry run while protecting references from live Pods and StatefulSets, then remove previous Secret versions after both rollouts succeed. This recovers the full Secret quota and prevents successful deploys from accumulating hashed authentication Secrets; inventory and deletion failures fail the job (#371).
- Starting or restarting the rule watcher no longer saves a default Wrong way rule. Absent or deleted rules stay absent, saved empty grid rules stay disabled, and saved configurations continue to be read from the existing per-camera/type files. Save rules in Admin before a demo (FR-107, ADR 0016) (#280).
- Running the migrations in-process no longer disables loggers created before them, so the full test suite keeps the statistical run's insufficient-baseline warning and W-T 41-262 passes (#327).
- Raw, records/rejection, and watcher micro-event writers separate unfinished last lines before appending without rewriting existing bytes. The records reader logs malformed JSON with its file and line number and continues with physical line-count cursors (#205).
- Normalize detector config values when loading with the same helpers used for fingerprinting: integral float counts become integers, thresholds become finite floats, and invalid values fail with the parameter named. Existing fixture fingerprints are unchanged (#198).

## Sprint 1 (28 September – 9 October 2026)

### Added

- CT3 statistical run `python -m company1.derivation.statistical run`: checks the baseline, its manifest and the detector config belong together, follows a camera's `track_completed` records without the training records, and publishes every statistical event to `micro_event/wrong_direction.statistical.jsonl` by an atomic full-file replace, with one writer and one camera per output folder (#178).
- The event store keeps `detector`, `anomaly`, `schema_version` and the source file of each event (migration 0005, nullable; old rows stay null), and the Query API returns `detector`, `anomaly` and `schema_version`. The loader reads `<event_type>.<rule|statistical>.jsonl` as whole snapshots, rejecting a file with any bad or unfinished line without changing anything, keeps loading the watcher's hourly files line by line, and skips files with any other name (#158).
- Add the pure CT3 statistical event producer with track-end fields, exact unsmoothed decision values and input order; call CT1's approved keyword-only event-ID helper with a six-decimal UTC string and the existing baseline id (#176, #158). All existing CT3 and helper tests pass on the #176 branch with !137 merged from main; loader/API verification remains for #178.
- Query API `GET`/`POST /cameras/{camera_id}/snapshot`: the POST saves the first frame of the newest buffered video segment as the camera's still (`<SNAPSHOT_DIR>/<camera_id>.jpg`, default `data/snapshots/`, replaced atomically, no history) and the GET serves it with `Cache-Control: no-cache`; unknown cameras get 404 and missing or stale video the same 503 as `/health/video`. CORS allows `POST`. The cluster sets `SNAPSHOT_DIR=/data/snapshots` (#173).
- Shared event-id helper `company1.store.event_id.event_id` (data model 01 §9.3): keyword-only, rejects missing required values and an `event_time` not written as `YYYY-MM-DDThh:mm:ss.ffffffZ`. The grid detector computes its ids with it, so every grid event id changes; the frozen replay ids are updated. The zone detector switches in a later #158 MR (#158).
- Deployment to the course cluster: Kustomize manifests in `deployment/k8s/` with a single-replica app StatefulSet (one container per process, migrations as an init container), PostgreSQL, a basic-auth HTTPS Ingress, NetworkPolicies, staging and production overlays and an optional camera component; `scripts/deploy.sh`; `deploy-staging` in every `main` pipeline and a manual, approved `deploy-production` of the same `IMAGE_REF`; the `manifests-render` check. `build` also tags `main` images `main-<sha>` and keeps its artifacts for a year. Proposed ADRs 0011 and 0012 (#186).
- The container image runs every process, the database migrations and the operator UI: FFmpeg, the `capture`, `store` and `api` extras, `alembic.ini`, `config/` and a UI built for same-origin use, which the Query API serves from `UI_DIR`. CI tags each image with its pipeline, exports its digest as `IMAGE_REF`, and the new `image-smoke` job starts the image's processes against PostgreSQL (#185).
- CT3 baseline command `python -m company1.derivation.statistical baseline`: builds a camera's direction baseline from the sealed `track_completed` storage hours `[from, to)` with the existing #96 functions, and writes a manifest with the hours, training record ids, detector config fingerprint and baseline checksum (#177).
- Admin saves the forbidden movement rule through the new Query API route `PUT /cameras/{id}/rule`, which calls `ConfigurationStore.save()`, and shows a confirmation or the reason the rule was not saved.
- Admin lets the user mark individual, also non-adjacent, grid cells as source (A, green) or destination (B, red), or clear them; each selected cell also shows its letter, and changing the grid resolution clears the selection (#107).
- Timeline presentation with explicit interval selection, camera/track labels, linked event markers and compact inline clip review, preserving the #142 shell (#163).
- Records follower `python -m company1.ingestion.records`: runs the normaliser over the raw store into append-only `track_completed` and rejection files per camera, kind, schema version and hour, with a single-writer lock, a saved raw-store position and replay with `--once`; consumers follow them with `read_records` and a cursor and check `is_sealed` (#125).
- ADR 0009: `track_completed` records and rejections are handed from Ingestion to Derivation as append-only JSON Lines files, one folder per camera, kind and schema version (#159).
- Admin shows the camera still with an equal-cell grid covering the whole image and a grid resolution choice; until the image provider and resolutions are decided, it uses a placeholder image and the test-data resolutions (#106).
- Saved forbidden movement rules carry a `version` hashed from their contents, so configured detection works on saved rules and keeps using the saved rule while a replacement is edited (#105).
- Delete a camera's saved forbidden movement rule in `company1.ct2.config` by removing its JSON file; other cameras' rules are kept and the deletion survives a restart (#104).
- Statistical wrong-way events carry the track id, heading, direction bin, bin probability, alpha and deterministic baseline id; baseline JSON preserves the id and source schema version (#99).
- Configured CT2 wrong-way detection with one event per source-to-destination passage, destination-entry timestamps and camera-rule lookup (#101).
- Admin navigation and page foundation, shared page addresses, and browser checks for offline access, history, keyboard use and notifications (#142).
- Statistical wrong-way detection: a scored Human track is an event when its direction bin's probability n_k / N in the camera's baseline is below alpha (#98).
- No statistical wrong-way events, and a warning that the baseline is insufficient, while a camera's baseline holds fewer than N_min tracks (#97).
- Forbidden movement rule saved per camera in `company1.ct2.config` as one JSON file per camera, replacing the previous rule, rejecting rules without source or destination cells, and kept across restarts (#102, #103).
- Per-camera direction baseline: scored Human tracks counted per direction bin, stored as a JSON file with camera id, K, N, build time and dataset id (#96).
- Normaliser in `company1.ingestion.normaliser`: every `object_track` raw-store line gives one validated `track_completed` record (schema version 1) or one rejection with a reason, with deterministic ids per ADR 0009, and a replay over a raw store in the host-folder layout (#114).
- Pure CT2 track-position mapping to configured grid cells, preserving timestamps and path order (#100).
- Minimum-displacement check for normalised completed tracks, accepting endpoint distances at or above configured d_min and skipping single-point tracks (#95).
- Track heading from the first and last box centres of a normalised completed track, returning `None` for a single point or identical endpoint centres (#94).
- Detector parameters (K, α, d_min, N_min) read from a detector config file in `company1.config`, with no values in source (#93).
- Playwright UI checks, a merge-request-only 60-second metadata smoke replay, and separate live-camera evidence validation, adapted from TrackLens with W-T traceability and CI artifacts (#118).
- Metadata capture reconnects with a fresh token after a dropped or unreachable camera connection (#115).
- Camera config and runtime settings for ingestion in `company1.config`: camera id, host, channel and topics from the camera config file, credentials and directories from the environment (#51).
- Operator UI (Vite + React) in `src/frontend`, migrated from the TrackLens prototype (#111).
- PostgreSQL event store, Query API and clip service, migrated from the TrackLens prototype (#110).
- Wrong-way derivation and its tests on an anonymised hallway recording, migrated from the TrackLens prototype (#109).
- Metadata capture, raw store and rolling video buffer, migrated from the TrackLens prototype (#108).
- Tests for camera configuration and runtime settings, written before development (#51).
- Tests for capturing camera messages into the raw store, written before development (#46).
- Test report document listing every test by W-T ID (#51).
- Project-specific risks and mitigations in the test plan.
- Merge request and release entry and exit criteria, and a definition of critical bug, in the test plan.
- Frontend and backend directories with README files describing their purpose (#39).
- Documentation PDF job with tag-based revision tables, independent CI execution, and build-script tests (#9).
- Tester workflow in AGENTS.md, including adding every new test to the test report, test level folders, and an `issue` marker with a `--issue` pytest option and strict `xfail` (#112).

### Changed

- Staging and production run side by side in the one course namespace `tddc88-2026-company1`: `scripts/deploy.sh` prefixes every object with the environment (`staging-app`, `production-postgres`), adds the label `app.kubernetes.io/instance=company1-<env>` to every object and selector, and points `DATABASE_URL` at the environment's PostgreSQL. It checks the render for this, refuses to deploy while unprefixed #186 objects remain, and no longer requires access limited per environment; both environments' CI jobs can change both. The `status` job also shows the namespace's objects, quota and the job's permissions. ADRs 0011 and 0012 revised (#202).
- Removed the unused zone detector (`wrong_way.detect`), its tests and `hallway-events.json`; the grid rule is the only rule detector (#158).
- Share the statistical detector config fingerprint in `company1.config` and normalize numeric representations so equivalent settings have the same identity in #177 manifests and producer events; existing CT3 fixture fingerprints stay unchanged, while manifests built with other representations need rebuilding. Document the CT3 producer mapping with exact unsmoothed scores and CT1's shared identity helper; update proposed ADR 0013 (#176).
- Data model 01 §9.4 detector event file names (`<event_type>.<detector>.jsonl`) and the write-to-`.tmp`-then-rename publication are marked Agreed by CT1, CT2 and CT3 (#192).
- Admin rule saves and the live watcher use the same per-camera JSON rule; subsequent completed tracks use the replacement A/B cells and carry its `config_version` without restarting the watcher (#183).
- Update the CI smoke replay to run the records follower and a saved hallway movement rule with frozen rule-event expectations; remove the obsolete raw-store watcher test now covered by W-T 41-246–250 (#172).
- The live watcher `python -m company1.derivation.watch` reads the camera's `track_completed` records with its own cursor instead of the raw store, drops repeated record ids and runs only the configured forbidden movement rule; it saves a default left-to-right rule (3 x 4 grid) when the camera has none, and refuses an old byte-offset `watch_state.json` (use a new `--out` and replay). Rule files are saved indented with `version` and `camera_id` first (#172).
- AGENTS.md no longer states that a tester must approve every MR that changes `tests/` (#184).
- Finalize Home recent-event rows and latest-event evidence presentation using the shared TrackLens foundation; retain existing notifications, clip states and Events handoff (#161).
- Architecture document rewritten as one Architecture Notebook covering the system after the MVP, relabelled from "approved 2.0" to "draft 0.3" because it was never formally inspected, and the first diagram renamed to `Architecture_v0.1.pdf` (#169).
- Data model 01 revised to v0.2: it records the detection event contract for #158 (event id, new fields, detector files, reloads, clips, withdrawals) with a status and an owner per point, and marks the sections replaced by data model 02 (#174).
- ADR 0013 accepted by CT3, CT1 and the architect; it now records that a count written as a float, such as `k: 8.0`, gets a fingerprint but fails in the detector until the loader normalizes (#199, follow-up #198).
- Present Events as full-width rows with camera, track, local time and clip status; open or close details and video on explicit event selection, with responsive keyboard controls and no list thumbnails (#162).
- CI runs the Level 3 `integration-test` also on pushes to `main`, caches pip and npm downloads, pins the test images by digest, shares a pinned `.kubectl` template between cluster jobs, marks `docs` interruptible, and adds report-only GitLab secret detection (#170).
- Store raw metadata by exact configured host, topic and computer UTC arrival hour; retain the latest file during clock rollback and preserve invalid JSON. Update watcher/replay paths and fixtures and reject incompatible checkpoints (#154).
- CT2 producer events include Draft 6 detector, anomaly and input schema version fields, UTC timestamps and optional whole-track heading metadata; canonical event IDs remain pending CT1 (#101).
- Recreate the Lovable visual composition using existing React and CSS: compact two-row branding/navigation, centered white content surfaces, and an Admin placeholder; no configuration controls (#142).
- Apply the approved white, yellow and red UI foundation, with dark text and focus outlines, a clearer Admin heading, and subtle shared borders and shadows (#142).
- Organize frontend screens under `pages/`, extract the navbar and navigation hook, and document where the UI team extends the Admin editor (#142).
- Ignore macOS `.DS_Store` files in git (#153).
- Replace the ten-minute replay with a 60-second, 24-update integration smoke check; ten-minute NFR-004 verification remains pending (#118).
- Retain per-clip coverage timings in replay artifacts for diagnosis of the first Linux MR pipeline's coverage failure; the coverage assertion remains required (#118).
- Carry the existing Events cleanup and strict clip-latency failures as scoped expected failures linked to #121/#122; keep other checks required and preserve actual browser statuses in JSON artifacts (#118).
- Run the imported database/API tests at Level 2 with PostgreSQL and full dependencies, keep fast video planning tests at Level 1, and run FFmpeg integration at Level 3; required CI prerequisites fail rather than skip, and the Level 1 issue job excludes service/replay tests (#118).
- The camera's host moved from `AXIS_HOST` into the camera config, and `TRACKLENS_CONFIG` is renamed `CAMERA_CONFIG`; update your `.env`. The config stays `cfg-v1`, because no derived value changes (#51).
- The test pipeline runs Python tests per level folder, adds a per-issue test job, and the test plan uses `test_<week>_<number>_<name>()` test names (#112).
- Removed the example calculator module and its tests, and updated source and deployment documentation (#39).
- Removed Java: CI runs only the Python checks and the container image builds the Python backend.

### Fixed

- W-T 41-254 also checks that the error names the missing option, so it stays xfail now that #177's `statistical` command exists without `run`, and `python-level2-test` passes on `main` again (#187).
- The Level 3 smoke replay guard also allows pipelines on `main`, so `integration-test` passes after a merge instead of stopping with a usage error (#171).
- Clock and video buffer stop with the same missing-credentials message as capture, and the camera time API reports non-200 answers as errors instead of a JSON parse failure (#141).
- Handle interrupted navigation View Transitions without unhandled cancellation errors or stale styling cleanup; preserve genuine update errors and add browser regressions (#160).
- Events page no longer crashes the Operator UI when navigating away (#121).
- Preserve indexed segment intervals during clip concatenation to prevent cumulative timeline shortening and missing post-event coverage; add a deterministic FFmpeg regression (#118).
- Reduce packet batching in synthetic replay video with immediate flushing and zero mux delay; keep clip coverage assertions unchanged (#118).
- Resolve the verification migration merge conflict while preserving all test-report entries and incoming TDD expectations (#118).
- Make documentation builds independent of other issues by including the testing guide and a real Pandoc smoke test with local tags (#9).
