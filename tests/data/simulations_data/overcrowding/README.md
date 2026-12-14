# Overcrowding end to end (#849)

A frame buffer for the Overcrowding end-to-end tests (47-CT2-104 to
47-CT2-106, `tests/python/level3/ct2/test_ct2_overcrowding_end_to_end.py`).
`<camera_id>/<first frame>.jsonl` holds the frame.v1 messages as capture
stores them, for cameras 1 and 2 of CT1's frame rules camera configs. All
track ids are fictional (R3, #467).

The frames start at 2026-11-10T09:00:00Z (10:00 in Europe/Stockholm), one
every 10 s, all within local hour 10. Every detection is a Human.

- Camera 1: one person (b1) from t=0 to 990, 100 samples of 1. Then 3
  people at 1000, 1010 and 1020 (p1 to p3), 1 at 1030 (b1), 3 at 1040 and
  1050 (q1 to q3), and 1 at 1060 (b1), which closes the last interval. The
  100 samples keep the 95th-percentile threshold at 1 while the highs are
  learned (with 30, the third high would not be high).
- Camera 2: 3 people (r1 to r3) in all 107 frames. Its own baseline makes
  3 the threshold, so it never has a high observation.

The expected events are in `tests/data/expected_results/overcrowding/events.json`.
