# CT3 baseline command simulation (#177)

Fictional `track_completed` records (schema version 1) in the ADR 0009 layout,
for building a baseline from storage-hour files. Expected results are in
`tests/data/expected_results/ct3/baseline-cli.json`.

`records/1/track_completed/v1/`, camera 1:

| Hour file | Contents |
|---|---|
| `2026-10-01T08` | Training: 30 Human tracks, 20 at about 10° and 10 at about 190°. The first track ran in hour 07 and was published in hour 08. |
| `2026-10-01T09` | Quiet hour: no file. |
| `2026-10-01T10` | Training: 26 Human tracks, 16 at about 10° and 10 at about 190°. The first ran in hour 09. Also a repeat of a record from hour 08, a Head track, a track below d_min and a single-point track. |
| `2026-10-01T11` | Evaluation: 3 tracks at about 10° and 1 at about 100°. |
| `2026-10-01T12` | Latest file, so the hour is not sealed. |

Hours 08 to 11 are sealed because a later file exists; 12 and later are not
(there is no writer state file). Training hours [08, 11) give 56 eligible
unique tracks, at least `n_min` = 50, and counts `[36, 0, 0, 0, 20, 0, 0, 0]`
with K = 8.

`records/3/` has only `rejections/v1/`: a camera folder without
`track_completed/v1`.

## Statistical run (#178)

`run/` holds extra fictional records for the statistical run tests
(`tests/python/level2/ct3/test_ct3_run.py`). The tests copy `records/` and
append these to its latest file, hour 12. Expected results are in
`tests/data/expected_results/ct3/statistical-run.json`.

| File | Contents |
|---|---|
| `late-arrival.jsonl` | Camera 1, a track at about 280° (an empty bin) that ended at 10:50 and was published at 12:10. |
| `new-record.jsonl` | Camera 1, a track at about 145° (an empty bin) published at 12:20. |
| `records/2/track_completed/v1/2026-10-01T08.jsonl` | Camera 2 training: 8 Human tracks at about 10°. |
| `records/2/track_completed/v1/2026-10-01T09.jsonl` | Camera 2 evaluation: 1 track at about 100°. It also seals hour 08. |
| `new-record-camera-2.jsonl` | Camera 2, a second track at about 100° published at 09:20 (#322). The tests append it to camera 2's latest file, hour 09. |
| `long-stay-072.jsonl`, `long-stay-073.jsonl`, `long-stay-074.jsonl` | Camera 1, tracks at about 10° that last 60 s, starting at 12:30, 12:40 and 12:50 and published 4 s after they end (#349). |

These records use the normaliser's `record_id` (ADR 0009). With training hours
[08, 11) the camera 1 run flags only track 063 (about 100°) of hour 11.

The #348 tests also put a camera 1 baseline over [08, 12) in place, which
makes track 063 a training track, and one over [08, 10), which is below
`n_min`. Tracks 070 and 071 are flagged with the first, and with `alpha` 0.1.

The #349 tests also build a camera 1 Long dwell baseline over [08, 11) with
`samples_data/ct3/config/statistics/1.json`. Every training stay lasts about
2 s, so the 60 s long stays 072 to 074 are flagged by Long dwell only, and
tracks 063, 070 and 071 by direction only.

## Long dwell demo (#418)

`long-dwell-demo/` is the reproducible camera 1 Long dwell demo of #418: 2,400
training stays (100 per local hour of 2026-11-02, 1.00 to 5.95 s), six
evaluation stays in hours `2026-11-03T13` and `2026-11-03T23`, three live
stays in `live/` and `settings/1.json`. `generate.py` writes them; see its
README. The spec and independent expected results are in
`tests/data/expected_results/ct3/long-dwell-demo.json` (test issue #419),
checked by tests 45-33 to 45-42.
