# Architecture Notebook

This chapter follows the OpenUP Architecture Notebook template.
It describes the system as it is on the `main` branch at commit `d38b390`, on 7 December 2026, in sprint 4.
Sprint 3 added frames ([ADR 0018]), pairs of completed tracks ([ADR 0019]), three event types (Man down, tailgating and proximity) and learning, and most of it is built.
Sprint 4's decisions ([ADR 0020], [ADR 0021], [ADR 0022]) are built, except the progress file that seals an hour of uploaded records ([AD-23](#ad-23)). Incidents ([ADR 0023]) are proposed. Blocked camera view sampling, settings and episode publication are built ([ADR 0024], [Sprint 4](#sprint-4)).
The status of each decision says which parts are not.

Every decision and mechanism below carries one of five statuses.

| Status | Meaning |
|---|---|
| Built | Implemented on `main`. |
| Partly built | Part of it is implemented on `main`, and the text says which part. |
| Agreed, not built | Decided in an ADR, a design document or this notebook, with no implementation on `main`. |
| Deferred | Designed, and not to be built unless the condition the text names occurs. |
| Open | Not decided. |

Requirement identifiers follow the requirements on GitLab, under Plan → Requirements, as they are on 7 December 2026: FR-001 to FR-414, with gaps, and NFR-001 to NFR-015.
The sprint 4 requirements FR-185 to FR-286, with revised FR-084 and FR-122 to FR-136, went onto GitLab on 16 November 2026, and FR-287 to FR-389 followed, among them Dead Zone (FR-289 to FR-296), Sudden scatter (FR-297 to FR-333, FR-365 to FR-369 and FR-379 to FR-383), bag handover (FR-334 to FR-347 and FR-364), and QAT's incidents and Detection History (FR-348 to FR-361 and FR-386 to FR-389).
FR-390 to FR-399 add the baseline charts (US-045), and FR-400 to FR-414 the Blocked camera view check (US-046).
The archived requirements are listed under [Teams](#teams).
Each functional requirement there names its core team, and most name their user stories.
The user stories US-001 to US-046 are in the [System Specification], with gaps.
`docs/requirements/` and some code comments still use an earlier numbering.
For example, the rolling video buffer is FR-006 there and FR-007 on GitLab.
CT3's draft numbers of 12 October 2026 changed when its requirements went onto GitLab on 13 October, and this notebook uses the GitLab numbers.

## Purpose

This document describes the philosophy, decisions, constraints, justifications, significant elements, and any other overarching aspects of the system that shape the design and implementation.

The [System Specification] defines the system as an always-on service that implements Layer 1 of Axis's processing pyramid.
It turns camera scene metadata into searchable events and anomalies, using deterministic computation and statistics and no AI models.

What is built today produces fourteen event types for the two configured cameras (`config/camera_1.json`, `config/camera_2.json`).
The watcher evaluates every completed Human track against its camera's saved Wrong way rule (`wrong_direction`).
The statistical run flags unusual directions, unusually long dwell times and unusually fast tracks (`wrong_direction`, `long_dwell`, `high_speed`), and learns its baselines from the tracks it scores ([AD-18](#ad-18)).
Two processes read the frame-by-frame stream, while the person is still in view ([AD-20](#ad-20)).
Man down flags a person who falls (`man_down`).
The frame rules process flags, as rules, a person in a forbidden cell or in view longer than allowed (`forbidden_zone`, `long_dwell`), a person moving faster than the camera's limit (`high_speed`), a person leaving or entering a vehicle (`vehicle_exit`, `vehicle_entry`), a person passing soon after another (`tailgating`) and a bag passing from one person to another (`bag_handover`).
Against baselines it learns from frames, it also flags a group larger than usual (`gathering`), a group whose members suddenly move apart (`sudden_scatter`), more people in view than usual (`overcrowding`), a person in view at an hour when the view is almost always empty (`dead_zone`), and a camera that sees no activity where its baseline expects some (`camera_obstruction`).
Forbidden zone and manual Long dwell moved from completed tracks to frames after the requirements of 11 November 2026 (FR-109, FR-111 to FR-113, #640), and tailgating on 30 November 2026 (#1239).
Statistical proximity was removed on 7 December 2026, because its user story, US-021, was retired (#1292).

Single decisions are recorded in full as ADRs in `docs/decisions/`, and data shapes in the data models in `docs/design/`.
This document summarises them and points to them.
It does not replace them.

## Architectural goals and philosophy

The architecture has six goals.

1. **Process every track cheaply.**
   All features, events and anomalies come from deterministic computation and statistics on metadata, with no AI or machine-learning model in the processing loop ([SC-001], NFR-005).
2. **Make every result explainable.**
   Anomaly detection is based on statistical baselines so that every score can be explained ([SC-002]), and a statistical event carries the values used in its decision (FR-018).
3. **Account for every message.**
   Every message from a configured camera gives exactly one record or one rejection, so nothing is dropped silently (NFR-004, [data model 02], section 5.1).
4. **Keep everything replayable.**
   The system accepts recorded or synthetic metadata in the same format as the live stream ([SC-009], [IF-007]).
   The same records and the same configuration give the same results ([data model 02], section 8.1).
5. **Keep video apart from metadata.**
   Video is used for recording and playback of event footage.
   The one exception is the Blocked camera view check, which decodes single frames of the rolling buffer in memory and keeps only numbers ([SC-006], [AD-01](#ad-01)).
   It is stored only as clips linked to an event, and as one image per event cut from its clip ([SC-012]).
6. **Stay inside the time budgets.**
   A notification appears within 1 second of the triggering update (NFR-001).
   A clip is playable within 2 seconds of the later of its video and the metadata that identifies the event (NFR-002).
   Video and metadata are aligned within 1 second (NFR-003).

Four conditions outside the system's control shape how these goals are met.

- **The camera's message format.**
  Capture stores messages unchanged, and the normaliser is the one component that maps them to the internal record ([data model 02], section 4).
  The detectors read only those records ([AD-03](#ad-03)).
- **Late tracks.**
  The camera sends a completed track only after the object has left the scene ([IF-001]).
  Tracks also arrive out of time order ([data model 01], section 8).
- **A connection that drops.**
  Capture reconnects by itself (`ingestion/capture.py`).
- **Two clocks.**
  Event times come from the camera's clock and video times from the recording computer's ([ADR 0008]).

### Direction after sprint 1

Axis reviewed the first sprint on 9 October 2026.
The points below come from the project management's summary of that meeting.
They were recorded as direction, not requirements: none of them was in the requirements list of 8 October 2026.

- Sprint 2 adds two event types, long dwell and wrong zone.
- Rules and statistics are to work on top of one another, and each is to be switchable on and off for flagging.
  If combining them proves too complex, the two run side by side.
- Configuration, for rules and for statistics, is to be set per combination of camera and event type, with filtering and bulk updates across cameras.
- The statistical threshold is to be changeable while the system runs.
- The final system is delivered through Git, preferably as a container.
- The second delivery is a live demonstration at Axis with the project's own cameras, in the first week of November.
  It is to show statistics, wrong zone with configuration only, and long dwell.

Since 13 October 2026 GitLab holds requirements for most of these points:

- long dwell, statistical (FR-053 to FR-063) and manual (FR-112);
- wrong zone, called Forbidden zone there (FR-111);
- a switch for each statistical detector (FR-102), and a rule that is off when its configuration is saved empty or deleted (FR-105, FR-108);
- configuration per camera, for each rule type (FR-105 to FR-108) and for statistics (FR-086 to FR-096);
- a threshold that changes while the system runs (FR-094);
- at least two cameras at the same time (FR-048).

Filtering and bulk updates across cameras, and delivery as a container, have no requirement.

On 12 October 2026 CT3's sprint 2 notes proposed how statistics meets three of these points: long dwell, settings per camera, and a threshold that changes while the system runs.
The decisions are [AD-17](#ad-17) and [AD-18](#ad-18).
CT2's three rule types are [AD-09](#ad-09), after [ADR 0016] of 14 October 2026, and the layout for several cameras is [AD-19](#ad-19).
What is still missing is listed under [Open decisions](#open-decisions).

### Sprint 3

Sprint 3 started on 7 November 2026.
Its requirements went onto GitLab between 7 and 11 November and add four areas:

- **Frames** (FR-138 to FR-143, US-017, US-018): the camera's frame-by-frame stream reaches detectors within 1 second and is kept for at most 600 seconds ([AD-02](#ad-02), [AD-20](#ad-20)).
- **Man down** (FR-144 to FR-181, US-018, US-023, US-024): a rule-based detector on frames, with its configuration and its events in the UI ([AD-20](#ad-20)).
- **Two-track events** (FR-122 to FR-137, FR-182, US-019 to US-021): tailgating as a rule and proximity as a statistical detector, both on pairs of completed tracks ([AD-21](#ad-21)).
- **Learning** (FR-069 to FR-085, US-014): the statistical run rebuilds its baselines from the tracks it has scored ([AD-18](#ad-18)).

Configuration got a defaults file per type, a version check on every rule save, and labels and help texts for the statistics settings (FR-116 to FR-120, [AD-09](#ad-09), [AD-17](#ad-17)).
On 11 November 2026 the requirements owners moved Forbidden zone and manual Long dwell from completed tracks to frames, so that their events appear while the person is still in view (FR-109, FR-111 to FR-113, #640).
Wrong way, tailgating and every statistical detector stay on completed tracks; tailgating moved to frames in sprint 4 ([Sprint 4](#sprint-4)).
The [direction view](#direction-for-sprint-3) shows each event type and its detectors.

### Sprint 4

Four core teams, CT2 to CT5, sent their sprint 4 drafts on 15 and 16 November 2026.
Their requirements went onto GitLab on 16 November 2026 (FR-185 to FR-286, and revised FR-084 and FR-122 to FR-136), and FR-287 to FR-389 followed.
On 7 December 2026 the parts below are built, except where a part says otherwise.

- **Live data on staging** (FR-183, IF-008): the lab computer uploads raw metadata, frames, video and camera status, and staging runs the whole pipeline on them, frame-based detectors included ([AD-23](#ad-23), [ADR 0020]).
  The receiver (#710), the sender (#724) and their deployment on staging (#711) are built; the progress file that seals an hour of uploaded records is not.
- **New frame-based detectors** run in the frame rules process, each as an adapter with its own event file and checkpoint (#830, #832 to #834, [AD-20](#ad-20), [ADR 0021]).
  Built: the High speed rule (CT5, #918, #1015), vehicle exit and entry (CT3, #861 to #869, #937, #1110, #1178, #1188), Overcrowding (CT2, #838 to #849, #1146), Camera obstruction (CT5, #1164 to #1170), Gathering (CT4, #873 to #883, #885 to #889, #1214 to #1217) and Dead Zone (CT2, #1075 to #1082, #1181).
- **Bag handover** (CT3, FR-334 to FR-347, FR-364) replaces car prowling, which the camera cannot support: a rule in the frame rules process ([ADR 0021], update of 2026-11-19), built (#1007 to #1013, #1227).
- **Statistical detectors learn from what one sample is.** Overcrowding, Camera obstruction and Dead Zone sample on a clock and learn from frames, and High speed samples tracks and learns from completed tracks. Gathering and Sudden scatter sample groups but learn and detect on frames, as exceptions, so each event has its clip; their sample settings are set at installation, and they learn every group of two or more ([AD-20](#ad-20), [ADR 0021], updates of 2026-11-25 and 2026-11-26).
  Built: the baselines learned from frames of Overcrowding (#841), Camera obstruction (#1169), Dead Zone (#1076), Gathering (#877, #1215) and Sudden scatter (#1219), and High speed's baseline from completed tracks (#928) with its statistical detector (#929, #930).
- **Sudden scatter** (CT4, FR-297 to FR-333, FR-365 to FR-369, FR-379 to FR-383) learns and detects on frames, as an exception, because every event needs its clip and an alert 12 minutes after the scatter is not accepted (decided on 25 November 2026, [ADR 0021], update of 2026-11-25).
  Built on frames (#1218 to #1223); the completed-track version built first is removed (#1221).
- **Tailgating pairs passages** from source cells to destination cells ([AD-21](#ad-21), [ADR 0019], update of 2026-11-16), on frames since 30 November 2026, so each event comes seconds after the follower's passage, with its clip ([AD-20](#ad-20), [ADR 0021], update of 2026-11-30).
  Built on frames (#1239); the completed-track version (#850, #852 to #856) is removed.
- **Who an event is about:** a track with a role goes in `attributes`, a group names its smallest member, and Camera obstruction has no track ([AD-22](#ad-22), [ADR 0022]).
  Built for tailgating, vehicle exit and entry and bag handover (#854, #864, #1013), for the groups of Gathering, Overcrowding, Sudden scatter and Dead Zone (#881, #846, #1220, #1081), and for the camera (#1167).
- **Incidents** (QAT, FR-348 to FR-361): the detections of one person and event type form one incident ([ADR 0023], proposed on 20 November 2026).
  Not built, except that statistical Long dwell and High speed events now carry the completed track's `frame_track_ids` (#1091, #1092, [open decision 19](#open-decisions)).
  QAT archived FR-348 to FR-361 on 7 December 2026, while #1093 to #1095 and #1097 to #1099 are still open.
- **Man down joins the frame rules process** as an adapter, with its event file unchanged ([AD-20](#ad-20), [ADR 0018], update of 2026-12-03).
  Built (#1265).
- **Baseline charts** (CT1, FR-390 to FR-393): the Query API returns the baselines of Sudden scatter, Camera obstruction and Dead Zone as chart data too, and the Admin page draws them with Overcrowding's.
  Built (#1257 to #1260, and #1284 for Dead Zone).
- **Testing sessions** (QAT): with `TESTING_PAGE_ENABLED`, a Testing page starts and ends a shared test run, and a run covers the events stored between its start and its end in the notification feed (`test_session`, [Query API](#query-api)).
  Built as a prototype (#1180).
- **The Blocked camera view check** (CT5, FR-400 to FR-414, US-046) decodes single frames of the video buffer in memory and keeps only numbers, as SC-006 allows ([AD-01](#ad-01), [ADR 0024], accepted on 6 December 2026).
  Sampling and classification (#1285), camera settings (#1286), episode publication (#1287) and reference capture (#1288) are built. Staging deployment is tracked in #1290.
- **Statistical proximity is removed,** because its user story, US-021, was retired (#1292).
  The statistical run pairs no tracks, and the proximity events already published stay readable ([AD-21](#ad-21), retired).

Wrong way and statistical Long dwell and direction stay as in sprint 3.
The [direction view for sprint 4](#direction-for-sprint-4) shows each event type and its detectors.

## Assumptions and dependencies

### The camera

- The camera's on-board analytics is the only source of object data ([SC-004]).
- Scene metadata comes over WebSocket from the camera's data hub ([SC-005]), and video over RTSP ([SC-006]).
- On the recorded data, a Human track arrives a median of 20.6 s after it ends, and a Head track 1.6 s ([data model 02], section 6).
- Events from completed tracks therefore appear after the person has left the frame, which Axis has accepted ([data model 02], section 6).
  Events from frames appear while the person is in view ([AD-20](#ad-20)).
- A camera that lists `com.axis.scene.frame.v1` sends 10 frame messages a second while anything is in view, about 1 KB each, and an empty one every 2 s otherwise ([ADR 0018]).
  Frame detections carry the camera's frame track id (`object_track_id`); a completed track lists the frame track ids it was built from (`frame_track_ids`, [data model 02], section 3.2).
- The camera's NTP is off, so capture sets the camera's clock from the recording computer at every start ([ADR 0008]).
- Capture connects with certificate verification disabled (`ingestion/capture.py`), which [SC-008] allows only on the controlled development network.
- The committed camera config names the camera by a private address, `192.168.0.95`.
  Capture and the video buffer run only on a computer on the camera's network, never on the cluster (#316).
- A second camera, at `192.168.0.93`, has been listed since every stage handles several cameras (#323, [AD-19](#ad-19)).

### Scale and data

- Two cameras are configured, as FR-048 asks ([AD-19](#ad-19)).
  The first produces a few tracks a minute ([ADR 0009]).
- The recordings described in [data model 02], section 6, are staged tests of 4 to 10 minutes each.
  That is enough to test code, not to build a baseline per camera, class and hour.

### Runtime

- The processes share one disk.
  The clip service and the Query API read the video buffer's files, the loader reads the detectors' files, the watcher reads the records and the rule files, and the frame-based detectors read the frame buffer ([ADR 0010], [ADR 0011], [ADR 0018]).
- The video buffer, the clip service and the Query API need ffmpeg (`.env.example`, `api/app.py`).
- The event store is PostgreSQL 17.11, pinned in `docker-compose.yml`.
- The backend needs Python 3.12 or later (`pyproject.toml`).
- The UI is built with Node.js, React and Vite (`src/frontend/README.md`).
- Third-party software must have licences that allow an open-source release ([SC-014]).
- Stored video and snapshots are personal data and must be deletable ([SC-012], [SC-013]).

### Running and deployment

- Every process runs from one container image, whose default command is the Query API (`Dockerfile`).
- The Query API in the image also serves the built UI.
- The system also runs on one computer without containers, with one command per process (see [Operational view](#operational-view)).
- Every pipeline on `main` deploys staging. It is the only environment; production will not be used (#316, [ADR 0011]).
- Staging's Ingress uses the class `nginx-public`, and a proxy container in the application pod asks for the password over HTTPS (#332, [ADR 0011]).
- The cluster never connects to the camera ([ADR 0011]).
  Its frames come from the lab computer's uploads, and staging runs the frame-based detectors on them (#711, [AD-20](#ad-20), [AD-23](#ad-23)).

### Teams

GitLab assigns each functional requirement to a core team.
Sprint 3 added a fifth team, CT5, and in sprint 4 each team owns at least one new event type.
Since sprint 4 the quality assurance team, QAT, also owns requirements.

| Team | Area | Requirements | Sprint 4 |
|---|---|---|---|
| CT1 | Metadata capture, frames and video; in sprint 4 the lab uplink and the baseline distribution | FR-002, FR-007, FR-008, FR-012, FR-048, FR-049, FR-052, FR-064, FR-081, FR-138 to FR-143 | FR-183, FR-184, FR-249, FR-362 |
| CT2 | The configured rules, tailgating and proximity; in sprint 4 tailgating passages, Overcrowding and Dead Zone | FR-001, FR-003, FR-032 to FR-034, FR-068, FR-105 to FR-113, FR-122 to FR-131, FR-182 | FR-252 to FR-260, FR-285, FR-286, FR-289 to FR-294, FR-296 |
| CT3 | Statistical detection, learning and the configuration checks; in sprint 4 vehicle exit and entry, and bag handover | FR-004, FR-014 to FR-019, FR-053 to FR-063, FR-069, FR-070, FR-072 to FR-079, FR-083, FR-086 to FR-096, FR-102, FR-116 to FR-119 | FR-261 to FR-281, FR-288, FR-334 to FR-347, FR-363, FR-364 |
| CT4 | The user interface and Man down; in sprint 4 Gathering and Sudden scatter | FR-005, FR-009 to FR-011, FR-013, FR-035 to FR-047, FR-066, FR-067, FR-097 to FR-101, FR-103, FR-104, FR-114, FR-115, FR-162 to FR-181 | FR-218 to FR-248, FR-282 to FR-284, FR-287, FR-297 to FR-333, FR-365 to FR-383 |
| CT5 | The user interface for sprint 3's features; in sprint 4 High speed and Camera obstruction | FR-084, FR-085, FR-120, FR-132 to FR-137, FR-144 to FR-161 | FR-185 to FR-217, FR-250, FR-251, FR-295 |
| QAT | Quality assurance; in sprint 4 incidents, the Detection History page and the detection methods in the Event List | None | FR-348 to FR-361, FR-386 to FR-389 |

CT1 also owns the loader, the event store and the Query API, which CT1's issues build, for example #264, #326, #327 and #390.
FR-020 to FR-031, FR-033, FR-082, FR-121, FR-127 to FR-131, FR-135, FR-137, FR-182, FR-223 to FR-229, FR-237, FR-283, FR-303, FR-315, FR-348 to FR-361, FR-386 and FR-388 are archived on GitLab: this notebook names them only to record what was removed or is not built, and a range that spans one of them does not include it.
The proximity requirements, and QAT's incident and history requirements FR-348 to FR-361, FR-386 and FR-388, were archived on 7 December 2026, and FR-050, FR-051 and FR-065 were restored the same day.

## Architecturally significant requirements

The requirements are kept on GitLab, under Plan → Requirements.
The [System Specification] holds the user stories US-001 to US-046, with gaps, the system constraints SC-001 to SC-014 and the interfaces IF-001 to IF-008.
The requirements in the table below are the ones that decide the structure of the system.

| Requirement | What it asks | Effect on the architecture |
|---|---|---|
| FR-001 | A completed person track is evaluated with the configuration saved for its camera at the time of receipt. | The watcher looks the rule up for every track ([AD-09](#ad-09)). FR-109 asks the same for every frame ([AD-20](#ad-20)). |
| FR-002 | A valid track update from the selected camera updates the movement information of its track. | Capture and the raw store keep every message ([AD-02](#ad-02)). |
| FR-003 | A wrong-way event when a completed person track has a box centre in a source cell and, later, one in a destination cell. | Detection needs the whole path, so it runs on completed tracks ([AD-03](#ad-03)). |
| FR-004 | A wrong-way event when a person track's direction has a probability below alpha. | A baseline per camera must exist before detection (FR-016). |
| FR-005 | A notification with event type, track identifier and event time when a wrong-way event is first identified. | Events reach the UI in the order they are stored ([AD-11](#ad-11)). |
| FR-007, FR-008 | At least the preceding 5 seconds of video stay available, and a clip covers 5 seconds before to 5 seconds after the event. | A rolling video buffer and a clip service, apart from metadata ([AD-01](#ad-01)). |
| FR-016, FR-019 | A baseline is stored with camera id, K, N, build time and dataset id, and K, alpha, d_min and N_min come from a configuration file. | Baselines and detector parameters are data, not code ([AD-10](#ad-10), [AD-12](#ad-12)). |
| FR-034 | While a rule is edited, tracks are evaluated with the previously saved rule. | The rule store holds only saved rules, and a draft stays in the UI (`src/frontend/README.md`). |
| FR-035 to FR-040 | The operator filters events by camera, event type and time interval. | The Query API filters on these fields, and also by detector ([AD-10](#ad-10)). |
| FR-041, FR-052 | The UI shows the snapshot of an event, and an image of the detected person is stored with each event. | The clip service cuts one image per event from its clip ([AD-01](#ad-01)). |
| FR-045 | The operator marks an event as reviewed. | The Query API sets one field of a stored event ([AD-11](#ad-11)). |
| FR-048 | Person tracks from at least two cameras are received, processed and stored at the same time. | Every stage handles a list of cameras ([AD-19](#ad-19)). |
| FR-049, FR-141 | The UI shows a camera whose connection is lost, whose video has stopped or whose frame stream has stopped. | Capture reports each camera's connections in status files ([Health checks](#health-checks)). |
| FR-069, FR-070, FR-073, FR-079 | While learning is on, the baselines are rebuilt in record time from every scored track of the learning window, recomputed from the records, and a rebuilt baseline gets a new id. | Learning reads the records again and needs no store of its own ([AD-10](#ad-10), [AD-18](#ad-18)). |
| FR-076, FR-094 | Published statistical events stay unchanged, and saved settings apply without a restart from the first record read after the save. | The statistical run keeps a history of its settings and baselines ([AD-17](#ad-17), [AD-18](#ad-18)). |
| FR-081 | Records are kept for at least the learning window plus one day. | Nothing deletes records ([AD-04](#ad-04)). |
| FR-083 | `GET /cameras/{camera_id}/baselines` lists a camera's baselines. | The Query API reads the baseline folder ([Query API](#query-api)). |
| FR-103 | The grid editors show a still image from the camera under the grid. | The Query API takes a still from the video buffer ([AD-15](#ad-15)). |
| FR-105, FR-107, FR-108 | A configuration is saved per camera and type, replaces only the previous one of that type, survives a restart, and can be deleted, which disables its rule. | One file per camera and type with an atomic replace, and a GET, a PUT and a DELETE route per type ([AD-09](#ad-09)). |
| FR-117, FR-118 | A save from an outdated version is refused with 409, and limits come from a defaults file. | A version check, and one defaults file per type ([AD-09](#ad-09), [AD-12](#ad-12)). |
| FR-109, FR-111, FR-112 | Forbidden zone and manual Long dwell judge each frame's person detections without waiting for the completed track. | A frame-based detector next to capture ([AD-20](#ad-20)). |
| FR-114 | A notification for every rule event, even when the same track already produced one. | The UI shows one notification per event; the grouping per track is dropped ([open decision 3](#open-decisions)). |
| FR-124 | Tailgating gives a person track a passage from source to destination cells. | Tailgating finds passages on frames, in the frame rules process ([AD-20](#ad-20)). |
| FR-138, FR-139, FR-140 | The frame-by-frame stream reaches the detectors within 1 second, and no frame is kept longer than 600 seconds. | Frames go to a rolling buffer, never to the raw store ([AD-02](#ad-02), [AD-20](#ad-20)). |
| FR-142 | Recorded or synthetic frames can be fed in without a camera. | A replay command writes them into the frame buffer ([Replay](#replay)). |
| FR-143 | An event of any type is stored with everything its detector provides, including a second track id. | A two-track event without roles carries `related_track_id`, and it is part of the event id; since #1292 no detector writes one, and the proximity events already stored keep theirs ([AD-07](#ad-07)). |
| FR-163, FR-180 | Man down keeps state per camera and track, and clears a camera's state when a new configuration version is activated. | Frame-based detectors keep their state per camera and track and clear it on a new version ([AD-20](#ad-20)). |
| FR-183 | The lab cameras' metadata and frames reach the deployed system within 1 second, and video within 3 seconds. | The lab computer uploads to a receiver on staging, and staging runs the pipeline on the uploads ([AD-23](#ad-23)). |
| NFR-001 | At most 1 second from receipt of the triggering update to the displayed notification. | It bounds the sum of all polling intervals between the raw store and the UI ([AD-13](#ad-13)). |
| NFR-002 | At most 2 seconds to a playable clip, counted from the later of the required video and the event's metadata. | The clip service joins stored segments without re-encoding ([Rolling video buffer and clips](#rolling-video-buffer-and-clips)). |
| NFR-003 | Video and metadata timestamps aligned within 1 second. | Both are tied to one clock ([AD-08](#ad-08)). |
| NFR-004 | Every valid track update is processed, with none dropped, over 10 minutes at the recorded rate. | Append-only stores, cursors and rejections ([AD-02](#ad-02), [AD-03](#ad-03)). |
| NFR-005 | Wrong-way events are derived without executing additional AI models. | It constrains every detector ([SC-001]). |

NFR-004 has no check: the ten-minute replay was removed, and the replay in the pipeline lasts 60 seconds (`tests/README.md`, "Replay").
The check for NFR-002, W-T 41-30, passes: since 2 November 2026 NFR-002 counts from the later of the video and the metadata, and the check has measured that way since !265 (#122, [open decision 10](#open-decisions)).
NFR-006, a detection rate on a labelled test set, went onto GitLab on 7 December 2026, with NFR-007 to NFR-015 for the statistical detector.

## Decisions, constraints, and justifications

### AD-01 Video never enters the metadata pipeline {#ad-01}

Video is recorded by its own process, the video buffer, and cut into clips by the clip service.
Capture, the normaliser and the detectors handle metadata only.
The buffer keeps the last 600 seconds by default and deletes older segments (`video/buffer.py`).
Besides clips, the system keeps one still per camera ([AD-15](#ad-15)).

Decided on 14 October 2026 for FR-052 (#328): it also keeps one image per event, a frame cut from the event's own clip.
For a statistical event, the clip service takes the frame where the person is seen best: the largest box of the event's track that is clear of the frame edge, between the clip's start and the event, read from the records; without one, the event's own moment (`video/clips.py`).
For a rule event it takes the event's own moment and box, so an event from frames needs no completed track (#635).
It draws the person's box on the frame, and the UI shows the image as it is (#329).
It is not the camera's object snapshot, which would put every passer-by in the raw store ([data model 01], section 7).
Like a clip, the image is footage of a flagged event shown to the operator, and nothing reads its pixels.

Accepted on 6 December 2026 ([ADR 0024]): the one exception is the Blocked camera view check, `blocked_view`, a process of its own that decodes single frames from the buffer in memory and keeps only numbers (#1263).
An operator can also capture a new reference for it (FR-410). It is built under #1285 to #1290, from FR-400 to FR-414.

Justification: [SC-006] allows video for recording and playback, and since #1264 for this check alone; [SC-012] allows it to be stored only as clips linked to a flagged event.

| Field | Value |
|---|---|
| Status | Built |
| Source | [SC-006], [SC-012], #328, #635 |
| Linked requirements | FR-007, FR-008, FR-041, FR-052, FR-156, FR-157 |

### AD-02 Capture stores what it receives unchanged: completed tracks in the raw store, frames in a rolling buffer {#ad-02}

Capture appends received messages other than `frame.v1`, unchanged, to `<raw>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl`.
The hour is the computer's UTC time when the message arrives, not the camera's timestamp.
A line that is not JSON goes to the `_unparseable` folder and a message without a topic to `_other`, so nothing is discarded.
Files are only appended to.
Raw files are never renamed, because a file's path and line number identify a message (`raw_ref`).

Capture subscribes to `com.axis.scene.object_track.v1` and, for cameras that list it, `com.axis.scene.frame.v1` (#595).
[SC-011] forbids persisting the complete frame-by-frame metadata stream in the raw store.
#318 removed the frame topics; #595 restores `frame.v1` only, using a separate connection and buffer as R1 allows (#463).
Frame files already in a raw store are read by nothing, and `docs/deployment/README.md` describes deleting them.

Capture writes frames unchanged to `<FRAMES_DIR>/<camera_id>/`, never to the raw store, in files started every 10 s on the capture computer's UTC clock (#595, [ADR 0018]).
Capture deletes, at start and every 10 s, every frame file whose name is more than 590 s old, which keeps each frame for at most 600 s (#596, FR-140).
The frame connection is separate from the track connection and reconnects on its own ([Health checks](#health-checks), #600).
Frame-based detectors read that buffer through the shared normaliser `normalise_frame` and reader `read_frames` (#597, #598, [AD-20](#ad-20)); everything else reads completed tracks.
The frame buffer is the only place frames are kept: a replay writes recorded or synthetic frames into it, never into the raw store (#599, FR-142).

Justification: files in arrival order let a follower read them in name order without missing a message ([ADR 0009]).
The stored messages are also the input for replay ([SC-009]).
Frames are kept apart because [SC-011] forbids storing the frame-by-frame stream, and the requirements owners allowed it only in a rolling buffer on 9 November 2026 (R1, #463).

| Field | Value |
|---|---|
| Status | Built |
| Source | [ADR 0009], [ADR 0018], [SC-011], `ingestion/raw_store.py`, `ingestion/frame_buffer.py`, #595 to #600 |
| Linked requirements | FR-002, FR-138 to FR-142, NFR-004 |

### AD-03 Derivation reads validated records, not camera messages {#ad-03}

The normaliser turns every `com.axis.scene.object_track.v1` message into one `track_completed` record or one rejection with a reason.
The six rules in [data model 02], section 5.2, hold for every record, so Derivation does not check them again.
The records follower runs the normaliser over the raw store (`ingestion/records.py`).
The watcher and the statistical commands read only records, never the raw store (`derivation/watch.py`, `statistics/run.py`).
Frames follow the same rule: `normalise_frame` turns every frame line into one `frame` record or one rejection, and the frame-based detectors read only those records, through `read_frames` ([data model 02], section 12, #597, #598).

Justification: one validated internal format keeps the camera's message format out of the detectors (#114).
Counting records and rejections also shows that no message was lost ([data model 02], section 5.1).

| Field | Value |
|---|---|
| Status | Built |
| Source | [data model 02], sections 1, 4, 5 and 12 |
| Linked requirements | FR-002, FR-139, NFR-004 |

### AD-04 Records are handed to Derivation as files {#ad-04}

Records and rejections are written as append-only JSON Lines files, one folder per camera, kind and schema version, and one file per hour.
Each consumer follows the files with its own cursor, a file name and a count of complete lines.
Exactly one writer runs per camera and version, enforced with a lock file.
Any change to what the normaliser writes raises `schema_version`.
`company1.ingestion.records` holds both the writer and the reader.

Nothing deletes records, so they are kept longer than any learning window, as FR-081 asks; #594 adds the check.

Justification: there is no database between Ingestion and Derivation, any number of consumers read at their own pace, and records can be committed as test data ([ADR 0009]).

| Field | Value |
|---|---|
| Status | Built; the check that records are kept past the learning window is #594 |
| Source | [ADR 0009], `ingestion/records.py` |
| Linked requirements | NFR-001, NFR-004, FR-081 |

### AD-05 One loader per event store {#ad-05}

Exactly one loader writes to an event store at a time.
On start the loader takes a PostgreSQL advisory lock and exits with an error if another loader holds it.

Justification: the notification feed pages on `micro_event.seq`.
`seq` is a safe cursor only if rows become visible in `seq` order, which two writers cannot guarantee ([ADR 0007]).

| Field | Value |
|---|---|
| Status | Built |
| Source | [ADR 0007], `store/load.py` |
| Linked requirements | FR-005 |

### AD-06 Detectors publish event files, and only the loader inserts events {#ad-06}

A detector writes its events as JSON Lines files under `<derived>/micro_event/`, and the loader inserts them into `micro_event`.
No detector connects to the database.
A detector may read another detector's event files, and never writes them ([AD-18](#ad-18)).
The agreed form is one snapshot file per event type and detector, `<event_type>.<detector>.jsonl`, replaced whole in one step ([data model 01], section 9.4).
Each file has exactly one writer:

| File | Written by |
|---|---|
| `wrong_direction.rule.jsonl` | The watcher ([AD-09](#ad-09)) |
| `forbidden_zone.rule.jsonl`, `long_dwell.rule.jsonl` | The frame-rule process since #640; lines the watcher wrote before stay ([AD-20](#ad-20)) |
| `high_speed.rule.jsonl`, `vehicle_exit.rule.jsonl`, `vehicle_entry.rule.jsonl`, `bag_handover.rule.jsonl` | The frame rules process, from frames ([AD-20](#ad-20), #918, #864, #1013) |
| `tailgating_frames.rule.jsonl` | The frame rules process, from frames, since #1239 ([AD-20](#ad-20)) |
| `tailgating.rule.jsonl` | The watcher, from pairs of tracks, until #1239; its lines stay, and nothing writes it now ([AD-21](#ad-21), #591) |
| `man_down.rule.jsonl` | The frame rules process, from frames, since #1265; the Man down process before it ([AD-20](#ad-20), #552) |
| `wrong_direction.statistical.jsonl`, `long_dwell.statistical.jsonl` | The statistical run ([AD-18](#ad-18), #297) |
| `proximity.statistical.jsonl` | The statistical run, from pairs of tracks, until #1292; its lines stay, and nothing writes it now ([AD-21](#ad-21), #592) |
| `high_speed.statistical.jsonl` | The statistical run ([AD-18](#ad-18), #929) |
| `gathering_frames.statistical.jsonl`, `sudden_scatter_frames.statistical.jsonl`, `overcrowding.statistical.jsonl`, `dead_zone.statistical.jsonl`, `camera_obstruction.statistical.jsonl` | The frame rules process, from frames ([AD-20](#ad-20), #881, #1220, #846, #1081, #1165) |
| `gathering.statistical.jsonl`, `sudden_scatter.statistical.jsonl` | The statistical run, from completed tracks, until #1214 and #1221; their lines stay, and nothing writes them now |

The loader checks a snapshot whole before it changes anything, and loads an old hourly file line by line until the cutover ([data model 01], section 9.8) (`store/load.py`).
A new event type adds a file and changes no other file, and the loader needs no change ([data model 01], section 9.4).

Decided on 14 October 2026 ([ADR 0016]) and built: like the statistical run, the watcher keeps every line it has published, and a change of rule affects only tracks received afterwards.
The frame-based detectors publish through the watcher's `publish` and keep every line too ([ADR 0018], decision 6).
No detector drops or changes a line it has published.
Withdrawals and the transfer of a clip to a new id are therefore deferred: CT1 closed #190 and #191 on 14 October 2026.
They are built if old lines start to expire ([open decision 17](#open-decisions)) or a detector starts regenerating its file ([data model 01], sections 9.6 and 9.7).

Approved on 9 October 2026, and moved after the November demonstration on 2 November 2026: each event store clears its old events once ([data model 01], section 9.8, #391).
The statistical events are then reloaded from their files, and the rule events are not rebuilt, because the rules they came from are gone ([ADR 0016]).
The watcher keeps its state, so no event is in both an old hourly file and a snapshot, and the loader reads the old hourly files until every store is done.

Justification: this follows from [AD-05](#ad-05).

| Field | Value |
|---|---|
| Status | Built; the cutover of the old events waits for #391, and withdrawals are deferred |
| Source | [data model 01], section 9, [ADR 0015], [ADR 0016], [ADR 0018], [ADR 0019] |
| Linked requirements | FR-003, FR-004, FR-005, FR-076, FR-113, FR-126, FR-143, FR-174, FR-175 |

### AD-07 Identifiers are deterministic, and loading is idempotent {#ad-07}

Every identifier the system creates is the first 16 hexadecimal characters of a SHA-256 over the fields that define the item.
This holds for `event_id`, `record_id`, `rejection_id`, the baseline id, the rule version and the detector config fingerprint.
Every detector computes `event_id` with one shared function, `company1.store.event_id.event_id` ([data model 01], section 9.3).
Proximity, a two-track event without roles, sorted its two track ids, stored the smaller as `object_track_id` and the other as `related_track_id`, and made both part of its id, so either arrival order gave the same event (#593, FR-143); its events stay as they were stored, and since #1292 no detector writes `related_track_id`.
Since sprint 4 tailgating names its follower in `object_track_id` and its leader in `attributes`, and its id leaves out the leader, so each follower passage gives one event (#854, [AD-22](#ad-22)).
Since sprint 4 a camera-level event, Camera obstruction's, has no track at all: its `object_track_id` is null, and `event_id` leaves the track out (#1167, [AD-22](#ad-22)).
An event from frames carries the camera's frame track id as `object_track_id` ([AD-20](#ad-20)).
The loader leaves an `event_id` it already holds alone.

Justification: a restart or a replay delivers the same record again, and the second copy must change nothing ([data model 02], section 5.3).

The loader only adds rows, because withdrawals are deferred ([AD-06](#ad-06)).
An event that a regenerated file no longer contains stays in the table ([data model 01], section 6).

| Field | Value |
|---|---|
| Status | Built |
| Source | [data model 01], sections 1, 4.2 and 9.3, and [data model 02], section 2 |
| Linked requirements | NFR-004, FR-143 |

### AD-08 Video is timed by the recording computer's clock {#ad-08}

The video buffer stamps video with the recording computer's clock as it arrives.
Capture sets the camera's clock to the computer's at every start.
`company1.video.clock` measures the difference and fails above 0.5 s.

Justification: this is simple and testable without the camera, and 0.5 s is half of NFR-003's budget ([ADR 0008]).

The camera's encoding and network delay is not measured by this check ([ADR 0008]).

| Field | Value |
|---|---|
| Status | Built |
| Source | [ADR 0008] |
| Linked requirements | FR-008, NFR-003 |

### AD-09 Configurations are JSON files, one per camera and type {#ad-09}

Decided on 14 October 2026 ([ADR 0016]) and built: each type has a file of its own, `<RULES_DIR>/<namespace>/<camera_id>/<type>.json`, each with its own `version` (`company1.rules.config`, #279).
Sprint 3 brought the types to six and sprint 4 to fourteen. After proximity was removed (#1292), Blocked camera view brought the total back to fourteen (#1286). They share the same folder and store, `ConfigurationStore` ([ADR 0016], updates of 8 to 30 November 2026).

| Type | Detector that reads it | Before the first save |
|---|---|---|
| `wrong_direction` | The watcher | No rule: `GET` answers 404 `rule_not_found` |
| `forbidden_zone`, `long_dwell` | The frame-rule process ([AD-20](#ad-20), #640) | No rule |
| `tailgating` | The frame rules process since #1239 ([AD-20](#ad-20)) | No rule; a file saved without the passage settings counts as none (FR-285) |
| `man_down` | The frame rules process since #1265 ([AD-20](#ad-20)) | The defaults: `GET` answers them with `"saved": false` and `"version": null` |
| `high_speed` | The frame rules process for the rule and the statistical run for the statistical detector (#917, #929) | No configuration: neither runs |
| `vehicle_exit_entry`, `bag_handover` | The frame rules process (#1110, #1012) | Off: `GET` answers `"enabled": false` |
| `gathering`, `sudden_scatter`, `camera_obstruction` | The frame rules process (#882, #1142, #1170) | The defaults, with the detector off, and its state for the Admin page |
| `overcrowding` | The frame rules process, which takes the other settings from the defaults file (#1146) | On |
| `dead_zone` | The frame rules process, likewise (#1181) | Off |
| `blocked_view` | The Blocked camera view process (#1287, [ADR 0024]) | Off, with a 6-second confirmation duration and the parameter table |

The camera's statistics settings, `statistics.json`, are in the same folder ([AD-17](#ad-17)).
`proximity` was a type until #1292: its saved files stay on disk unread, and `/cameras/{camera_id}/rules/proximity` answers 404 `unknown_rule_type`.
A save syncs a temporary file and renames it over the old one, so a reader sees the old configuration or the new one (FR-093).
A saved configuration carries a `version` hashed from its contents, which events carry as `config_version`.
A save must send the version it was loaded with, and a different version is refused with 409 and the current version (FR-117, #524).
One function, `checked_rule`, checks every type for the Query API and the store alike, and a 422 lists every wrong field ([ADR 0016], update of 9 November 2026, #577).
The defaults and allowed ranges of each type are in `<DEFAULTS_DIR>/<type>.json`, by default `config/defaults/`, with no limits in source (FR-118, #523).
A key such as Man down's `max_gap_seconds` can be in the defaults file only, never saved per camera.
A grid rule saved with empty cells is disabled; a Man down or tailgating configuration and those of the types added in sprint 4 have their own `enabled`, High speed's one per class and detector; and a deleted configuration has no file.
No detector creates or replaces a configuration at start or restart, so a camera has no rule until one is saved through the Admin page (`derivation/watch.py`, #280).
The watcher evaluates every completed Human track against its camera's Wrong way configuration, and the frame rules process evaluates every frame against the configurations of its detectors (`derivation/rules.py`, #283, #640, [AD-20](#ad-20)).
The Query API has `PUT`, `GET` and `DELETE /cameras/{camera_id}/rules/{type}` for every type, which answer 404 for a camera that is not in `CAMERA_CONFIG` (#315).
The Admin page opens, saves and deletes each type through these routes (#272, #273, #295, #386, #410), including the tailgating cells and time limits (#513, #519, #638, #855, #856) and Man down's settings (#511, #514), and since sprint 4 the settings of High speed (#919), Gathering (#886), Sudden scatter (#1143) and Camera obstruction (#1166), and the switches of vehicle exit and entry (#1110), bag handover (#1012), Overcrowding (#1146) and Dead Zone (#1181).
The Blocked camera view editor reads its Enabled switch and confirmation duration from `GET /cameras/{camera_id}/rules/blocked_view` (#1286).
The same response supplies labels, help, defaults and the inclusive 2-to-540-second range from `config/defaults/blocked_view.json`. Before the first save it returns `saved: false` and `version: null`.
PUT accepts whole seconds and saves the values in the camera's own `blocked_view.json`. An omitted version expects that no file has been saved yet. Invalid fields return 422 and stale versions return 409, both preserving the last save. Clear all rules deletes this configuration for the selected camera, and the editor shows the defaults again.
The old file per camera, `<RULES_DIR>/<namespace>/<camera_id>.json`, is no longer read ([ADR 0010]).
The old route `PUT /cameras/{camera_id}/rule` is removed (#387); Wrong way saves use `/cameras/{camera_id}/rules/wrong_direction`.
A published rule event is never withdrawn ([AD-06](#ad-06)).
FR-033, which rejected a save with no source or no destination cells and contradicted FR-105 and FR-106, was archived on 25 November 2026.

Justification: no table, migration or running database is needed to save or read a rule, and restart persistence comes with the files ([ADR 0010]).
A file per type means that a save of one type never changes another type's version or event ids ([ADR 0016]).
One store and one check for every type mean that a new event type registers its configuration type and defaults file in the existing store and routes instead of adding its own (`README.md`, "Adding a new event type", #533).

| Field | Value |
|---|---|
| Status | Built |
| Source | [ADR 0010], [ADR 0016], `rules/config.py`, `api/app.py` |
| Linked requirements | FR-001, FR-034, FR-105 to FR-113, FR-117, FR-118, FR-122, FR-123, FR-177 to FR-181, FR-363, FR-364 |

### AD-10 Events are stored in PostgreSQL, and baselines as files {#ad-10}

Events are stored in PostgreSQL, in the table `micro_event`.
Schema changes are Alembic migrations written in plain SQL ([data model 01], section 6).
Baselines are files: the baseline command writes each as JSON, with a manifest next to it (`statistics/baseline.py`).
A camera has up to two from the tracks the statistical run scores, direction and dwell.
Proximity's baselines, under `<BASELINE_DIR>/<camera_id>/proximity/` (#590), stay on disk unread since #1292.
Since sprint 4 High speed's baseline is under `high_speed/` (#928), and each frame-based detector that learns keeps a copy of its baseline under `gathering/`, `sudden_scatter/`, `overcrowding/`, `dead_zone/` or `camera_obstruction/` ([AD-20](#ad-20)).
Decided on 9 October 2026: track features, and the scores of tracks that are not flagged, are not stored.
An evaluation recomputes them from the records.
Decided on 12 October 2026: baselines and their manifests are kept under `BASELINE_DIR`, each under its own id, and a rebuilt baseline never replaces an earlier one ([AD-18](#ad-18)).
Each camera has its own folder there, `<BASELINE_DIR>/<camera_id>/` ([AD-19](#ad-19)).
A learned baseline is rebuilt from the records of its learning window, so learning needs no store of its own either (#528, FR-079).
`GET /cameras/{camera_id}/baselines` lists a camera's direction and dwell baselines, with their sample counts, build times and whether they were learned, from these files (#527, FR-083).
Since sprint 4 it also lists those of High speed, Gathering, Sudden scatter, Overcrowding, Dead Zone and Camera obstruction (`api/app.py`).

Justification: the operator filters events by camera, type and time interval (FR-036 to FR-039), and the Query API answers with SQL filters on `micro_event`.
A baseline is read whole by the detector, and the same records and configuration always give the same scores ([data model 02], section 8.1).

[SC-010] names PostgreSQL for features and baselines too, and gives an architecture decision "to be confirmed" as its source.
This is that decision.
The wording of SC-010 is for the owner of the System Specification to change.

| Field | Value |
|---|---|
| Status | Built |
| Source | [SC-010], [ADR 0015], `docker-compose.yml`, `store/migrations/`, `statistics/learning.py` |
| Linked requirements | FR-016, FR-035 to FR-040, FR-073, FR-079, FR-083 |

### AD-11 The UI reads only through the Query API, by polling {#ad-11}

The operator UI gets all its data from the Query API.
It polls `GET /events/feed` every 500 ms with the cursor from the previous response (`src/frontend/src/App.jsx`).
The feed is ordered by `seq`, the order rows were stored in.
The API also serves the clip files, the camera still and, when `UI_DIR` is set, the built UI (`api/app.py`).
It also serves each event's image beside its clip (#328), and reports each camera's status ([Health checks](#health-checks), #324).
The API writes configuration: a camera's configurations per type, its statistics settings and its still ([AD-09](#ad-09), [AD-17](#ad-17), [AD-15](#ad-15)).
It reads, and never writes, the camera's baselines ([AD-10](#ad-10)).
It also sets an event's reviewed mark, `reviewed_at`, through `PUT /events/{event_id}/reviewed`, as decided on 14 October 2026 (#264).
It deletes an event through `DELETE /events/{event_id}` (#949, SC-013), every event at once through `DELETE /events` (#1118), or a selection through `POST /events/delete` (#1160): it sets `deleted_at`, clears `clip_path` and `image_path` and deletes the clip and image; the row stays, so a reload does not bring the event back.
Those are the only changes it makes to an event, and it never inserts an event ([AD-05](#ad-05)).
The feed does not deliver the mark, so another open browser shows it after a reload ([data model 01], section 4.2).
The API has no authentication of its own: on the cluster a proxy container in the application pod asks for the password over HTTPS, and the API listens only inside the pod ([AD-16](#ad-16), [ADR 0011]).

Justification: a cursor on arrival order never skips a late track, which a cursor on `event_time` would ([data model 01], section 8).
The reviewed mark is set by the operator, so no detector file holds it, and the event store is the one place it can be kept.

| Field | Value |
|---|---|
| Status | Built |
| Source | `api/app.py`, `src/frontend/src/App.jsx`, #264 |
| Linked requirements | FR-005, FR-013, FR-035 to FR-040, FR-045 to FR-047, FR-049, FR-052, FR-083, FR-114, FR-136, FR-154, NFR-001 |

### AD-12 Configuration is versioned data, stamped on every event {#ad-12}

Rules and detector parameters live in files, not in source.
The detector parameters K, alpha, d_min and N_min have no default in source (`config.py`).
Every stored event carries the `config_version` that produced it.
For a rule event it is the rule's content hash ([ADR 0010]), and for a statistical event the detector config's fingerprint ([ADR 0013]).
Both are computed from the values, so a changed setting always gives a new version.
A changed setting therefore also gives every later event a new id ([AD-07](#ad-07)).
Each statistical detector has a version of its own, so a changed Long dwell setting leaves the direction events' version as it is ([AD-17](#ad-17)).
Both versions are computed in `company1.statistics.settings` (#291).
Man down's events carry the version of their own configuration file ([AD-09](#ad-09)).
Defaults, ranges, labels, help texts and the sensitivity levels are data as well, one file per type in `<DEFAULTS_DIR>/<type>.json`, by default `config/defaults/` (#523, FR-118, FR-119).

Justification: results computed under different settings must carry different labels, or they cannot be told apart ([data model 01], section 5).

The camera config's own `version` is no longer stamped on any event.
Its `zones` and `thresholds` are read by nothing since the zone detector was removed in #158.

| Field | Value |
|---|---|
| Status | Built |
| Source | [data model 01], section 5, [ADR 0010], [ADR 0013], [ADR 0016] |
| Linked requirements | FR-001, FR-019, FR-118, FR-119, FR-174 |

### AD-13 The polling intervals share NFR-001's one second {#ad-13}

Between the raw store and the screen there are four polling steps: the records follower, a detector, the loader and the UI.
Their intervals add up, so their sum must stay under the 1 second of NFR-001.

Decided on 9 October 2026: the records follower, the watcher and the loader default to 0.1 s.
With the UI's 0.5 s, that is at most 0.8 s of waiting.

The records follower (`ingestion/records.py`), the watcher (`derivation/watch.py`) and the loader (`store/load.py`) default to 0.1 s (#64).
`.env.example` sets the watcher's and the loader's intervals, `WATCH_INTERVAL_S` and `LOAD_INTERVAL_S`, to the same 0.1 s, and the records follower's interval is its `--interval` option.
The cluster deployment sets no interval, so it runs with these defaults (`deployment/k8s/base/kustomization.yaml`).
The replay check for NFR-001 (`tests/ci/deploy.py`) also runs with these defaults, so a slower default fails it.
Any later change to an interval reruns the NFR-001 check.

The statistical run takes the watcher's place on its own path and polls every 0.1 s (`statistics/run.py`).

Frames take a shorter path: capture writes the frame buffer, a frame-based detector follows it every 0.1 s (`WATCH_INTERVAL_S`), and the loader and the UI follow as before ([AD-20](#ad-20)).
A frame therefore waits at most 0.1 s for its detector and at most 0.7 s from the buffer to the notification.
Where FR-139's 1 second is measured is CT1's answer R5 of 13 November 2026: on the deployed system, from when it receives a frame to when the frame is written to its frame buffer (#464, [data model 02], open question 2).
The detector's 0.1 s comes after that second and counts towards NFR-001.

Decided on 12 October 2026: this one budget holds for every event type and detector, also while a baseline is rebuilt.
NFR-001 names wrong-way events, and no requirement on GitLab sets a time for the other event types.
The intervals are the same on every path, so every event has the same 0.8 s of waiting.
A baseline rebuild does not hold up scoring, so it adds nothing to the wait of a record ([AD-18](#ad-18)).

| Field | Value |
|---|---|
| Status | Built |
| Source | `.env.example`, `derivation/watch.py`, `derivation/man_down.py`, `store/load.py`, `tests/ci/deploy.py`, `src/frontend/src/App.jsx` |
| Linked requirements | NFR-001, FR-139 |

### AD-14 Python backend, React user interface {#ad-14}

The backend is Python, with aiohttp for capture, FastAPI for the Query API, psycopg and Alembic for the event store, and ffmpeg for video.
The UI is React with Vite, in plain JavaScript.
Dependencies are pinned to exact versions in `pyproject.toml` and `src/frontend/package.json`.

Justification: these came with the TrackLens prototype that the MVP was migrated from (`changelog.md`, #108 to #111).

| Field | Value |
|---|---|
| Status | Built |
| Source | `pyproject.toml`, `src/frontend/package.json` |
| Linked requirements | Not specified |

### AD-15 The camera still comes from the video buffer, through the Query API {#ad-15}

`POST /cameras/{camera_id}/snapshot` saves the first frame of the newest buffered segment as `<SNAPSHOT_DIR>/<camera_id>.jpg`.
`GET /cameras/{camera_id}/snapshot` serves it.
There is one still per camera and no history: a new one replaces the old.
The still does not follow the camera, so it changes only when someone takes a new one.
Every camera in `CAMERA_CONFIG` has a still of its own, taken from that camera's video folder, and a camera that is not listed gets 404 (`api/app.py`, #320).

Justification: the browser has no camera credentials, and the Query API already reads the buffer's files, so nothing new connects to the camera.
The user picks the moment, so a still can be taken while nobody is in view (`docs/deployment/README.md`).

A still can show people, so it is deleted with the stored video when the project ends ([SC-013]).
The Admin page shows the saved still through the GET, or a placeholder while there is none, and its "Take new still" button sends the POST (`src/frontend/src/pages/Admin.jsx`, #106).

| Field | Value |
|---|---|
| Status | Built |
| Source | #173, `api/app.py` |
| Linked requirements | FR-103 |

### AD-16 One pod per environment on the course cluster {#ad-16}

On the cluster the receiver, the records follower, the watcher, the statistical run, the frame rules process with Man down (#1265), the loader, the clip service and the Query API run as containers of one pod with one shared volume, `data`, and two `emptyDir` volumes, `video` (2Gi) and `frames` (512Mi) ([ADR 0011], #711).
A proxy container in the same pod asks for the password in front of the Query API, which listens only inside the pod (#332).
The migrations run as an init container before them.
PostgreSQL runs in a pod of its own.
Staging, the only environment, runs in the namespace `tddc88-2026-company1` (#316).
The manifests are plain YAML arranged for Kustomize ([ADR 0012]).

Justification: the processes hand over through files on one disk, and the records follower and the loader must never run twice, which one pod with one volume guarantees ([ADR 0011]).

Staging's address is served through the class `nginx-public` and the password proxy (#332).
The cluster did not enforce NetworkPolicies when #331 probed it on 14 October 2026, and it does since LiU IT's fix of 2 November 2026.
The application's policy then admitted only traffic from pods, which blocked the cluster's ingress, so the staging address gave no response until #405 was merged on 4 November 2026.
Since #405 every source reaches the proxy's port, which asks for the password, and the PostgreSQL policy admits only the application pod ([ADR 0011]).
Decided on 12 October 2026 and built (#201): the statistical run is one more container of the application pod.
Its settings are `statistics.json` beside each camera's rules under `RULES_DIR`, and its baselines are under `BASELINE_DIR`, both on the volume `data`, where the Query API reads and writes them ([AD-17](#ad-17), [AD-18](#ad-18), #526).
Staging gets its camera data from the lab computer's uploads, through the receiver behind the proxy location `/uplink/` ([AD-23](#ad-23), #711).
The frame rules process, with Man down, reads the uploaded frames from the `frames` volume, so the frame-based detectors run on staging too ([AD-20](#ad-20)).

| Field | Value |
|---|---|
| Status | Built |
| Source | [ADR 0011], [ADR 0012], `deployment/k8s/base/` |
| Linked requirements | Not specified |

### AD-17 Statistics settings are one file per camera, with a version per detector {#ad-17}

A camera's statistics settings are the file `statistics.json` in its rule folder, `<RULES_DIR>/<namespace>/<camera_id>/`, saved by the same store as the rules ([AD-09](#ad-09), [ADR 0016], update of 8 November 2026, #524).
The old `<DETECTOR_CONFIG_DIR>/<camera_id>.json` is read only when the new file does not exist yet, and the next save writes the new one.
It holds the camera's time zone, the thresholds of each statistical detector, a switch for each detector, and the learning settings.
The defaults file gives each setting a label and a short help text, which the API returns and the UI shows in place of the key (FR-119, FR-120, #510).
The statistical detectors of sprint 4 are not configured here ([AD-09](#ad-09)): High speed, Gathering, Sudden scatter and Camera obstruction in their own files, and Overcrowding and Dead Zone with only a switch per camera, their other settings coming from their defaults files.
The UI saves it through `PUT /cameras/{camera_id}/statistics`, which validates the complete settings and replaces the file in one step.
An invalid value, a save made from an outdated copy or an unknown camera writes nothing.
An unknown camera is one that is not in `CAMERA_CONFIG`; for a listed camera without a file, `GET` returns the defaults and the first save creates the file ([ADR 0014], #322).
The run checks the file on each poll, so a save takes effect on the next completed track without a restart.
The change happens at a record: the new settings apply from the first record the run reads after it has seen the saved file ([AD-18](#ad-18)).

Each statistical detector has its own `config_version`, computed with the recipe of [ADR 0013] over that detector's keys.
The direction version keeps its four keys, so no existing event id changes.
A hash of the whole file is used only to refuse an outdated save.
The baseline check compares only the settings that a baseline depends on, `k` and `d_min`.
When one of them changes, the direction baseline is rebuilt, and records are scored with the previous settings and baseline until it is ready ([AD-18](#ad-18)).

Justification: one version over the whole file would give direction events new ids whenever a Long dwell setting changed, and would stop the run on every save ([ADR 0014]).
The file is separate from the rule files, so a rule save and a statistics save never touch each other ([AD-09](#ad-09)).

The detector switches turn each statistical detector off and on per camera; a detector that is off scores nothing, and its records are not scored later (#349, FR-102).
Since #1111 the Admin page shows the switches and the learning switch outside the advanced settings (FR-362).

| Field | Value |
|---|---|
| Status | Built (#291 to #293, #349, #524) |
| Source | [ADR 0014], [ADR 0016], CT3's sprint 2 notes of 12 October 2026, `statistics/settings.py` |
| Linked requirements | FR-019, FR-063, FR-078, FR-086 to FR-096, FR-102, FR-116, FR-119 |

### AD-18 The statistical run keeps what it has published {#ad-18}

A line that the statistical run has published never changes.
When a baseline is rebuilt, the settings change or the run restarts, the run keeps its event files as they are, does not score past tracks again, and continues from a saved cursor.
Every version of the settings and every baseline it has used stays stored under its id, together with the position of the first record it was applied to.
A change of settings or baseline therefore happens at a record, never at a clock time.
A run from an empty folder, over the same records and the same history of settings and baselines, gives the same bytes.

Baselines are kept under `<BASELINE_DIR>/<camera_id>/`, and a rebuild adds a baseline without replacing one ([AD-10](#ad-10)).
A baseline built by hand becomes current at the first record the run reads after it appears, and the run stores that position.
Learning rebuilds a camera's baselines from the records of its learning window.
It is timed by record time, the `end_time` of the tracks received, not by the computer's clock.
A rebuild never holds up scoring: the records received while it runs are scored with the baseline in use, and the rebuilt baseline applies from the first record read after it is ready ([AD-13](#ad-13)).
The run stores that record's position with the baseline, so a run with the stored history changes over at the same record.
A track that went into a learned baseline keeps the events it already has.
Decided by CT3 for sprint 3 and built: learning uses every scored track of the window, whether or not it produced an event, and recomputes each from the records with the camera's current settings (FR-070, FR-079, [data model 02], section 2.9, #528).
It therefore reads no event files.
A nonempty rebuild with fewer than `n_min` tracks is used until the baseline in use for that feature holds at least `n_min` tracks; after that, an insufficient rebuild keeps the previous baseline and logs it, an empty rebuild never replaces it, and while learning is off nothing is rebuilt (#1120, #530, FR-074, FR-075).
Learning makes behaviour that repeats within the window normal, so it is off by default ([data model 02], section 2.9).

The run publishes one file per event type: `wrong_direction.statistical.jsonl`, `long_dwell.statistical.jsonl` and, since sprint 4, `high_speed.statistical.jsonl` ([AD-06](#ad-06), #297, #929).
Until 26 November 2026 it also judged Gathering and Sudden scatter on completed tracks; both moved to frames (#1214, #1221, [AD-20](#ad-20)).
Until #1292 it also paired tracks for proximity and published `proximity.statistical.jsonl`, which stays as it was published; the run ignores the proximity ids of an older history, and leaves an older state's `window_from` out when it saves the state again (`statistics/run.py`).
An evaluation scores against a frozen, labelled snapshot of the camera's baselines, made with `python -m company1.statistics.run snapshot`, so learning cannot change what it measures (FR-077).
No line is dropped from these files, because a line that is missing from a new version of a file withdraws its event ([data model 01], section 9.5).

Justification: before #348 each start rebuilt the file with the current settings and baseline, so after any change every past flagged track got a new id and reached the operator as a new notification ([ADR 0015]).
Settings saved from the UI and learned baselines would make that happen during normal operation.
Timing by record time lets a replay rebuild its baselines at the same records as the live run did (goal 4).

| Field | Value |
|---|---|
| Status | Built (#348, #293, #528 to #530, #592, #929) |
| Source | [ADR 0015], CT3's sprint 2 notes and interface notes of 12 October 2026, `statistics/run.py`, `statistics/learning.py` |
| Linked requirements | FR-069, FR-070, FR-072 to FR-077, FR-079, FR-094 |

### AD-19 Several cameras are one list, and every stage handles all of them {#ad-19}

Decided on 14 October 2026 for FR-048.
`CAMERA_CONFIG` takes a comma-separated list of camera config files, and a single file still works.
One function in `company1.config` reads the list, and every process that reads `CAMERA_CONFIG` uses it.
One process per stage handles every camera in the list: capture, the records follower, the watcher, the statistical run, the video buffer, the clip service and the Query API.
The raw store stays by host and the records by camera, as today ([AD-02](#ad-02), [AD-04](#ad-04)).
An event file stays one per event type and detector and holds the events of every camera, so the loader does not change ([AD-06](#ad-06)).
The statistical run's check that binds its output folder to one camera goes ([data model 02], section 2.8).
The video buffer records each camera into its own folder, `<VIDEO_BUFFER_DIR>/<camera_id>/`.
The clip service cuts each event from the folder of the event's camera, and the Query API takes each camera's still from that camera's folder ([AD-15](#ad-15)).
The second camera was listed only after every stage handled several cameras, so that no event of one camera is cut from or scored with another camera's data (#323).
All cameras use the same `AXIS_USER` and `AXIS_PASSWORD`.

The details were settled on 14 October 2026 in the issues for each stage:

- **Capture and records** (#317, #595): one track connection per camera and a separate frame connection when `capture_topics` lists `frame.v1`, each reconnecting independently. The clock is set once per camera before either connects. The track connection writes `<camera_id>.json`; the frame connection writes `<camera_id>.frames.json` and reconnects alone after 5 s without a message (#600). Two files with the same `camera_id` or host stop the start.
- **Video** (#320): one ffmpeg per camera in the one buffer process; `GET /health/video` checks every camera.
- **Watcher** (#321): one cursor per camera, stored with its `camera_id`.
  A camera added later starts from its first record, and a camera without a saved rule produces no rule events.
- **Frames** (#595, #553): each camera's frames go to `<FRAMES_DIR>/<camera_id>/`, and each frame-based detector keeps a cursor and its state per camera ([AD-20](#ad-20)).
  A camera config without `image` is skipped by the frame-based detectors, because Man down's ratio needs the image's shape.
- **Statistical run** (#322): each camera's settings in its `statistics.json` and its baselines in `<BASELINE_DIR>/<camera_id>/` ([AD-17](#ad-17)).
  A listed camera without a settings file is scored with the defaults ([AD-17](#ad-17)).
  A camera without a usable baseline gets no events, and its records are still read, so they are not scored later.
- **Unknown camera:** every route that takes a camera id answers 404 for a camera that is not in `CAMERA_CONFIG`.
- **Order:** the second camera was listed last, after the issues above had merged (#323).

Justification: every record and every event already carries its `camera_id`, so a second camera needs no new file or table.
One process per stage keeps the number of processes the same for any number of cameras.

| Field | Value |
|---|---|
| Status | Built: every stage handles every listed camera, and both cameras are listed (#317, #320 to #323, #595) |
| Source | Open decision 16, #317, #320 to #323, #595 |
| Linked requirements | FR-048, FR-138 |

### AD-20 Frame-based detectors follow the frame buffer next to capture {#ad-20}

Decided on 10 November 2026 ([ADR 0018]), after the requirements owners allowed frames in a rolling buffer (R1, #463) and set its limit to 600 s (R2, #465).

- **Its own process.** A frame-based detector runs as its own process and follows each camera's folder in the frame buffer with `read_frames` and a cursor of its own, a file name and a count of complete lines, as the watcher follows records ([AD-04](#ad-04), [ADR 0018], decision 4).
  It shares nothing with other processes but files.
- **State per camera and track.** Its state is kept per camera and frame track, and three things clear a camera's state: a new version of its configuration, a step back in `frame_time`, and frames deleted before they were read (a gap) (FR-163, FR-180, [ADR 0018], decision 5).
  The configuration is read on each check, so a saved version applies from the next frame (FR-109).
- **Restart.** The detector saves, beside its cursor, the position of the camera's last reset, and a restart reads again from there to rebuild its state, as far back as the buffer still reaches.
- **Events are kept, not rebuilt.** It publishes through the watcher's `publish` into its own snapshot file, which keeps every line ([AD-06](#ad-06)).
  Once its frames are older than 600 s, a replay cannot rebuild an event ([ADR 0018], decision 6).
- **Track id and image.** Its events carry the camera's frame track id as `object_track_id` ([AD-07](#ad-07)), and their image is cut at the event's own moment and box, so they need no completed track ([AD-01](#ad-01), #635).
- **Where it runs.** On the capture computer, from the frame buffer that capture writes, and on staging, from the frames the lab computer uploads (#711, [AD-16](#ad-16), [AD-23](#ad-23)).

Two processes used this, until Man down moved into the second (#1265):

- **Man down** (CT4, #549, #552, #553; since #1265 the adapter `frame_detectors/man_down.py` of the frame rules process): a person whose box has been upright for `T_upright` and then lying for `T_lying` gives an event, with the box's height-to-width ratio corrected by the camera config's `image` ([ADR 0018], decision 7).
  A track that has not been seen for more than `max_gap_seconds`, a backend setting in `config/defaults/man_down.json`, loses its state (FR-169).
  Its state is the adapter's checkpoint `<DERIVED_DIR>/frame_detectors/man_down.json`, which the first start builds once from the old `man_down_state.json`, and its events go to `man_down.rule.jsonl`.
- **Forbidden zone and manual Long dwell** (`python -m company1.derivation.frame_rules`, #640): built after the requirements of 11 November 2026 (FR-109, FR-111 to FR-113).
  Both rules run in one process, as the watcher runs several rules in one process.
  Each rule has its own cursor and state file, and an error in one rule is logged and retried without stopping the other; a crash of the process stops both until it restarts.
  This narrows [ADR 0018], decision 4, which gives every frame-based detector a process of its own: #640 decided one process for these two rules, and records it in ADR 0018's decisions 4 and 6.
  A frame track counts as a person from its first `Human` observation on.
  Forbidden zone fires at the first person observation whose box centre is in a forbidden cell, and manual Long dwell at the first observation more than `max_seconds` after the track's first person observation; the elapsed time restarts after a gap of more than `max_gap_seconds` (2 s) between two observations, and on every reset above.
  Each rule gives at most one event per camera and frame track, also after a restart, because it reads the tracks already in its snapshot.
  The watcher then evaluated only Wrong way and tailgating on completed tracks, and since tailgating moved to frames (#1239) only Wrong way.

Justification: a frame detector needs the person while still in view, which completed tracks cannot give, since they arrive about 20 s after the person leaves.
Following files with a cursor keeps the handover of [AD-04](#ad-04), and separate processes mean that a failing detector never stops capture.
Clearing state on a gap, instead of guessing across it, keeps every event explainable from frames that were seen (goal 2).

A stay or a pass during missing frames is missed, and a frame detector cannot be replayed from the raw store.
Rule events from frames and statistical events from completed tracks carry different track ids for the same person; the completed track's `frame_track_ids` links them ([open decision 19](#open-decisions)).

**Sprint 4, built** ([ADR 0021], [ADR 0018], update of 2026-11-16):

- **One process for the new frame-based detectors.** The frame rules process also runs vehicle exit and entry (CT3), the High speed rule (CT5), Overcrowding (CT2), Dead Zone (CT2), Camera obstruction (CT5), Gathering (CT4), Sudden scatter (CT4), bag handover (CT3) and Tailgating (CT2), each with its own cursor and state file and its logic in its team's module.
  Each detector builds its own events and decides when it may fire again; the process only reads frames, saves state atomically and drops an event id already published.
  Detectors register in one package without a shared list, and one that fails to load or restore is disabled alone.
  After a restart a new detector restores its committed state and resumes after its cursor; only Forbidden zone and Long dwell read again from the last reset.
  Man down runs in the frame rules process as an adapter since #1265 (3 December 2026, [ADR 0018], update of 2026-12-03).
  Staging's memory quota has no room for a container per detector, and the cost is accepted: a crash of the process stops all of them until it restarts.
  Built: the adapters in `derivation/frame_detectors/`, their own event files and their checkpoints (#830, #832 to #834), and nine detectors: vehicle exit and entry (#861 to #869), the High speed rule (#918), Overcrowding with its restore (#848, #847), Dead Zone (#1075 to #1082), Camera obstruction (#1164 to #1170), Gathering (#874 to #881, #1214 to #1217), Sudden scatter (#1218 to #1223), bag handover (#1011, #1013, [ADR 0021], update of 2026-11-19) and Tailgating (#1239).
- **A statistical detector learns from what one sample is.**
  A sample taken on a clock from what the camera sees now, such as Overcrowding's count every 10 s or Camera obstruction's activity per window, is learned from frames, and the baseline fills within hours.
  A sample that is one track, as for High speed, is learned from completed tracks, whose history the raw store keeps.
  High speed's statistical detector stays on completed tracks, and its rule gives the live alert.
  Gathering and Sudden scatter are the exceptions: their samples are groups, but they learn and detect on frames, so that each event has its clip, and their sample settings are set at installation ([ADR 0021], updates of 2026-11-25 and 2026-11-26). Both completed-track versions are removed (#1214, #1221).
  Built: High speed's baseline from completed tracks (#928) and its statistical detector (#929), and the baselines learned from frames of Gathering (#877), Sudden scatter (#1219), Overcrowding (#841), Camera obstruction (#1169) and Dead Zone (#1076).
- **Delivery health.** A window counts only when no two frames in it are more than 5 s apart and the reader reports no gap; the camera's empty message every 2 s keeps a running stream from looking silent, and a gap, in the stream or in the upload to staging, is "no data", never "empty".
  Windows close on `frame_time`, never on the computer's clock, so a catch-up gives the same result as live while its frames are still in the buffer with no gap.
  Built in Gathering's live confirmation, which no gap of more than 5 s bridges (#874), and in the sampling windows of Overcrowding (#838, #840) and Camera obstruction (#1164).
- **Baselines learned from frames** are committed in one atomic write with the frame position they include and the events not yet published, so a restart never learns a frame twice; they hold aggregates only, are keyed by camera, the class where the detector has one, and local hour, are kept on the `data` volume, cannot be rebuilt, and start again from empty when they are lost or what a sample is changes; until a camera and hour have enough samples, the detector publishes nothing for them.
  The lab computer and staging each learn their own.
  Built for Gathering, in its adapter's committed state with a copy under `<BASELINE_DIR>/<camera_id>/gathering/` ([data model 02], section 12.11, #877), and in the same way for Sudden scatter, Overcrowding, Camera obstruction and Dead Zone, each under its own folder (#1219, #841, #1169, #1076).
- **Tailgating moves to frames; the other existing detectors stay.** Tailgating finds each frame track's passage and decides its event at the follower's passage, so the event comes seconds after it ([ADR 0021], update of 2026-11-30).
  A frame track that splits between the source and destination cells loses its passage; on our recordings this would miss about 8 in 100 events, and up to about 3 in 10, which CT2 and the product manager accepted on 30 November 2026.
  Built (#1239).
  Moving Wrong way or the existing statistical detectors still waits for CT1's parity recording, whose split rate is the acceptance number for the rules too.

| Field | Value |
|---|---|
| Status | Built (#549, #552, #553, #595 to #600, #640), with the sprint 4 additions (above), on the lab computer and on staging (#711) |
| Source | [ADR 0018], [ADR 0021], [data model 01], sections 4.2 and 9.4, [data model 02], section 12, `derivation/man_down.py`, `derivation/frame_rules.py`, `derivation/frame_detectors/` |
| Linked requirements | FR-109, FR-111 to FR-113, FR-139, FR-140, FR-162 to FR-176, FR-180; sprint 4: FR-124 to FR-126, FR-185, FR-186, FR-190, FR-191, FR-196 to FR-207, FR-218 to FR-222, FR-238, FR-250 to FR-281, FR-284, FR-286, FR-289 to FR-347, FR-363 to FR-383 |

### AD-21 Two-track events pair completed tracks in a window inside each detector (retired) {#ad-21}

Decided on 10 November 2026 ([ADR 0019]) and built; retired on 7 December 2026, when its last user, statistical proximity, was removed (#1292).
Tailgating, a rule, and proximity, a statistical detector, judge two completed person tracks of one camera together, but a detector receives one completed track at a time, about 20 s after it ends and not in the order the tracks ended.

- **A window per camera, inside each detector.** The watcher kept one for tailgating until #1239, and the statistical run one for proximity until #1292, both with the shared module `company1.derivation.pairs` (#589, #591, #592).
  No process, file format or cursor is added.
- **What the window holds.** Every completed Human track of the camera that ended at most 720 s before the largest end time seen so far: the camera's 600 s split plus 120 s for late and out-of-order arrival.
  Only the tracks' own times are used, never the computer's clock, so a replay forms the same pairs.
- **Each pair is judged once,** when the later of its two tracks arrives, with the configuration in force then.
  Tailgating kept no history of versions, as for every rule; proximity's versions were kept in the run's history ([AD-18](#ad-18)).
- **Restart.** Beside its cursor each detector saves the earliest records position among the tracks it holds, and refills the window from there without judging anything (#589).
- **What a pair is judged on.** Points of the two paths with exactly equal timestamps; no equal timestamp gives no observation, and on equal distances the earliest timestamp is used.
  Tailgating flags a pair whose minimum distance inside its zone's cells is at or below the saved maximum (FR-124, FR-125).
  Proximity places the pair's minimum distance over the whole view in the camera's proximity baseline for that hour, and flags a share of baseline values at or below it that is at or below the saved `percentile` (FR-128 to FR-130).
- **Late tracks.** A track that ended more than 120 s before the window's newest end may have lost its partners; this is a known limitation, logged and counted per camera.
- **Split tracks** are not joined: two people together for more than 600 s can give one event per pair of pieces.

Justification: a separate pairing stage would add a process, a file format and a cursor for the same result, and a wait on the computer's clock would make a replay or a catch-up form different pairs ([ADR 0019]).

**Sprint 4, built, then moved to frames** (#850, #852 to #856, [ADR 0019], update of 2026-11-16): tailgating pairs passages instead of people close together.
A track's passage is the earliest time its box centre is in the destination cells after it has been in the source cells.
Two tracks of a camera pair when their passages are between `min_delta` and `max_delta` apart, whether or not the tracks overlap, and the later passage is the follower.
Each follower passage gives at most one event, which names the follower in `object_track_id` and the leader in `attributes` ([AD-22](#ad-22)).
Tailgating holds tracks for 720 s plus `max_delta`; proximity keeps the overlap test and 720 s.

**Changed on 30 November 2026 and built** ([ADR 0021], update of 2026-11-30, #1239): Tailgating moved to frames ([AD-20](#ad-20)).
On frames both people's passages arrive in time order, so it needs no window, and its events name frame tracks.
Only proximity pairs completed tracks here; the watcher's tailgating window is removed, and an old watcher state that still holds its position loads.

**Retired on 7 December 2026** ([ADR 0019], update of 2026-12-07, #1292): statistical proximity was removed because its user story, US-021, was retired, so no detector pairs completed tracks any more.
`derivation/pairs.py` and `statistics/proximity.py` are gone.
The proximity events already published stay readable ([AD-06](#ad-06)), and the statistical run leaves an older state's window position out when it saves the state again ([AD-18](#ad-18)).

| Field | Value |
|---|---|
| Status | Retired (#1292). Built for proximity (#589, #590, #592) until its removal; tailgating used it, with its passages (#591, #852 to #854), until it moved to frames (#1239, [AD-20](#ad-20)) |
| Source | [ADR 0019]; `derivation/pairs.py` and `statistics/proximity.py` were removed in #1292 |
| Linked requirements | FR-122 to FR-131, FR-143, FR-182; sprint 4: revised FR-122, FR-124 to FR-126, FR-132, FR-133, FR-136, and FR-285 |

### AD-22 Who an event is about: one track, a role, a group or the camera {#ad-22}

Decided on 16 November 2026 for sprint 4 ([ADR 0022]); built.
Until sprint 3 every event named one track, or two equal tracks with the smaller id first (data model 01, section 4.2).

- **`object_track_id` is the track the event is about,** and `bounding_box` and `event_time` are that track's.
- **`related_track_id` is only for two tracks without roles,** as in proximity; since proximity was removed (#1292) no detector writes it, and the proximity events already stored keep theirs.
- **A track with a role goes in `attributes`, as `<role>_track_id`:** tailgating names the follower and keeps `leader_track_id` in `attributes`, vehicle exit and entry names the person and keeps `vehicle_track_id` there, and bag handover names the receiver and keeps `giver_track_id` there.
- **A group names its smallest member,** lists every member in `attributes.track_ids` and has the box around all of them, with the members fixed at `event_time`: Gathering's moment of confirmation, or the frame of Overcrowding's first high observation.
- **A camera-level event has no track:** Camera obstruction has a null `object_track_id` and the whole image as its box, and its `event_time` is the start of the first empty window.
  CT5 dropped `NOT NULL` from the column (migration 0009), let `event_id` accept a missing track id and made the API field optional (#1167).
- **Facts of one type go in `attributes`, statistical evidence in `anomaly`;** no column is added.

Justification: sorted ids hide which track is the follower or the vehicle, and `event_id` refuses unsorted ones.
A null track id says "no track" to anyone reading the API, as its other optional fields do, while a placeholder id would be a convention every reader must know, also after the handover to Axis.

| Field | Value |
|---|---|
| Status | Built: the roles of tailgating (#854, #1239), vehicle exit and entry (#864) and bag handover (#1013), the groups of Gathering (#881), Overcrowding (#846), Sudden scatter (#1220) and Dead Zone (#1081), and Camera obstruction's camera-level event (#1165, #1167) |
| Source | [ADR 0022], [data model 01], sections 4.2 and 9.3, `store/event_id.py` |
| Linked requirements | FR-143, FR-125, FR-126, FR-204, FR-212 to FR-217, FR-235, FR-236, FR-260, FR-272 |

### AD-23 The lab computer uploads its camera data to staging {#ad-23}

Decided on 16 November 2026 with the infrastructure owner ([ADR 0020]); partly built: the receiver (#710), the sender (#724) and the staging deployment (#711) are built, and the progress file that seals an hour is not.
FR-183 asks for the lab cameras' metadata and frames on the deployed system within 1 second, and video within 3 seconds.

- **The lab computer pushes, over HTTPS.** A receiver on staging, behind the proxy location `/uplink/` with its own password, stores raw metadata, frames, video segments, the video index and camera status as they are; the cluster still never connects to a camera or to the lab computer (IF-008).
- **The receiver's size is the sender's cursor.** Appends happen only at the file's current size and only in complete lines, and whole files are renamed into place, so a lost, repeated or interrupted upload never loses, doubles or rewrites bytes.
- **600 s from lab receipt, on staging too.** Every second the receiver deletes frames older than 590 s by their names and video older than 590 s by the lab's modification time, refuses older uploads, and refuses uploads stamped more than 5 s ahead of its clock, so nothing is kept past 597 s (SC-011, SC-012).
- **Staging runs the pipeline on the uploads, except capture and the video buffer,** with Man down and the frame rules included and with its own configurations.
- **An hour of records is sealed only after the lab computer has uploaded it,** through a progress file that a later issue adds.

Justification: FR-183 and IF-008 ask for live data on the deployed system without it ever connecting to the lab computer or a camera, and storing the files as they are reuses every stage, except that staging seals an hour of records only after the lab computer has uploaded it.
Staging's `data` volume is 5Gi since 3 December 2026 ([open decision 21](#open-decisions), #1262).

| Field | Value |
|---|---|
| Status | Partly built: the receiver, `ingestion/receiver.py` (#710), the sender, `ingestion/sender.py` (#724), and their staging deployment (#711) are built; the progress file that seals an hour is not |
| Source | [ADR 0020], [ADR 0011], update of 2026-11-16 |
| Linked requirements | FR-183, IF-008, SC-011, SC-012, FR-140, FR-049, FR-141, FR-249 |

### Rules for developers

Do:

- Publish events as files and let the loader insert them ([AD-06](#ad-06)).
- Compute every event id with `company1.store.event_id.event_id` ([AD-07](#ad-07)).
- Read records through `company1.ingestion.records`, not from the files directly ([data model 02], section 1).
- Read settings from configuration files or the environment ([AD-12](#ad-12)).
- Leave a half-written last line for the next poll when following an appended file, and log and skip a complete line that is not valid (`ingestion/records.py`, `store/load.py`, [ADR 0009]).
- End an unfinished last line with a newline before appending to a file ([ADR 0009]).
- Ignore fields you do not know when reading a record ([data model 02], section 2).
- Measure time with timestamps, never by counting path points ([data model 02], section 6).
- Time periodic work by record time, the `end_time` of the records read, not by the computer's clock ([AD-18](#ad-18)).
- Read another detector's results from its event file, not from the Query API or the event store ([AD-06](#ad-06)).
- Read frames only through `read_frames`, and keep a frame detector's state per camera and track ([AD-20](#ad-20)).
- Name the track an event is about in `object_track_id`; put a track with a role in `attributes` as `<role>_track_id`, and use `related_track_id` only for two tracks without roles ([AD-22](#ad-22)).
- Save and read every configuration through `ConfigurationStore`, checked by `checked_rule`, with its limits in its defaults file ([AD-09](#ad-09)).

Do not:

- Pass video to capture, the normaliser or a detector ([AD-01](#ad-01)).
- Read the raw store from a detector ([AD-03](#ad-03)).
- Store frames anywhere but the frame buffer, or keep one longer than 600 seconds ([AD-02](#ad-02), [SC-011], FR-140).
- Run a frame-based detector anywhere but on the computer that runs capture, or on staging from uploaded frames ([AD-20](#ad-20), [AD-23](#ad-23)).
- Start a second loader, or insert into `micro_event` from anywhere else ([AD-05](#ad-05)).
- Rename or rewrite raw-store or records files ([AD-02](#ad-02), [AD-04](#ad-04)).
- Run an AI or machine-learning model in processing ([SC-001], NFR-005).
- Use `event_time` as a cursor ([AD-11](#ad-11)).
- Change or remove a line that a detector has published ([AD-06](#ad-06), [AD-18](#ad-18)).
- Make a record wait for a baseline rebuild ([AD-13](#ad-13), [AD-18](#ad-18)).
- Put error text from a camera connection into a log line, a file or an API answer: a failed handshake's address holds the session token ([Health checks](#health-checks)).
- Commit recordings, clips or credentials (`.gitignore` excludes `data/`, `clips/`, `*.mp4` and `.env`).

### Open decisions

The first five come from the [direction after sprint 1](#direction-after-sprint-1).
A struck-through heading marks a closed decision, and its text says whether it is built, waits to be built, is deferred or was resolved.
A heading that is not struck through still has an open part, which its text names together with its owner.

1. **Configuration per camera and event type.**
   Axis asks for it for rules and for statistics, with filtering and bulk updates across cameras.
   Decided for statistics on 12 October 2026: one settings file per camera, with a switch and thresholds for each statistical detector ([AD-17](#ad-17)).
   Decided for rules on 14 October 2026: one file per camera and rule type ([AD-09](#ad-09), [ADR 0016]).
   Still open: filtering and bulk updates across cameras have no requirement yet, and with one file per camera and type a bulk update is one save per camera.
   Owner: the requirements owner for filtering and bulk updates.
2. ~~**A threshold that changes while the system runs.**~~
   Decided on 12 October 2026.
   The run checks the camera's settings on each poll, each detector has its own `config_version`, and a published event never changes ([AD-17](#ad-17), [AD-18](#ad-18)).
   Built (FR-094, #293).
3. **Rules and statistics together, each switchable.**
   Decided for statistics on 12 October 2026: each statistical detector has a switch per camera ([AD-17](#ad-17), FR-102).
   Decided for rules on 14 October 2026: a grid rule saved with empty cells is disabled, and a deleted rule has no file ([AD-09](#ad-09), FR-105, FR-108).
   Each detector publishes its own events.
   Decided on 16 October 2026: FR-114 applies, and every rule event gets its own notification, also when the same track already has one (#275).
   Each statistical event gets one notification too, so the UI follows one rule.
   The grouping per camera and track decided on 12 October 2026 is dropped: it was never signed off, and FR-114 is an accepted requirement ([data model 01], section 9.9).
   Built: a notification for every event (#275), disabled and deleted rules (#279), and the statistical switches (#349).
   How a rule event and a statistical event of the same person could strengthen each other is [open decision 19](#open-decisions).
   Still open: FR-005 still speaks of a wrong-way event "first identified for a track", and the requirements owner is asked to align it with FR-114.
   Owner: the requirements owner.
4. ~~**The two new event types.**~~
   Decided on 12 October 2026 for statistical long dwell: `event_type` `long_dwell`, the file `long_dwell.statistical.jsonl` and its explanation fields ([AD-18](#ad-18), [data model 02], section 2.9).
   Decided on 14 October 2026 for the two rule detectors that GitLab asks for, manual Long dwell (FR-112) and Forbidden zone (FR-111), which is what Axis called wrong zone: `event_type` `long_dwell` and `forbidden_zone` with `detector` `rule`, their files, times and fields ([ADR 0016]).
   No requirement asks for a statistical wrong zone detector.
   Built (#285, #286, #297).
5. **Running at the live demonstration.**
   Decided by the infrastructure owner on 14 October 2026: capture and the video buffer never run on the cluster, and a demonstration with the cameras runs on the lab computer (#316).
   The Query API and the clip service run there as well, because they read the video buffer and capture's status files, and so do the frame-based detectors, which read the frame buffer ([AD-20](#ad-20)).
   `README.md`, "Run it on the lab computer", lists the command of every process.
   Still open: no script in the repository starts them all, so each is started by hand or by a local script.
   Owner: the architect, with the infrastructure owner.
6. ~~**Withdrawals reaching an open UI** (#190).~~
   Deferred on 14 October 2026: CT1 closed #190, because no detector drops a published line once [ADR 0015] and [ADR 0016] are built ([AD-06](#ad-06)).
   The design stays in [data model 01], section 9.7, for when old lines start to expire (open decision 17).
7. ~~**Clips when an id changes, and the loader and the clip service updating a row at once** (#191).~~
   Deferred on 14 October 2026: CT1 closed #191, because no published event changes its id once [ADR 0015] and [ADR 0016] are built.
   The design stays in [data model 01], section 9.6, for a detector that starts regenerating its file.
8. ~~**The statistical run in the deployment** (#200).~~
   Decided on 12 October 2026.
   The run becomes one more container of the application pod, with its settings and baselines on the volume `data` ([AD-16](#ad-16)).
   Where the files are kept answers the first criterion of #200.
   Built (#201, #526).
9. ~~**The staging address** (#203).~~
   Decided on 14 October 2026.
   The Ingress uses the class `nginx-public`, and a proxy container in the application pod redirects HTTP to HTTPS and asks for the password ([AD-16](#ad-16), [ADR 0011]).
   #203 no longer exists; the work is #332.
   Built (#332); the address was blocked from 2 November 2026, when the cluster began to enforce NetworkPolicies, until #405 on 4 November ([AD-16](#ad-16)).
10. ~~**NFR-002 with late tracks** (#122).~~
    The requirement counted from the video, and the track arrives about 20 seconds later.
    Resolved on 2 November 2026: NFR-002 on GitLab now counts from the later of the required video and the event's metadata.
    Its check, W-T 41-30, has measured the same way since !265 and passes (#122).
11. **Camera outages.**
    Each subscription starts from new messages, so messages the camera sent while the connection was down are not requested again (`ingestion/capture.py`).
    FR-049 asks that the UI shows a camera that is not delivering data.
    Decided on 14 October 2026 for FR-049: capture reports each camera's connection in a status file, and `GET /health/cameras` reports the metadata and the video of every camera ([Health checks](#health-checks), #324).
    Since sprint 3 the frame connection reports its own status and reconnects alone after 5 s without a message (#600, FR-141).
    Still open: messages sent during an outage are not requested again.
    For frames that means the frame-based detectors see a gap and clear their state, so a fall, a stay or a pass during the outage is missed ([AD-20](#ad-20)).
    Owner: CT1.
12. **Marking replayed events.**
    [IF-006] and [IF-007] ask that an event says whether it comes from live or replayed data, and `micro_event` has no field for it.
    Today a replay is kept apart only by its own output folder (`README.md`).
    Owner: the architect, with the requirements owner.
13. **The statistics questions 10 and 11** in [data model 02], section 11.
    Questions 8, 9, 12 and 13 were closed on 12 October 2026, and question 10 is closed for dwell time.
    Owner: CT3.
14. ~~**The event image (FR-041, FR-052).**~~
    Decided on 14 October 2026 and built (#328, #329): the clip service cuts one frame from the event's own clip and draws the person's box on it ([AD-01](#ad-01), [Rolling video buffer and clips](#rolling-video-buffer-and-clips)).
    An event without video gets no image.
    FR-052, [IF-002] and [SC-005] were updated on 15 and 16 October 2026 to match: an event without a clip records that it has no image, and the camera's object snapshot is not used.
    The reviewed mark, deferred together with it, was decided on the same day ([AD-11](#ad-11), [data model 01], section 4.2).
15. ~~**Grid details.**~~
    Decided on 14 October 2026 in [ADR 0016]: `zone_id` is null, ADR 0016 defines the `event_time` of every rule event, and a published event never changes when its rule changes.
    Built with the rule detectors (#283, #285, #286).
16. ~~**Several cameras.**~~
    Decided on 14 October 2026 for FR-048: one list of cameras, which every stage handles ([AD-19](#ad-19)).
    This replaces the decision of 12 October 2026 that sprint 2 runs one camera.
    Built (#317, #320 to #323).
17. **Expiry of old event-file lines.**
    A snapshot repeats every line, and a line that is missing withdraws its event ([data model 01], section 9.5).
    No line is dropped from any event file, statistical, rule or frame-based ([AD-06](#ad-06), [AD-18](#ad-18), [AD-20](#ad-20)).
    Removing old lines needs the loader to tell an expired line from a withdrawn one, so it would reopen #190.
    Owner: CT1, with CT2 and CT3.
18. **Old rule versions.**
    A rule file holds only the saved configuration, so after a change or a delete nothing shows which cells produced an older rule event; the event carries only its `config_version` ([AD-09](#ad-09)).
    Decided on 15 October 2026: the archive of rule versions in PostgreSQL proposed in #341 is not part of sprint 2.
    It would change the event store and the loader after the interface freeze, and no requirement asks for it.
    Still open: whether old versions are needed.
    CT1 raised it again on 10 November 2026: an operator should see the configuration behind an old event, also after the rule has changed or been deleted (#341).
    The architect's answer: a requirement from the requirements owner comes first.
    If it comes, the rule store writes each saved version to a history file named by its version, `<RULES_DIR>/<namespace>/<camera_id>/<type>/<version>.json`, the Query API returns one by its version when an event is opened, and a missing version is answered 404, never with today's configuration.
    The loader is not involved, so one missing version cannot stop the loading of every event ([AD-05](#ad-05)).
    Owner: the requirements owner, then CT2 for the store and CT4 for the view.
19. **A rule event and a statistical event of the same person.**
    Every detector publishes its own events, and none suppresses another (FR-113, open decision 3).
    Nothing yet combines them, for example to rank higher a person flagged by both a rule and a statistical detector, and no labelled data exists to measure whether that would improve precision.
    Since sprint 3 a rule event from frames carries the frame track id and a statistical event the completed track's id; the completed track's `frame_track_ids` links the two ([data model 02], section 3.2, [AD-20](#ad-20)).
    Since #1091 and #1092 statistical Long dwell and High speed events also carry those `frame_track_ids`.
    [ADR 0023], proposed on 20 November 2026 for QAT's FR-348 to FR-361, groups the detections of one person and event type into incidents; it decides part of this question and is not built, and those requirements were archived on 7 December 2026.
    Raised for the architecture meeting of 12 November 2026.
    Owner: the architect, with CT2 and CT3.
20. ~~**Live data on the deployed system.**~~
    Decided on 16 November 2026, after FR-183 on GitLab (#691) and the changes to IF-008 and SC-011 in !449.
    The lab computer uploads raw metadata, frames, video and camera status to a receiver on staging, and staging runs the whole pipeline on them ([AD-23](#ad-23), [ADR 0020], #710, #711).
    Built (#710, #711, #724), except the progress file that seals an hour ([AD-23](#ad-23)).
21. ~~**Size of staging's `data` volume.**~~
    Decided on 3 December 2026 by the infrastructure owner (#1262): 5Gi, after the 1Gi volume filled on 1 December ([ADR 0020], decision 8 and its update of that date).
    With the uploads it gets the raw store and records of both lab cameras, and a clip of about 1.6 MB for every event, which is deleted only when the operator deletes the event (#949, #1118, #1160).
    Nothing deletes old data yet: whether it is deleted before the project ends is the team's decision F-06 under [SC-013].

## Architectural mechanisms

### Camera connection

Purpose: keep receiving metadata across connection drops.

Capture requests a session token, opens the data hub WebSocket and subscribes to the topics and channel in the camera config.
When the connection closes, fails or the camera does not answer within 10 seconds, capture waits 5 seconds and subscribes again with a new token.
A heartbeat ends a connection that dropped without a close frame.
Each subscription starts from new messages (`ingestion/capture.py`).
For FR-049, capture also reports each camera's connection state in a status file ([Health checks](#health-checks), #324).
A camera whose config lists `frame.v1` gets a second connection for frames only, which reconnects on its own after 5 seconds without a message, while the track connection keeps running (#595, #600).

Status: Built.

### Raw store

Purpose: keep every message as received, in arrival order, for following and for replay.

It is described under [AD-02](#ad-02).
If the computer's clock steps back, capture keeps appending to the latest file (`ingestion/raw_store.py`).

Status: Built.

### Frame buffer

Purpose: hand frames to the frame-based detectors without storing the frame-by-frame stream ([AD-02](#ad-02), [AD-20](#ad-20)).

Capture appends each frame line unchanged to `<FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl`, a new file every 10 seconds by the capture computer's UTC clock (`ingestion/frame_buffer.py`).
At start and every 10 seconds it deletes the files whose names are more than 590 seconds old, so no frame is kept for more than 600 seconds (#596).
`read_frames(frames_dir, camera, cursor)` yields every complete line after the cursor as a frame record, a rejection or a gap, the name of a file deleted before it was read to the end (#598).
`python -m company1.ingestion.frame_buffer replay <file> --camera <id>` writes recorded or synthetic frames into the buffer, and refuses a camera that is capturing live frames (#599, FR-142).

Status: Built.

### Normalisation and rejection

Purpose: give Derivation one validated format and account for every message.

`normalise(line, host, cameras, raw_ref)` returns a record or a rejection.
A rejection carries a machine-readable reason, such as `unparseable_json`, `unknown_camera`, `missing_field:<name>` or `box_out_of_range`, and a human-readable detail ([data model 02], section 5.1).
`normalise_frame` does the same for a frame line, with the `frame` record and the rejection names of [data model 02], sections 12.2 and 12.3 (#597).
Rejections are meant to be counted in health reporting ([data model 02], section 5.1).

Status: Partly built.
Nothing counts or reports the rejections yet.

### Records files

Purpose: hand records from Ingestion to Derivation ([AD-04](#ad-04)).

The records follower runs the normaliser over the raw store from its start and keeps following it, polling every 0.1 s (`ingestion/records.py`).
With `--once` it catches up and exits, which is the replay.
One writer per camera and version holds a lock file, and a second one exits.
An hour is sealed once a later hour's file exists, or once the writer was caught up more than 10 minutes after the hour ended.
Batch jobs, such as the baseline command, read only sealed hours.
Learning reads the records of its window again for every rebuild ([AD-18](#ad-18)).
A consumer reads with `read_records` and keeps its own cursor, a file name and a count of records read.

Status: Built.

### Following a file with a cursor

Purpose: let a stage stop and resume without losing or repeating work.

A follower polls a folder, reads files in name order and remembers how far it has read.
The records follower keeps the number of lines read per raw file in a state file next to its lock (`ingestion/records.py`).
The watcher keeps, for each camera, its records cursor and the record ids of the last two records files in `watch_state.json`, stored with the `camera_id` and written to a temporary file that is then renamed (`derivation/watch.py`, #321). Until #1239 it also kept `window_from`, the earliest records position among the tracks in the camera's tailgating window (ADR 0019, decision 4, #591); a state that still holds it loads.
The statistical run keeps, for each camera, its cursor and the record ids of its last two records files in `micro_event/wrong_direction.statistical.state.json` (#1244).
Until #1292 it also kept that kind of second position for its proximity window; a state that still holds it loads, and the position is left out when the state is saved again ([AD-21](#ad-21)).
Each frame-based detector keeps, per camera, its frame cursor, the version of its configuration and the cursor of its last reset, in `forbidden_zone_state.json` or `long_dwell_state.json`, and each adapter of the frame rules process, Man down included since #1265, in its checkpoint `frame_detectors/<name>.json` ([AD-20](#ad-20), #834).
The loader keeps the path, byte offset, modification time and a hash of the part already read in the table `load_progress`, committed together with the rows.
For an hourly file the loader leaves a half-written last line for the next poll, and reads the file again from the start when the part already read has changed; a snapshot with a half-written last line is rejected and its rows stay as they were (`store/load.py`).

A write that stops partway through a line does not join the next record to it, as decided on 14 October 2026 (#205).
A writer that finds the last line of a raw or records file unfinished ends it with a newline before it appends.
A reader still waits for a half-written last line, and logs and skips a complete line that is not valid, which still counts in its cursor ([ADR 0009]).

Status: Built.

### Publishing a snapshot

Purpose: let a detector replace all its events in one step, so that the loader never sees half a file.

The statistical run and the watcher write the complete content to a temporary file in the same folder, sync it, rename it over the final name and sync the folder (`statistics/run.py`, `derivation/watch.py`).
The frame-based detectors publish through the watcher's `publish` ([AD-20](#ad-20)).
A start keeps the published lines and continues from the writer's own cursor ([AD-18](#ad-18), [ADR 0016]).
The loader reads a snapshot whole: one bad or unfinished line rejects it, and its rows and progress stay as they were (`store/load.py`).
A file whose name is neither a snapshot name nor an hour name is not loaded.

Status: Built.

### Single-writer locks

Purpose: keep exactly one writer where two would corrupt an order or a file.

The loader holds a PostgreSQL advisory lock tied to its connection, released when it exits or crashes ([ADR 0007]).
The records writer holds a lock file per camera and version ([ADR 0009]).
The statistical run holds a lock file in its output folder, so one run writes a folder at a time (`statistics/run.py`).

Status: Built.

### Notification feed

Purpose: deliver every stored event to the UI once, in the order it was stored.

`GET /events/feed/cursor` returns the current end of the feed.
`GET /events/feed?after=<cursor>` returns the events stored after the cursor, and a new cursor.
On start the UI reads the cursor and loads up to 1000 existing Human events, and then polls the feed every 500 ms (`src/frontend/src/App.jsx`).
The feed delivers only new rows, so the UI fetches each event with a pending clip again every second until the clip is settled.

Status: Built.

### Rolling video buffer and clips

Purpose: have video from before an event when the event is detected ([FR-007 and FR-008](#architecturally-significant-requirements)).

For each camera in `CAMERA_CONFIG`, ffmpeg copies the camera's H.264 stream into one-second segments without re-encoding, in the camera's own folder `<VIDEO_BUFFER_DIR>/<camera_id>/` (`video/buffer.py`, #320).
An index file lists each finished segment with its start and end time (`video/segments.py`).
The buffer restarts a camera's ffmpeg with a backoff when it exits or stops producing segments, and the other cameras keep recording.

One Blocked camera view process per buffer host (`python -m company1.video.blocked_view`, #1287) invokes the sampler every 2 seconds per enabled camera.
It reads the newest completed index entry once and decodes its first frame in memory.
It builds a numeric reference from 15 distinct valid clear-view samples and compares subsequent samples with that reference.
A segment is stale when its indexed end is more than 4 seconds before sampling.
A separate gap of more than 4 seconds between valid sample times interrupts pending confirmation before the next valid classification is applied.
Missing, unreadable, repeated and stale entries also interrupt confirmation and are excluded from reference learning.
Each camera confirms blockage using the elapsed time between the indexed starts of its first and confirming blocked samples. Three consecutive clear samples close an open episode and leave its event intact.
The host atomically checkpoints its numeric references, segment positions, streaks and episode state in `<DERIVED_DIR>/blocked_view_state.json`. A confirmed event is checkpointed as pending before publication and acknowledged afterward. Restart retries a pending event by its deterministic ID even if the buffer has already deleted its segment.
The process adds events to `<DERIVED_DIR>/micro_event/blocked_view.rule.jsonl` using the shared snapshot publisher and loader. Camera obstruction continues to publish independently.

Admin offers **Capture new reference** for each camera. After the operator confirms the view is clear, `POST /cameras/{camera_id}/rules/blocked_view/calibration` returns HTTP 202 and the ID of an atomically written request. The request file is `<RULES_DIR>/<namespace>/<camera_id>/blocked_view.calibration.json`, with fields `id` and `confirmed_at` (UTC epoch seconds). It leaves the saved rule and its version intact.

The detector reads the latest request even when monitoring is disabled. It collects 15 fresh distinct valid samples whose indexed segment starts follow confirmation. Manual capture pauses visual confirmation and recovery while leaving video capture and Camera obstruction running. A restart during capture or a newer request starts a new collection.

The host checkpoint records the completed request and its result together. Success installs the numeric reference and closes any open visual episode. Failure keeps any usable reference and open episode and allows retry. Both outcomes preserve previously published events. Changed settings require automatic recalibration, deferred while an episode is open so ordinary recovery can still use the existing reference.

`GET /cameras/{camera_id}/rules/blocked_view/calibration` returns `camera_id`, `state` and `updated_at` from the atomically replaced `<STATUS_DIR>/<camera_id>.blocked_view.json`. The states are `no_reference`, `calibrating`, `insufficient_reference` and `ready`. Before the detector writes a status, GET returns `no_reference` with a null timestamp. Admin polls this route while the camera's editor is open.

The clip service takes the events whose `clip_status` is `pending`.
For each it cuts `event_time` minus 5 seconds to plus 5 seconds out of the folder of the event's camera into `clips/<event_id>.mp4` (`video/clips.py`).
It then sets the status to `ready`, `partial` or `unavailable` ([data model 01], section 7).
An event is settled once the buffer has recorded past the end of its window, or 30 seconds after that if the buffer is not recording (`video/clips.py`).
A clip starts at a segment boundary, up to a second before the window, and `clip_start_time` records the exact start.

For FR-052 (#328), once a clip is settled as `ready` or `partial`, the clip service cuts one frame from it: for a rule event the event's own moment, and for any other event where the person is seen best between the clip's start and the event, or else the event's own moment ([AD-01](#ad-01), #635).
It draws the person's box on the frame, writes it to `<CLIPS_DIR>/<event_id>.jpg` through a temporary file and a rename, and then sets the event's `image_path`.
A frame that fails is tried again on the next pass, and an event whose clip is `unavailable`, or ends before the event, gets no image.
The image never changes or delays the clip (NFR-002), and it is deleted with the clips ([SC-013]).
A null `image_path` on an event whose clip is settled is the record that the event has no image, as FR-052 asks; while the clip is `pending`, null only means "not yet".

Status: Built.

### Camera still

Purpose: show the user the camera's view under the grid ([AD-15](#ad-15)).

The Query API runs ffmpeg on the newest finished segment and writes the image to a temporary file, which it then renames (`api/app.py`).
It answers with a `no-cache` header, because a retaken still keeps its address.
Taking a still needs fresh video, like `GET /health/video`.

Status: Built.

### Clock alignment

Purpose: keep event times and video times comparable (NFR-003).

It is described under [AD-08](#ad-08).

Status: Built.

### Configuration and versions

Purpose: keep every setting outside the source, and label results with the settings that produced them.

Each kind of configuration, where it is kept, and what it holds:

- **Camera config**: `config/camera_1.json` and `config/camera_2.json`, named by `CAMERA_CONFIG`, a comma-separated list read by `company1.config.load_cameras` ([AD-19](#ad-19), #317).
  It holds the camera's id, host, channel and capture topics, and the size of the image its metadata refers to, `image`, which Man down needs ([AD-20](#ad-20), #605); its version, zones and thresholds are unused.
- **Configurations per camera and type**: `<RULES_DIR>/<namespace>/<camera_id>/<type>.json`, for the fourteen types of [AD-09](#ad-09), each with its version.
- **Statistics settings**: `statistics.json` in the same folder, read by the statistical run on each poll and by the baseline command (#525), and saved through `PUT /cameras/{camera_id}/statistics` ([AD-17](#ad-17)).
  They hold the time zone, the thresholds and the switch of each statistical detector, and the learning settings.
- **Defaults**: `<DEFAULTS_DIR>/<type>.json`, by default `config/defaults/`, one file per type and one for the statistics settings (#523).
  Each holds the default, the allowed and recommended range of each setting, and for statistics its label, help text and the sensitivity levels; a backend-only key such as `max_gap_seconds` is kept here and never saved per camera.
- **Runtime settings**: environment variables, listed in `.env.example` ([Operational view](#operational-view)).
  They hold credentials, directories, intervals and addresses.

The repository holds settings files only as defaults and as test data.
Records and frame records carry `schema_version`, which is 1 (`ingestion/normaliser.py`, [data model 02], section 12).

Status: Built.

### Replay

Purpose: reprocess recorded data and get the same result (goal 4).

The records follower replays a raw store when it is started with `--once`, and the watcher when it is started with `--once` and a new output folder (`README.md`).
The loader, the clip service and the statistical run have the same `--once` flag.
From sprint 2 a replay of the statistical run also needs the stored history of settings and baselines ([AD-18](#ad-18)).
The replay check feeds an anonymised recording of 24 completed tracks into the raw store and runs the whole system against it (`tests/README.md`, "Replay").
Frames are replayed into the frame buffer instead, with recorded or synthetic frames, and a frame-based detector then reads them as live ([Frame buffer](#frame-buffer), FR-142).
A frame-based event cannot be rebuilt from the raw store, and only within 600 seconds from the frame buffer ([AD-20](#ad-20)).

Status: Built.

### Health checks

Purpose: show the operator when the system is not delivering.

`GET /health` reports whether the database is reachable.
`GET /health/video` fails when the newest video segment of any listed camera is more than 5 seconds old, and names those cameras (`api/app.py`, #320).
The UI polls `GET /health` and `GET /health/cameras`, described below, and shows the result (`src/frontend/src/App.jsx`).

Decided on 14 October 2026 for FR-049 (#324): the system reports per camera whether its metadata and its video are delivering.
The track connection can be quiet when nobody walks past, so capture reports its connection itself. A separate frame connection (#595) receives an empty frame every 2 s and times out after 5 s without a message (#600, ADR 0018 decision 8).

- Capture writes `<STATUS_DIR>/<camera_id>.json` for every listed camera, on every change of state and every 2 seconds, as for the frame status, through a temporary file and a rename.
- The file holds `camera_id`, `connected`, `since`, `reason`, `http_status` and `updated_at`.
- `reason` is one fixed code, never error text: `closed`, `heartbeat`, `refused`, `failed` or `stopped`, the last written by a clean stop.
- The frame connection writes `<STATUS_DIR>/<camera_id>.frames.json` with the same fields and refreshes every 2 s. A timeout writes `frame_timeout`, closes only that connection, waits `RETRY_DELAY_S`, and subscribes again. Both statuses become `stopped` on Ctrl-C.
- `GET /health/cameras` answers 200 with the metadata, frames and video state of every camera in `CAMERA_CONFIG`. `frames` is null without the frame topic, otherwise it uses the same freshness rules as metadata.
- Metadata is not delivering when the file says so, when there is no file (`no_status`), or when its `updated_at` is more than 15 seconds old (`stale`).
- Video is not delivering when the camera's newest segment is more than 5 seconds old.

`GET /health/video` stays as it is, because the deployment check uses it (`tests/ci/deploy.py`).
The Query API reads `STATUS_DIR`, so it runs on the computer that runs capture, or on staging, where the receiver writes the status files the lab computer uploads ([AD-23](#ad-23), #711).
CT4 shows the result per camera (#325), and since #600 the UI also names a camera whose frame stream has stopped, and says that Man down does not run on it (FR-141).

Since #1262 `GET /health/storage` reports how full the volume that holds the clips is, `data` on staging, and how large the database is; from 80 % it answers 503 with the status `full`.
The deployment job prints the same numbers after every deploy and warns from 80 % without failing, and the receiver refuses an upload with 507 when the volume is full (`docs/deployment/README.md`).

Status: Built.

### Schema migrations

Purpose: change the event store's schema in recorded steps.

The schema is defined by ten Alembic migrations in `store/migrations/versions/`.
On the cluster an init container applies them before the other containers start ([ADR 0011]).

Status: Built.

### Delivery pipeline

Purpose: test every change and deliver the same image everywhere.

Every pipeline runs the unit tests, lint, a syntax check and a secret scan, then the Level 2 tests of the backend, and of the UI when a merge request changes the UI's paths (#583).
The [Test Plan] defines the test levels, and `tests/README.md` names the job that runs each one.
Merge requests to `main`, and `main` itself, also run the whole system once in a 60-second replay.
The pipeline then builds one image and checks it: the migrations, the six processes that need no camera, the UI and a clip (`docs/deployment/README.md`).
On `main` it deploys that image to staging, the only environment.
The AI schema review of Level 3 is disabled in the pipeline (`scripts/test.yml`).
Level 4 is a human test outside the pipeline, usually two days before each milestone ([Test Plan]).
A nightly pipeline on `main`, at 02:00, measures and reports outside the test levels and never gates a merge (`scripts/nightly.yml`, #420); since #1194 its replay also runs the frame-based and statistical detectors.

Status: Partly built.
Staging is reached through the password proxy ([AD-16](#ad-16)).

### Withdrawals and clip transfer

Purpose: keep the event store true to what the detectors currently report, without losing clips ([AD-06](#ad-06)).

Status: Deferred.
CT1 closed #190 and #191 on 14 October 2026, because no detector drops or changes a published line once [ADR 0015] and [ADR 0016] are built.
They are built if old lines start to expire or a detector starts regenerating its file ([data model 01], sections 9.6 and 9.7).

## Key abstractions

- **Raw message.**
  One line in the raw store, exactly as the camera sent it ([AD-02](#ad-02)).
- **`track_completed` record.**
  The validated internal form of one completed track: an envelope with `record_id`, `camera_id`, `published_at`, `schema_version` and `raw_ref`, and a payload with the track id, times, classes and path ([data model 02], section 3).
- **Rejection.**
  What a message becomes when it cannot be a record, with a reason ([data model 02], section 5.1).
- **Frame record.**
  The validated internal form of one frame message: its camera, frame time, image size, the detections in view with their frame track ids, classes and boxes, and the tracks that ended ([data model 02], section 12.2).
- **Frame buffer.**
  The folder of each camera's frame files, kept for at most 600 seconds ([Frame buffer](#frame-buffer)).
- **Detector.**
  A component that reads records or frame records and publishes events: `rule` for a configured rule, `statistical` for a comparison with a baseline ([data model 01], section 9.2).
- **Two-track event.**
  An event about two tracks without roles, as proximity's were until #1292: the smaller id is `object_track_id` and the other `related_track_id` ([AD-07](#ad-07)).
  Since sprint 4 a track with a role, such as tailgating's leader, goes in `attributes` ([AD-22](#ad-22)).
- **Event.**
  A discrete fact about a track at a time, stored as a `micro_event` row; it is what the operator UI lists ([data model 01], section 4.2).
- **Snapshot file.**
  All events of one event type from one detector, replaced whole on every publish ([data model 01], section 9.4).
- **Configuration.**
  For one camera and one type: a grid with source cells (A) and destination cells (B) for Wrong way, a grid with forbidden cells for Forbidden zone, a time limit for manual Long dwell, source cells (A), destination cells (B) and two time limits for tailgating, or Man down's thresholds and durations ([ADR 0016], [AD-09](#ad-09)).
  Since sprint 4 also the settings of High speed, Gathering, Sudden scatter and Camera obstruction, and the switch of vehicle exit and entry, bag handover, Overcrowding or Dead Zone.
- **Defaults file.**
  For one type: the defaults and allowed ranges of its settings, and settings that are never saved per camera ([AD-12](#ad-12)).
- **Statistics settings.**
  For one camera: the thresholds and switches of the statistical detectors and the learning settings, saved from the UI ([AD-17](#ad-17)).
- **Baseline.**
  For one camera: the number of scored Human tracks per direction bin, with its id, dataset id, K and N ([data model 02], sections 2.3 and 2.5).
  The dwell baseline holds the durations of scored Human tracks per local hour of day ([data model 02], section 2.9).
  Since sprint 4 High speed's baseline is built from completed tracks, and the frame-based detectors learn theirs from frames ([AD-20](#ad-20)).
  A learned baseline is rebuilt from the tracks of the learning window ([AD-18](#ad-18)).
- **Manifest.**
  The file next to a baseline that lists the storage hours and record ids it was built from, the config fingerprint and the baseline file's checksum ([data model 02], section 2.6).
- **Configuration version.**
  The label that every stored event carries to say which settings produced it ([AD-12](#ad-12)).
- **Video segment.**
  About one second of video with its start and end time on the recording computer's clock (`video/segments.py`).
- **Clip.**
  The video file of one event, with a status of `pending`, `ready`, `partial` or `unavailable` ([data model 01], section 7).
- **Event image.**
  One frame cut from an event's clip, with the person's box drawn on it: at the event's own moment for a rule event, and where the person is seen best for any other ([AD-01](#ad-01)).
- **Camera still.**
  One image per camera for the configuration page ([AD-15](#ad-15)).
- **Camera status.**
  Whether a camera's metadata connection, frame connection and video are delivering, as capture and the video buffer report it ([Health checks](#health-checks)).
- **Cursor.**
  A consumer's own position in an append-only sequence: a line count in a file, a byte offset in a file, or a `seq` value in the feed.
  A frame cursor is a frame file name and a count of lines read ([AD-20](#ad-20)).
- **Environment.**
  One complete deployment on the cluster; staging is the only one ([ADR 0011]).

## Layers or architectural framework

The system is a pipeline of separate processes.
Each stage reads the output of the stage before it.
The stages are joined by files and, at the end, one database.
The records follower, the watcher, the statistical run, the frame-based detectors and the loader each keep a cursor, so a stage that stops leaves its input in place and continues where it stopped.

Since sprint 3 metadata takes two paths: completed tracks through the raw store and the records, and frames through the frame buffer ([AD-02](#ad-02), [AD-20](#ad-20)).
Both end in event files, which the one loader reads.

Video follows a third path beside the metadata paths.
The two meet in the clip service, which reads event times from the event store and video from the buffer.
The Query API also reads the buffer, for the camera still and the video health check.

| Stage | Reads | Writes | Status |
|---|---|---|---|
| Capture | The camera's data hub | Raw store, frame buffer, camera status files | Built |
| Sender, on the lab computer | Raw store, frame buffer, video segments, camera status files | Uploads over HTTPS | Built (#724) |
| Receiver, on staging | Uploads | Raw store, frame buffer, video segments, camera status files | Built (#710, #711) |
| Records follower | Raw store | Records and rejections | Built |
| Watcher | Records, configurations | `wrong_direction.rule.jsonl` | Built |
| Frame rules | Frame buffer, configurations | One snapshot file per event type of its twelve detectors, Man down included since #1265, and their baselines ([AD-06](#ad-06)) | Built (#640, #830, #1265) |
| Statistical run | Records, baselines, each camera's statistics settings and `high_speed.json` | One snapshot file per event type, learned baselines | Built |
| Loader | Event files | Event store | Built; withdrawals deferred |
| Query API | Event store, clips, video segments, camera status files, baselines | HTTP responses, configurations, statistics settings, camera still, reviewed marks | Built |
| Operator UI | Query API | The screen | Built |
| Video buffer | The camera's RTSP stream | Video segments | Built |
| Clip service | Event store, video segments, records | Clips, clip status, event images | Built |

The backend package is `src/main/python/company1/`, and the UI is `src/frontend/`.

| Package | Responsibility |
|---|---|
| `company1.config` | Camera config and runtime settings |
| `company1.ingestion` | Capture, raw store, frame buffer and its reader (`frame_buffer`), normalisers, records files, and the uplink's sender and receiver (`sender`, `receiver`) |
| `company1.derivation` | Watcher, grid mapping, the geometry shared by the detectors (`geometry`), the rule detectors, Man down (`man_down`), and the frame rules process (`frame_rules`) with its adapters (`frame_detectors`) |
| `company1.statistics` | The Statistical Anomaly Detector: statistics settings, their defaults and the versions (`settings`); track heading, displacement filter, direction baseline, statistical detection and its events (`direction`); Long dwell baseline and scoring (`dwell`); High speed (`high_speed`); the statistics of the frame-based detectors (`gathering`, `sudden_scatter`, `overcrowding`, `dead_zone`, `camera_obstruction`); learning (`learning`); the baseline command (`baseline`); the run and the command line (`run`) |
| `company1.rules` | Configuration store, defaults and `checked_rule` (`config`), and Man down's checks (`man_down`) |
| `company1.store` | Database connection, event id, loader and migrations |
| `company1.api` | Query API |
| `company1.video` | Video buffer, segment index, clip service and clock |
| `src/frontend` | Operator UI |

The statistics settings, their defaults and versions are in `company1.statistics.settings`, and they are saved through `ConfigurationStore` in `company1.rules.config` with every other configuration (#524, [AD-17](#ad-17)).
`python -m company1.derivation.statistical` still forwards to `company1.statistics.run`, so older commands keep working, and staging's pod starts the run through it (`deployment/k8s/base/app-statefulset.yaml`).
`company1.derivation.frame_rules` holds the frame-based Forbidden zone and manual Long dwell, and #640 removed the track-based modules for them ([AD-20](#ad-20)).
It also runs the adapters in `company1.derivation.frame_detectors`, which it finds without a shared list (#830).

## Architectural views

Each diagram is an image drawn from the Mermaid file of the same name in `docs/architecture/diagrams/`, so that it shows in the PDF as well as on GitLab.
In every diagram a rectangle is something that runs (a process, a container or the UI), a cylinder holds data (a store or a volume), and a rounded box is outside the system: the camera or the browser.
An arrow shows which way data or a request goes, except that in the course-cluster diagram an arrow to a volume or the database shows that a container uses it.

### Logical view

The diagram shows the system as built.
It groups the processes and stores by stage, and leaves out four links that the text describes: the receiver, which writes the same stores on staging ([Operational view](#operational-view)), the baseline command, the camera still ([AD-15](#ad-15)) and the records the clip service reads.

![Logical view: the system as built](diagrams/logical-view.png)

The grid detector flags a Human track that visits a source cell and later a destination cell of the saved rule (`derivation/configured_wrong_way.py`).
The watcher passes every completed Human track to its camera's Wrong way rule (`derivation/rules.py`, #283, #640).
The frame rules follow the frame buffer and flag a person in a forbidden cell or in view longer than the camera's limit ([AD-20](#ad-20), #640).
Their adapters in `derivation/frame_detectors/` flag High speed (#918), vehicle exit and entry (#864), tailgating (#1239) and bag handover (#1013) as rules, and Gathering (#881), Sudden scatter (#1220), Overcrowding (#846), Dead Zone (#1081) and Camera obstruction (#1165) against baselines they learn from frames.
Man down, an adapter of the frame rules process since #1265, follows the frame buffer and flags a person who has fallen ([AD-20](#ad-20)).
The statistical run flags a scored Human track whose direction bin has a probability below alpha in the camera's direction baseline, and a Human track whose dwell time is unusually long against the camera's dwell baseline (`statistics/run.py`, #297).
While learning is on, it rebuilds those baselines from the records ([AD-18](#ad-18)).
It also flags a track unusually fast against the camera's High speed baseline, which the baseline command builds (#928, #929).
Every detector produces events about people, except High speed, which also flags vehicles, and Camera obstruction, which is about the camera ([AD-22](#ad-22)).
The Admin page lets the user pick a camera (FR-115), shows the camera still under the grid, saves each configuration type and the statistics settings through the API, and shows each camera's learning and baseline status ([AD-15](#ad-15), #512, #518).

#### Persistent data

Each store, where it is kept, who writes it and who reads it:

- **Raw store**: `<RAW_DIR>/<host>/<topic>/<hour>.jsonl`.
  Written by capture, read by the records follower.
- **Frame buffer**: `<FRAMES_DIR>/<camera_id>/<time>Z.jsonl`, each file kept at most 600 seconds.
  Written and pruned by capture, or by the frame replay; read by the frame-based detectors.
- **Records and rejections**: `<RECORDS_DIR>/<camera_id>/<kind>/v<schema_version>/<hour>.jsonl`.
  Written by the records follower, read by the watcher, the statistical commands and the clip service.
- **Configurations**: `<RULES_DIR>/<namespace>/<camera_id>/<type>.json`, and the statistics settings `statistics.json` beside them.
  Written by the Query API, read by the detectors and the Query API.
- **Defaults**: `<DEFAULTS_DIR>/<type>.json`.
  Part of the repository, read by the Query API, the store and the detectors.
- **Baselines and manifests**: `<BASELINE_DIR>/<camera_id>/`, the current baselines and every one used, kept by id, with High speed's under `high_speed/` (#928), and a copy of each baseline learned from frames under `gathering/`, `sudden_scatter/`, `overcrowding/`, `dead_zone/` and `camera_obstruction/` (#877, #1219, #841, #1076, #1169).
  Written by the baseline command and by learning, with the history kept by the statistical run, and by the frame rules process for its copies; read by the statistical run and the Query API.
- **Event files**: `<DERIVED_DIR>/micro_event/`.
  Written by the watcher, the statistical run and the frame-based detectors, one writer per file, and read by the loader ([AD-06](#ad-06)).
- **Detector state**: `<DERIVED_DIR>/watch_state.json`, the statistical run's state next to its event files, the frame rules' `<rule>_state.json`, and each adapter's checkpoint `frame_detectors/<name>.json` (#834).
  Each written and read by its own detector.
- **Event store**: the PostgreSQL tables `micro_event` and `load_progress`, and since migration 0010 `test_session` (#1180).
  Written by the loader and the clip service, and by the Query API for `reviewed_at`, `deleted_at` and the Testing sessions; read by the Query API and the clip service.
- **Video segments**: `<VIDEO_BUFFER_DIR>/<camera_id>/`.
  Written by the video buffer, read by the clip service and the Query API.
- **Clips**: `<CLIPS_DIR>/<event_id>.mp4`.
  Written by the clip service, read by the Query API, and deleted by it with the event (#949).
- **Event images**: `<CLIPS_DIR>/<event_id>.jpg`.
  Written by the clip service, read by the Query API, and deleted by it with the event (#949).
- **Camera still**: `<SNAPSHOT_DIR>/<camera_id>.jpg`.
  Written and read by the Query API.
- **Camera status**: `<STATUS_DIR>/<camera_id>.json`, and `<camera_id>.frames.json` for the frame connection.
  Written by capture, or on staging by the receiver, read by the Query API.

The receiver (#710), on staging since #711, writes the raw store, the frame buffer, the video segments and the camera status in the same layout from the lab computer's uploads, and the sender (#724) reads them on the lab computer ([AD-23](#ad-23)).
On the cluster the configurations, the statistics settings and the baselines are on the volume `data` ([AD-16](#ad-16)).
The video buffer keeps one folder per camera, `<VIDEO_BUFFER_DIR>/<camera_id>/`, as decided on 14 October 2026 ([AD-19](#ad-19), #320).

The table `micro_event` has the columns `event_id`, `camera_id`, `object_track_id`, `event_type`, `event_time`, `bounding_box`, `class_type`, `zone_id`, `related_track_id`, `attributes`, `clip_status`, `clip_path`, `clip_start_time`, `config_version`, `detector`, `anomaly`, `schema_version`, `source_file`, `loaded_at`, `seq`, `reviewed_at`, the time the operator first marked the event as reviewed (#264), `image_path`, the event's image (#328), and `deleted_at`, when the operator deleted the event (#949) (`store/migrations/versions/`).
`object_track_id` is null for a camera-level event since migration 0009 (#1167).

#### Query API

| Endpoint | Does |
|---|---|
| `GET /events` | Returns events, newest `event_time` first, filtered by `camera_id`, `event_type`, `class_type`, `detector`, `start` and `end` |
| `GET /events/feed` | Returns events stored after the cursor `after`, in stored order, and a new cursor; filtered like `GET /events`, without the time interval |
| `GET /events/feed/cursor` | Returns the current end of the feed |
| `GET /events/{event_id}` | Returns one event |
| `PUT /events/{event_id}/reviewed` | Marks one event as reviewed and returns it; marking again keeps the first time (#264) |
| `DELETE /events/{event_id}` | Deletes one event: sets `deleted_at` and deletes its clip and image, and the row stays ([AD-11](#ad-11), #949, SC-013) |
| `DELETE /events` | Deletes every event in the same way (#1118) |
| `POST /events/delete` | Deletes the selected events in the same way (#1160) |
| `GET /clips/<file>` | Returns a clip file or an event image |
| `PUT`, `GET` and `DELETE /cameras/{camera_id}/rules/{type}` | Saves, returns and deletes one configuration for each of the fourteen types. A save from an outdated version answers 409 ([AD-09](#ad-09), #315, FR-117). |
| `GET /cameras/{camera_id}/rules/high_speed/parameters` | Returns High speed's object classes and the defaults, ranges, labels, help and editability of its settings, including before the first save (#919, FR-194, FR-195) |
| `GET /cameras/{camera_id}/statistics` | Returns the saved statistics settings, their versions, and the defaults, ranges, labels, help texts and sensitivity levels ([AD-17](#ad-17), FR-086, FR-119) |
| `PUT /cameras/{camera_id}/statistics` | Saves the complete statistics settings ([AD-17](#ad-17), FR-087 to FR-091) |
| `GET /cameras/{camera_id}/baselines` | Returns the camera's baselines, with their feature, id, sample count, build time and whether they were learned: direction and dwell, and since sprint 4 High speed, Gathering, Sudden scatter, Overcrowding, Dead Zone and Camera obstruction ([AD-10](#ad-10), #527, FR-083) |
| `GET /cameras/{camera_id}/baselines/{feature}/distribution` | Returns the direction or dwell baseline in use as chart data, with what its detector flags under the saved setting or a previewed one ([data model 02], section 2.11, #675, FR-184) |
| `GET /cameras/{camera_id}/baselines/gathering/distribution`, and the same for `high_speed`, `overcrowding`, `sudden_scatter`, `camera_obstruction` and `dead_zone` | Returns that baseline as chart data (#887, #1102, #1104, #1229, #1257, #1284, FR-184, FR-390) |
| `GET /cameras/{camera_id}/snapshot` | Returns the camera's stored still |
| `POST /cameras/{camera_id}/snapshot` | Takes a new still from the newest buffered segment |
| `GET /health` | Reports whether the database is reachable |
| `GET /health/video` | Reports whether every listed camera has fresh video |
| `GET /health/cameras` | Reports the metadata, frames and video state of every camera ([Health checks](#health-checks), #324, #600) |
| `GET /health/storage` | Reports how full the volume that holds the clips is, and the database's size; answers 503 from 80 % ([Health checks](#health-checks), #1262) |
| `GET /features/testing` | Says whether the Testing page is on, which `TESTING_PAGE_ENABLED=1` sets (#1180) |
| `GET` and `POST /test-sessions`, `POST /test-sessions/{session_id}/end`, `GET` and `DELETE /test-sessions/{session_id}`, `GET /test-sessions/{session_id}/export.csv` | Only with the Testing page on: lists and starts Testing sessions, ends one, returns or deletes a completed one, and exports its detections as CSV (#1180) |
| `GET /` | Serves the built UI when `UI_DIR` is set |

Every event has a `clip` object with a status, `image_path` and `reviewed_at`.
It also carries `detector`, `schema_version` and `anomaly` as the detector wrote them.
`anomaly` is null for a rule event, and all three are null on rows loaded before #158 ([data model 01], section 9.2).

The rule and statistics routes answer 422 with `{"errors": [...]}` and other errors with `{"error": "<code>", ...}`, as CT1 decided on 16 October 2026; the routes built before keep `{"detail": ...}` ([data model 01], section 8, #315).

A proximity event, published until #1292, also carries `related_track_id` ([AD-07](#ad-07)), its distance as `attributes.min_distance` and its rank in `anomaly`; a tailgating event names its leader and interval in `attributes` ([AD-22](#ad-22), [data model 01], section 4.2).
CT3's first notes also proposed a route that returns the rule violations of a camera and interval.
It was not adopted, and learning reads no events at all ([AD-18](#ad-18)).

### Operational view

#### On one computer

Each process is started by its own command.

Each process, the command that starts it, and what it needs:

- **Capture**: `python -m company1.ingestion.capture`.
  Needs the camera, `AXIS_USER`, `AXIS_PASSWORD`, the camera config, `RAW_DIR` and `STATUS_DIR`, and `FRAMES_DIR` for a camera that lists `frame.v1`.
- **Video buffer**: `python -m company1.video.buffer`.
  Needs the camera, ffmpeg, `AXIS_USER`, `AXIS_PASSWORD` and `VIDEO_BUFFER_DIR`.
- **Records follower**: `python -m company1.ingestion.records`.
  Needs `RAW_DIR`, `RECORDS_DIR` and the camera config.
- **Watcher**: `python -m company1.derivation.watch`.
  Needs `RECORDS_DIR`, `DERIVED_DIR`, `RULES_DIR` and the camera config.
- **Frame rules**, with Man down since #1265: `python -m company1.derivation.frame_rules`.
  Needs `FRAMES_DIR`, `DERIVED_DIR`, `RULES_DIR`, `DEFAULTS_DIR`, the camera config with `image`, and `BASELINE_DIR` for the copies of the baselines its detectors learn; runs on capture's computer ([AD-20](#ad-20)).
- **Statistical run**: `python -m company1.statistics.run run`.
  Needs `--records` and `--out`, the camera config, each camera's `statistics.json` and `high_speed.json` under `RULES_DIR`, `DEFAULTS_DIR` and its baselines in `BASELINE_DIR`.
- **Loader**: `python -m company1.store.load`.
  Needs `DERIVED_DIR` and `DATABASE_URL`.
- **Clip service**: `python -m company1.video.clips`.
  Needs ffmpeg, `VIDEO_BUFFER_DIR`, `CLIPS_DIR`, `RECORDS_DIR` and `DATABASE_URL`.
- **Query API**: `python -m company1.api.app`.
  Needs ffmpeg, `DATABASE_URL`, `CLIPS_DIR`, `VIDEO_BUFFER_DIR`, `SNAPSHOT_DIR`, `STATUS_DIR`, `RULES_DIR`, `DEFAULTS_DIR`, `BASELINE_DIR` and the camera config; `DETECTOR_CONFIG_DIR` only for statistics settings saved before #524.
- **Operator UI**: `npm run dev` in `src/frontend`, or the built files served by the Query API.
  Needs `VITE_API_URL`, or `UI_DIR` for the Query API.
- **Event store**: `docker compose up -d`.
  Needs Docker.
- **Sender**: `python -m company1.ingestion.sender`, on the lab computer beside capture.
  Needs `UPLINK_URL`, `UPLINK_USER`, `UPLINK_PASSWORD`, `UPLINK_RAW_SINCE` and the folders capture and the video buffer write (#724, [AD-23](#ad-23)).
- **Receiver**: `python -m company1.ingestion.receiver`, on staging behind `/uplink/` (#711).
  Needs the camera config, `RAW_DIR`, `FRAMES_DIR`, `VIDEO_BUFFER_DIR` and `STATUS_DIR`, and listens on `127.0.0.1:RECEIVER_PORT` (8001) (#710, [AD-23](#ad-23)).

Capture and the video buffer are the only processes that connect to the camera.
The Query API listens on `127.0.0.1:8000` by default, and the UI's development server on `http://localhost:5173`.
Settings are environment variables, listed in `.env.example` except for the optional `UI_DIR`, `VIDEO_SOURCE`, `RECEIVER_PORT` and `TESTING_PAGE_ENABLED` (#1180).
Sprint 2 added `DETECTOR_CONFIG_DIR`, `BASELINE_DIR` and `STATUS_DIR` ([AD-17](#ad-17), [AD-18](#ad-18), [Health checks](#health-checks)), sprint 3 `FRAMES_DIR` and `DEFAULTS_DIR` ([AD-02](#ad-02), [AD-09](#ad-09)), and sprint 4 the four `UPLINK_` settings ([AD-23](#ad-23)).

The clip service and the Query API must run on the video buffer's machine, because they read its files (`api/app.py`, `video/clips.py`).
The Query API also reads capture's status files, and the frame-based detectors capture's frame buffer, so capture, the video buffer, the clip service, the Query API and the frame-based detectors run on one computer (#324, [AD-20](#ad-20)).
The loader must see the detectors' output folder.
The Query API and every detector must use the same `RULES_DIR`, and every process that reads defaults the same `DEFAULTS_DIR` ([data model 01], "Saving through the Query API").

The replay check starts the video buffer, the records follower, the watcher, the loader, the clip service and the Query API as separate processes (`tests/ci/deploy.py`).

#### On the course cluster

The pipeline builds one container image from the repository and publishes it to the project's container registry (`docs/deployment/README.md`).
The image holds the backend, ffmpeg and the built UI (`Dockerfile`).

![The lab computer and the application on the course cluster](diagrams/course-cluster.png)

Capture and the video buffer never run on the cluster; they run only on a computer on the camera's network (#316).
The lab computer's sender uploads their files to the receiver in the pod, through the proxy location `/uplink/`, which has its own password, and the frame-based detectors run on the uploaded frames ([AD-20](#ad-20), [AD-23](#ad-23), #711).

- Staging has one application pod and one PostgreSQL pod, in the namespace `tddc88-2026-company1` ([ADR 0011]).
- The volume `data` holds the raw store, records, event files, configurations and statistics settings, baselines, clips, camera stills and camera status, and the uploaded video segments and frames are in the `emptyDir` volumes `video` and `frames`, which go with the pod (`deployment/k8s/base/app-statefulset.yaml`).
- Staging is `https://tddc88-company1-ht26-staging.kubernetes-public.it.liu.se`, deployed by every pipeline on `main`.
- The settings are in a ConfigMap, and the passwords in Secrets made from CI variables ([ADR 0012]).
- The cluster enforces NetworkPolicies since 2 November 2026: the proxy's port admits every source, and PostgreSQL admits only the application pod and also needs its password ([ADR 0011], #405).
- The statistical run is one more container of the pod (#201), and so are the receiver and the frame rules process, which runs Man down since #1265 (#711, [AD-16](#ad-16)).
- Staging's input is what the lab computer uploads; without uploads it shows only what is already on its volume ([open decision 20](#open-decisions)).

### Use case view

| User story | Functional requirements linked to it | What is built |
|---|---|---|
| [US-001] Wrong-direction notification | FR-001 to FR-005, FR-007 to FR-019, FR-049, FR-050, FR-109, FR-110, FR-113, FR-114, FR-183, FR-249 | The whole path with the grid rule: capture, records, watcher, loader, API, notification and clip. The statistical detector runs beside it, on the lab computer and as a container on staging (#201). On staging the path runs on the lab computer's uploads (#711, [AD-23](#ad-23)). |
| [US-002] Filter events | FR-035 to FR-040, FR-048, FR-065, FR-067, FR-159, FR-160, FR-215 | The Query API filters by camera, event type, class, detector and time interval. The Timeline page offers the last 1 hour, 6 hours, 24 hours or 7 days, and zooming. The Events page filters by camera, event type, including Man down, High speed and Camera obstruction, detector and time interval (#294, #268, #327, #516, #904, #1168). |
| [US-003] Open a detected event | FR-041 to FR-044, FR-052, FR-212, FR-214, FR-216 | The Events page shows an event's type, time, camera, clip and image, with the person's box drawn on the image ([AD-01](#ad-01), #328, #329), and for High speed and Camera obstruction also the detector and the reason (#920, #972, #1168). |
| [US-004] Long-dwell notification | FR-053 to FR-068, FR-076, FR-085, FR-116 | The statistical Long dwell detector and its baseline command are built and run in the pod (#297, #201, [AD-17](#ad-17), [AD-18](#ad-18)). The Events page detail shows a Long dwell event's detector (Statistical or Manual), duration and reason text (#267). |
| [US-005] Configure unintended directions | FR-001, FR-003, FR-032, FR-034, FR-048, FR-093, FR-103 to FR-110, FR-117, FR-118 | The Admin page draws a grid with a resolution choice over the camera still, lets the user mark cells, saves the rule through the API, opens it again and deletes it (#295, #410). The watcher applies the saved rule ([AD-09](#ad-09)). |
| [US-006] Unusual behaviour highlighting | FR-004, FR-014 to FR-018, FR-050 | The statistical direction detector and its baseline are built, and the event store keeps everything a detector writes, including the `anomaly` block (#158). |
| [US-007] Event video playback | FR-216, FR-249 | Clip playback, built under US-001 (FR-008, FR-010), for every event type; a camera-level event's image is cut without a track (#1167). |
| [US-008] Mark event as reviewed | FR-045 to FR-047, FR-051, FR-161, FR-217 | The Query API stores and returns the reviewed mark (#264). The Events page marks an event from its detail and shows each event's state in its row (#265, #266). Home and Timeline do not show it. |
| [US-009] Forbidden zone configuration and detection | FR-103 to FR-109, FR-111, FR-113, FR-114, FR-117, FR-118 | The Forbidden zone editor saves the rule (#272), and the frame rules evaluate it on every frame (#640, [AD-20](#ad-20)). |
| US-010 | FR-050 | As for US-001 and US-006, which FR-050 also links: the event store keeps everything a detector writes (#158). |
| [US-011] Manual Long dwell configuration and detection | FR-068, FR-103, FR-105 to FR-109, FR-112 to FR-114, FR-117, FR-118 | The Long dwell editor saves the time limit, the Query API warns at exactly 600 s (#273, #287), and the frame rules evaluate it on every frame (#640, [AD-20](#ad-20)). |
| US-012 | FR-050 | As for US-010. |
| [US-013] Select detector settings per camera | FR-097, FR-103, FR-115 | Built under US-005, US-009, US-011 and US-015, which these requirements also link. |
| [US-014] Baseline learning | FR-069, FR-070, FR-072 to FR-075, FR-077 to FR-079, FR-081, FR-083 to FR-085, FR-362 | The statistical run learns its baselines (#528 to #530), the Query API lists the direction and dwell baselines (#527), and the Admin page shows learning, the last update and the tracks per baseline, and warns while a baseline is too small (#512, #518). The check that records are kept is #594 ([AD-18](#ad-18)). |
| [US-015] Statistical parameter configuration | FR-076, FR-086 to FR-102, FR-115, FR-116, FR-119, FR-120, FR-184, FR-362 | The Admin page picks a camera (#347), and shows, changes and saves its statistics settings through the API, with each setting's label and help (#269 to #271, #292, #510). A save applies without a restart (#293), and each detector has a switch (#349), shown on top since #1111 ([AD-17](#ad-17)). The Admin page charts the baselines (#675, #887, #1102, #1104, #1229). |
| [US-017] Unavailable camera notification | FR-141 | Capture reports the frame connection, and the API and the UI show a stopped frame stream per camera (#600, [Health checks](#health-checks)). |
| US-018 | FR-138 to FR-140, FR-142, FR-143, FR-162 to FR-174 | Frames are captured into the buffer, pruned after 600 s, read by detectors and replayed (#595 to #599). The Man down detector runs on them live (#549, #552, #553, [AD-20](#ad-20)). |
| US-019 | FR-122, FR-123, FR-132 to FR-134, FR-285 | The tailgating configuration is saved and restored (#536, #537), and the Admin page edits its cells, time limits and switch and saves it (#513, #519, #638, #855, #856); a file saved before the passage settings counts as unconfigured (#851). |
| US-020 | FR-124 to FR-126, FR-136, FR-143 | The frame rules process finds each frame track's passage and flags potential tailgating at the follower's passage (#1239, [AD-20](#ad-20)), and the notification shows the passage interval (#857). |
| US-021 | None open: FR-127 to FR-131, FR-135, FR-137 and FR-182 were archived on 7 December 2026 | Retired in the specification. The statistical run paired tracks and flagged proximity anomalies (#541 to #545, #592) until #1292 removed it; the events already published stay readable. |
| US-022 | FR-195, FR-207 | As for US-027 and US-029, which these requirements also link. |
| US-023 | FR-142, FR-144 to FR-153, FR-176 to FR-181 | Man down's configuration route and checks (#550, #551) and its Admin form, feedback and help (#511, #514, #515, #517). |
| US-024 | FR-143, FR-154 to FR-161, FR-174, FR-175 | Man down events are published and delivered (#552), and the UI notifies, shows, filters and marks them (#516). |
| US-025 | FR-185, FR-186, FR-190 to FR-192, FR-213, FR-250, FR-251 | The High speed rule detects on frames with the shared speed calculation and publishes once per camera and track ID, at the first sustained exceedance (#916, #918, #900, #901, #1015, [AD-20](#ad-20)); its events are notified and filtered (#904). |
| US-026 | FR-185, FR-187 to FR-189, FR-191, FR-192, FR-213, FR-250, FR-251 | The baseline command builds High speed's baseline from completed tracks (#928), the statistical run flags against it (#929), and the Admin page shows its readiness and chart (#930, #1102). |
| US-027 | FR-193 to FR-195, FR-208 to FR-211 | Admin's High speed editor (#919) shows Rule-based and Statistical views for Human and Vehicle. Both views save the selected camera's complete configuration with its version (#917). The editor uses service metadata for defaults, ranges and help. Applying a new version (#902), save feedback (#903) and the limit shown against a camera reference (#1189) are built. |
| US-028 | FR-196 to FR-204, FR-213 | Camera obstruction counts activity in healthy frame windows (#1164), learns hourly baselines from frames (#1169) and publishes camera-level episodes (#1165, #1167) in the frame rules process ([AD-20](#ad-20)); the UI notifies, filters and reviews them (#1168). |
| US-029 | FR-205 to FR-211 | The Admin page edits and saves Camera obstruction's settings (#1166, #1170). |
| US-031 | FR-218 to FR-222, FR-230 to FR-236, FR-238, FR-287, FR-370, FR-371, FR-377, FR-378 | Gathering confirms groups on frames (#873, #874), learns its baseline from frames (#877, #1215), and scores, checks and publishes its events from frames only (#878 to #881, #1214, #1217). |
| US-032 | FR-239 to FR-245, FR-282, FR-284, FR-372 to FR-376 | The Gathering settings route, with its version and sensitivity level (#882, #883), applying a change with a rebuild (#885), the editor (#886, #1005) and the readiness (#887, #1216) are built. |
| US-033 | FR-246 to FR-248 | Gathering events are delivered with their evidence and group media (#888), and the UI notifies and shows them (#889). |
| US-034 | FR-252 to FR-260, FR-286 | The sampling, the count, the baseline, the decision and the event run in the frame rules from the defaults (#838 to #846, #848), restore after a restart (#847), are verified end to end (#849), and can be switched off per camera (#1146). |
| US-035 | FR-261 to FR-281, FR-288, FR-363 | The defaults file, the latches, the next-to and stopped-vehicle memory, the full exit and entry events, the edge margin and the second entry path run in the frame rules (#861 to #868), with the UI (#869), the default ranges (#937), the switch per camera (#1110), the late car entry filters (#1178) and the vehicle's box on the image (#1188). |
| US-036 | FR-289 to FR-296 | Dead Zone records each hour's Human presence from frames (#1076), suppresses its events without a baseline and reports readiness (#1077), and publishes an event at the first person in view in an hour that is almost always empty (#1078 to #1081); it restores its state after a restart (#1082), and the Admin page has its switch (#1181). |
| US-037 | FR-297 to FR-302, FR-304 to FR-314, FR-316, FR-333, FR-365 to FR-369 | Sudden scatter finds candidates on frames (#1218), learns its baseline from frames (#1219) and publishes its events with their clips (#1220); its completed-track version is removed (#1221). |
| US-038 | FR-317 to FR-326, FR-379 to FR-383 | The settings route and editor (#1142, #1143), the readiness from the frame baseline (#1222) and the warnings on the sample settings (#1223) are built. |
| US-039 | FR-327 to FR-332 | The UI shows, filters and reviews Sudden scatter events (#1139). |
| US-040 | FR-334 to FR-347, FR-364 | The frame normaliser keeps `carries_bag` (#1007), and bag handover runs in the frame rules process from its defaults file, with its person latch, bag state and meetings (#1008 to #1011), publishes its events (#1013), and is shown, filtered and switched per camera in the UI (#1012); #1227 fixed missed handovers. |
| US-041 | None open: FR-386 was archived on 7 December 2026 | Not built. |
| US-042 | FR-387, FR-389 | Not built (#1233, #1235). |
| US-043 | None open: FR-348 and FR-349 were archived on 7 December 2026 | Not built, and #1093 is still open; statistical Long dwell and High speed events carry `frame_track_ids` (#1091, #1092, [ADR 0023]). |
| US-044 | None open: FR-350 to FR-361 were archived on 7 December 2026 | Not built, and #1094, #1095 and #1097 to #1099 are still open. |
| US-045 | FR-390 to FR-399 | The Query API serves each detector's baseline as chart data (#1257), and the Admin page charts Sudden scatter, Overcrowding and Camera obstruction (#1258 to #1260). FR-394 to FR-399 have no issue of their own. |
| US-046 | FR-400 to FR-414 | Not built: [ADR 0024] is accepted, and the tests of #1285 to #1289 are written. |

The links come from GitLab as it is on 7 December 2026, and from the list of 8 October 2026 for FR-001, FR-003, FR-004 and FR-014 to FR-034, whose text on GitLab named no story; FR-004 and FR-014 to FR-018 now name US-006 there.
The titles of US-018 to US-046 are in chapter 2 of the [System Specification].
No open requirement on GitLab links US-016, US-021, US-030, US-041, US-043 or US-044.

### Direction for sprint 3

The diagram shows every event type with its detectors in sprint 3, after the [direction from Axis](#direction-after-sprint-1) and the [sprint 3 requirements](#sprint-3).
Every part is built.
All configuration goes from the Admin page through the Query API into one store ([AD-09](#ad-09)), every detector writes its own event file, and the one loader reads them all ([AD-06](#ad-06)).
Each detector reads one of three inputs: completed tracks, pairs of completed tracks, or frames.

![Event types and their detectors in sprint 3](diagrams/direction-sprint-3.png)

| Event type | Rule detector | Statistical detector |
|---|---|---|
| Wrong direction | Built, on completed tracks (FR-003, FR-110, CT2) | Built, on completed tracks (FR-004, CT3) |
| Long dwell | Built, on frames (FR-112, #640, CT2's requirement) | Built, on completed tracks (FR-053 to FR-063, #297, CT3) |
| Forbidden zone, Axis's wrong zone | Built, on frames (FR-111, #640, CT2's requirement) | No requirement |
| Two people close together | Tailgating, built on pairs of completed tracks (FR-124 to FR-126, #591, CT2) | Proximity, built on pairs of completed tracks (FR-127 to FR-131, #592, CT2) |
| Man down | Built, on frames (FR-162 to FR-176, #553, CT4) | No requirement |

Tailgating and proximity are the rule and the statistical detector for the same situation, so Axis's wish that rules and statistics work side by side holds for three of the five event types.
How a rule event and a statistical event of one person could strengthen each other is still open ([open decision 19](#open-decisions)).

Sprint 3 bore out three things in the design.
Event files are named by event type and detector, so the three new event types added a file each and changed no other file or the loader ([data model 01], section 9.4).
The event id contains the event type and the detector, so events of new types cannot collide with existing ones ([data model 01], section 9.3).
Every completed-track detector reads the same records, and every frame detector the same frame records, so a new one needs no change in Ingestion ([AD-03](#ad-03)).

### Direction for sprint 4

The diagram shows every event type with its detectors in sprint 4 ([Sprint 4](#sprint-4)), as built on 7 December 2026.
Every part is built.
Staging gets its input from the lab computer ([AD-23](#ad-23)), the frame rules process runs every new frame detector, and each statistical detector learns from what one sample is ([AD-20](#ad-20)).

![Event types and their detectors in sprint 4](diagrams/direction-sprint-4.png)

| Event type | Rule detector | Statistical detector |
|---|---|---|
| Wrong direction | Built, on completed tracks | Built, on completed tracks |
| Long dwell | Built, on frames | Built, on completed tracks |
| Forbidden zone, Axis's wrong zone | Built, on frames | No requirement |
| Tailgating, a passage soon after another | Built, on frames (CT2, #1239), after pairs of completed tracks (#854) | No requirement |
| Proximity, two people close together | No requirement | Removed on 7 December 2026, because US-021 was retired (#1292) |
| Man down | Built, on frames | No requirement |
| Vehicle exit and entry | Built, on frames, with full event, second entry path and UI (CT3, #864 to #869) | No requirement |
| High speed | Built, on frames (CT5, #918) | Built, on completed tracks (CT5, #928, #929) |
| Gathering | No requirement | Built, on frames only (CT4, #873 to #881, #1214) |
| Overcrowding | No requirement | Built, on frames (CT2, #846, #848) |
| Camera obstruction | No requirement | Built, on frames (CT5, #1164 to #1170) |
| Dead Zone, a person at an hour when nobody is usually there | No requirement | Built, on frames (CT2, #1075 to #1082) |
| Bag handover | Built, on frames (CT3, #1011, #1013) | No requirement |
| Sudden scatter | No requirement | Built, on frames (CT4, #1218 to #1223); the completed-track version built first is removed |

Rules and statistics work side by side for three event types: Wrong direction, Long dwell and High speed.

[System Specification]: ../system-specification/01-purpose-and-scope.md
[Test Plan]: ../test-plan/01-test_plan.md
[data model 01]: ../design/01-data-model.md
[data model 02]: ../design/02-data-model-statistics.md
[ADR 0007]: ../decisions/0007-single-loader.md
[ADR 0008]: ../decisions/0008-video-timed-by-host-clock.md
[ADR 0009]: ../decisions/0009-track-completed-records-as-files.md
[ADR 0010]: ../decisions/0010-forbidden-movement-rules-as-json-files.md
[ADR 0011]: ../decisions/0011-deployment-topology-and-environments.md
[ADR 0012]: ../decisions/0012-kustomize-for-kubernetes-manifests.md
[ADR 0013]: ../decisions/0013-statistical-detector-config-fingerprint.md
[ADR 0014]: ../decisions/0014-statistics-settings-per-camera.md
[ADR 0015]: ../decisions/0015-statistical-run-keeps-published-events.md
[ADR 0016]: ../decisions/0016-rule-configurations-per-camera-and-type.md
[ADR 0018]: ../decisions/0018-frames-through-a-rolling-buffer.md
[ADR 0019]: ../decisions/0019-pairs-of-completed-tracks.md
[ADR 0020]: ../decisions/0020-lab-uplink-to-staging.md
[ADR 0021]: ../decisions/0021-statistical-detectors-on-frames.md
[ADR 0022]: ../decisions/0022-who-an-event-is-about.md
[ADR 0023]: ../decisions/0023-incidents.md
[ADR 0024]: ../decisions/0024-visual-check-of-the-camera-view.md
[SC-001]: ../system-specification/04-system-constraints.md#sc-001
[SC-002]: ../system-specification/04-system-constraints.md#sc-002
[SC-004]: ../system-specification/04-system-constraints.md#sc-004
[SC-005]: ../system-specification/04-system-constraints.md#sc-005
[SC-006]: ../system-specification/04-system-constraints.md#sc-006
[SC-008]: ../system-specification/04-system-constraints.md#sc-008
[SC-009]: ../system-specification/04-system-constraints.md#sc-009
[SC-010]: ../system-specification/04-system-constraints.md#sc-010
[SC-011]: ../system-specification/04-system-constraints.md#sc-011
[SC-012]: ../system-specification/04-system-constraints.md#sc-012
[SC-013]: ../system-specification/04-system-constraints.md#sc-013
[SC-014]: ../system-specification/04-system-constraints.md#sc-014
[IF-001]: ../system-specification/05-interfaces.md#if-001
[IF-002]: ../system-specification/05-interfaces.md#if-002
[IF-006]: ../system-specification/05-interfaces.md#if-006
[IF-007]: ../system-specification/05-interfaces.md#if-007
[US-001]: ../system-specification/02-user-stories.md#us-001
[US-002]: ../system-specification/02-user-stories.md#us-002
[US-003]: ../system-specification/02-user-stories.md#us-003
[US-004]: ../system-specification/02-user-stories.md#us-004
[US-005]: ../system-specification/02-user-stories.md#us-005
[US-006]: ../system-specification/02-user-stories.md#us-006
[US-007]: ../system-specification/02-user-stories.md#us-007
[US-008]: ../system-specification/02-user-stories.md#us-008
[US-009]: ../system-specification/02-user-stories.md#us-009
[US-011]: ../system-specification/02-user-stories.md#us-011
[US-013]: ../system-specification/02-user-stories.md#us-013
[US-014]: ../system-specification/02-user-stories.md#us-014
[US-015]: ../system-specification/02-user-stories.md#us-015
[US-017]: ../system-specification/02-user-stories.md#us-017
