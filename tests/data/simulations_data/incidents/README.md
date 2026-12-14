# Incidents (#1093–#1095)

Fictional detections for grouping detections into incidents and counting them
on Detection History (FR-348 to FR-361, US-043, US-044; ADR 0023, proposed in
!646). Tests: `tests/python/level2/api/test_incidents.py`.

`history.json` holds one camera-and-hour history:

| Incident | Detections | Why they belong together |
|---|---|---|
| Long dwell, camera 1 | `ld-r1` (rule, frame track F1, 09:59:00), `ld-r2` (rule, F2, 10:00:30), `ld-s1` (statistical, completed track C1 with `frame_track_ids` [F1, F2], 10:01:00) | the completed track links both frame tracks; the counting example of #1029 |
| High speed, camera 1 | `hs-r1` (rule, F3), `hs-s1` (statistical, C3 with [F3]) | linked by `frame_track_ids` |
| Wrong way, camera 2 | `wd-r1` | alone |
| Long dwell, camera 2 | `ld-r3` (rule, F1) | same track id as `ld-r1`, other camera |
| Forbidden zone, camera 1 | `fz-r1` (rule, F1) | same track as `ld-r1`, other event type |
| Gathering, camera 1 | `ga-1`, `ga-2` | group events (`attributes.track_ids`): each its own incident |
| Overcrowding, camera 2 | `oc-1` | group event |

`unlinked` is a statistical detection without `frame_track_ids` and a rule
detection of the same person: they stay apart. `repeat` is a second rule
detection on F1, as a rule that rearms gives.
