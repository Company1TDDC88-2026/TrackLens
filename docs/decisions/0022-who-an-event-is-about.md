# 0022. Who an event is about: one track, a role, a group or the camera

**Status:** Accepted, 2026-11-16, after CT2 and CT5 confirmed it and CT3
approved its event fields. Proposed the same day.
**Deciders:** Prithvi Raj A (Architect). Consulted: CT2, CT3, CT4 (Victor
Kallenberg), CT5 (Hanna Hennung)
**Extends:** data model 01 (sections 4.2 and 9.3), ADR 0019 (decision 3),
AD-07
**Requirements:** FR-143, and the draft sprint 4 requirements of
16 November 2026: tailgating (FR-126), Camera obstruction (FR-204, FR-212),
Overcrowding (FR-260), Gathering (CT4) and vehicle exit and entry (CT3's draft
of 15 November 2026)

## Context

Every `micro_event` names one track in `object_track_id`, a `uuid NOT NULL`
column (migration `0001_micro_event.py`). The shared `event_id` hashes it and
refuses an empty one (`store/event_id.py`). A two-track event adds
`related_track_id`, with the smaller id in `object_track_id`, so either order
gives the same event, and `bounding_box` is the box of `object_track_id` (data
model 01, section 4.2). That fits proximity, where the two tracks are equal.

Sprint 4 brings events that are not about one track, or not about equal
tracks:

- **A role:** tailgating names a follower and a leader (CT2's draft FR-126).
  Vehicle exit and entry names a person and a vehicle (CT3's draft).
- **A group:** Gathering (CT4) and Overcrowding (CT2).
- **Nobody:** Camera obstruction fires when the camera sees no one at all
  (CT5's draft FR-204: "without requiring a person track identifier").

The API already returns `related_track_id`, `zone_id`, `class_type`, `anomaly`
and `image_path` as optional fields (`api/app.py`, the `Event` model). The UI
shortens `object_track_id` in the toast, the event list and the timeline.

## Decision

1. **`object_track_id` is the track the event is about.** `bounding_box` is
   that track's box at `event_time`. Decisions 4 and 5 define both for groups
   and for the camera.

2. **`related_track_id` is only for two tracks without roles,** such as
   proximity. The smaller id stays in `object_track_id`.

3. **A track with a role goes in `attributes`, as `<role>_track_id`.**
   `related_track_id` stays null.
   - Tailgating: `object_track_id` is the follower, with
     `attributes.leader_track_id` and `attributes.time_difference_s` (ADR 0019,
     update of 2026-11-16).
     *Changed on 2026-11-30 (ADR 0021, update of 2026-11-30): tailgating
     moves to frames, so the follower and the leader are frame tracks.*
   - Vehicle exit and entry: `object_track_id` is the person, with
     `attributes.vehicle_track_id` and `attributes.distance`.
     *Changed on 2026-11-30 (#1188, FR-272): also
     `attributes.vehicle_bounding_box`, the vehicle's box the match was made
     against (data model 01, section 4.2).*

4. **A group names its smallest member.** `object_track_id` is the smallest
   member id, compared as lowercase strings as in data model 01, section 4.2.
   `attributes.track_ids` lists every member, and `bounding_box` is the box
   around all of them at `event_time`. The members are fixed at that moment:
   - **Gathering:** `event_time` is the group's moment, the first time it has
     stayed within `r_gather` for `t_confirm` (CT4's FR-220 and FR-227), and
     the members are the people in the group then. A member who leaves or
     joins later does not change the event. The later groups of the same
     gathering are continuations and publish nothing (FR-234).
   - **Overcrowding:** `event_time` is the `frame_time` of the first high
     observation (CT2's FR-258), and the members are the people counted in
     that frame.

   Whether a gathering or a high count may give another event is each
   detector's repeat policy (ADR 0021, decision 4), not the id.

5. **A camera-level event has no track.** For Camera obstruction,
   `object_track_id` is null, and `bounding_box` is the whole image,
   `{"left": 0, "top": 0, "right": 1, "bottom": 1}`. `event_time` is the start
   of the first empty window, and `attributes.confirmation_time` the end of the
   last one (CT5's FR-204), so the clip shows the moment the camera stopped
   seeing activity. CT5's MR makes this
   possible:
   - a migration that drops `NOT NULL` from `micro_event.object_track_id`;
   - `event_id` accepting a missing `object_track_id`, as it accepts a
     missing `zone_id`, so every existing id stays the same;
   - the API's `object_track_id` becoming `str | None`;
   - the UI handling null where it shortens the id;
   - the clip service skipping the track lookup for the event image.

   CT5 (Hanna Hennung) confirmed on 16 November 2026 that these come together
   in one CT5 MR, with the implementation owner named by CT5. The event types
   are `high_speed` and `camera_obstruction`, and the UI shows the latter as
   "Suspected camera obstruction", which is what the detector can establish.

6. **Facts specific to one type go in `attributes`, and statistical evidence
   in `anomaly`.** Examples are `confirmation_time` for High speed and
   obstruction, and window lengths and counts. No column is added.

## Consequences

- Tailgating's events change from two sorted ids to a follower and a leader.
  Their ids change, and so does their configuration's version. Events already
  published stay as they are.
- The UI reads role tracks from `attributes` and shows "no track" for a null
  `object_track_id`. That is CT5's code.
- Data model 01 v0.19 records decisions 1 to 6 as agreed, not built. Each
  team writes the full row for its own type in its code MR.
- Open decision 19 in the Architecture Notebook is unchanged: a rule event
  from frames still names the frame track.

## Alternatives considered

- **Sorted ids, with the roles also in `attributes`** (CT3's proposal). It
  keeps `event_id` as it is, but `object_track_id` and `bounding_box` would
  sometimes be the vehicle or the leader, and one track would be stored in two
  places.
- **Unsorted ids in `related_track_id`** (CT2's draft FR-126). `event_id`
  refuses a `related_track_id` that is not the larger id, so about half the
  events would fail, and the column would mean different things for
  different types.
- **A `relation` table,** dropped from data model 01 on 9 November 2026.
- **A fixed placeholder id for camera-level events,** such as the nil UUID. It
  needs no migration, but every reader would have to know the convention. Code
  that forgot it would silently treat all obstruction events as one track, and
  stored placeholders could not be changed after the handover without
  rewriting rows.

## Update 2026-11-16, requirements on GitLab

Recorded for #828. The decisions above are now in these GitLab requirements of
16 November 2026:

- **Roles:** tailgating's follower and leader in FR-125 and FR-126, and vehicle
  exit and entry's person and vehicle in FR-272, which also names `class_type`
  Human, `detector` rule, `zone_id` null and `anomaly` null.
- **Groups:** Gathering in FR-235 and FR-236, and Overcrowding in FR-260.
- **The camera:** Camera obstruction in FR-204, and the optional
  `object_track_id` through the store, the API and the UI in FR-212 to FR-217.

## Update 2026-11-16, a group event's id

After Johan Larsson's (CT1) review. A group event's id comes from its
representative track (the smallest member), its `event_time` and the other
identity fields of data model 01, section 9.3. `attributes.track_ids` is not
part of the id. Two group events with the same representative and the same
moment are therefore the same event. Each detector defines its episodes and
when it rearms (ADR 0021, decision 4), and nothing in the id needs to
distinguish groups beyond that.
