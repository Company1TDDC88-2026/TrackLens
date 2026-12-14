# Bag handover persons (#1009)

Fictional frame.v1 streams for FR-335 (#990), FR-336 (#991), FR-338 (#993)
and FR-339 (#994), used by
`tests/python/level1/ct3/test_ct3_bag_handover_persons.py` (test issue
#1103). The expected answers are in
`tests/data/expected_results/ct3/bag-handover-1009/expected.json`.

`frames.jsonl` holds raw camera messages for one camera, tagged with
`scenario`, one frame every 0.2 s. A bag is reported as
`class.carries_bag: true`; a frame without it reports no bag.
`camera_1.json` is the camera config.

`scenarios.json` gives each scenario's start, its frame count, the track id of
each letter, and the meeting time in seconds after the start (4.0 s, or null
when the scenario has no meeting). Times in `expected.json` (`at`) are seconds
after the start: the check runs after every frame up to that time is observed.

| Scenario | What happens |
|---|---|
| `latch` | P scores 0.74, then 0.75 at 0.4 s, then sends a classless frame and bag reports scored 0.5 from 0.8 s. Q scores 0.74 throughout, with bag reports from 0.8 s. |
| `possession` | P reports a bag at 1.0 to 1.6 s (four frames), and again from 2.0 s. |
| `gap` | X is last seen at 1.0 s; Y is seen throughout. |
| `track-ended` | Z is last seen at 1.0 s; the frame at 1.2 s sends its TrackEnded. |
| `handover` | A reports a bag up to the meeting, B from 0.4 s after it. |
| `giver-leaves` | As `handover`, but A ends 1.6 s after the meeting and C, a second giver, 0.4 s after it (TrackEnded). |
| `both-carry` | A and B report a bag throughout. |
| `neither-carries` | Neither reports a bag. |
| `receiver-entry` | A gives. C enters 0.6 s before the meeting with a bag. D enters 1.6 s before it and E 0.4 s before it, both without a bag; both report one from 0.4 s after the meeting. |
| `window` | A gives. B's fifth bag report is 9.8 s after the meeting, C's 10.4 s after it. |
| `occlusion` | A reports a bag up to the meeting, is unseen from 4.2 to 5.4 s and reports a bag again from 5.6 s. B reports one from 0.4 s after the meeting. |

## Boundary scenarios

`boundaries.json` lists the frame offsets in seconds from a fixed UTC start.
For each person, `seen` gives the first and last observed offsets, inclusive.
`missing_at` omits detections inside that range and `ends_at` marks an explicit
track end. `boxes` gives the box label effective from each listed offset.
`bag_at` and `scores_at` supply the bag reports and any non-default Human scores.

The matching file under `expected_results` gives checkpoints after the specified
frame. Person checks list the offset, method and expected answer. Pair checks
list the offset, giver status, receiver status and the first bag report offset
when gain is expected. The detector tests replay the same positive and negative
series. In the two window variants the first four bag reports are identical;
the fifth is at +9.9 s and +10.1 s from the meeting, respectively.
