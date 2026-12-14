# Frame-track links (#1091, #1092)

Fictional `track_completed` probes whose `payload.frame_track_ids` hold the
frame tracks that belong to the completed track (FR-348, US-043). Tests:
48-CT1-21 and 48-CT1-22 in `tests/python/level2/ct3/test_ct3_run.py` (#1091),
48-CT1-23 and 48-CT1-24 in `tests/python/level1/ct5/test_ct5_high_speed_scoring.py`
(#1092).

| File | Contents |
|---|---|
| `long-dwell-t1-linked.jsonl` | The Long dwell probe `../dwell/probes/t1-97_5s-1411.jsonl` (camera 1, 14:11, 97.5 s, flagged) with two fictional frame-track IDs. All other bytes are the same, so `track_id` and `record_id` are the same and both files describe one detection. |
| `high-speed-linked.json` | The High speed scoring track `v_above` (`tests/data/samples_data/ct5/high_speed_scoring.json`, flagged) and two fictional frame-track IDs for its `payload.frame_track_ids`. |
