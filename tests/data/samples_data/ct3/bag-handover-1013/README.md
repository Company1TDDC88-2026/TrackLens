# Bag handover event output (#1013)

Fictional frame.v1 streams for FR-341 (#996), FR-342 (#997) and FR-343
(#998), used by `tests/python/level1/ct3/test_ct3_bag_handover_output.py`
and `tests/python/level2/ct3/test_ct3_bag_handover_publication.py` (test
issue #1106). The expected events are in
`tests/data/expected_results/ct3/bag-handover-1013/events.json`.

`frames.jsonl` holds raw camera messages for one camera, tagged with
`scenario`, one frame every 0.2 s. A bag is reported as
`class.carries_bag: true`; a frame without it reports no bag. Every person
scores 0.9. `camera_1.json` is the camera config. `scenarios.json` gives each
scenario's start, frame count, the track id of each letter and the meeting
time in seconds after the start.

| Scenario | What happens |
|---|---|
| `handover` | A stands still and reports a bag up to 4.0 s. B walks up to A: their box centres are 0.12 apart at 3.8 s (no meeting) and 0.08 apart from 4.0 s (meeting, with 0.1-wide boxes and margin 0.5). B reports a bag from 4.4 s to the end, 12.0 s, and the two stay together. |
| `second-receiver` | The same with C giving to D, one minute later, ending at 8.0 s. It is the positive control after a reset or restore. |

So the event is for B with A as the giver, `meeting_time` is the 4.0 s frame,
and `event_time` and `bounding_box` are B's at 4.4 s, its first bag report
after the meeting (FR-342).

`defaults/<variant>/bag_handover.json` follow #1008's flat
`{"default", "allowed"}` format with FR-344's values and ranges. `reordered`
changes only key order and whitespace, and `changed-value` changes
`meeting_margin` to 0.6. The version is the first 16 hex characters of the
SHA-256 of the whole file as JSON with sorted keys (ADR 0010), as for
vehicle exit and entry. These are test files, independent of the file #1008
ships.
