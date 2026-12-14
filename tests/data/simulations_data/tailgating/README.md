# Tailgating on completed tracks (#858)

Fictional completed person tracks, written for the passage-based Tailgating
end-to-end tests of #858. Those tests were removed with #1239, which moves
Tailgating to frames. Camera 51's records and rule are still used by
49-CT2-11 (`tests/python/level1/ct2/test_ct2_tailgating_frames.py`), which
checks that the watcher gives no Tailgating events from them. All track ids
are fictional (R3, #467).

- `records/<camera_id>/track_completed/v1/2026-11-21T10.jsonl`: the
  track_completed records as the watcher reads them, in arrival order.
- `rules/default/<camera_id>/tailgating.json`: the camera's saved
  Tailgating configuration, as under `RULES_DIR`.

Every configuration but camera 58's has a 4 x 4 grid, source cells (A) in
row 3, destination cells (B) in row 2, `min_delta` 0.5 s and `max_delta`
4 s. Each track walks from A to B and out of the grid: in A 0.2 s before its
passage, in B at its passage and outside 0.4 s after, all at 2026-11-21
10:00 UTC plus the seconds below.

| Camera | Scenario | Passages (s) |
|---|---|---|
| 51 | one leader | 10 and 11.5 |
| 52 | two leaders, 0.2 s apart (below `min_delta`) | 10.3, 10.5 and 12 |
| 53 | follower first | 11.5, then 10 (stays until 15) |
| 54 | below `min_delta` | 10 and 10.3 |
| 55 | above `max_delta` | 10 and 14.5 |
| 56 | equal times | 10 and 10 |
| 57 | disabled (`enabled: false`) | 10 and 11.5 |
| 58 | sprint 3 file (`tailgating_cells`, `proximity_threshold`) | 10 and 11.5 |
