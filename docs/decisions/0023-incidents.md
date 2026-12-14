# 0023. Incidents: the detections of one person and event type

**Status:** Proposed, 2026-11-20. Revised the same day: notifications stay
one per detection. Revised 2026-11-23 after Johan Larsson's QAT issues:
incidents merge when a later detection links them, and the counting rule of
FR-361.
**Deciders:** Prithvi Raj A (Architect). To be confirmed by: CT1 (store and
Query API), CT3 and CT5 (statistical events), QAT (Johan Larsson, #1091 to
#1099), and Lilly Eriksson (requirements)
**Extends:** AD-07, ADR 0022 (decisions 4 and 5), data model 01 (sections
4.2, 8 and 9.4). Decides part of open decision 19 in the Architecture Notebook
**Requirements:** FR-348 to FR-361 (QAT, on GitLab since 20 November 2026),
FR-113, FR-114, FR-246

## Context

Every detector publishes its own events, and none suppresses another (FR-113).
The UI shows one notification for every new `event_id` (`App.jsx`), and FR-114
asks for that even when the same track has already been notified.

Three event types have both a rule and a statistical detector, so one person
can give two events and two notifications:

| Event type | Rule reads | Statistics read |
|---|---|---|
| `wrong_direction` | completed tracks | completed tracks |
| `long_dwell` | frames | completed tracks |
| `high_speed` | frames (#918) | completed tracks (#929) |

The two kinds of event name different tracks:

- **Different ids:** an event from frames names the camera's frame track
  (FR-113), and an event from completed tracks names the completed track. A
  completed track lists the frame tracks it was built from in
  `frame_track_ids` (data model 02, section 3.2), but no event carries that
  list today.
- **Different times:** an event from frames arrives while the person is in
  view. A completed track arrives a median of 20.6 s after it ends (data model
  02, section 6).
- **Split tracks:** the camera ends a completed track after ten minutes and
  starts a new one with a new id (data model 02, section 2.9).
- **Groups and the camera:** a group event names its smallest member and lists
  every member in `attributes.track_ids` (ADR 0022, decision 4). A camera-level
  event has no track (decision 5).

The loader only inserts. It leaves an `event_id` it already holds alone,
reads the snapshot files in name order, and numbers rows in insertion order in
`seq`, which the notification feed pages on (ADR 0007, migration 0003).

The QAT requirements of 20 November 2026 group detections of the same object
track and event type into one incident (FR-348, FR-349), and a Detection
History page counts incidents and detections (FR-350 to FR-361). They keep
FR-114, so notifications stay one per detection. QAT issues #1091 to #1099
build them, and testing starts in the week of 23 November 2026.

## Decision

1. **An incident is the detections of one person, of one event type, on one
   camera.** Two events with the same `camera_id` and `event_type` are about
   the same person when either holds:
   - they have the same `object_track_id`;
   - the `object_track_id` of one is in the `attributes.frame_track_ids` of
     the other.

   The tracks decide, not a time limit.

2. **A group or camera event is its own incident.** An event with
   `attributes.track_ids` (a group, ADR 0022, decision 4) or a null
   `object_track_id` (the camera, decision 5) never joins an incident, and
   no other event joins it. Its `object_track_id` names a representative,
   not the person the incident is about (FR-246).

3. **A statistical event from a completed track carries the track's frame
   pieces when its event type has a rule on frames.** Today these are
   `long_dwell` and `high_speed`:
   - their statistical events add `attributes.frame_track_ids`, copied from
     the completed track record;
   - #1091 adds them in `score_dwell` (`statistics/dwell.py`, CT3's code),
     and #1092 in `score_high_speed` (`statistics/high_speed.py`, CT5's);
   - `attributes` is not part of `event_id` (data model 01, section 9.3), so
     no id changes. Lines already published stay as they are.

4. **The loader sets `incident_id` when it inserts an event, and merges the
   incidents the event links** (#1093). Matching follows decisions 1 and 2:
   - **No stored event matches:** the new event's `incident_id` is its own
     `event_id`.
   - **Stored events of one incident match:** the new event joins that
     incident.
   - **Stored events of several incidents match:** the new event joins the
     incident with the earliest-stored detection (the smallest `seq`). In the
     same transaction as the insert, the loader moves every row of the other
     incidents to that incident.

   The incidents are therefore the groups of linked detections, whatever
   order the detections arrive in. An incident's id is the `event_id` of its
   earliest-stored detection, so only the id can depend on order. In a
   stored row only `incident_id` ever changes, never the event's own fields.
   The loader is the only writer (ADR 0007), so two merges cannot race.

   Migration 0008 adds `micro_event.incident_id`, sets it to each existing
   row's own `event_id`, and adds indexes for the lookup and for
   `incident_id`.

5. **The Query API returns `incident_id` with every event,** from
   `GET /events`, `GET /events/{event_id}` and `GET /events/feed` (#1093). A
   tester can therefore see which detections were joined and open each one's
   clip.

6. **Notifications and the event list stay one per detection** (FR-114,
   FR-136, FR-137, FR-154, FR-213, FR-247).
   - Every detection keeps its own notification, list row, clip and image, as
     today.
   - A wrong link therefore hides nothing, and nothing is suppressed
     (FR-113).
   - Incidents appear only on the Detection History page (decision 7).

7. **The Detection History page counts through one new route,
   `GET /incidents/summary`** (#1094, #1095). Each filter may be repeated:
   `camera_id`, `event_type`, `detector` and `topic`. `start` and `end` limit
   the time, with `start` included and `end` excluded, as in `GET /events`.
   Values of one filter are combined with OR, and different filters with AND
   (FR-353 to FR-355).
   - **Which incidents count:** a detection passes when it matches every
     filter except the time. An incident counts when at least one of its
     detections passes and its time is in the interval. An incident's time
     is the earliest `event_time` among its detections.
   - **What is counted** (FR-360, FR-361): each counted incident once, and
     each of its passing detections once, under its method. Detections of
     an incident that does not count are not counted. An incident with two
     rule detections and one statistical detection gives rule-based 2,
     statistical 1 and incidents 1. With only Statistical selected, it gives
     rule-based 0, statistical 1 and incidents 1.
   - **Replays:** loading a detection again changes no count, because the
     loader skips an `event_id` it already holds.
   - The route also returns the overview: the counted incidents, their
     distinct event types and their cameras (FR-352).
   - The topic comes from `source_file`, since each file has one topic.
     A row without `source_file`, loaded before #158, has no topic.

   | Topic | Event files under `<derived>/micro_event/` |
   |---|---|
   | `tracks` | `wrong_direction.rule`, `wrong_direction.statistical`, `tailgating.rule`, `long_dwell.statistical`, `proximity.statistical`, `high_speed.statistical`, `gathering.statistical`, `sudden_scatter.statistical`, and the watcher's old hourly files |
   | `frames` | `forbidden_zone.rule`, `long_dwell.rule`, `man_down.rule`, `high_speed.rule`, `vehicle_exit.rule`, `vehicle_entry.rule`, `gathering_frames.statistical`, `overcrowding.statistical`, `bag_handover.rule`, `camera_obstruction.statistical`, `dead_zone.statistical` |

   A new event file adds one row to this table. Sudden scatter's frame file,
   `sudden_scatter_frames.statistical`, will be `frames` (ADR 0021, update of
   2026-11-25). Tailgating's frame file, `tailgating_frames.rule`, will be
   `frames` too, and `tailgating.rule` keeps the events published from
   completed tracks (ADR 0021, update of 2026-11-30).

## Consequences

- **Two notifications remain.** When both methods flag the same person, the
  operator still gets two notifications, as today.
- **Some people give two incidents.** A person in view for more than ten
  minutes gets a new completed track and a second incident. Events published
  before decision 3, or stored before migration 0008, do not link.
- **Frame pieces link only through a statistical detection.** A completed
  track tells the store which frame tracks belong to one person only through
  a statistical detection that carries its `frame_track_ids`. Without one,
  rule detections on two frame pieces of one person stay two incidents.
- **Some incidents hold repeated events.** Repeated events of one type about
  one track form one incident: for example, a Wrong direction rule or Man down
  that rearms, or two proximity pairs that share their smaller track.
- **Group and camera events give one incident per occurrence.** Each of their
  detectors already publishes one event per occurrence:
  - a gathering that continues publishes nothing (FR-234), and only one
    Gathering path publishes for each camera and hour (ADR 0021, decision 2);
  - Overcrowding and Camera obstruction publish one event per episode
    (FR-258, FR-259, FR-202, FR-203).

  On the History page, their incidents therefore equal their detections.
- **`incident_id` is not a hash, and a merge changes it (AD-07).** The loader
  still only adds events, but a merge updates `incident_id` in rows it
  already holds. A full reload into an empty store forms the same incidents,
  but an incident can get another id.
- **Open decision 19 is half decided.** Detections of one person are grouped.
  Whether a person flagged by both methods should rank higher is still open.
- **Documents to update:** data model 01 (section 4.2: `incident_id` and
  `attributes.frame_track_ids`; section 8: the new field and route;
  section 9.4: the topic table) and the Architecture Notebook (open
  decision 19 and an AD).

## Alternatives considered

- **Grouping when events are read,** in the API or a database view. It needs
  no migration and no loader change. But the counts would rebuild every
  incident on each request, including detections outside the chosen interval
  that belong to an incident inside it. A tester would also have no incident
  id to check the grouping against.
- **One notification per incident** (the requirements' first draft). It
  conflicts with FR-114 and the per-type notification requirements. It would
  change the UI's notifications and event list just before testing, and a
  wrong link would hide a detection's notification.
- **A time limit instead of track ids.** Two people at one place at the same
  time would be joined. A frame event and a completed-track event of the same
  person can also be minutes apart, and the tracks already link them exactly.
- **The loader looking up completed tracks itself.** It reads only event files
  (data model 01, section 9.5). Reading the records files would tie it to the
  derivation's input.
- **Keeping incidents apart when a later detection links them** (this ADR's
  first version). No stored row would ever change, but the count would
  depend on arrival order. Rule detections stored first would give two
  incidents, and a statistical detection stored first would give one (#1093).
- **Linking group events by shared members.** It needs a rule for when two
  groups are the same. FR-348 does not ask for it.
