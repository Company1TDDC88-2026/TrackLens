# CT3 statistical Long dwell data (#297)

Fictional `track_completed` records (schema version 1) in the ADR 0009 layout
for the statistical Long dwell detector (US-004), built from the acceptance
tests of the CT3 US-004 brief. `generate.py` writes `records/` and `probes/`;
run it again after changing it, and two runs give byte-identical files.
Settings are in `tests/data/samples_data/ct3/config/dwell-fixture.json`
(`dwell_percentile` 0.95, `n_min` 50, `dwell_neighbour_hours` 1, time zone
Europe/Stockholm). Expected results are in
`tests/data/expected_results/ct3/long-dwell.json`, and W-T 42-6
(`tests/python/level1/ct3/test_ct3_dwell_data.py`) checks that the data gives
them.

The hallway recordings cover only hours 12, 13 and 17 UTC, so every hour here
is generated: short stays at night, longer stays by day. The labelled set for
the NFR-008 evaluation is not here; keep it apart from this baseline data.

## Rules

- A duration is `end_time − start_time` and equals `payload.duration_s`.
- The hour is the local hour of `start_time` in Europe/Stockholm. The baseline
  day is 2026-10-05 and the probes are on 2026-10-12, both UTC+2.
- `record_id` is the normaliser's: the first 16 hex of
  `sha256("track_completed|1|<camera>|<track_id>")`. A record is in the file of
  its `published_at` hour, 4 s after `end_time`.
- Only `Human` tracks with at least two path points count (FR-060).
- `hours_pooled` lists the hours from h − 1 to h + 1, wrapping at midnight, so
  23:30 pools `[22, 23, 0]`.
- `typical_duration_s` is the median of the compared durations (the brief's
  50.5 s for 1, 2, …, 100 s).

## Baselines, `records/<camera>/track_completed/v1/`

| Camera | Contents | Counted |
|---|---|---|
| 1 | The brief's fixture: 100 stays of 1, 2, …, 100 s in local hours 13–15 (34/33/33); 10 night stays of 6–24 s in hours 02–04; 10 stays of 20–128 s in hours 08–10; one Head track and one single-point Human track, which must not be counted | 120 |
| 2 | 30 stays over the whole day, below `n_min` | 30 |
| 3 | A day profile: 20 stays of 5–30 s in each night hour 22–05 and 30 stays of 20–180 s in each day hour 06–21 | 640 |

## Probes, `probes/`

One file per brief acceptance test. The tests score them against the
baselines above.

| File | Brief test | Track | Expected |
|---|---|---|---|
| `t1-97_5s-1411.jsonl` | 1 | Camera 1, 14:11, 97.5 s; the brief's track id and box | Rank 97/100 = 0.97: event, as in the brief |
| `t2-50s-1411.jsonl` | 2 | Camera 1, 14:11, 50 s | Rank 49.5/100 = 0.495: no event |
| `t3-95s-1411.jsonl` | 3 | Camera 1, 14:11, 95 s | Rank 94.5/100 = 0.945: no event |
| `t4-0310.jsonl` | 4 | Camera 1, 03:10, 150 s | Hours 02–04 hold 10, so all-day 120: rank 1.0, event with `fallback_applied` |
| `t5-any.jsonl` | 5 | Camera 2, 14:11, 500 s | All-day 30: no event, baseline insufficient |
| `t6-2330.jsonl` | 6 | Camera 3, 23:30, 45 s | Pools hours 22, 23 and 0 (60 stays): rank 1.0, event |
| `t7-dst.jsonl` | 7 | Camera 3, 2026-10-24T22:30Z and 2026-10-26T22:30Z, 20 s | Local hours 0 (UTC+2) and 23 (UTC+1) |
| `t8-600s.jsonl` | 8 | Camera 1, 14:11, 600 s | Event marked `truncated` |
| `t9-skipped.jsonl` | 9 | Camera 1, a Head track and a single-point Human track | Neither scored; one skip per reason |

Not yet decided, so not fixed by the expected results: the hash fields
(`event_id`, `baseline_id`, `config_version`), the skip reason names in the
log, the exact log text, and `hours_pooled` on an event that used the all-day
fallback. The expected results give the pooled hours that were tried.
