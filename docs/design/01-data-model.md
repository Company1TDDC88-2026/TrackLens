# Tracklens Data Model

**Project:** Axis Communications, from metadata to knowledge
**Author:** Prithvi Raj A, Architect
**Status:** Draft v0.41, revised 6 December 2026 to record that statistical proximity is no longer detected or configured, while its published events stay readable (sections 1, 4.2, 5, 8 and 9; #1292). Draft v0.40, revised 1 December 2026 to describe shared Testing sessions and their API (sections 6 and 8, #1180, #1182, #1096, #1107). Draft v0.39, revised 30 November 2026 to record that Tailgating is built on frames and the watcher no longer evaluates it (sections 4.2, 5 and 9.4; #1239). Draft v0.38, revised 30 November 2026 to record that Tailgating moves to frames (sections 4.2 and 5; ADR 0021, update of 2026-11-30; #1238). Draft v0.37, revised 30 November 2026 to record the vehicle's box on vehicle exit and entry events and their event image (sections 4.2, 7 and 9.4, #1188). Draft v0.36, revised 26 November 2026 to record that Sudden scatter and Gathering move to frames, so their events will have a clip and an image, and that their sample settings are set at installation (sections 4.2 and 5; ADR 0021, updates of 2026-11-25 and 2026-11-26; #1173). Draft v0.35, revised 25 November 2026 to record the Dead Zone event and its producer (sections 4.2 and 9.4, #1081). Draft v0.34, revised 25 November 2026 to record how the operator UI shows Sudden scatter as a group (section 9.4, #1139). Draft v0.33, revised 25 November 2026 to record the Sudden scatter event type and its delivery (section 4.2, #1138). Draft v0.32, revised 24 November 2026 to record the Sudden scatter settings route, its required version and its errors with allowed values (section 5, #1142). Draft v0.31, revised 24 November 2026 to record the bag handover event, its one event per receiver and bag gain, and its producer (sections 4.2, 5 and 9.4, #1013). Draft v0.30, revised 23 November 2026 to record Gathering's `learning_enabled` setting, its frozen baseline and the route's checks (section 5, #1014). Draft v0.29, revised 22 November 2026 to record the vehicle exit and entry events and producer (sections 4.2 and 9.4, #865). Draft v0.28, revised 19 November 2026 to record Gathering's event image at the group's moment and box, and the CT1/CT4 delivery handoff (sections 7 and 9.4, #888). Draft v0.27, revised 19 November 2026 to record canonical Gathering payloads and crash-safe publication to separate producer files (sections 4.2 and 9.4, #881). Draft v0.26, revised 19 November 2026 to record what is built on that day in the introduction, and that ADR 0022's rules are partly built (section 4.2). Draft v0.25, revised 18 November 2026 to record the live High speed rule producer (section 9.4, #918). Draft v0.24, revised 18 November 2026 to record the Gathering settings route, its sensitivity level and required version (section 5) (#883). Draft v0.23, revised 18 November 2026 to record High speed event fields and snapshot publication (sections 4.2 and 9.4, #901). Draft v0.22, revised 18 November 2026 to record Gathering live confirmation, its committed state and handoff (#874). Draft v0.21, revised 16 November 2026 to name Gathering's two event files and that a group's id does not include its members (section 4.2, ADRs 0021 and 0022). Draft v0.20, revised 16 November 2026 to cite the sprint 4 requirements on GitLab in section 4.2 (#828). Draft v0.19, revised 16 November 2026 to record the sprint 4 decisions on who an event is about as agreed, not built (sections 4.2 and 9.3, ADR 0022), the changes #640 made to sections 4.2, 5 and 9.4 on 12 November 2026, and the parts built since that still read "not built" (sections 4.2, 5, 7, 8 and 9) (#723). Draft v0.18, revised 13 November 2026 to record the Man down defaults from the live camera tests (section 5) (#606). Draft v0.17, revised 11 November 2026 to record separate frame delivery status and recovery (section 8) (#600). Draft v0.16, revised 10 November 2026 to record the Man down producer and CT1/CT5 delivery handoff (section 9.4) (#552). Draft v0.15, revised 10 November 2026 to record that the Man down configuration route and its checks are built (section 5) (#551). Draft v0.14, revised 10 November 2026 to record how the Man down configuration's checks are used (section 5) (#550). Draft v0.13, revised 10 November 2026 to record the frame message's `track_events`, the keys the camera leaves out and its message rate (section 3.2) (#597). Draft v0.12, revised 10 November 2026 to record CT4's Man down configuration, its defaults and how a saved version takes effect (section 5), and the measured ratio of a Man down event (section 4.2) (#547). Draft v0.11, revised 10 November 2026 to record ADR 0018 as accepted, after the requirements owners decided R1 and R2 (sections 3.2, 5 and 9.4) (#581). Draft v0.10, revised 9 November 2026 to record the camera config's `image` (section 5) and how frames reach frame-based detectors (sections 3.2 and 9.4), proposed in ADR 0018. Draft v0.9, revised 9 November 2026 to record, for sprint 3, the statistics file beside the rule files, the synced save, the version check for rule saves, one defaults file per type and an own file for each new event type (section 5), and the 409 of a rule save (section 8) (ADR 0016, update of 2026-11-08) (#509). Draft v0.8, revised 9 November 2026 to record the event types `man_down`, `tailgating` and `proximity` (section 4.2), the second track in the event id (section 9.3) and what the camera's frame ids refer to (section 3), as decided with CT1 for FR-143 (#468). Draft v0.7, revised 16 October 2026 to record one notification per event (sections 9.1 and 9.9), the "no image" record of FR-052 (section 7) and CT1's error answers (section 8) (#369). Draft v0.6 of 14 October 2026 recorded the event image, ADR 0016 as accepted, and withdrawals and clip transfer as deferred (#330).

This is the contract between all workstreams. Once agreed, every team builds
against these shapes.

This file lives in the repo so it changes through merge requests together with
the code. The event store columns themselves are defined by the migrations in
`src/main/python/company1/store/migrations/versions/`; when the two disagree,
fix whichever is wrong in the same merge request.

Sections 3, 4.1, 4.4 and 4.5 are replaced by
`docs/design/02-data-model-statistics.md` (data model 02). Section 9 holds the
contract for detection events from CT2 and CT3 (#158). Each point there carries
a status and an owner.

What is built today: the `micro_event` table and its loader, the clip fields
and the event image, the Query API response, the configurations of section 5,
and the event contract of section 9 except withdrawals and clip transfer,
which are deferred (#190, #191). On 19 November 2026 these event types of
section 4.2 publish events: `wrong_direction`, `long_dwell`, `forbidden_zone`,
`man_down`, `tailgating`, the `high_speed` rule, `vehicle_exit`
and `vehicle_entry`, plus `gathering` from frames or completed tracks (#881).
The `overcrowding` event is built but does not run yet
(#846, #848). The statistical `high_speed` and the missing track id of
section 9.3 are not built. `camera_obstruction` publishes from the frame
rules process (#1165). The tables of sections
4.1, 4.3 and 4.5 and the example config in section 5 are not built.

---

## 1. Conventions

- All coordinates are **normalised image space, 0 to 1**. `left`, `right`,
  `top`, `bottom` are box edges. Position means box centre unless stated.
- All timestamps are **ISO 8601 UTC with microseconds**, as the camera emits
  them. Example: `2026-09-18T13:23:14.734949Z`.
- `event_time` always comes from the camera. Never from the clock of the machine
  running the code.
- Every derived record carries `config_version`. Nothing derived is written
  without it.
- Identifiers from the camera are UUID strings. Identifiers we create are
  deterministic, so reprocessing produces the same ids.

---

## 2. Entity relationships

The diagram shows what the system stores today. `MICRO_EVENT` and
`LOAD_PROGRESS` are PostgreSQL tables; everything else is a file.

```mermaid
erDiagram
    TRACK_COMPLETED ||--o{ MICRO_EVENT : "flagged as"
    RULE ||--o{ MICRO_EVENT : "config_version of rule events"
    BASELINE ||--o{ MICRO_EVENT : "baseline_id of statistical events"
    BASELINE ||--|| BASELINE_MANIFEST : "described by"
    TRACK_COMPLETED }o--o{ BASELINE : "counted in"
    MICRO_EVENT ||--o| CLIP : "clip_path"

    TRACK_COMPLETED {
        string record_id PK
        int camera_id
        int schema_version
        timestamp published_at
        string raw_ref
        uuid track_id
        string class_type
        timestamp start_time
        timestamp end_time
        array path
    }

    REJECTION {
        string rejection_id PK
        string host
        int camera_id
        string raw_ref
        string reason
    }

    RULE {
        int camera_id PK
        string version
        json grid_resolution
        array source_cells
        array destination_cells
    }

    BASELINE {
        string id PK
        int camera_id
        string dataset_id
        int schema_version
        int k
        int n
        array counts
        timestamp built_at
    }

    BASELINE_MANIFEST {
        array hours
        array record_ids
        string config_version
        string baseline_sha256
    }

    MICRO_EVENT {
        string event_id PK
        uuid object_track_id
        int camera_id
        string event_type
        string detector
        timestamp event_time
        jsonb bounding_box
        string class_type
        string zone_id
        uuid related_track_id
        jsonb attributes
        jsonb anomaly
        int schema_version
        string config_version
        string clip_status
        text clip_path
        timestamp clip_start_time
        text source_file
        bigint seq
    }

    LOAD_PROGRESS {
        text path PK
        bigint byte_offset
        bigint mtime_ns
        text read_sha256
    }

    CLIP {
        text clip_path PK
    }

    CAMERA_STILL {
        int camera_id PK
    }
```

| Entity | Where | Defined in |
|---|---|---|
| `TRACK_COMPLETED`, `REJECTION` | Records files, written by the records follower | Data model 02, sections 3 and 5.1 |
| `RULE` | `<RULES_DIR>/<namespace>/<camera_id>/<type>.json` | Section 5 |
| `BASELINE`, `BASELINE_MANIFEST` | Files written by the baseline command | Data model 02, sections 2.5 and 2.6 |
| `MICRO_EVENT`, `LOAD_PROGRESS` | PostgreSQL | Sections 4.2 and 6 |
| `CLIP` | `<CLIPS_DIR>/<event_id>.mp4` | Section 7 |
| Video segments | `<VIDEO_BUFFER_DIR>/<camera_id>/`, one folder per camera (AD-19) | `company1.video.segments` |
| `CAMERA_STILL` | `<SNAPSHOT_DIR>/<camera_id>.jpg`, one per listed camera, taken from its video folder | `docs/deployment/README.md` |

Not stored: track features and anomaly scores (sections 4.1 and 4.5). A
statistical detector computes them per track, and a flagged track's values go
into its event's `anomaly` block (data model 02, section 11, question 14).
The `relation` of section 4.3 is not built, and is dropped (section 4.2).

---

## 3. Raw layer

Replaced by data model 02, sections 3 and 4, which define the `track_completed`
record and its mapping from the camera message. Section 12 of data model 02
defines frame records; sections 3.2 and 3.3 below describe the camera messages.

The raw store is written by Capture, never modified, and read by replay.

Completed tracks go to the raw store. As R1 allows (#463), `frame.v1` goes
only to the separate frame buffer of ADR 0018 (#595), never to the raw store.
The static attribute topic remains forbidden (SC-005).

### 3.1 Raw track, from `com.axis.scene.object_track.v1`

Stored as received, one JSON object per line.

| Field | Type | Note |
|---|---|---|
| `channel_id` | int | Camera channel |
| `id` | uuid | The track identifier |
| `start_time` | timestamp | |
| `end_time` | timestamp | |
| `duration` | float | Seconds |
| `classes[]` | array | `type` (Human, Head, Bike), `score`, plus class-specific fields such as `face_visible` |
| `parts[]` | array | `object_track_id` of each original track combined into this one. Kept in the record as `frame_track_ids` (data model 02, section 3.2). See below. |
| `path[]` | array | One entry per 100 ms: `bounding_box` and `timestamp` |

`parts[]` does not link a Head track to its Human track. Axis describes it as
the "original object tracks combined to create this track"
([Object Track](https://developer.axis.com/analytics/axis-scene-metadata/reference/data-formats/analytics-data-format/object-track/)).
In the recordings of 6 November 2026, 238 tracks had 239 parts, and no part
was another track's `id`. The ids in `parts[]` are taken to be the ids that
`frame.v1` detections carry (section 3.2). CT1 confirms this on the first real
frames (#468).

### 3.2 Raw detection, from `com.axis.scene.frame.v1`

Capture writes these messages unchanged to
`<FRAMES_DIR>/<camera_id>/<YYYYMMDDTHHMMSS.ffffff>Z.jsonl`, outside the raw
store (#595, ADR 0018). `FRAMES_DIR` defaults to `data/live/frames`. A new file
starts once the newest file is at least 10 s old, measured by the capture
computer's UTC clock; a clock rollback keeps the newest file. Retention
cleanup is #596, which must be deployed together with #595. Detectors read
the frame record of data model 02, section 12, not this message.

| Field | Type | Note |
|---|---|---|
| `timestamp` | timestamp | Frame time, with microseconds |
| `channel_id` | int | |
| `detections[]` | array | Each with `object_track_id`, `bounding_box` and `class`; `class` can be missing. Left out when nothing is in view |
| `track_events[]` | array | Each with `type` and `object_track_id`; the only type seen is `TrackEnded`. Left out when there are none |

Arrives at 10 messages a second while anything is in view, and as one empty
message every 2.0 s otherwise (data model 02, section 12.5).

A detection's `object_track_id` is the "reference to the object track that
this detection belongs to" (Axis,
[Basic types](https://developer.axis.com/analytics/axis-scene-metadata/reference/data-formats/analytics-data-format/basic-types/)).
It is not the `id` of the completed track in section 3.1. A Man down event
carries it as its `object_track_id` (section 4.2).

### 3.3 Track attributes, from `com.axis.scene.frame.experimental.static.v0`

Not captured (#318).

The only source of these fields. Joined to tracks on `object_track_id`.

| Field | Type | Note |
|---|---|---|
| `object_track_id` | uuid | Join key |
| `carries_bag` | bool | Required for the bag handover case |
| `moving` | bool | |
| `confidence_group` | string | |
| `upper_clothing_color` | string | Singular here, plural in `frame.v1` (confirm) |

Experimental topic.

---

## 4. Derived layer

### 4.1 `track_features`

Replaced by data model 02, section 8.2.

One row per completed track. Feeds both baselines and scoring.

| Field | Type | Note |
|---|---|---|
| `camera_id` | int | |
| `object_track_id` | uuid | Primary key with camera |
| `class_type` | string | Human, Head, Bike |
| `start_time` | timestamp | |
| `end_time` | timestamp | |
| `hour_of_day` | int | Derived, used as baseline key |
| `duration_s` | float | |
| `avg_speed` | float | Frame fractions per second |
| `peak_speed` | float | |
| `stop_count` | int | |
| `total_dwell_s` | float | |
| `heading_changes` | int | |
| `path_irregularity` | float | Path length over straight-line distance |
| `start_position` | point | Normalised |
| `end_position` | point | Normalised |
| `carries_bag` | bool, nullable | From the attribute join |
| `config_version` | string | |

Speeds are in normalised image units, not metres. Baselines are therefore per
camera and thresholds are not transferable between cameras.

### 4.2 `micro_event`

Discrete facts with timestamps. This is what the operator UI lists.

| Field | Type | Note |
|---|---|---|
| `event_id` | string | Deterministic, see below |
| `camera_id` | int | |
| `object_track_id` | uuid | The track's `track_id`. For `man_down`, `forbidden_zone` and rule-based `long_dwell`, the frame detection's `object_track_id`; for two-track events, the smaller of the two ids (below). Sprint 4, agreed, not built: the track the event is about, and null for a camera-level event (ADR 0022, below) |
| `event_type` | string | See enum below |
| `event_time` | timestamp | Camera time |
| `bounding_box` | jsonb | Position at the moment of the event |
| `class_type` | string | |
| `zone_id` | string, nullable | For zone events |
| `related_track_id` | uuid, nullable | The second track of a `proximity` event (below). Null otherwise; `tailgating` names its leader in `attributes.leader_track_id` (ADR 0022, #854) |
| `attributes` | jsonb | Class-specific extras |
| `clip_status` | string | `pending`, `ready`, `partial` or `unavailable`, see section 7 |
| `clip_path` | text, nullable | Filled in later by the clip service |
| `clip_start_time` | timestamp, nullable | So the UI can seek to the event |
| `config_version` | string | |
| `detector` | string, nullable | `rule` or `statistical`, see section 9.2 |
| `anomaly` | jsonb, nullable | Null for rule events, see section 9.2 |
| `schema_version` | int, nullable | See section 9.2 |
| `source_file` | text, nullable | Loader only, see section 9.2 |
| `reviewed_at` | timestamp with time zone, nullable | When the operator first marked the event as reviewed; null if not. Built in migration `0006`, see below |
| `image_path` | text, nullable | The event's image, `clips/<event_id>.jpg`; null until it exists. Built (#328), see section 7 |
| `deleted_at` | timestamp with time zone, nullable | When the operator deleted the event; null if not. Built in migration `0008` (#949), see below |

`event_id` is the hash defined in section 9.3. It is deterministic, so
reprocessing the same data with the same config produces identical ids and
nothing duplicates.

**Event types:** `started`, `stopped`, `long_dwell`, `entered_zone`,
`exited_zone`, `crossed_line`, `sharp_turn`, `wrong_direction`,
`forbidden_zone`, `man_down`, `tailgating`, `proximity`, `high_speed`,
`vehicle_exit`, `vehicle_entry`, `bag_handover`, `blocked_view`.

Wrong way remains a completed-track rule. Forbidden zone and manual Long dwell
use frame observations (#640, FR-109/FR-111/FR-112/FR-113), and can fire before
a completed track exists. Their `object_track_id` is the frame detection's id;
the loader, API, UI and event image require no completed-track record.
Both can publish independently for the same camera and frame track.
`event_time` and `bounding_box` are those of the triggering observation;
`schema_version` comes from its frame record, `config_version` from the saved
rule. Both use `class_type: Human`, `detector: rule`, `anomaly: null` and
`zone_id: null`. Forbidden zone has empty attributes; manual Long dwell has
`duration_s` (elapsed time at detection) and `limit_s` (saved `max_seconds`).
The statistical Long dwell event remains defined in data model 02, section 2.9.

**Man down, tailgating and proximity** (FR-143). Decided by the architect on
9 November 2026, on CT1's questions A2 and A4 (#468). Man down event mapping
and delivery are built by #552 (section 9.4); the other producers remain separate.

| `event_type` | `detector` | File (section 9.4) | `related_track_id` | Extra fields |
|---|---|---|---|---|
| `man_down` | `rule` | `man_down.rule.jsonl` | null | `attributes.ratio`: the height-to-width ratio of data model 02, section 12.4, at `event_time`, rounded to two decimals |
| `tailgating` | `rule` | `tailgating_frames.rule.jsonl` (#1239); `tailgating.rule.jsonl` keeps the events published from completed tracks | null | `attributes.leader_track_id`, and `attributes.time_difference_s`: the positive seconds from the leader's passage to the follower's (FR-126, #854) |
| `proximity` | `statistical` | `proximity.statistical.jsonl` | The second track | `attributes.min_distance` and `anomaly` (FR-131) |

- All three carry `zone_id` null and `class_type` `Human`.
- **Man down** fires before its track has ended (FR-165), so no
  `track_completed` record exists yet. Its `object_track_id` is the
  `object_track_id` of the frame detection (section 3.2). Once the track has
  ended, the event's track is the record whose `frame_track_ids` holds that id,
  so the event needs no link column. `event_time` is the first observation of
  the lying interval (FR-171), and `bounding_box` is the box at that time.
  `schema_version` is the version of the frame record the event was built
  from, and `config_version` is the version of the camera's Man down
  configuration (FR-174). The event image uses the event's own moment and box,
  because no track record carries this id (section 7, FR-052).
- **Tailgating** (FR-126, #854, ADR 0022) is about the follower. Its events
  come from the frame rules process (#1239, ADR 0021, update of 2026-11-30)
  and name frame tracks: `object_track_id` is the follower's frame track,
  `attributes.leader_track_id` the leader's, and `event_time` and
  `bounding_box` are the `frame_time` and box of the follower's passage.
  `schema_version` is the frame record's. `event_id` is built from these
  fields without the leader, so each follower passage gives one event.
  `tailgating.rule.jsonl` keeps the events published from completed tracks,
  which name completed tracks.
- **Proximity's two tracks.** `object_track_id` is the smaller of the two track
  ids and `related_track_id` the larger, both compared as lowercase strings. A
  pair therefore gives the same event whichever track the detector took first.
  `bounding_box` is the box of `object_track_id` at `event_time`.
- **`min_distance`** is proximity's distance. Its unit is that of the proximity
  threshold setting, which CT2 states in its defaults file.
- **Proximity's `anomaly`** has the form of the statistical Long dwell event
  (data model 02, section 2.9). `feature_name` is `min_distance`, `value` the
  measured distance, `score_type` `percentile_rank`, and it carries
  `percentile_rank`, `threshold` and `baseline_id`. A pair is flagged at or
  below the threshold (FR-130), the opposite direction from Long dwell, so the
  `reason` says "closer than".
- **Proximity is its own type**, not the statistical detector of tailgating,
  because it measures the whole view, regardless of the tailgating zone
  (FR-127).
- **Proximity is no longer produced** (#1292): US-021 and FR-127 to FR-131,
  FR-135, FR-137 and FR-182 were retired on 3 December 2026. The events
  already in `proximity.statistical.jsonl` keep the form above and are still
  loaded, served and shown (ADR 0015).
- The planned `near_other_track` type and the `relation` table of section 4.3
  are dropped. Two-track events use `related_track_id`, which the loader and
  the API already carry (FR-143).

**Who an event is about, sprint 4.** Decided by the architect on
16 November 2026 for the sprint 4 requirements, on GitLab since that day
(FR-125, FR-126, FR-204, FR-212, FR-235, FR-236, FR-260, FR-272) (ADR 0022);
partly built: the roles of tailgating (#854) and vehicle exit and entry
(#864), Overcrowding's group (#846) and Gathering's group (#881) are built;
the camera-level event is not.

- `object_track_id` is the track the event is about, and `bounding_box` and
  `event_time` are that track's.
- `related_track_id` is only for two tracks without roles, as in `proximity`.
- A track with a role goes in `attributes` as `<role>_track_id`, and
  `related_track_id` stays null.
- A group names its smallest member, compared as lowercase strings, lists every
  member in `attributes.track_ids`, and has the box around all of them.
- A camera-level event has a null `object_track_id` and the whole image as its
  box, `{"left": 0, "top": 0, "right": 1, "bottom": 1}`. This needs a migration
  that drops `NOT NULL` from the column, `event_id` accepting a missing track
  id (section 9.3), the API's field becoming optional and the UI handling null.
- Facts of one type go in `attributes` and statistical evidence in `anomaly`.
  No column is added.

| `event_type` | `detector` | `object_track_id` | `attributes` named so far | `bounding_box` | Team |
|---|---|---|---|---|---|
| `tailgating` (changed, built #854, on frames #1239) | `rule` | The follower's frame track | `leader_track_id` (the leader's frame track), `time_difference_s` | The follower's at its passage, which is also `event_time` | CT2 |
| `vehicle_exit` | `rule` | The person's frame track | `vehicle_track_id`, `distance`, `vehicle_bounding_box` | The person's at its first observation | CT3 |
| `vehicle_entry` | `rule` | The person's frame track | `vehicle_track_id`, `distance`, `vehicle_bounding_box` | The person's at its last observation | CT3 |
| `bag_handover` (built #1013) | `rule` | The receiver's frame track | `giver_track_id`, and `meeting_time`: the `frame_time` of the pair's first meeting frame (FR-343) | The receiver's at its first bag report after the meeting, which is also `event_time` (FR-342) | CT3; null `related_track_id`, `zone_id` and `anomaly`, `class_type: Human`; `config_version` is the defaults file's version (section 5) |
| `gathering` (built #881) | `statistical` | The smallest member at the group's moment, compared as lowercase strings; frame IDs on frames, completed-track IDs on tracks | All sorted members in `track_ids`; null `related_track_id` and `zone_id`, `class_type: Human` | Around all members at the group's moment, UTC with six decimals, the first time it has stayed for `t_confirm` | CT4; `gathering.statistical.jsonl` from the statistical run and `gathering_frames.statistical.jsonl` from the frame rules process; `anomaly` in section 9.4 |
| `overcrowding` (built #846) | `statistical` | The smallest track counted in the first high frame | `track_ids` | Around everyone counted in that frame | CT2; `anomaly` in section 9.4 |
| `high_speed` | `rule` | The frame track | `confirmation_time`, `speed`, `speed_unit`, `threshold` | The track's | CT5 |
| `high_speed` | `statistical` | The completed track | `confirmation_time`, `speed`, `speed_unit`, `threshold`, `baseline_id`, `percentile`, `frame_track_ids` | The track's | CT5 |
| `camera_obstruction` (built #1165) | `statistical` | Null | `confirmation_time` (end of the last empty window), `window_s`, `windows`, `observed_counts`, `expected_lower_percentile_count`, `baseline_samples` | The whole image, at the start of the first empty window | CT5; shown as "Suspected camera obstruction"; null `class_type`, `zone_id` and `related_track_id`; `anomaly` in section 9.4 |
| `blocked_view` (built #1287) | `rule` | Null | `confirmation_time`, `confirmation_seconds`, `usable_regions`, `changed_regions`, `region_losses`, `reference_version` | The whole image, at the indexed start of the first blocked segment | CT5; null `class_type`, `zone_id`, `related_track_id` and `anomaly` |
| `sudden_scatter` (built #1134) | `statistical` | The smallest ID among the members accelerating away, compared as lowercase strings; a representative of the group, not one person | `track_ids` (all sorted accelerating members), `origin`; null `related_track_id` and `zone_id`, `class_type: Human` | Around the accelerating members at the origin moment | CT4; `sudden_scatter.statistical.jsonl` from the statistical run; served by the existing loader, event API and feed (#1138); `anomaly` and fields in 02, section 12.22 |
| `dead_zone` (built #1081) | `statistical` | The smallest Human track in the triggering frame, compared as lowercase strings | `track_ids` (every track Human under FR-253 in that frame); null `related_track_id` and `zone_id`, `class_type: Human` | Around those tracks in that frame | CT2; `dead_zone.statistical.jsonl` from the frame rules process; `anomaly` in section 9.4 |

**Blocked camera view** (FR-412) uses the shared camera-level `event_id` with
the camera ID, `event_type: blocked_view`, `detector: rule`, schema version 1,
the saved `config_version` and `event_time`. The two timestamps are UTC with
six fractional digits and a trailing `Z`. The `event_time` is the first
blocked segment's indexed start. The `confirmation_time` is the confirming
segment's indexed start, and `confirmation_seconds` is the saved duration.
The two region counts and `region_losses` describe the confirming sample.
Losses are fractions from 0 to 1, keyed by zero-based region index in row-major
order. The `reference_version` identifies the numeric edge reference by its
content hash. The process publishes to `blocked_view.rule.jsonl` through the
shared snapshot writer. Recovery keeps the published event intact.

*Changing (ADR 0021, updates of 2026-11-25 and 2026-11-26): Sudden scatter
and Gathering move to frames, so their events will come from the frame rules
process with a clip and an image. CT4 rewrites the `sudden_scatter` and
`gathering` rows, and their parts of section 9.4, with the frame versions.*

Each team adds the full row for its type, its file in section 9.4 and its
`anomaly` in its code MR. Where each detector learns and runs is ADR 0021.

**Vehicle exit and entry (FR-272, #865).** The person's first observation
supplies `event_time`, `bounding_box` and `schema_version` for an exit. The
last observation supplies them for an entry. Both events carry the frame's
`camera_id`, the person's frame `object_track_id`, `class_type: Human`,
`detector: rule` and null `related_track_id`, `zone_id` and `anomaly`.
`attributes.vehicle_track_id` is the selected vehicle's frame track id.
`attributes.distance` is the Euclidean distance between the centres of the
person and vehicle boxes in image units. `attributes.vehicle_bounding_box`
(#1188, FR-272) is the vehicle's box the match was made against, in the same
units as `bounding_box`: the vehicle's latest remembered box when the person
observation is matched, which can be from an earlier frame up to `memory`
ago, and for a late entry (FR-288) the vehicle's first box, which can be up
to `second_entry_wait` after `event_time`. `config_version` is the first 16 hex
characters of the SHA-256 of the full defaults object serialized as JSON
with sorted keys (ADR 0010). Both events use the shared `event_id` helper
(section 9.3).

High speed storage (FR-192, #901) keeps the detector's retained `Vehicle` or
`Human` class, non-null track reference, box, schema version and configuration
version. The adapter normalizes `event_time` to UTC with six fractional digits
before building the canonical ID (section 9.3). The ID includes the detector
and, for statistical events, the baseline ID. The adapter copies the evidence
values and sets `speed_unit` to `box heights per second` (#916, #1246; events
stored before #1246 keep `image units per second`). Both methods
set `zone_id` and `related_track_id` to null. Rule events have a null
`anomaly`. Statistical events carry the block supplied by #929 when present.

Gathering's live confirmation is built in #874. Its internal confirmed-group
handoff carries the confirming frame's time, members, size and enclosing
box, plus the fixed common point. It preserves Human eligibility and first
positions across restart. Data model 02, section 12.8 defines that handoff
and checkpoint. Scoring, path selection and episodes are built by #878 to
#880; #881 builds and publishes the events described in section 9.4.

**Reviewed mark.** Decided by the architect on 14 October 2026 for #264
(FR-045 to FR-047, FR-051); built.

- `reviewed_at` is null until the operator marks the event as reviewed, and
  then holds the time of the first mark. Marking again keeps that time. An
  event cannot be unmarked, because FR-045 to FR-047 ask only for marking.
- The Query API sets it through `PUT /events/{event_id}/reviewed`
  (section 8). It and the deletion below are the only changes the API makes
  to an event, and the loader stays the only process that inserts events
  (ADR 0007).
- It survives a page reload, a restart and a reload of the event files,
  because the loader leaves a row it already holds alone (section 9.5). It
  does not survive a store that is cleared and reloaded, as in the cutover of
  section 9.8: it is the first data in the event store that the event files
  cannot restore.
- It stays on its row. When an event gets a new id (section 9.6), the new row
  starts as not reviewed, and a withdrawn row keeps its mark (section 9.7).
- The feed orders by `seq`, which only the loader sets, so the feed does not
  deliver a mark. Another open browser shows it after a reload.
- Migration `0006` (after `0005`) adds the nullable column without a default;
  existing rows start unreviewed. Run `alembic upgrade head` before starting
  the updated API.

**Deleted event.** Decided for #949 (SC-013, SC-012); built.

- The operator deletes one event at a time from the Events page, through
  `DELETE /events/{event_id}` (section 8). The API sets `deleted_at`, sets
  `clip_path` and `image_path` to null and deletes `<CLIPS_DIR>/<event_id>.mp4`
  and `<CLIPS_DIR>/<event_id>.jpg`. A deletion cannot be undone.
- The operator can also delete all events of every camera at once, through
  `DELETE /events` (#1118, section 8), whatever the Events page's filters. The
  API does the same to every row whose `deleted_at` is null, in one
  transaction. Events stored afterwards are shown as usual.
- The operator deletes a selection of the listed events through
  `POST /events/delete` (#1160, section 8). The API does the same to each
  listed row whose `deleted_at` is null, in one transaction. This replaces
  the Events page's "Delete all events" button; `DELETE /events` stays in
  the API.
- The row is kept: event ids are deterministic and the loader skips a row it
  already holds (section 9.5), so a reload or replay of the event files does
  not bring the event back. No route returns a deleted event, and the clip
  service neither cuts nor images it; a clip or image it finishes for an event
  deleted meanwhile is removed again.
- The feed does not deliver a deletion. Another open browser drops the event
  when it loads the page again.
- Migration `0008` (after `0007`) adds the nullable column without a default.
  Run `alembic upgrade head` before starting the updated API.

### 4.3 `relation`

*Dropped on 9 November 2026: two-track events use `micro_event.related_track_id`
(section 4.2). Kept as the plan of v0.1.*

| Field | Type | Note |
|---|---|---|
| `relation_id` | string | Deterministic |
| `camera_id` | int | |
| `track_a` | uuid | |
| `track_b` | uuid | |
| `relation_type` | string | `near`, `following`, `converging`, `attribute_transfer` |
| `start_time` | timestamp | |
| `end_time` | timestamp | |
| `attributes` | jsonb | For attribute transfer, which attribute moved |
| `config_version` | string | |

### 4.4 `baseline`

Replaced by data model 02, section 8.3. The baseline built so far is the
direction baseline in data model 02, sections 2.3 and 2.5.

Not in the event store. Kept as files, loaded by the scorer.

| Field | Type | Note |
|---|---|---|
| `camera_id` | int | Key |
| `class_type` | string | Key |
| `hour_of_day` | int | Key |
| `feature_name` | string | Key, for example `total_dwell_s` |
| `bins` | array | Bucket edges |
| `counts` | array | Count per bucket |
| `sample_count` | int | Total observations |
| `built_from` | timestamp range | Which data produced it |
| `config_version` | string | |

A minimum `sample_count` is required before any score is emitted against this
baseline. A percentile from four observations is meaningless.

### 4.5 `anomaly_score`

Replaced by data model 02, section 8.4.

| Field | Type | Note |
|---|---|---|
| `camera_id` | int | |
| `object_track_id` | uuid | |
| `feature_name` | string | |
| `value` | float | The measured value |
| `percentile_rank` | float | 0 to 1 |
| `baseline_key` | string | Which baseline was used |
| `baseline_sample_count` | int | How much it was built from |
| `config_version` | string | |

`baseline_key` and `baseline_sample_count` exist so every score is explainable.
The brief asks for statistics precisely so scores can be justified.

---

## 5. Configuration

Versioned, released independently of code, stamped on every derived record.
Any change to the values needs a new `version`, otherwise events computed under
different settings carry the same label and cannot be told apart.

Each detector stamps the version of the settings it used:

| Detector | `config_version` of its events | Defined in |
|---|---|---|
| `rule` | The saved rule's `version`, a hash of the rule's contents | ADR 0010, and below |
| `statistical` | The fingerprint of the detector config's `k`, `alpha`, `d_min` and `n_min` | ADR 0013; data model 02, section 2.6 |

Both are computed from the values, so a changed value always gives a new
version, and with it a new event id (section 9.3).

Decided on 12 October 2026 (ADR 0014) and built (#291 to #293, #349, #524): each statistical detector
stamps a version of its own, computed with the same recipe. Direction keeps
the fingerprint above. Long dwell stamps the fingerprint of
`dwell_percentile`, `dwell_neighbour_hours`, `n_min` and `timezone`. A changed
Long dwell setting therefore leaves the direction events' version and ids as
they are. The settings move to one file per camera, saved through the Query
API. Data model 02, section 2.9, gives its place.

The committed camera config, `config/camera_1.json`, holds `version`,
`camera_id`, `host`, `channel_id`, `capture_topics`, `zones` and two
thresholds, `min_track_duration_s` and `wrong_way_min_distance`.
`company1.config.load_camera_config` loads the first five and the optional
`image` described below, and refuses an `image` that is not positive whole
numbers (#597). Its `version`
(`cfg-v1`) is no longer stamped on any event, and its `zones` and thresholds
are read by nothing since the zone detector was removed (#158), so nothing in
the camera config affects detection any more. ADR 0018 adds an
optional `image`, `{"width": ..., "height": ...}` in positive whole numbers:
the size of the image the camera's metadata refers to, verified at the lab
before it is set. Frame records copy it, and Man down uses only its aspect
ratio (data model 02, section 12.4). A camera without it cannot normalise
frames. Adding it changes no event id, because the camera config's `version`
is in none. Both committed cameras list `com.axis.scene.frame.v1` alongside
`com.axis.scene.object_track.v1` (#595). Capture gives frames their own
connection and writes them only to `FRAMES_DIR`, never the raw store. Remove
the frame topic and restart capture to stop receiving frames for that camera;
detector enable switches do not change subscriptions. A config listing
`com.axis.scene.frame.experimental.static.v0` is rejected (SC-005).
The second committed camera
config, `config/camera_2.json`, holds only the five loaded fields (#323).
The statistical detector reads `k`,
`alpha`, `d_min` and `n_min` from the camera's statistics settings
(data model 02, section 2.9).

The example below is the zone and line config proposed in v0.1. It is
illustrative: no code reads it.

```json
{
  "version": "cfg-v3",
  "camera_id": 1,
  "zones": [
    {
      "zone_id": "loading_dock",
      "polygon": [[0.2,0.3],[0.8,0.3],[0.8,0.9],[0.2,0.9]],
      "intended_direction_degrees": 90,
      "direction_tolerance_degrees": 45
    }
  ],
  "lines": [
    { "line_id": "entrance", "from": [0.1,0.5], "to": [0.9,0.5] }
  ],
  "thresholds": {
    "long_dwell_s": 20.0,
    "stop_speed": 0.005,
    "sharp_turn_degrees": 60,
    "near_distance": 0.08,
    "min_track_duration_s": 1.0
  },
  "baselines": {
    "bin_count": 20,
    "min_sample_count": 50,
    "anomaly_percentile": 0.99
  }
}
```

### Rule configurations (CT2)

Saved by the user in `company1.rules.config`, one file per camera and rule type
(ADR 0016, replacing ADR 0010's one rule per camera):

    <RULES_DIR>/<namespace>/<camera_id>/wrong_direction.json
    <RULES_DIR>/<namespace>/<camera_id>/forbidden_zone.json
    <RULES_DIR>/<namespace>/<camera_id>/long_dwell.json

A save replaces only that camera's file of that type, and a delete removes only
that file. `version` is written by the save: the first 16 hex characters of the
SHA-256 of the file's other fields as JSON with sorted keys. Events carry it as
`config_version` and in their id, so saving one type never changes another
type's event ids. Cells count from 0, row 0 at the top. The file is indented
with `version` and `camera_id` first, like the camera config.

`ConfigurationStore` in `company1.rules.config` provides `get(camera_id, type)`,
`save(camera_id, type, values, expected_version=<omitted>)` and
`delete(camera_id, type)`. One shared lock serialises saves across store
instances, covering the version check and the write. `save` returns the new
version. An omitted `expected_version` saves unconditionally; explicit `None`
expects no saved configuration. A string must match the current version.
A mismatch raises `VersionConflict(current_version)` before writing; the
current version is `None` after a delete. The API preserves the distinction
between an omitted `version` key and `"version": null` (FR-117).
The store writes a temporary file in the camera's folder, flushes and
`fsync`s it, then atomically replaces the saved file. A failure before the
replace keeps the previous file, and temporary files are removed on failure.
Statistics uses this same store and lock, with its existing `checked_settings`
validation and its own byte-based file version, rather than the rule hash.
`get_versioned(camera_id, type)` returns values and their version from the
same bytes; `get` returns only the saved values.

From sprint 3 the folder also holds the camera's statistics settings,
`statistics.json` (data model 02, section 2.9). It is not a rule: the watcher
and the rule routes never read it. One store saves all four files by writing a
temporary file, syncing it and replacing the saved file in one step (FR-093,
ADR 0016, update of 2026-11-08). A new event type, such as `man_down` or
`tailgating` (section 4.2), gets its own file in the folder and
its own defaults file `config/defaults/<type>.json`.

```json
{"version": "1cb954c3bdf4f95b", "camera_id": 1,
 "grid_resolution": {"rows": 3, "columns": 4},
 "source_cells": [{"row": 0, "column": 1}],
 "destination_cells": [{"row": 2, "column": 3}]}
```

```json
{"version": "…", "camera_id": 1,
 "grid_resolution": {"rows": 6, "columns": 8},
 "forbidden_cells": [{"row": 5, "column": 0}, {"row": 5, "column": 1}]}
```

```json
{"version": "…", "camera_id": 1, "max_seconds": 300}
```

- **Wrong way:** A and B both set, or both empty, which saves a disabled rule.
  Exactly one empty, or a cell in both, is rejected.
- **Forbidden zone:** `forbidden_cells` may be empty, which saves a disabled rule.
- **Tailgating (FR-122, #536, passage keys #850):** a passage from source
  cells (A) to destination cells (B), followed by another passage within
  `min_delta` and `max_delta` seconds (ADR 0016 and ADR 0019, updates of
  2026-11-16). `grid_resolution` holds positive integer `rows` and `columns`.
  `source_cells` and `destination_cells` follow Wrong way's cell rules
  (zero-based `{row, column}` within the grid, no cell in both) and hold at
  least one cell each. `min_delta` and `max_delta` are numbers with
  0 <= `min_delta` <= `max_delta` <= 60; `enabled` is a boolean. All six
  fields are required, including when `enabled` is false; the sprint 3 keys
  `tailgating_cells` and `proximity_threshold` are rejected as missing A, B
  and deltas. `config/defaults/tailgating.json` records the grid and cell
  minimums, `source_cells.allowed.min_items` and
  `destination_cells.allowed.min_items`, and for each delta its
  `allowed.min` and `allowed.max` with a `label` and `help` for the UI
  (FR-133). It supplies limits, not a default zone. The store saves these fields with `camera_id` and the
  content-hashed `version` in
  `<RULES_DIR>/<namespace>/<camera_id>/tailgating.json`. A missing file means
  no rule, and the per-type GET contract is 404 `rule_not_found` (ADR 0016,
  update of 2026-11-10). A saved file without `source_cells`,
  `destination_cells`, `min_delta` or `max_delta` answers the same 404 and is
  kept unchanged until a valid save replaces it (FR-285). The API registers the type on the existing rule
  routes and parses its six fields with strict types. The store makes the
  rule checks through `checked_rule`, and rejected saves use the existing
  422 response. The route's shared version check and 409 handling apply
  unchanged (#524). The common field-specific validation refactoring is
  tracked separately in #577.
  The frame rules adapter `company1.derivation.frame_detectors.tailgating`
  (#1239, ADR 0021, update of 2026-11-30) reads the saved file for each check;
  a new version applies from the next frame and clears the camera's
  Tailgating state. A file without A, B or the deltas, or a disabled one,
  gives no events (FR-285), and the adapter logs once per camera that an old
  file must be saved again. A frame track's positions count from its first
  observation, and it is a person from its first `Human` observation on. Box
  centres map to cells as for Forbidden zone. Its passage is the first frame
  in which it is a person and its centre is in a destination cell, after an
  earlier frame with its centre in a source cell; each frame track passes at
  most once (FR-124). At the follower's passage the leader is the latest
  earlier passage of another frame track of the camera, more than 0 s and
  from `min_delta` to `max_delta` before it, both included. Passages in the
  same frame are never paired, and each follower passage gives at most one
  event (FR-125, section 4.2). Per camera the state holds each frame track's
  A visit, person latch and passage, and the passages of the last
  `max_delta` seconds; a track the camera reports ended is forgotten. The
  state is saved with the adapter's cursor and cleared by a reset.
- **Long dwell:** `max_seconds` is an integer from 1 to 600 for the whole
  camera view. The UI's minutes and seconds are converted before the save.
  These are the shipped limits in `config/defaults/long_dwell.json` (FR-118).
  Its backend-only `max_gap_seconds: {"default": 2}` restarts elapsed time
  after an excessive observation gap. It is never saved per camera.
- **Proximity** (`proximity.json`) was removed with statistical proximity
  (#1292). `proximity` is no longer a configuration type, and
  `config/defaults/proximity.json` is gone. A saved `proximity.json` is left
  in place and never read.

The API and store read rule limits from `config/defaults/<type>.json`
(FR-118). For Long dwell, `max_seconds.allowed.min` and
`max_seconds.allowed.max` supply the allowed range (1–600 seconds), and
`max_seconds.warning_at` supplies the warning threshold (600 seconds).
The grid rules read their grid-size and cell-coordinate minimums from their
own defaults files. The API loads the defaults at startup; a missing file
stops startup with an error naming it. Store validation is retained for
existing direct callers and also reads its limits from these files (#523).

Every cell must lie within its grid resolution. A rejected save raises
`ValueError` and leaves every file unchanged. A camera without a file of a
type has no rule of that type; that is a valid state. Starting or restarting
the watcher never creates or replaces a rule (#280, ADR 0016). Save rules
through Admin, also for a demo. The completed-track watcher evaluates only
Wrong way through `company1.derivation.rules.evaluate_track(record, store)`.
`company1.derivation.frame_rules`
reads Forbidden zone and manual Long dwell settings independently once per
check. New versions apply to the next frame and clear that rule's camera
state, as do missing frames and backwards camera time. Detection starts at
that track's first Human observation after a reset; later null classes count.
An absent rule or empty Forbidden Cells disables that rule. Events from one
rule never suppress the other rule's event.

The old `<RULES_DIR>/<namespace>/<camera_id>.json` files are not read and not
carried over. They are removed in the cutover (9.8). A camera with no per-type
rule gets its rules saved again through the Admin page.

#### Gathering configuration (FR-240, #882)

Gathering is its own configuration type in `ConfigurationStore`, saved only
to `<RULES_DIR>/<namespace>/<camera_id>/gathering.json`. It owns its time
zone and never reads or modifies `statistics.json`. Its central defaults,
allowed and recommended ranges, sensitivity levels, units, labels and help
are in `config/defaults/gathering.json`, resolved through `DEFAULTS_DIR`
like the other types. A missing defaults file stops API startup.

| Setting | Default | Allowed | Recommended | Unit |
|---|---|---|---|---|
| `enabled` | false | Boolean | Enable after configuration | — |
| `r_gather` | 0.10 | 0 < value <= 1 | 0.02–0.20 | Normalized image coordinates, not metres |
| `t_confirm` | 5 | 0.1–600, inclusive | 1–30 | Seconds |
| `t_gap` | 10 | 0–600, inclusive | 2–30 | Seconds |
| `n_min_group` | 3 | Integer 2–100 | 3–10 | People |
| `n_min_baseline` | 50 | Integer 10–1000 | 50–500 | Samples |
| `gathering_percentile` | 0.98 | 0 < value <= 0.999 | 0.80–0.999 | Percentile rank |
| `learning_window_days` | 7 | Integer 1–7 | 3–7 | Days |
| `timezone` | Europe/Stockholm | Known IANA time zone | Camera's local time zone | — |
| `learning_enabled` | true | Boolean, optional | — | — |

All nine fields are required on a save, including while disabled.
`learning_enabled` (#1014) is optional: a file without it, such as one saved
before it existed, learns. Unknown
fields are rejected. Numeric values must be finite and cannot be booleans;
integer fields reject fractions and normalize integral floats to integers,
using the existing integer validator. Recommended ranges guide calibration
and do not reject values within the allowed bounds. Radius and timing
defaults are initial calibration values, not validated camera measurements.
`checked_rule` performs the same field checks for the API and direct store
callers, collecting every invalid field before any write.

The `levels` entries `rare`, `very_rare` and `extremely_rare` set
`gathering_percentile` to 0.98, 0.995 and 0.999 respectively, following the
statistics convention. Custom sensitivity is an explicit valid percentile,
not a fourth fixed preset or a saved `sensitivity` key. Integer group sizes
can give several levels the same threshold; the UI should explain the
minimum flagged group size rather than promise an alert frequency (#878).

The existing per-type GET returns defaults with `camera_id`, `version: null`
and `saved: false` when no file exists, without creating a camera file
(FR-239). A saved file returns `saved: true`; deleting it restores the
unsaved defaults. The store's `get` itself continues to return `None` for
an absent file. The saved file contains the nine settings, `camera_id` and
the existing content-based `version`: the first 16 hexadecimal characters
of SHA-256 over the other fields serialized with `json.dumps(sort_keys=True)`.
Identical normalized content keeps its version. An omitted save version is
unconditional, null expects no saved file, and a stale version conflicts
without writing. The existing locked, flushed, fsynced temporary-file
replacement and failure cleanup apply unchanged. Other cameras, namespaces
and configuration types keep their files and versions.

The Gathering route (FR-239, FR-242, #883), `GET` and `PUT
/cameras/{camera_id}/rules/gathering`, answers the saved file or the unsaved
defaults above, flat, plus `saved`, `sensitivity_level`, `parameters` and
`levels`. `sensitivity_level` is the level whose `gathering_percentile`
equals the saved one, otherwise `custom`; it is derived, never saved.
`parameters` gives each of the nine settings its `default`, `label`, `help`
and `editable`, and, when editable, its `allowed` bounds (`min`,
`min_exclusive`, `max`), `recommended_min`, `recommended_max` and `integer`
for whole numbers, as the statistics route does. `timezone` is shown but not
`editable` there. `levels` lists `level`, `label` and `gathering_percentile`
per level. The PUT body is the nine settings, `sensitivity_level` (`rare`,
`very_rare`, `extremely_rare` or `custom`) and `version` from the GET, null
on the first save. Through the API `version` is required: left out, the
save is 422, so it never overwrites a saved file unchecked. A named level
sets `gathering_percentile` from `levels` and ignores the number sent;
`custom` checks and saves the number sent. A stale version is 409 with
`current_version`, an invalid body is 422 with an entry per field, and an
unknown camera is 404; none of them writes. A save answers 200 with the
same body as the GET and `warnings` (empty).

A saved Gathering file applies at the next record read after the detector
observes it (#885, FR-243); unsaved UI drafts have no effect. Changes to
`r_gather`, `t_confirm` or `n_min_group` rebuild the track baseline from
records and start the frame baseline empty with a new identity (FR-284).
Changing `timezone` likewise replaces incompatible hourly aggregates.
Percentile and minimum-count changes reuse stored samples. Changing the
learning window rebuilds tracks but keeps the frame identity and its retained
buckets; shortening expires buckets and extending never reconstructs frames.
Live events require a comparison of the new frame identity before resuming.
Version/activation recovery, rebuild failures and compatible resets are
specified in data model 02, section 12.15.

*Changing (ADR 0021, update of 2026-11-26): Gathering moves to frames only,
and its track baseline, the rebuild from records and the comparison go. A
change to `r_gather`, `t_confirm` or `timezone` will start the frame baseline
again from empty, after a warning, and a change to `n_min_group` will keep it.
CT4 rewrites this paragraph with the change.*

`learning_enabled` (#1014, FR-240) controls learning independently of
`enabled`, which controls publication. Both detection paths run while either
is true and nothing runs while both are false; baseline readiness, scoring and
the publishing path still gate events. With learning disabled the baseline is
frozen: confirmed groups are scored against it but not counted, expired hours
are not pruned, and neither the frame baseline nor the track activation
history is replaced, including by a rebuild that was already running when the
disabling version was activated. Its learned period stays as it was. Without
a compatible, sufficient baseline the groups are `insufficient_baseline` and
nothing is published; no baseline is created. A version that only changes
`learning_enabled` keeps confirmations in progress. Enabling learning again
resumes the rolling window, and a rebuild left pending by a frozen period.

The route answers `learning_enabled` (true for a file without it) and its
entry in `parameters`. A PUT without it keeps the saved value. While the saved
and the requested settings both disable learning, a change to `r_gather`,
`t_confirm`, `n_min_group`, `timezone` or `learning_window_days` is 422 with
"Enable learning to change these settings. Changes may rebuild the baseline."
at each such field; one PUT may enable learning and change them, and
sensitivity and `enabled` stay changeable. Each Gathering entry of `GET
/cameras/{camera_id}/baselines` has `learning_enabled`.

#### Sudden scatter configuration (FR-318, #1141)

Sudden scatter (US-038) is its own configuration type in `ConfigurationStore`,
saved only to `<RULES_DIR>/<namespace>/<camera_id>/sudden_scatter.json`
(ADR 0016). Saving it never changes another camera's or type's file. Its
defaults, allowed and recommended values, sensitivity levels, units, labels
and help are in `config/defaults/sudden_scatter.json`, resolved through
`DEFAULTS_DIR`, in the `levels` and `settings` shape of `gathering.json`.
Categorical settings list their choices as `allowed: {"values": [...]}`, as
`bag_handover.json` does.

| Setting | Default | Allowed | Recommended | Unit |
|---|---|---|---|---|
| `enabled` | false | Boolean | false until the camera's configuration is reviewed | — |
| `r_origin` | 0.10 | 0 < value <= 1 | 0.02–0.20 | Normalized image coordinates, not metres |
| `t_window` | 2 | 1–10, inclusive | 1–5 | Seconds |
| `speed_floor` | 0.2 | 0–5, inclusive | 0.1–0.5 | Body heights per second (speed increase, not acceleration; replaced `a_min`, #1231) |
| `n_min_scatter` | 3 | Integer 2–100 | 3–10 | People |
| `n_min_baseline` | 50 | Integer 10–1000 | 50–500 | Samples |
| `learning_window_days` | 7 | Integer 1–7 | 3–7 | Days |
| `scatter_percentile` | 0.98 | 0 < value <= 0.999 | 0.80–0.999 | Percentile rank |
| `sensitivity_level` | rare | rare, very_rare, extremely_rare, custom | rare | Named level |
| `timezone` | Europe/Stockholm | Known IANA time zone | Camera's local time zone | — |

All ten settings are required on every save, including while `enabled` is
false; there is no unset or null mode, and no `t_sync`. Unknown fields are
rejected. Numeric values must be finite and cannot be booleans; integer
fields reject fractions and normalize integral floats. `checked_rule`
collects every invalid field before any write, for the API and direct store
callers alike. The defaults are team-agreed starting values for calibration,
not values validated on real camera footage.

The `levels` entries `rare`, `very_rare` and `extremely_rare` set
`scatter_percentile` to 0.98, 0.995 and 0.999. Unlike Gathering,
`sensitivity_level` is a saved setting: a named level replaces the
`scatter_percentile` sent with the level's value before the checks, so a
missing, null or invalid number is ignored, as Gathering does (#1142), and
`custom` checks and saves the percentile sent. The saved file holds the ten
settings, `camera_id` and the content-based `version` described for
Gathering. A file saved before #1231 holds `a_min` instead of `speed_floor`;
`ConfigurationStore` reads it without `a_min` and with the default
`speed_floor`, keeping the saved version, so the next save writes
`speed_floor`.

Learning starts from these values and continues while `enabled` is false,
which only suppresses events. Changes to `r_origin`, `t_window`,
`speed_floor`, `n_min_scatter` or `timezone` rebuild the baseline from
records (FR-324, #1136).

*Changing (ADR 0021, updates of 2026-11-25 and 2026-11-26): Sudden scatter
moves to frames. A frame baseline cannot be rebuilt from records, so a change
to `r_origin`, `t_window`, `speed_floor` or `timezone` will start it again from
empty, after a warning, and a change to `n_min_scatter` will keep it. CT4
rewrites this paragraph with the frame version.*

The Sudden scatter route (FR-317, FR-319–FR-322, #1142), `GET` and `PUT
/cameras/{camera_id}/rules/sudden_scatter`, follows the Gathering route. GET
answers the saved file, or without one the ten defaults with `camera_id`,
`version: null` and `saved: false`, without creating a file; never a null
setting and never `t_sync`. It adds `saved`, `parameters` and `levels`.
`parameters` gives each setting its `default`, `label`, `help`, `unit` and
`editable`, and, when editable, its `allowed` entries, `recommended_min`,
`recommended_max` and `integer` for whole numbers; `timezone` is shown but
not `editable`, as for Gathering. Recommended ranges are calibration guidance
only: a value outside them but within `allowed` saves. `levels` lists
`level`, `label` and `scatter_percentile` per named level. The PUT body is
the ten settings and `version` from the GET, null on the first save;
`version` is required, so a save never overwrites unchecked. A stale version
is 409 with `current_version`. An invalid body is 422 with an entry per
invalid field, each with `field`, `message` and, for a setting with one,
its `allowed` bounds or values; this holds while `enabled` is false. An
unknown camera is 404. None of them writes. A save answers 200 with the
same body as the GET and `warnings` (empty), and changes only this camera's
`sudden_scatter.json`.

#### Dead Zone defaults (FR-296, #1075)

The Dead Zone Detector (US-036, ADR 0021) reads its settings from
`config/defaults/dead_zone.json` only, resolved through `DEFAULTS_DIR` with
`load_defaults("dead_zone")["settings"]`. The file follows the `settings`
convention of `gathering.json`. These settings have no saved per-camera
file, API route or UI; they change only by editing the file. Its `enabled`
entry (default `false`) is not a detector setting but the default of the
event switch below.

| Setting | Default | Unit |
|---|---|---|
| `timezone` | Europe/Stockholm | Known IANA time zone |
| `min_coverage` | 0.9 | Share (0 to 1) of a date-hour covered by frames |
| `min_observed_dates` | 7 | Observed prior dates |
| `max_presence_share` | 0.05 | Share (0 to 1) of observed dates with Human presence |

Shares are fractions, as FR-294 requires for the event's `value` and
`threshold`.

#### Dead Zone event switch (FR-294, #1181)

The camera's Dead Zone events are switched per camera (ADR 0016, update of
2026-11-26). The saved file holds only `version`, `camera_id` and `enabled`:

    <RULES_DIR>/<namespace>/<camera_id>/dead_zone.json

- Without a saved file the camera's events are **off**, the defaults file's
  `enabled` entry.
- `GET /cameras/{camera_id}/rules/dead_zone` answers the saved file with
  `"saved": true`, or `{"version": null, "camera_id": <id>, "enabled":
  false, "saved": false}` without one.
- `PUT` takes `{"enabled": true|false}` and the optional `version` (409 on a
  stale one). A missing or non-boolean `enabled`, or any other key such as
  a detector setting, is a 422 naming the field (checked as Overcrowding's,
  `checked_overcrowding_switch` in `company1.rules.config`). `DELETE`
  answers 204 and turns the events off.
- The switch is for events only. `create().configuration(camera_id, store)`
  of `company1.derivation.frame_detectors.dead_zone` returns the detector
  settings and their `version` either way, plus the camera's `enabled`. The
  version is the hash of the defaults without their `enabled` entry, so
  switching resets neither the baseline nor the detector state and changes
  neither `config_version` nor an event id. Every frame is still learned and
  decided, including the visit state (FR-291, FR-293); while `enabled` is
  false the events decided are dropped, never published later, and their
  visit stays suppressed until an empty healthy interval closes. Events
  already pending publication are published as before.
- Admin shows "Dead Zone" (Statistical) with one Enabled checkbox and Save
  rule (`src/frontend/src/pages/admin/DeadZone.jsx`).

#### Saving through the Query API

The API saves through `ConfigurationStore()`, namespace `default`, the store
the detector reads with `evaluate_track(record, store)`. Both must therefore
run with the same `RULES_DIR` (`.env.example`) and see the same folder. The
API has no authentication.

| Route | Answer |
|---|---|
| `PUT /cameras/{camera_id}/rules/{type}` | 200 with the saved file and `warnings` (a list of strings); from sprint 3, 409 when the body's `version` is outdated |
| `GET /cameras/{camera_id}/rules/{type}` | 200 with the saved file, or 404 `{"error": "rule_not_found"}`; for `man_down`, below, and `gathering`, above |
| `DELETE /cameras/{camera_id}/rules/{type}` | 204 with no body, also when nothing was saved |

`type` includes `wrong_direction`, `forbidden_zone`, `long_dwell`, `man_down`
and `gathering`; an unregistered type is 404 `{"error": "unknown_rule_type"}`,
which since #1292 includes `proximity`. For `man_down` a missing
file means the defaults, so its GET answers 200 with the saved file and
`"saved": true`, or, with nothing saved, `camera_id`, the defaults,
`"saved": false` and `"version": null`
(ADR 0016, update of 2026-11-10, table "What a GET answers"). The three rules
answer as before, without `saved`. The API checks a `man_down` body with
`checked_rule` and the other types with their models. A camera that is not in `CAMERA_CONFIG` is 404
`{"error": "unknown_camera", "camera_id": n}` on all three, and nothing is
written. The body of a PUT is the file above without `version` and
`camera_id`. From sprint 3 the body may carry the `version` the client loaded
(FR-117). Left out, the save is not checked, so Admin keeps working. `null`
expects nothing of that type to be saved. Any other value must equal the
saved version. A failed check is 409
`{"error": "version_conflict", "current_version": "..."}`, with null when
nothing is saved, and the file is unchanged (ADR 0016, update of 2026-11-08).
An invalid body is 422 `{"errors": [{"field": ..., "message":
...}]}`, and the saved file is kept. `warnings` is empty except when a manual
Long dwell limit equals `max_seconds.warning_at` in its defaults file
(600 seconds in the shipped file). That save succeeds with a warning that
the camera splits tracks after 10 minutes, so the limit may never be exceeded
(#287, FR-068). The warning is part of the PUT response only; it is not stored in the rule file or returned by GET. A limit of 599
seconds saves without this warning; a limit above 600 is rejected with 422
without changing the saved configuration (FR-106).

The Admin editor saves Wrong way with
`PUT /cameras/{camera_id}/rules/wrong_direction` (#386). The sprint-1 route
`PUT /cameras/{camera_id}/rule` is removed (#387, ADR 0016): a PUT answers 404
or 405 and cannot create or replace a configuration. Deploy Admin with #386
before deploying the API removal, or deploy both together. Existing per-type
rule files are kept; no storage migration is needed for this endpoint removal.

Admin's Event list (#664, #697, FR-115) shows each event's saved detection
state for the selected camera, one row per event, without tabs or an
overview table. The states use the existing per-type GET and successful
PUT/DELETE responses, separately from the open editor's unsaved edits.
Those exist only while their editor is shown: leaving it asks before they
are discarded, so no editor opens with a draft (#673). Empty saved grid
selections disable Wrong way and Forbidden zone; a saved manual Long dwell
limit enables that rule. Tailgating and Man down use their `enabled` flags.
Man down defaults (`saved: false`, `version: null`) show **Default (not
saved)**. Only a 404 with `error: rule_not_found` means no configuration;
other read failures show **Not loaded**. Incomplete Tailgating settings show
**Not loaded**, while enabled Tailgating without cells shows **Enabled, no
area**. High speed shows **Enabled** when at least one method is enabled
for Human or Vehicle. Its Rule-based and Statistical views edit one saved
configuration (#919). Enablement here describes saved settings.

**Clear all rules** (#671, FR-108) sends `DELETE /cameras/{camera_id}/rules/{type}`
for `wrong_direction`, `forbidden_zone`, `long_dwell`, `tailgating`,
`man_down` and `high_speed`, even if one fails. Man down then shows the
defaults its GET answers. Deleting `high_speed` removes both methods'
settings for that camera. The separate `statistics` configuration is
kept.

### Man down (CT4)

Decided for sprint 3 (#547); built by CT4 in #550, #551 and #553. One file per
camera, saved through the same `ConfigurationStore` as the rules (ADR 0016,
update of 2026-11-08):

    <RULES_DIR>/<namespace>/<camera_id>/man_down.json

```json
{"version": "117942336943b53c", "camera_id": 1, "enabled": true,
 "upright_ratio_threshold": 2.1, "lying_ratio_threshold": 0.6,
 "upright_confirmation_duration": 3, "lying_confirmation_duration": 8}
```

| Field | Requirement name | Unit | Allowed | Default |
|---|---|---|---|---|
| `enabled` | | boolean | true or false | false |
| `upright_ratio_threshold` | R_upright | height / width | finite, > 0 | 1.5 |
| `lying_ratio_threshold` | R_lying | height / width | finite, > 0, below `upright_ratio_threshold` | 0.8 |
| `upright_confirmation_duration` | T_upright | seconds | finite, > 0 | 2 |
| `lying_confirmation_duration` | T_lying | seconds | finite, > 0 | 5 |

- The ratio is that of data model 02, section 12.4, corrected for the image's
  shape. A frame is upright at `ratio >= upright_ratio_threshold` and lying at
  `ratio <= lying_ratio_threshold`; a ratio between them is neither (FR-162).
  The checks are FR-177's, made by `checked_rule` in `company1.rules.config`
  like every rule type (ADR 0016, update of 2026-11-10, !329).
- The FR-177 checks live in `checked_rule` in `company1.rules.config`
  (#577). Both the API and the store call it before writing. Invalid input
  raises `RuleErrors`, a `ValueError` with an `errors` list of `{field,
  message}` entries; the API returns those entries with 422 (section 8).
  It requires the five settings and saves only those keys.
  `company1.rules.man_down.validate_configuration` remains a compatibility
  adapter for #550's callers: it translates logical names to saved keys,
  calls `checked_rule`, and translates errors back to logical names with
  `positive_finite` or `threshold_order` codes. It has no rule checks.
  An order error identifies both thresholds. A rejected save keeps the file.
- `version` is computed as for the rule files above, so events carry it as
  `config_version` (FR-174).
- **G_max** is `max_gap_seconds` in `config/defaults/man_down.json`, 2 s
  (FR-169). It is a backend setting: not in the saved file, the PUT body or the
  GET answer, and there is no field for it in the UI. The detector reads it at
  start, so a change needs a restart.

**Routes.** `/cameras/{camera_id}/rules/man_down` works as the rule routes
above, with the same version check, 422 and 409, and these differences:

- `GET` without a saved file answers 200 with the defaults, `"saved": false`
  and `"version": null` (FR-181), as the statistics GET does, not 404. With a
  saved file the answer is the file with `"saved": true`.
- `PUT` answers 200 with the saved file, `"saved": true` and `"warnings": []`.
  When `lying_ratio_threshold` is not below `upright_ratio_threshold`, the 422
  names both fields. A rejected save keeps the saved file (FR-179).
- After a `DELETE`, `GET` returns the defaults again.

Examples of every answer: `tests/data/expected_results/ct4/configuration-api.json`.
Examples of the events: `tests/data/expected_results/ct4/events-api.json`.

**How a saved version takes effect** (FR-180). Each time the detector calls
CT1's `read_frames` (ADR 0018, decision 3), before it evaluates the frames that
call returns, it reads the camera's `man_down.json` with
`ConfigurationStore.get`. When its `version` differs from the one in use, the
detector clears that camera's detection state and evaluates the following
frames with the new values. Other cameras keep their state. A camera without a
file, or with `enabled` false, produces no Man down events, so every event
carries a saved version.

**Why these defaults.** CT4 set them from the live tests on 11 and 12 November
2026 with cameras 1 and 2 (2688×1512, mounted at about chest height). CT4
changed the settings in the Admin page during the tests until Man down was
raised for a person lying down and not for one standing or walking. The
evidence is the values each camera ended with and the 30 Man down events of
those two days: the ratio of their first lying frame (`attributes.ratio`) was
0.55 to 0.98, most of them above 0.7. Ratio ranges per posture were not
recorded, and no frames were kept (R3, SC-011). The ratio depends on the
camera's height and angle, so these values are a starting point for a camera
mounted like these. Tune each new camera in the Admin page (#606).

- `upright_ratio_threshold` 1.5: both cameras ended the tests at 1.5.
- `lying_ratio_threshold` 0.8: the cameras ended at 0.9 and 0.8. At these
  cameras a person lying down reads higher than expected, so 0.7 misses most
  of the events above. The lower of the two keeps more distance to sitting and
  crouching, which should confirm neither.
- `upright_confirmation_duration` 2 s: about 20 frames at 10 frames a second
  (section 12.5), so one wrong box does not confirm upright. Camera 2 ended the
  tests at 2 s.
- `lying_confirmation_duration` 5 s: about 50 frames, so bending down briefly
  does not raise an event. The tests used 2 s only so that testers did not
  have to lie still for 5 s on each try.
- `max_gap_seconds` 2 s: about 20 missing frames while a person is in view.
  The 28 s and 39 s gaps of section 12.5 reset continuity.
- `enabled` false: a camera raises no Man down events until someone switches
  them on.

### Vehicle exit and entry (CT3)

Built in #861 (FR-274, FR-280, US-035). One defaults file for both event
types, `vehicle_exit` and `vehicle_entry`, the same for every camera:

    config/defaults/vehicle_exit_entry.json

It uses the shared defaults format, `{"<key>": {"default": <value>,
"allowed": {...}}}`. The twelve thresholds below are not configurable through
the API or the UI (ADR 0016, update of 2026-11-16). Positions are in image
units, 0 to 1.

The camera's switch is saved per camera (FR-363, #1110, ADR 0016, update of
2026-11-23). The file holds only `version`, `camera_id` and `enabled`:

    <RULES_DIR>/<namespace>/<camera_id>/vehicle_exit_entry.json

- Without a saved file the camera is off: the `enabled` entry of the
  defaults file is `{"default": false, "label": ..., "help": ...}`.
- `GET /cameras/{camera_id}/rules/vehicle_exit_entry` answers the saved
  file with `"saved": true`, or `{"version": null, "camera_id": <id>,
  "enabled": false, "saved": false}` without one.
- `PUT` takes `{"enabled": true|false}` and the optional `version` (409 on a
  stale one). A missing or non-boolean `enabled`, or any other key, is a 422
  naming the field. `DELETE` answers 204 and turns the camera off.
- Admin shows "Vehicle exit and entry" with one Enabled checkbox and Save
  rule (`src/frontend/src/pages/admin/VehicleExitEntry.jsx`).

| Field | Meaning | Unit | Allowed | Default |
|---|---|---|---|---|
| `vehicle_classes` | Classes that count as a vehicle | | non-empty list of distinct, non-empty strings | `["Car", "Truck", "Bus"]` |
| `minimum_class_score` | Minimum class score | | finite, 0 to 1 inclusive | 0.75 |
| `next_to_margin` | Next-to margin around the vehicle box | fraction of its width and height | finite, >= 0 | 0.4 |
| `stopped_movement_limit` | Movement of the box centre that still counts as stopped | fraction of the image width | finite, 0 to 1 inclusive | 0.02 |
| `stopped_window` | Window for the movement limit | seconds | finite, > 0 | 2 |
| `memory` | Memory time | seconds | finite, > 0 and <= 600 | 60 |
| `max_gap_seconds` | Gap tolerance, as agreed with CT1 in #832 | seconds | finite, > 0 | 2 |
| `edge_margin` | Edge margin | fraction of the image | finite, 0 to 0.5 inclusive | 0.05 |
| `minimum_exit_length` | Minimum length of an exit | seconds | finite, >= 0 | 1 |
| `second_entry_wait` | Entry wait time, second entry path | seconds | finite, > 0 and <= 600 | 300 |
| `second_entry_max_start_speed` | Maximum start speed, second entry path | image widths per second | finite, >= 0 | 0.09 |
| `second_entry_min_travel` | Minimum travel, second entry path | image widths | finite, >= 0 | 0.1 |

- The limits are FR-280's and are the file's `allowed` entries.
  `checked_vehicle_thresholds` in `company1.rules.config` requires all twelve
  keys, rejects any other key and raises `RuleErrors` naming every invalid
  field. `checked_rule` checks only the saved `enabled`, so
  `ConfigurationStore` saves nothing else for this type.
- `company1.derivation.frame_detectors.vehicle_exit_entry` is CT3's frame
  adapter. `create().configuration(camera_id, store)` returns `None` while
  the camera has no saved file or `enabled` is false. Otherwise it reads the
  defaults file with `load_defaults`, checks the twelve values and returns them
  as a flat dict. A missing file, a file that is not JSON or an invalid
  value returns `None`, so the rule does not run, and logs an ERROR naming
  the missing file, or the invalid field and its value. Turning a camera off
  or on resets its state, and frames received while it was off are never
  processed.
- `config_version`, computed from this file as ADR 0016 describes, is added
  to that dict as `version` in #865. It is the defaults file's hash, the same
  for every enabled camera, so the saved switch does not change event ids.
  Adding `enabled` to the file in #1110 changed the hash once.
  The defaults changes in #1178 change the hash again. On deployment, the
  runtime resets active state once per enabled camera when it first sees the
  new version (FR-275). Existing checkpoints use the same format and are read
  as usual. The reset clears pending candidates and remembered person tracks.

Track classification and person endings are implemented in #862 (FR-263 to
FR-265). `create().process(frame, configuration)` consumes normalised frames
and keeps independent track state per camera. A vehicle latches at its first
detection in `vehicle_classes` with a score at least `minimum_class_score`.
A person latches at its first qualifying `Human` detection; earlier
unclassified or low-score observations do not backdate its start. Later
observations update the last time and box even without a class, while the
first time and box stay unchanged.

A person ends on `ended_track_ids` or when the difference between frame
time and its last observation strictly exceeds `max_gap_seconds`. Equality
keeps it alive. Absence is checked before processing new observations, so
an observation after a timeout needs to qualify again. An end reported in
the same frame as a detection is applied after that observation.

Proximity, stopped state and vehicle memory are implemented in #863
(FR-266 to FR-268). `next_to(person_box, vehicle_box, configuration)` tests
the person's centre against the vehicle box expanded by `next_to_margin`
times its width on each horizontal side and its height on each vertical
side. The rectangle's boundary is included.

Each vehicle keeps a bounded history of observed box centres and a `stopped`
flag. A complete `stopped_window` must have elapsed before it can be stopped.
Every observed centre within that window must be strictly closer than
`stopped_movement_limit` to the current centre. Distances use image-width
units: vertical differences are multiplied by image height / image width.
One observation at or before the window start is retained to establish
coverage; older observations are removed. Positions are not interpolated.

Only observations update `stopped`, `box` and `last_seen`. Thus an unseen
stopped vehicle stays stopped at its last box, and an unseen moving vehicle
does not become stopped through absence. On every frame, including empty
frames, vehicles whose age since `last_seen` is at least `memory` are removed
before processing detections. State remains independent per camera.

Exit and entry events are implemented in #864 (FR-261, FR-262, FR-271).
`process` returns the events each frame completes. After a frame's
detections are applied, every observed person is judged against the
vehicles in memory. A vehicle qualifies when it is `stopped` and the
person's centre is next to it, and the nearest qualifying vehicle wins.
Distance is the Euclidean distance between box centres in image units.
The event names the person in `object_track_id` and keeps
`vehicle_track_id`, `distance` and the matched vehicle's box,
`vehicle_bounding_box` (#1188), in `attributes`.

- `vehicle_exit` is judged at the person's first observation, with that
  frame's time and box. It is emitted on the first observation where
  `last_seen - first_seen` reaches `minimum_exit_length` (inclusive), once
  per person track. A person that first appears away from a stopped vehicle
  and walks up to one later is no exit.
- `vehicle_entry` is judged at the person's latest observation, with that
  frame's time and box. It is emitted when the person ends, by
  `ended_track_ids` or by the gap timeout. The time is the last observation,
  not the frame that ends the track.
- Both keep the vehicle, its stopped state and the distance of the judged
  observation. A vehicle that stops or starts moving later does not change
  the event.

Edge and history guards are implemented in #866 (FR-269, FR-270, FR-281):

- `near_edge(person_box, configuration)` rejects a centre at or within
  `edge_margin` of any image edge, in normalised image coordinates. Exit
  checks the person's first box; entry checks the last observed box. A
  later move into or out of the margin does not change the exit anchor.
- Every event returned by `process` passes through the same emitted-event
  history, keyed by camera, event type and person track id. Exit and entry
  are independent, so an exit still allows the person's first entry.
  Vehicles and persons are matched only inside the frame's camera state.
- `reset(camera_id, cause)` clears that camera's active vehicles, persons
  and pending events, retaining both emitted-event histories. Runtime
  causes include configuration change, backwards time and missing buffer;
  the runtime calls reset before processing the triggering frame.
- `export_state()` includes active tracks, vehicle motion observations,
  pending person events and both histories. `restore_state(state)` replaces
  them with the saved state. The checkpoint is detached JSON data, with
  camera and track ids stored as values, timestamps as ISO strings and
  histories as lists. An uninterrupted track can complete after restore.
  Emitted-event history has no expiry, since FR-270 also covers resets and
  restarts.

The second entry path (#867, FR-288) remembers a person whose track ended
away from the image edge for up to `second_entry_wait`. When a vehicle track
starts next to the person's last box, the person becomes an entry candidate.
The match uses the vehicle's first box.

- At every observation up to and including one second after the vehicle's
  first observation, the rule measures displacement from the first box
  centre. A displacement greater than `second_entry_max_start_speed` times
  one second immediately clears the vehicle's candidates.
- Only an observation more than one second after the first can complete an
  entry. Its displacement must be strictly greater than
  `stopped_movement_limit` and at least `second_entry_min_travel`. The rule
  discards the candidates if it forgets the vehicle under `memory` first.

Both filters measure distance between box centres in image widths, with the
vertical difference multiplied by image height divided by image width. The
event keeps the person's last observed time and box, and the common history
filter applies to both entry paths.

The full event with `event_id` and `version` belongs to #865, the second
entry path to #867, and runtime integration to #868. Level 1 #863 component tests
(W-T 47-CT3-123 to 137) verify geometry and remembered vehicle state without
events. Level 1 #862 component tests (W-T 47-CT3-141 to 151)
replay the existing frames and inspect `cameras[camera_id][role][track_id]`.
They compare `first_seen`, `first_box`, `last_seen` and `box` against the
fixture's expected observation indices after every frame. This inspection
is specific to the component tests. The Level 2 #864 integration tests
(W-T 47-CT3-29 to 54) keep the original #862 and #863 event assertions and
fixtures, including no false entry after class dropout. Together with the
Level 1 event tests (W-T 47-CT3-55 to 69) they verify the events.

### Bag handover (CT3)

Built in #1008 (FR-344, US-040). One defaults file, the same for every
camera, shared by person classification, bag state, meeting detection and
handover timing:

    config/defaults/bag_handover.json

It uses the shared defaults format, `{"<key>": {"default": <value>,
"allowed": {...}}}`. The thresholds below are not saved per camera and not
editable. The per-camera on/off switch (FR-364, #1109, implemented in #1012) saves
only `enabled` in `bag_handover.json`, off by default, as #1110 does for
vehicle exit and entry (ADR 0016, update of 2026-11-23). Admin shows a
Bag handover tile with an Enabled checkbox and Save rule. GET, PUT and
DELETE use `/cameras/{camera_id}/rules/bag_handover`. GET without a saved
file returns `enabled: false`, `version: null` and `saved: false`; DELETE
removes the switch and disables the camera. Thresholds cannot be saved
through this route. The event list shows "Bag handover" and offers its type
filter even before any such event has been loaded (FR-346).

| Field | Meaning | Unit | Allowed | Default |
|---|---|---|---|---|
| `enabled` | Default camera switch; only this setting is editable per camera | | true or false | false |
| `minimum_class_score` | Minimum Human class score | | 0 to 1 inclusive | 0.65 |
| `bag_frame_count` | Bag frame count | frames | integer, >= 1 | 2 |
| `bag_window` | Bag window | seconds | > 0 | 4 |
| `no_bag_time` | No-bag time | seconds | > 0 | 2 |
| `minimum_time_seen` | Minimum time seen | seconds | >= 0 | 1 |
| `meeting_margin` | Meeting margin | | >= 0 | 0.5 |
| `handover_window` | Handover window | seconds | > 0 and <= 600 | 60 |
| `max_gap_seconds` | Gap tolerance | seconds | > 0 | 60 |

- The limits are FR-344's and are the file's `allowed` entries. `checked_rule`
  in `company1.rules.config`, with `thresholds_only=True`, requires all eight
  threshold keys, rejects any other key and raises `RuleErrors` naming every
  invalid field. For saved camera settings, its normal call requires a
  boolean `enabled` and rejects every other setting. `CONFIGURATION_TYPES`
  registers the type for this camera switch.
- `company1.rules.bag_handover.configuration()` reads the file with
  `load_defaults`, checks it and returns the eight values as a flat dict. A
  missing file, a missing setting (including `enabled`), a file that is not JSON or an invalid
  value returns `None`, so the rule does not run, and logs an ERROR naming
  the missing file, the missing setting, or the invalid setting and its
  value.
- The frame adapter `company1.derivation.frame_detectors.bag_handover`
  (#1011, FR-345, FR-347) runs the rule in the frame rules dispatcher for
  every camera that delivers frames and owns `bag_handover.rule.jsonl`. Its
  `configuration()` returns that dict plus `version`, the first 16 hex
  characters of the SHA-256 of the defaults file as JSON with sorted keys
  (ADR 0010), or `None` when the defaults are invalid or the camera has no
  saved `enabled: true`. The dispatcher reads past frames while disabled;
  switching in either direction resets active state and preserves event
  history. The switch does not change `config_version`. A reset clears only that
  camera's active state (persons, bags and meetings) and keeps its
  emitted-event history, which is created when the camera first reports an
  event. `export_state()` lists both per camera, with camera ids as values,
  and `restore_state()` replaces them. #1009 and #1010 fill the active state.
- `process()` returns a `bag_handover` event (section 4.2, #1013) for each
  handover the rule confirms on the frame, at most once per receiver and bag
  gain (FR-341). The history holds `[receiver track id, event_time]`, where
  `event_time` is the receiver's first bag report after the meeting. It does
  not hold `config_version`, so the same frames processed again after a
  reset for any cause (`config_version`, `backwards_time`, `missing_buffer`)
  or after a restart report nothing. A later, different gain by the same
  receiver has another `event_time` and is reported. The history is never
  pruned, like vehicle exit and entry's, so a clock rollback cannot repeat
  an old handover.

#### Person and bag history (#1009)

`company1.rules.bag_handover.Persons()` holds one camera's history. Feed
normalised frames in frame-time order to `observe(frame, configuration)`,
using the flat checked defaults. A track latches as a person at its first
`Human` detection meeting `minimum_class_score`; later classless detections
continue it. Bag and no-bag observations are retained for the same camera
track even before that latch (#1227). Queries require a qualified person;
a track that never qualifies cannot contribute a handover. Once qualified,
its retained early observations can establish pre-meeting possession or
prevent a false gain. Histories are not shared across camera or track IDs.
Possession requires `bag_frame_count` reports within the inclusive `bag_window`.
`ended_track_ids` ends a track explicitly; a gap strictly greater than
`max_gap_seconds` ends it at its last observation for the minimum-seen check.

`bag_changes(person_a, person_b, meeting_time, now, configuration)` takes two
track IDs and ISO frame timestamps. It returns two dictionaries in argument
order, first A then B, each with `status`: `pending`, `none`, `gained` or
`lost`. `pending` means the meeting can still qualify; `none` means it cannot.
A confirmed gain or loss remains queryable for twice the handover window
after the meeting (120 seconds with defaults), inclusive. Older meeting
queries return `none`; this limit also applies to `gained` and `lost`.

- Gain requires no bag report during the pre-meeting `no_bag_time`, shortened
  to the track's observed history only if at least `minimum_time_seen` remains.
  Possession must be confirmed by the handover deadline. A `gained` result
  includes `time` and `box` from the first post-meeting bag report, rather
  than the report that confirms possession.
- Loss requires possession at the meeting and an uninterrupted `no_bag_time`
  without a bag within the handover window. Brief continued possession after
  the meeting leaves the candidate pending (#1227). A fresh bag report resets
  the interval; the first subsequent observation without a bag starts it again.
  If no fresh report follows the meeting, the interval starts at the meeting.
  An earlier track end qualifies only after `minimum_time_seen` in that interval.
  A temporary 1.5-second occlusion does not confirm loss.
  For an active track, the interval extends only through its latest observation;
  advancing frame time alone cannot confirm loss while departure is unresolved.
  An explicit track end uses its end time; a gap uses the last observation.

The original boolean queries remain available: `is_person(track_id)`,
`has_bag(track_id)`, `ended(track_id)`, `gained(track_id, meeting_time)` and
`lost(track_id, meeting_time)`. They use the last observed frame and defaults.

History is pruned on each observed frame, using frame time rather than wall
time. Bag reports are retained for `2 * handover_window + max(bag_window,
no_bag_time)` (122 seconds with defaults), inclusive, so every supported meeting
retains its required pre-meeting history. Ended tracks older than this limit
are removed, including unqualified tracks. The boolean track queries then
return false for those forgotten IDs. Active tracks retain their original
start time and latched classification; old bag reports and observations without
a bag are pruned. Both observation histories are included in checkpoints;
checkpoints from before #1227 have no observations without a bag, and build
that history from subsequent frames.
This bounds history by recent traffic rather than total process uptime and
does not require changes to #1010's method calls. Long jumps in frame time
can expire meetings; arbitrary historical replay queries need the raw store.

#### Meetings and handover detection (#1010)

`company1.rules.bag_handover.Handovers().observe(frame, configuration)` takes
ordered normalised frames for one camera and the flat checked defaults. Two
person tracks meet when either box centre lies inside or on the edge of the
other box expanded by `meeting_margin` on each side. The first meeting frame
sets the time and the centre-to-centre distance in normalised image coordinates.

Each pending pair is checked once per frame against its original meeting time.
A handover requires a confirmed gain and loss within `handover_window`, by the
frame that establishes the giver's track end at the latest. Resolved and
expired pairs are removed from the pending set.

When gain and loss first confirm a handover for a receiver, choose among the
givers who qualify on that frame. The shortest centre-to-centre distance on each
pair's first meeting frame wins. Equal distances are resolved by the lowest
giver track ID. The result contains `receiver_track_id`, `giver_track_id`,
`meeting_time`, `event_time` and `bounding_box`. The last two fields come from
the receiver's first bag report after the selected meeting. Runtime reset and
state recovery belong to #1011, and the event and its publication to #1013.
`export_state()` returns the persons, pending meetings and nearby pairs as
JSON, and `restore_state(state)` replaces them, so the frame adapter can
checkpoint them.

### Overcrowding (CT2)

The detector settings (FR-252 to FR-257) are one defaults file, the same for
every camera and not editable: `interval_seconds`, `percentile`,
`min_samples` and `timezone` under `settings` in

    config/defaults/overcrowding.json

The camera's event switch is saved per camera (#1146, FR-260, ADR 0016,
update of 2026-11-25). The file holds only `version`, `camera_id` and
`enabled`:

    <RULES_DIR>/<namespace>/<camera_id>/overcrowding.json

- Without a saved file the camera's events are on. The default is in the
  code, not in the defaults file, whose hash is `config_version`.
- `GET /cameras/{camera_id}/rules/overcrowding` answers the saved file with
  `"saved": true`, or `{"version": null, "camera_id": <id>, "enabled":
  true, "saved": false}` without one.
- `PUT` takes `{"enabled": true|false}` and the optional `version` (409 on a
  stale one). A missing or non-boolean `enabled`, or any other key such as
  a detector setting, is a 422 naming the field (`checked_overcrowding_switch`
  in `company1.rules.config`). `DELETE` answers 204 and turns the events on.
- The switch is for events only. `create().configuration(camera_id, store)`
  of `company1.derivation.frame_detectors.overcrowding` returns the defaults
  and their `version` either way, plus the camera's `enabled`, so switching
  resets neither the baseline nor the detector state and changes no event
  id. Every frame is still counted, evaluated and learned; while `enabled`
  is false the events decided are dropped, never published later, and an
  event decided then is still active (FR-259).
- Admin shows "Overcrowding" (Statistical) with one Enabled checkbox and Save
  rule (`src/frontend/src/pages/admin/Overcrowding.jsx`).

### Camera obstruction (CT5)

The camera's settings (FR-208, FR-209, #1170, ADR 0016, update of
2026-11-16) are one file per camera:

    <RULES_DIR>/<namespace>/<camera_id>/camera_obstruction.json

It holds `version`, `camera_id`, `enabled`, `window_seconds`, `k_windows`,
`a_min`, `lower_percentile`, `n_min_baseline`, `timezone` and
`baseline_reset`. Defaults, limits, labels and help come from
`config/defaults/camera_obstruction.json`, whose `max_confirmation_seconds`
(540) caps `window_seconds` × `k_windows`, so that `event_time` − 5 s is
still inside the 590 s video retention when an episode is confirmed (ADR
0020, decision 4). A missing defaults file stops the API at start.

- `GET /cameras/{camera_id}/rules/camera_obstruction` answers the saved file
  with `"saved": true`, or every default with `"version": null` and
  `"saved": false` without one, `enabled` false. Reading saves nothing.
  Both answers, and a successful `PUT`'s, carry Admin's `parameters` table
  (#1166): per setting its `label`, `help`, `default`, `editable`, the
  `allowed` `min` and `max`, `integer` and any `unit`, from the defaults
  file. The time zone has `editable` false.
- `PUT` takes every setting, the optional `baseline_reset` (null or a
  non-empty string, #1169's Reset baseline) and the optional `version` (409
  `version_conflict` with `current_version` on a stale one). Each invalid,
  missing or unknown field is a 422 naming it (`checked_rule` in
  `company1.rules.config`); a product over the cap names `k_windows`. A
  rejected save keeps the saved file and version. The file is replaced
  atomically, as for every type.
- The frame adapter learns and detects only after a save with `enabled`
  true (data model 02, section 12.24).

---

## 6. Event store

PostgreSQL **17.11**, pinned in `docker-compose.yml`. Use the same version in any
other compose file, container or CI job; bump it deliberately and tell the team.
Schema changes go through Alembic migrations written in plain SQL.

### Testing sessions (#1180, QAT)

Alembic revision 0010 adds `test_session` and preserves sessions from the
prototype's revision 0009. Each event store keeps its own
sessions, so lab and staging can run independently.

| Column | PostgreSQL type | Meaning |
|---|---|---|
| `id` | `bigint` identity | Stable session ID, shown as `Test <ID>`. |
| `started_at` | `timestamptz` | Database statement time when Start succeeds. |
| `ended_at` | `timestamptz`, nullable | Database statement time when End succeeds. |
| `start_seq` | `bigint` | Committed event feed cursor at Start, exclusive. |
| `end_seq` | `bigint`, nullable | Committed event feed cursor at End, inclusive. |

An active session has both end fields null. A partial unique index enforces
one active run per store. Start and End serialize session changes and record
the same committed `coalesce(max(seq), 0)` as the event feed cursor in the
statement that writes the boundary. ADR 0007 makes sequence order agree
with the loader's commit order. A loader transaction still in flight is
outside the sampled boundary. Repeating End for the same run returns the
stored boundaries.

The run stores its boundaries only. Counts, details and CSV read every
current row with `start_seq < seq <= end_seq` and `deleted_at IS NULL`, across
all cameras. The sequence gives display and export order, and `event_time`
gives the timestamp shown. Deletion through Events reduces the visible count
and removes the detection from subsequent detail and export requests. A
manual reset that reuses feed sequence numbers must also reset the sessions
in that store.

Deleting a completed run removes its `test_session` row permanently. Its
detections and media remain available through Events. Other sessions keep
their IDs and the identity sequence continues allocating new IDs.

### Known limitations

- **The loader only adds rows.** When a detector file is loaded again, an
  `event_id` already stored is skipped, but a row whose event is no longer in
  the file stays in `micro_event`. That happens when a rule or a baseline
  changes, because every event then gets a new id (section 9.3). The loader
  records which file each row came from (`source_file`, #158). Marking the
  rows that are gone as withdrawn is deferred (#190, section 9.7), because
  once ADR 0015 and ADR 0016 are built no detector drops a published line.
  Until then, a store with stale rows is cleared by hand
  (`TRUNCATE micro_event, load_progress`) and reloaded, as in the cutover of
  section 9.8.
- **Resolved: a config version that did not follow the values.** The camera
  config's `version` was declared by hand, and `cfg-v1` covered both 110° and
  135° intended direction while the zone detector existed. No event carries
  that version any more. Rule events carry a hash of the rule and statistical
  events a fingerprint of the detector config (section 5), and neither can
  stay the same when a value changes.

---

## 7. Clip

Files on disk. Only the reference is stored in the database.

| Field | Type | Note |
|---|---|---|
| `clip_status` | string | Where the clip stands, below |
| `clip_path` | text | Relative path, `clips/<event_id>.mp4` |
| `clip_start_time` | timestamp | When the clip begins, so the UI can seek |

Written back onto the `micro_event` row by the clip service
(`company1.video.clips`), which cuts `event_time` -5 s to +5 s out of the video
of the event's camera, `<VIDEO_BUFFER_DIR>/<camera_id>/`.

| `clip_status` | Meaning | UI |
|---|---|---|
| `pending` | Not settled yet, video still arriving | "Video pending" (FR-008) |
| `ready` | Clip covers the whole window | Play |
| `partial` | Clip exists but part of the window has no video, e.g. an event right after recording started (FR-010) | Play, labelled incomplete |
| `unavailable` | No video for the window: before the buffer started, aged out, or stream down | "No video" |

FR-008 and FR-010 above follow the numbering in `docs/requirements/`. On
GitLab they are FR-009, and FR-011 together with FR-012.

Clips are joined from one-second segments without re-encoding, so a clip
starts at a segment boundary up to a second before the window. Seek to
`event_time - clip_start_time` to show the event itself.

**Event image.** Decided by the architect on 14 October 2026 for FR-052
(#328, #329); built (#328), for rule events at their own moment and box
(#635), and for Gathering events at the group's moment and whole-group box
(#888).

- Once the clip service has settled a clip as `ready` or `partial` and the
  clip is playable, it cuts the frame at `event_time - clip_start_time` of
  that clip, at the clip's full resolution, to `<CLIPS_DIR>/<event_id>.jpg`.
  It writes a temporary file and renames it, and only then sets
  `image_path` to `clips/<event_id>.jpg`.
- An event whose clip is `unavailable`, or does not cover `event_time`, gets
  no image, and its `image_path` stays null. FR-052, updated on 15 October
  2026, asks to record that such an event has no image: a null `image_path`
  on an event whose clip is settled is that record. While the clip is
  `pending`, null only means "not yet".
- A failed cut is tried again on the next pass of the clip service. Making
  the image never changes the clip's status, path or start time, and never
  delays them (NFR-002).
- The clip service draws the event's `bounding_box` on the image in red. When
  the event has `attributes.vehicle_bounding_box` (vehicle exit and entry,
  #1188, FR-278), it also draws that box in blue. It decides on the presence
  of the attribute, not on the event type, so an event without it gets only
  the red box.
- The image is the full frame. The UI draws the event's `bounding_box` on it,
  because video and metadata can be up to 1 s apart (NFR-003) and a crop could
  miss the person.
- The image is not the camera's object snapshot
  (`com.axis.scene.object_snapshot.v1`), which would put every passer-by in
  the raw store. IF-002 and SC-005 were updated on 15 and 16 October 2026
  to match.
- The image is deleted with the clips, by hand, as section 9.8 describes
  (SC-013). One event's clip and image are also deleted with the event
  (#949, section 4.2).

---

## 8. API response shape

What the operator UI receives. Flattened, so the UI does not join anything.
The example is a statistical event; its ids and values are made up.

```json
{
  "event_id": "8f3a2b91c4d05e67",
  "camera_id": 1,
  "object_track_id": "b3f36ba5-3f23-42b0-97e9-94672d96f9b0",
  "event_type": "wrong_direction",
  "event_time": "2026-09-18T13:23:16.534954Z",
  "reviewed_at": null,
  "class_type": "Human",
  "bounding_box": { "left": 0.69, "right": 0.73, "top": 0.25, "bottom": 0.33 },
  "zone_id": null,
  "related_track_id": null,
  "attributes": { "heading_degrees": 312.4 },
  "detector": "statistical",
  "anomaly": {
    "feature_name": "travel_direction_deg",
    "value": 312.4187,
    "score_type": "bin_probability",
    "score": 0.02,
    "threshold": 0.05,
    "percentile_rank": null,
    "baseline_id": "5d1c0a9e7b3f2a46",
    "baseline_sample_count": 250,
    "direction_bin": 6,
    "bin_center_deg": 292.5,
    "bin_count_in_baseline": 5,
    "dominant_bin_center_deg": 112.5,
    "dominant_bin_share": 0.7,
    "reason": "Direction 312.4187 degrees: 5 of 250 baseline tracks in bin 6 (p=0.02 < alpha=0.05)."
  },
  "schema_version": 1,
  "clip": {
    "status": "ready",
    "path": "clips/8f3a2b91c4d05e67.mp4",
    "start_time": "2026-09-18T13:23:11.534954Z"
  },
  "config_version": "3c9a5e0f1b7d2e84"
}
```

`anomaly` is null for a rule event. `clip` is always present; `clip.status`
says whether there is video (section 7), and `path` and `start_time` are null
until there is.

The API returns `detector`, `anomaly` and `schema_version` as the detector
wrote them (section 9.2). The `anomaly` block above is the one the statistical
detector writes, with K = 8 (data model 02, section 2.7). `zone_id` is null
for the events of both detectors. Rows loaded before #158 return null
`detector` and `schema_version`.

The API also returns `related_track_id` and `attributes` from section 4.2.
Both detectors write the track's heading as `attributes.heading_degrees` when
it is defined, and proximity events published before #1292 carry
`related_track_id` (#592, #593).
Tailgating writes `attributes.leader_track_id` and
`attributes.time_difference_s` instead (#854). `clip.path` is
relative to the API root, which serves the clip files.

Built (#264), as agreed on 14 October 2026: every event also carries
`reviewed_at`, null until the operator marks it (section 4.2), and
`PUT /events/{event_id}/reviewed` marks one event. It answers 200 with the
event, also when the event was already marked, and 404 for an unknown id, as
`GET /events/{event_id}` does. The timestamp is the API's UTC time of the
first mark, in the same format as `event_time` (six decimal places and `Z`).
List, feed and detail responses always include the field. The PUT needs no
request body; body values cannot clear or replace the timestamp, and there
is no route to unmark an event.

Built (#949): `DELETE /events/{event_id}` deletes one event with its clip and
image (section 4.2) and answers 204 with no body. An unknown or already
deleted id answers 404. Afterwards the list, the feed and
`GET /events/{event_id}` no longer return the event, and
`PUT /events/{event_id}/reviewed` answers 404 for it.

Built (#1118): `DELETE /events` deletes every event that is not yet deleted,
each with its clip and image, and answers 200 `{"deleted": <number of
events>}`, `{"deleted": 0}` on an empty event store. A clip or image that
cannot be deleted rolls the whole deletion back and answers 500, as
`DELETE /events/{event_id}` does.

Built (#1160): `POST /events/delete` with body `{"event_ids": ["<id>", ...]}`
deletes the listed events, each with its clip and image, and answers 200
`{"deleted": <number of events marked>}`. Ids that are unknown or already
deleted are skipped and not counted. An empty or missing `event_ids` answers
422 `{"errors": [...]}`. A clip or image that cannot be deleted rolls the
whole request back and answers 500, as `DELETE /events` does. It is a POST,
not a DELETE with a body: proxies may drop that body, and a list of ids can
be too long for a URL.

Agreed on 14 October 2026 and built (#328): every event also carries
`image_path`, null until the event's image exists (section 7). The API
serves the image under `/clips`, like the clip.

Built (#920, FR-214): every event also carries `loaded_at`, when the event
store loaded the row (`micro_event.loaded_at`), in the same format as
`event_time`. It is the later processing time, never the source time: a
statistical High speed event is loaded after its track has completed.

**Error answers.** Decided by CT1 on 16 October 2026 (#315), as ADR 0016
left to CT1:

- The new routes, the statistics routes and the rule routes per type
  (ADR 0014, ADR 0016), answer an invalid request with 422 and
  `{"errors": [...]}`: one entry per invalid field, each with its `field` and
  a `message`. Other errors are `{"error": "<code>", ...}`, for example
  `{"error": "unknown_camera", "camera_id": 7}` or
  `{"error": "version_conflict", "current_file_version": "..."}`. From
  sprint 3 a rule save with an outdated `version` answers
  `{"error": "version_conflict", "current_version": "..."}` (FR-117).
- The routes built before keep FastAPI's `{"detail": ...}`: the event, feed,
  reviewed, snapshot and health routes.

The notification feed (`GET /events/feed`) pages on `micro_event.seq`, the
order rows were stored in, not on `event_time`. Tracks arrive out of time
order: a Human track comes about 20 s after its Head track but has an earlier
`event_time`, so a cursor on `event_time` would skip it. `seq` has gaps and is
only meaningful as a cursor.

The API returns every stored row, and callers filter. Both detectors evaluate
only Human tracks, so a person's Head track gives no event, and an event
appears only after the Human track has arrived, a median of about 20 s after
the person left (data model 02, section 6). The UI still asks for
`class_type=Human`, and from #920 also for every `high_speed` event, whose
`class_type` is `Vehicle` or `Human`. Its feed is unfiltered and the UI
keeps the same events.

`GET /events` and `GET /events/feed` also take `detector=rule` or
`detector=statistical` (FR-065, #327) and then return only that detector's
events, combined with the route's other filters. Any other value answers 422,
as an invalid `camera_id` does. Rows with `detector` null, loaded before #158,
are returned only when no `detector` is given.

### Testing prototype API (#1180, #1182, #1096, #1107)

`GET /features/testing` returns `{"enabled": false}` by default. Set
`TESTING_PAGE_ENABLED=1` in the Query API environment before it starts to
enable the following routes and show Testing in the operator navigation.

| Route | Result |
|---|---|
| `GET /test-sessions` | `active` is a session or null. `completed` lists completed sessions newest first, each with its current `detection_count`. |
| `POST /test-sessions` | Starts a session or returns the existing active session. |
| `POST /test-sessions/{id}/end` | Ends the specified session or returns its original completion. An unknown ID returns 404. |
| `GET /test-sessions/{id}` | Returns `session` with its visible count and `events` in sequence order. Active or unknown sessions return 404. |
| `DELETE /test-sessions/{id}` | Deletes the completed session and returns 204. An active session returns 409. A missing session returns 404. |
| `GET /test-sessions/{id}/export.csv` | Exports the same visible detections, in sequence order, as UTF-8 `test-<ID>.csv`. Empty runs have only the header. |

The session fields match the table in section 6. CT1 owns the event response
contract. The Testing detection has `event_id`, `event_time` (UTC ISO 8601),
`event_type`, `camera_id`, `detection_topic` and `detection_method`, plus
`incident_id` where the store supplies it. The topic is `frame`, `track`, or
null and comes from the loader's `source_file` producer filename (ADR 0023,
decision 7 and section 9.4 here). For example,
`gathering_frames.statistical.jsonl` yields `frame` and
`gathering.statistical.jsonl` yields `track`. Both have method `statistical`.
Records with unrecognised or missing provenance have a null topic and remain
visible. The method is independently `rule-based`, `statistical`, or null.

The CSV header is
`event_id,event_time,event_type,camera_id,detection_topic,detection_method,incident_id,clip_url`.
Unknown values are empty. A ready or partial clip with a stored path uses the
operator-facing API origin and the player path for its URL. The export
includes every visible detection even when several have the same incident ID.

### Camera delivery status (#324)

Built for FR-049, as decided by the architect on 14 October 2026. Capture
keeps the track connection status in `<STATUS_DIR>/<camera_id>.json` for each
camera in `CAMERA_CONFIG` (default `data/live/status`). A camera configured
for `com.axis.scene.frame.v1` also has `<camera_id>.frames.json`, with the same
fields for its independent frame connection (FR-141, ADR 0018 decision 8).
Only the Query API reads these files.

| Field | Meaning |
|---|---|
| `camera_id` | the camera's id in its camera config |
| `connected` | true from the camera's answer to the subscribe request until the connection ends |
| `since` | UTC time `connected` last changed; a retry that fails for another reason keeps it |
| `reason` | null while connected, otherwise one fixed code, below |
| `http_status` | the HTTP status of a `refused` connection, otherwise null |
| `updated_at` | UTC time of this write |

| `reason` | When |
|---|---|
| `closed` | the camera closed the connection |
| `heartbeat` | the heartbeat ended a connection that went silent |
| `frame_timeout` | no message arrived on the frame connection for 5 s |
| `refused` | the token request or the handshake answered with an HTTP error |
| `failed` | the connection could not be made or failed otherwise, including a timeout |
| `stopped` | capture was stopped cleanly (Ctrl-C) |

The file holds fixed codes only, never error text, URLs or the session token.
Capture writes it on every change and at least every 2 s, to a temporary
file renamed over the old one, so a reader never sees half a file. Nothing is
written before the connection's first attempt has a result. A frame timeout
closes only the frame connection, writes `frame_timeout` immediately, waits
`RETRY_DELAY_S` (5 s), and subscribes again. A successful subscription clears
the failure. Track capture and its status continue independently; a quiet
track connection has no message timeout.

`GET /health/cameras` answers 200 with one entry per camera in
`CAMERA_CONFIG`, ordered by `camera_id`:

```json
[
  {
    "camera_id": 1,
    "metadata": { "ok": true, "since": "2026-10-15T09:00:00.000000Z", "reason": null, "http_status": null },
    "frames": { "ok": false, "since": "2026-11-11T09:00:05.000000Z", "reason": "frame_timeout", "http_status": null },
    "video": { "ok": true, "age_s": 0.8 }
  }
]
```

- `metadata` is the file's state while it is fresh. Without a file it is not
  ok with reason `no_status` and `since` null (capture never ran). A file not
  written for over 15 s is not ok with reason `stale` and `since` set to its
  `updated_at` (capture stopped without a clean stop). A `stopped` file stays
  `stopped`, since capture no longer refreshes it.
- `frames` reads the frame status file with the same freshness and clean-stop
  rules as `metadata`, and the same `{ok, since, reason, http_status}` fields.
  It is null when the camera config has no frame topic. Both connection
  statuses refresh every 2 s and become `stopped` on Ctrl-C.
- `video` is not ok when the camera's newest segment in
  `<VIDEO_BUFFER_DIR>/<camera_id>/` is over 5 s old, with `age_s` null when
  there is none.

---

## 9. Detection events from CT2 and CT3 (#158)

Two detectors produce `wrong_direction` events: the grid rule of CT2
(`company1.derivation.configured_wrong_way`), which the watcher runs since
#172, and the statistical detector of CT3 (`company1.statistics`), which the
command `company1.derivation.statistical run` runs since #178. The earlier
zone detector was removed in #158. This section is the contract for getting
their events through the loader, the event store and the Query API to the
operator UI.

It is based on the interface draft attached to #158 (draft 6, 7 October 2026)
and on the acceptance criteria of #158. CT1 has agreed to the draft; CT2 and
CT4 have not signed it. The draft itself says that the repository wins where
the two disagree.

### 9.1 Status

Nothing in this section is built unless it says so.

| Point | Status | Owner | Section |
|---|---|---|---|
| New event fields | Built (#158), except `withdrawn_at`, deferred with withdrawals (#190) | CT1 | 9.2 |
| Event identity | Decided by the architect, 8 October 2026; built, and used by both detectors | Architect; CT1 owns the helper | 9.3 |
| Detector file names and atomic replace | Agreed (#192); built for the statistical run (#178) and the watcher (#278) | CT1, CT2, CT3 | 9.4 |
| Reloads compared per source file | Built (#158), except withdrawals, which are deferred (#190) | CT1 | 9.5 |
| Statistical Long dwell event file | Decided by the architect on CT3's proposal, 12 October 2026 (ADR 0015); built (#297) | CT3 | 9.4 |
| Forbidden zone and manual Long dwell rule event files | Decided by the architect on CT2's proposal, 14 October 2026 (ADR 0016); built, from frames since #640 | CT2 | 9.4 |
| Published rule lines never withdrawn | Decided by the architect on CT2's proposal, 14 October 2026 (ADR 0016); built (#278) | Architect; CT2 builds it | 9.5 |
| Published statistical lines never change | Decided by the architect on CT3's proposal, 12 October 2026 (ADR 0015); built (#348) | Architect; CT3 builds it | 9.5 |
| Expiry of old event-file lines | Decided by the architect, 12 October 2026: no line is dropped in sprint 2 (ADR 0015, ADR 0016); a rule for expiry is designed before any line is removed, which reopens #190 | CT1, with CT2 and CT3 | 9.7 |
| Clips kept when an id changes | Deferred: CT1 closed #191 on 14 October 2026, because no published event changes its id once ADR 0015 and ADR 0016 are built | CT1 | 9.6 |
| Loader and clip service updating at once | Deferred with #191 | CT1 | 9.6 |
| Withdrawals | Deferred: CT1 closed #190 on 14 October 2026, because no detector drops a published line once ADR 0015 and ADR 0016 are built | CT1, with CT4 | 9.7 |
| Legacy cutover | Approved by the architect, 9 October 2026; rule events are cleared, not rebuilt (ADR 0016), and `watch_state.json` is kept (architect, 1 November 2026). The watcher has switched to its snapshot files (#278); the cutover comes later, after the demo, and then the loader's hourly path is removed (architect, 2 November 2026). Not carried out | Architect; CT1 and CT2 carry it out | 9.8 |
| Clip cleanup | Decided by the architect, 9 October 2026: no automatic cleanup | Architect | 9.8 |
| One notification per event | Decided by the architect, 16 October 2026: FR-114 applies, and the grouping per camera and track of 12 October 2026 is dropped (#275); built (#275) | Architect; CT4 builds it; the requirements owner aligns FR-005 | 9.9 |
| Explanation fields and labels | Open | CT4; the label wording with Axis | 9.9 |
| Contents of the `anomaly` block | Built (#176, #158); CT4 display decisions pending | CT3, CT1, CT4 | 9.9 |
| `zone_id` and `event_time` for the rule events | Built for the grid rule as described in 9.9; defined for every rule type in ADR 0016, 14 October 2026 | CT2 | 9.9 |
| Gathering group notifications and evidence | Built (#889), FR-246 to FR-248 | CT4 | 9.4 |
| Sudden scatter group notifications and evidence | Built (#1139), FR-328 to FR-332 | CT4 | 9.4 |

An approval of the merge request that adds or changes a point here counts as
that team's sign-off.

### 9.2 New event fields

#158 adds these to `micro_event` (section 4.2) and, except `source_file`, to
the API response (section 8).

| Field | Type | Note |
|---|---|---|
| `detector` | string, nullable | `rule` for CT2, `statistical` for CT3 |
| `anomaly` | jsonb, nullable | Why a statistical event was flagged. Null for rule events. CT3 mapping and pending CT4 display decisions, see 9.9. |
| `schema_version` | int, nullable | Version of the input record the event was built from (ADR 0009) |
| `source_file` | text, nullable | The name of the file the row was loaded from. Used by the loader only, not returned by the API. |
| `withdrawn_at` | timestamp, nullable | Set by the loader when the event is withdrawn, see 9.7. Null otherwise. |

The loader and the API pass `detector`, `anomaly`, `schema_version` and
`attributes` through unchanged (#158). Migration 0005 adds the columns as
nullable and fills nothing in: rows loaded before #158 keep null `detector`,
`schema_version` and `source_file` until the cutover (9.8) clears them. The
API returns null for those rows, so clients must accept null in both fields.
`withdrawn_at` comes with withdrawals, which are deferred (#190, 9.7).

### 9.3 Event identity

`event_id` is the first 16 hexadecimal characters of the SHA-256 of this
string, encoded as UTF-8:

```text
micro_event|<camera_id>|<object_track_id>|<event_type>|<detector>|<zone_id>|<event_time>|<schema_version>|<config_version>|<baseline_id>
```

- Only `zone_id` and `baseline_id` may be missing, `None` or empty; they are
  hashed as the empty string. `zone_id` is empty for statistical events, and
  `baseline_id` is empty for rule events. Any other missing, `None` or empty
  value is an error (architect, 8 October 2026).
- `event_time` is hashed exactly as written in the event:
  `YYYY-MM-DDThh:mm:ss.ffffffZ`, in UTC, always with six decimals. Any other
  form, or a `datetime` instead of a string, is an error, so it never gives a
  different id silently.
- `baseline_id` is the baseline's `id` as defined in data model 02,
  section 2.5.
- CT1 provides one shared helper, and CT2 and CT3 call it. If the helper and
  this text ever differ, the helper wins and this text is corrected.

**Two-track events** (`proximity`, section 4.2). Decided by the
architect on 9 November 2026, on CT1's question A3 (#468); shared helper built
by #593. The event producers remain separate. Tailgating has no
`related_track_id` and appends nothing (#854).

- An event with a `related_track_id` appends `|<related_track_id>` to the
  string above. An event without one appends nothing, so its string, and every
  existing id, stays as it was. An omitted or `None` second track appends
  nothing; an empty second track is an error.
- `object_track_id` is the smaller of the two ids and `related_track_id` the
  larger, both as lowercase strings. A–B and B–A therefore give one id, and
  A–B and A–C give two.
- The helper accepts an optional `related_track_id=None`. It raises
  `ValueError` when `related_track_id` is not larger than `object_track_id`
  as lowercase strings (including equal ids), so a
  detector that takes the pair in the wrong order fails instead of giving a
  second id.
- Sprint 4, agreed, not built (ADR 0022): the helper accepts a missing
  `object_track_id` for a camera-level event and hashes it as the empty
  string, as it does `zone_id`, so every existing id stays as it was.
- A–B and A–C cases are in `event-id-vectors.json`; they await the
  architect's approval in #593's merge request.

The helper is `company1.store.event_id.event_id`. It takes keyword-only
arguments, including the optional second track, and raises on an error:

```python
event_id(camera_id=..., object_track_id=..., event_type=..., detector=...,
         zone_id=None, event_time=..., schema_version=..., config_version=...,
         baseline_id=None, related_track_id=None)
```

The grid detector (`company1.derivation.configured_wrong_way`) uses it, with
`detector` `rule` and no `zone_id` or `baseline_id`; this changed every grid
event id. The statistical producer (`company1.statistics.direction.statistical_events`)
uses it with `detector` `statistical`, no `zone_id` and the baseline's id
(#176). The zone detector, which had no caller since #172, was removed
instead of switched (#158). `company1.derivation.geometry.event_id` is now
used only for the CT3 baseline id, and goes when that id moves next to
`build_baseline` (data model 02, section 2.5) in its own MR.

Tests of the helper itself compare it with the fixed examples the architect
approved (`tests/data/expected_results/ct1/event-id-vectors.json`); other tests
may compute expected ids with the helper.

### 9.4 Detector event files

`company1.derivation.frame_rules` (#640) publishes Forbidden zone and manual
Long dwell from normalised frames read with the shared `read_frames` reader.
Forbidden zone maps each person's box centre using its own grid (row
`min(int(y * rows), rows - 1)`, column likewise). The first observation in a
Forbidden Cell produces the event, including first appearance inside.
Re-entry of the same frame track produces no second event.

Long dwell measures `frame_time` since the first person observation and fires
only on the first observation strictly beyond `max_seconds`, with that
observation's time and box. A gap between track observations greater than
`max_gap_seconds` restarts elapsed time. A new saved configuration version,
a backwards camera clock or missing frames clears that rule's camera state.
Earlier observations before the first Human class do not count; subsequent
null classes do. Events have the fields in section 4.2 and ids from the shared
helper (9.3).

Each rule keeps its own cursor, saved version and last reset cursor per
camera in `<derived>/forbidden_zone_state.json` or `long_dwell_state.json`.
Restart replays from the last reset cursor to rebuild pending state. Each
rule reads previously emitted camera/frame-track identities from its snapshot
at startup, ensuring at most one event per camera, frame track and rule even
when the triggering time or version changes. Both rules can emit on one track.
They reuse the watcher's `publish` to preserve all existing lines in
`forbidden_zone.rule.jsonl` and `long_dwell.rule.jsonl`. The old completed-track
producers are deleted; Wrong way remains with the watcher. Tailgating moved
to frames with #1239 and writes `tailgating_frames.rule.jsonl` from a frame
rules adapter; `tailgating.rule.jsonl` keeps the events published from
completed tracks.
Frames expire after 600 s, so historical completed-track replay cannot rebuild
these events. Keep their published snapshots (ADR 0018).

- A detector writes its events to
  `<derived>/micro_event/<event_type>.<detector>.jsonl`, for example
  `wrong_direction.rule.jsonl` and `wrong_direction.statistical.jsonl`.
  File names never change, because the loader tracks rows by source file.
- A detector writes the event of section 8 without `clip`. The loader gives
  every new event the clip status `pending`, so only CT1 touches clip state.
- A detector replaces the whole file in one step and never appends to it: it
  writes the complete content to `<final name>.tmp` in the same folder,
  flushes and syncs it, renames it over the final name, and syncs the folder.
- The raw store and the records files stay append-only and are not snapshots.

The statistical run publishes `wrong_direction.statistical.jsonl` this way
(#178), and the watcher publishes `<event_type>.rule.jsonl` (#278). The loader
loads only the names in 9.5, so a `.tmp` file, a lock file or any other name is
not read.

The statistical run also publishes
`long_dwell.statistical.jsonl` (#297), under the same rules (ADR 0015). The loader's
name pattern already accepts it. Its event is described in data model 02,
section 2.9.

**Man down producer (#552).**
`company1.derivation.man_down.man_down_event(detection)` maps an internal
`ManDownDetector` detection (data model 02, section 12.4) to the event of
section 4.2. It uses `event_type: man_down`, `detector: rule`, `class_type:
Human`, null `zone_id`, `related_track_id` and `anomaly`, and
`attributes.ratio` rounded to two decimals. Camera, frame track id, box,
schema version and configuration version come from the detection. The first
qualifying lying observation supplies both the box and event time, formatted
as six-decimal UTC before calling the shared event id helper (9.3). The
adapter does not look up the currently saved configuration or mutate its input.

`publish(out, events)` writes `<out>/micro_event/man_down.rule.jsonl` using
the watcher's snapshot publisher. It keeps every existing line byte for byte
and adds only ids not already published, including after a producer restart.
A later rearmed transition has a different time and id; retrying the same
detection leaves the existing event untouched. Changed settings never rewrite
published events. ADR 0018, decision 6, requires retaining this file because
the input frames expire. Live frame subscription is #553, using ADR 0018's
shared reader, rather than the completed-track watcher.

**CT1/CT5 handoff.** CT1's existing loader reads this file and owns storage;
the existing Query API serves it through `GET /events/{event_id}`, the
`man_down` filter on `GET /events`, and `GET /events/feed` (FR-143/174/175).
The producer omits `clip`, `image_path` and `reviewed_at`: CT1 owns their
lifecycle, with a pending clip and null image/review fields on insertion.
CT5's #516 consumes those existing responses. The producer-confirmed fictional
pending/ready and reviewed/unreviewed examples are
`tests/data/expected_results/ct4/events-api.json` (#547). W-T 46-222 checks
their producer fields, canonical ids, image-corrected ratio and matching media
paths; #552 replaces the original illustrative ids with those canonical ids.
Their ready media paths illustrate the response and do not promise footage
absent from the buffer.
W-T 46-225 takes real state-machine detections through this producer, the
loader, PostgreSQL and retrieval/feed/review routes; it uses no mocked boundary.

**Vehicle exit and entry producer (#865).**

| `event_type` | Producer | Snapshot under `<derived>/micro_event/` |
|---|---|---|
| `vehicle_exit` | `company1.derivation.frame_detectors.vehicle_exit_entry` | `vehicle_exit.rule.jsonl` |
| `vehicle_entry` | `company1.derivation.frame_detectors.vehicle_exit_entry` | `vehicle_entry.rule.jsonl` |

The adapter returns the records in section 4.2. `FrameRulesRuntime`
discovers it like any other adapter and publishes its events unchanged,
through the shared snapshot publisher (#833), on the frame that completes
each exit or entry. The runtime keeps the adapter's checkpoint in
`<derived>/frame_detectors/vehicle_exit_entry.json`, so a restart restores
active tracks and both emitted histories (FR-273, #868). The loader stores both snapshots and the Query API
returns both event types (FR-277).

**Bag handover producer (#1013).**

| `event_type` | Producer | Snapshot under `<derived>/micro_event/` |
|---|---|---|
| `bag_handover` | `company1.derivation.frame_detectors.bag_handover` | `bag_handover.rule.jsonl` |

The adapter returns the record in section 4.2, and `FrameRulesRuntime`
publishes it unchanged, through the shared snapshot publisher (#833), on the
frame that confirms the handover. The runtime keeps the adapter's checkpoint
in `<derived>/frame_detectors/bag_handover.json`, so a restart restores the
active state and the emitted history (FR-341, section 5). The loader stores
the snapshot like any other file in `micro_event/`.

**High speed storage (#901).**
`company1.derivation.high_speed.high_speed_event(detection)` maps the
detector's evidence to the record in section 4.2. `publish(out, events)`
uses the shared snapshot publisher for
`<out>/micro_event/high_speed.rule.jsonl` and
`<out>/micro_event/high_speed.statistical.jsonl`. Each snapshot keeps its
published lines and is replaced atomically only when new event IDs are added.
The rule snapshot accepts only the first event for each camera and track ID,
even if a later candidate has a different canonical ID (#1015).
The two methods can each publish an event for the same track and time.
The rule producer is the live frame adapter
`company1.derivation.frame_detectors.high_speed` (#918), which publishes to
`high_speed.rule.jsonl` through the frame runtime.
The statistical producer is the completed-track statistical run
(`company1.statistics.run`, #929), which scores each completed track with
`company1.statistics.high_speed.score_high_speed` and adds its events to
`high_speed.statistical.jsonl`.
The scorer copies the completed track's frame-track IDs into
`attributes.frame_track_ids` in their original order for incident grouping
(FR-348, #1092). Older records without the field give an empty list. The list
does not enter the event ID (section 9.3).

**Overcrowding event (#846).**
`company1.statistics.overcrowding.overcrowding_event(decision, config_version,
schema_version)` maps the decision of the first high observation (FR-258) to
the record in section 4.2, without I/O and without changing the decision. It
uses `event_type: overcrowding`, `detector: statistical`, `class_type: Human`
and null `zone_id` and `related_track_id`. `camera_id` and `event_time` are
the first high observation's. `object_track_id` is the smallest counted track
id, compared as lowercase strings, `attributes.track_ids` lists every counted
id in that order, and `bounding_box` encloses all their boxes (smallest `left`
and `top`, largest `right` and `bottom`). `anomaly` is `{"feature_name":
"people_count", "value": <count>, "threshold": <threshold>, "baseline_id":
<baseline_id>}`, where the threshold is the one the count strictly exceeded
(FR-257). The id comes from the shared helper (9.3) with that `baseline_id`
and the `config_version` given. The frame runtime publishes the events to
`overcrowding.statistical.jsonl` (#833), which the adapter of #848 registers.

**Dead Zone event (FR-294, #1081).**
`company1.statistics.dead_zone.dead_zone_event(decision, config_version,
schema_version)` maps a decision of FR-291 (#1078) to the record in section
4.2, without I/O and without changing the decision. It uses `event_type:
dead_zone`, `detector: statistical`, `class_type: Human` and null `zone_id`
and `related_track_id`. `camera_id` and `event_time` are the triggering
frame's. `object_track_id` is the smallest track in that frame that is Human
under FR-253, compared as lowercase strings, `attributes.track_ids` lists all
of them in that order, and `bounding_box` encloses their boxes in that frame.
`anomaly` is `{"feature_name": "human_presence_share", "value": <share>,
"threshold": <max_presence_share>, "baseline_sample_count": <observed prior
dates>, "baseline_id": <baseline_id>, "local_hour": <hour>}`: the share of the
local hour's observed prior dates with Human presence, and the configured
maximum share, both as fractions (0 of 7 dates gives `value` 0.0 and
`threshold` 0.05). `baseline_id` is the camera's Dead Zone baseline, the one
`GET /cameras/{camera_id}/baselines` shows. The id comes from the shared
helper (9.3) with that `baseline_id` and the defaults file's version as
`config_version`. The frame runtime publishes the events to
`dead_zone.statistical.jsonl` (#833), which the adapter
`company1.derivation.frame_detectors.dead_zone` registers.

**Camera obstruction event (FR-204, #1165).**
`company1.statistics.camera_obstruction.obstruction_event(decision,
config_version, schema_version)` maps a confirmed episode (02, section 12.24)
to the record in section 4.2, without I/O and without changing the decision.
It uses `event_type: camera_obstruction`, `detector: statistical`, null
`object_track_id`, `class_type`, `zone_id` and `related_track_id`, and the
whole image as `bounding_box`. `event_time` is the start of the first of the
K qualifying windows and `attributes.confirmation_time` the end of the last,
both from `frame_time`. `attributes` also holds `window_s` (W), `windows` (K),
`observed_counts` (one per window) and `expected_lower_percentile_count` and
`baseline_samples` of the last window, before it is learned. `anomaly` is
`{"feature_name": "activity_count", "value": <last observed count>,
"threshold": <expected lower-percentile count>, "baseline_id": <baseline_id>}`.
The id comes from the shared helper (9.3) without a track, with that
`baseline_id` and the saved `camera_obstruction.json` version as
`config_version`. The frame runtime publishes the events to
`camera_obstruction.statistical.jsonl` (#833), which the adapter
`company1.derivation.frame_detectors.camera_obstruction` registers.

**Blocked camera view storage (FR-409, FR-412, #1287).**
`company1.video.blocked_view` atomically checkpoints confirmed events as
pending in `<DERIVED_DIR>/blocked_view_state.json`. It adds the events to
`<DERIVED_DIR>/micro_event/blocked_view.rule.jsonl` with the shared snapshot
publisher and then records their published identities. After restart the
publisher can confirm that a pending event is already present by its ID.
The loader reads this snapshot alongside Camera obstruction's.

**Gathering events (FR-235, FR-236, FR-287, #881).**
`company1.statistics.gathering.gathering_event(detection)` builds the common
event without I/O or changing the confirmed/scored group. Both paths use
`event_type: gathering`, `detector: statistical`, `class_type: Human`, and
null `zone_id` and `related_track_id`. `event_time` is the confirmed group's
moment, normalized to six-decimal UTC. `object_track_id` is the smallest
member ID compared as lowercase strings; `attributes.track_ids` contains all
members in that order. `bounding_box` encloses the whole group at that moment.
The input record supplies `schema_version`, and the configuration actually
used supplies `config_version`. The canonical helper of section 9.3 uses the
representative, moment, schema/configuration versions and scoring baseline ID;
the member list is not part of the identity.

The scoring evidence is copied to `anomaly`: `feature_name: group_size`,
`value` (group size), `percentile_rank`, `threshold` (the applied
`gathering_percentile`), `group_size_threshold` (the corresponding integer
size), `baseline_id` and `n` (the number of compared baseline groups, before
learning the current group). A previously saved `anomaly` is copied unchanged.

The frame adapter owns `gathering_frames.statistical.jsonl`, declared through
`EVENT_FILES` and `EVENT_FILE_BY_TYPE`; the statistical run alone writes
`gathering.statistical.jsonl`. A frame event retains frame track IDs and needs
no completed-track record; later consumers resolve these through completed
tracks' `frame_track_ids`, as for Man down. The files preserve all published
lines byte-for-byte, deduplicate canonical IDs, and replace snapshots
atomically only when new IDs are added. The shared frame checkpoint already
holds pending payloads. The statistical run keeps `gathering_pending` in its
own state file with its cursor and episodes, saves that checkpoint before
publication, and acknowledges it afterwards. Restart delivers these exact
payloads before reading new input, preserving the original baseline and
configuration evidence even if settings have since changed.

The CT1/CT4 handoff (FR-246, FR-248, #888) reuses CT1's loader, API and feed
unchanged for both files, so every evidence field above reaches the event
list, detail and feed, and a frame event is served without any completed
track. The clip service cuts the clip around `event_time` and takes the image
at the group's moment with the whole-group `bounding_box` (section 7), never
the representative's best-seen frame. Media can stay `pending`, or settle as
`partial` or `unavailable`: a track event published long after its moment
can outlive the video buffer, and then has no clip or image. The event's
metadata stays retrievable in every case.

The operator UI (#889, FR-246 to FR-248) presents Gathering as a group in
notifications, Home, Events and Timeline, using `anomaly.value` as group size
and `attributes.track_ids` as the members. The representative
`object_track_id` is not labelled as a single person's track. Notifications
retain the existing per-event identity and show the type, camera and
`event_time`. Gathering is registered in the event-type filter even before
one has arrived. Its detail shows the whole-group `bounding_box`, group size,
`anomaly.percentile_rank` as a percentage, `anomaly.baseline_id` and every
member ID. The existing image and clip controls show available media and
pending, partial or unavailable states independently of the group's evidence.

Sudden scatter (#1139, FR-328 to FR-332) is shown as a group in the same
places. `isGroup` in `api.js` lists both group types, so its representative
`object_track_id` is never labelled as one person's track. Sudden scatter is
in the event-type filter before one has arrived, and the filter combines with
camera, detector and time. Its detail shows the group size (`anomaly.value`),
`anomaly.percentile_rank` as a percentage, `anomaly.baseline_id`, every member
ID and the `attributes.origin` point as its location. The record-time delay
normally leaves no clip or image, and the existing controls then show "No video
for this event" and "No image", never a pending state. Review uses the existing
`PUT /events/{id}/reviewed`.

The other new types of section 4.2 publish `tailgating_frames.rule.jsonl`
(the frame rules process, #1239; the completed-track events stay in
`tailgating.rule.jsonl`) and, until #1292, `proximity.statistical.jsonl`
under the same rules. The loader's name pattern
already accepts these names.

With several cameras (Architecture Notebook, AD-19), a file still holds one
event type from one detector, with the events of every camera. Each event
carries its `camera_id`, so the loader does not change.

A detector may read another detector's event files and never writes them.
The statistical run's learning reads the rule detectors' files this way, to
leave tracks with a rule violation out of a baseline (ADR 0015).

### 9.5 Reloads

Each file is the complete truth for the rows that came from it. The loader
records each row's `source_file` and compares ids per file.

| Id in the store, from this file | Id in the new file | The loader |
|---|---|---|
| yes | yes | Keeps the row untouched, including its clip |
| no | yes | Inserts it, with clip status `pending` or the clip it inherits (9.6) |
| yes | no | Withdraws it (9.7); deferred, see below |

- A missing file changes nothing. A valid empty file withdraws all of that
  file's rows.
- A snapshot is validated whole before anything is changed. An invalid or
  incomplete file leaves the stored rows as they were, and the failure is
  reported.
- Reloading one file never touches another file's rows.
- The single loader and its lock (ADR 0007), idempotent loads, progress
  committed together with the rows, and the feed on `seq` all stay as they are.

The loader tells files apart by name (architect, 8 October 2026):

- `<event_type>.<detector>.jsonl`, with detector `rule` or `statistical`, is a
  snapshot and follows the rules above. Any bad or unfinished line rejects it:
  its rows and progress stay as they were, and the rejection is logged.
- `YYYY-MM-DDTHH.jsonl`, the watcher's hourly file, keeps the earlier
  line-by-line loading: a bad line is skipped and logged, and a half-written
  last line waits for the rest.
- A file with any other name is not loaded, and that is logged.

The watcher publishes `wrong_direction.rule.jsonl` since #278 and writes no new
hourly files. The loader keeps reading the old ones until the cutover (9.8), so
an event not yet loaded from them still loads, and a reload by hand still finds
them. The hourly path and W-T 41-36 and 41-41 are removed after the cutover has
been carried out in every store (architect, 2 November 2026). No event is in
both an hourly file and a snapshot.

#158 built this section except the third row of the table.

Decided on 12 October 2026 (ADR 0015) and built (#348): the statistical run
never changes or removes a line it has published. It still replaces its file
whole, and every new version repeats all earlier lines and adds the new ones. A
settings change, a baseline rebuild or a restart therefore inserts rows and
withdraws none.

Decided on 14 October 2026 (ADR 0016), built (#278): the watcher does the same
for the rule events. It keeps every published line and drops an event id it has
already published, so a change, a disable or a delete of a rule affects only
tracks received afterwards.

Deferred on 14 October 2026: once both are built, no detector drops a line it
has published, so the third row of the table does not occur, and CT1 closed
#190. It is built if old lines start to expire (9.7) or a detector starts
regenerating its file.

### 9.6 Clips when an id changes

Deferred on 14 October 2026: CT1 closed #191. A config change or a baseline
rebuild gives an event a new id, but once ADR 0015 and ADR 0016 are built no
detector changes an event it has published. The rule below is kept for a
detector that starts regenerating its file. To keep an event's clip, and its
image (section 7):

- In one reload, the loader pairs a row that vanished with a new row that has
  the same `camera_id`, `object_track_id`, `event_type`, `detector`, `zone_id`
  and `event_time`.
- It copies the clip status, path and start time, and `image_path`, to the
  new row in the same database transaction. The files are not renamed, so
  `clip.path` and `image_path` can carry an earlier id, and the UI always uses
  them as given.
- If more than one row matches, nothing is moved, the new row starts as
  `pending`, and the loader logs it.
- The clip service never overwrites a clip file that another row's clip path
  points to.

Today the clip service updates a row only while its `clip_status` is `pending`
(`company1.video.clips`). How the loader and the clip service behave when both
touch a row at the same time, and after a crash, is deferred with #191.

### 9.7 Withdrawals

Deferred on 14 October 2026: CT1 closed #190, because once ADR 0015 and
ADR 0016 are built no detector drops a line it has published (9.5). The
design below is kept for when old lines start to expire, or a detector starts
regenerating its file. No requirement asks for withdrawals.

An event whose id is no longer in its source file is withdrawn, not deleted.
The row stays and the loader sets `withdrawn_at`. The API returns
`withdrawn_at`, and the feed delivers the change to a UI that is already open.

Why: notifications and clips have to stay accessible for the session (FR-013
on GitLab, FR-011 in `docs/requirements/`), and a deleted row cannot be shown
as withdrawn.

Today this cannot work. The feed returns rows whose `seq` is above the cursor,
and `seq` is set once, when the row is inserted. The UI keeps the events it
has received and re-fetches only those with a pending clip
(`src/frontend/src/App.jsx`).

- How the feed delivers a withdrawal is for #190 to design, if it is
  reopened. One constraint applies: whatever the feed orders by, only the
  loader may change it, so that ADR 0007 still holds.
- What a withdrawn event looks like in the UI, and whether it is hidden once a
  replacement exists, is for CT4 to decide.
- When an id is replaced (9.6), the old row is withdrawn and the new row
  inherits its clip.
- A withdrawn id that is in a later version of its file is current again: the
  loader clears `withdrawn_at`, and the row keeps its clip (architect,
  9 October 2026). This follows from 9.5, where each file is the complete
  truth for its rows. The feed delivers that change the same way as a
  withdrawal.
- A line is never dropped from a snapshot to save space, because under 9.5
  that withdraws its event. Expiry of old lines needs a rule of its own, to
  be designed when #190 is reopened (architect, 12 October 2026, ADR 0015).

### 9.8 Legacy cutover

Approved by the architect on 9 October 2026: a clean start. After the watcher
has switched to its snapshot files (9.4), the old events are cleared, as CT1
proposed when it closed #193. A store that still holds rows from before #158
can be cleared the same way before that. The cutover comes later than the
switch, after the demo (architect, 2 November 2026): until it runs, old rows
stay, the loader still reads the hourly files, new tracks go to the snapshot
files, and no event is in both.

In each event store that goes through the cutover, this is cleared:

- the rows of `micro_event` and `load_progress`;
- the hourly event files in `<derived>/micro_event/`;
- the old rule files, `<RULES_DIR>/<namespace>/<camera_id>.json` (ADR 0016);
- the clips and images of the cleared events.

The loader then reloads the snapshot files, which brings the statistical events
back; the statistical run resumes from its own cursor (#348). The rule events
are not rebuilt: the watcher's `watch_state.json` and the per-type rule files
are kept, so it goes on from where it is and the rules apply only to tracks
received afterwards (architect, 1 November 2026, ADR 0016). The rules are saved
again through the Admin page only for a camera with no per-type rule. The raw
store and the records are not touched, and an already-applied migration is not
changed. Reviewed marks are lost with the rows (section 4.2).

In each store, check the camera's `wrong_direction.json`. Before #280, a
one-camera store with no rule got a default saved at start, and that file stays.
If the rule is left column to right column on a 3 x 4 grid and nobody drew it,
save the real rule or delete it in Admin.

Once every store has been through the cutover, the loader's hourly path and
W-T 41-36 and 41-41 are removed (9.5).

Why a clean start: rows loaded before #158 have no `detector`,
`schema_version` or `source_file`, and every event id changed with the formula
of 9.3, so old and new rows cannot be paired.

Conditions:

- A store that holds events from the real camera is saved first: a database
  dump, a copy of its clips folder and a copy of `rules/`, kept outside git as
  in "Backup and restore" in `docs/deployment/README.md`. A store that holds only test or
  replay data needs no copy. Staging never connects to a camera, and it is
  the only environment on the cluster (#316), so this concerns only the
  computers that recorded from a camera.
- The reloaded events get no clip unless their video is still in the buffer.
  The buffer keeps 600 seconds, so the clip service settles older events as
  `unavailable`. The saved copy is then the only video of those events.

Clip files have no automatic cleanup, and the clip service never deletes one.
Clips and event images are deleted by hand in a cutover as above, and all of
them when the project ends (SC-013).

### 9.9 What the UI shows

- **One notification per event.** Decided by the architect on 16 October
  2026 (#275): FR-114 applies. Every Wrong way, Forbidden zone and manual
  Long dwell event gets its own notification when it first reaches the UI,
  also when the same track already has one, and a later event does not
  replace an earlier notification. Each statistical event gets one
  notification as well, so the UI follows one rule; a statistical detector
  flags a track at most once. The API keeps returning one event per
  detection. The UI shows one notification per arrived event
  (`src/frontend/src/App.jsx`, #275).

  This drops the grouping per `camera_id` and `object_track_id` decided on
  12 October 2026 on CT3's draft, which never got the sign-off of CT4 and
  CT2 and did not go onto GitLab. FR-005 still speaks of a wrong-way event
  "first identified for a track", which disagrees with FR-114 for a second
  Wrong way passage of the same track; the requirements owner is asked to
  align FR-005 with FR-114.
- **Explanation fields and labels.** Which `anomaly` fields the UI displays is
  for CT4. Whether a statistical event is labelled "wrong direction" or
  "unusual direction" is a question for Axis.
- **Contents of the `anomaly` block.** CT3's #176 mapping is documented in
  data model 02, section 2.7. CT1 has no objections under #158 and preserves the
  block unchanged; CT4's display decisions remain pending. For
  `score_type: bin_probability`, `score` is the exact unsmoothed `n_k / N`
  that the merged detector compares strictly with `alpha`. `value` is the
  unrounded endpoint heading; only `attributes.heading_degrees` is rounded
  to one decimal and then wrapped modulo 360. Bins start at `i * 360 / K`;
  their centres are `(i + 0.5) * 360 / K`. `baseline_id` is the existing id
  from data model 02, section 2.5. `reason` reports raw counts, this same
  probability and the threshold, without smoothing or interpreting behaviour.
  These rules replace the conflicting smoothed score and baseline identity
  in Draft 6. The loader and the API pass the block through unchanged (#158),
  and the statistical run publishes it (#178).
- **The rule events.** Defined in ADR 0016 (14 October 2026). Every rule
  event has `zone_id` null. The grid detector of today uses the time the
  track enters a destination cell after it has been in a source cell, and one
  such passage gives one event, so a track can give several (data model 02,
  section 2). A Forbidden zone event is at the track's first position in a
  forbidden cell, and a manual Long dwell event at `start_time` plus the
  limit. A published rule event never changes when its rule changes (9.5).
- **New event types.** Long dwell and wrong zone (section 4.2) get their own
  detector files under 9.4 and their own ids under 9.3. The statistical Long
  dwell event and its `anomaly` block are defined in data model 02,
  section 2.9 (12 October 2026), and the rule events `forbidden_zone` and
  manual `long_dwell` in ADR 0016. What they show in the UI is for CT4. No
  requirement asks for a statistical wrong zone detector.

### 9.10 What can be asserted today

Built, and not changed by #158:

- Every event from the API has a `clip` object whose `status` is `pending`,
  `ready`, `partial` or `unavailable`.
- The feed returns events in the order they were stored.
- Loading the same file again adds no rows.
- A second loader against the same database exits instead of starting.

Built by #158:

- `detector`, `anomaly`, `schema_version` and `attributes` come back from the
  API as the detector wrote them, and a rule event has `anomaly` null. Rows
  loaded before #158 return null `detector` and `schema_version`.
- Event ids from the shared helper (9.3), with fixed examples in
  `tests/data/expected_results/ct1/`.
- The reload rules and file names of 9.5, except withdrawals.

Built by #176 to #178:

- The statistical producer writes the event of section 8 with the `anomaly`
  block of data model 02, section 2.7, and ids from the shared helper.
- The statistical run publishes `wrong_direction.statistical.jsonl` as 9.4
  describes, and a restart gives the same bytes.

Each half of the statistical path is tested: the run's snapshot (#178), and a
supplied statistical file through the loader and the API (#158, W-T 41-289).
No test takes the run's own output through the loader and the API.

Built by #278: the watcher's snapshot files (9.4), which keep every published
line (9.5).

Not yet: the rule events of ADR 0016 beyond Wrong way,
statistical Long dwell, the event image, one notification per event (9.9)
and the labels. Withdrawals (9.7) and the clip rules of 9.6 are deferred
(#190, #191).
