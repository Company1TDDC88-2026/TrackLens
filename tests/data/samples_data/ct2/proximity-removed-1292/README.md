# Statistical Tailgating removed (#1292)

Fictional data for 49-CT2-13 to 49-CT2-18
(`tests/python/level1/ct2/test_ct2_proximity_removed.py` and
`tests/python/level2/ct2/test_ct2_proximity_removed.py`). The camera is CT3's
fictional camera 1 (`tests/data/samples_data/ct3/cameras/camera_1.json`).

- `cases.json`: the saved `proximity.json`, a PUT body, the manifest fields
  of the proximity baseline, and the CT3 files and baseline commands of
  camera 1's Wrong way and Long dwell (as in 46-293).
- `proximity-baseline.json`: a proximity baseline of camera 1, as
  `build_proximity_baseline` gave it before #1292: 50 distances (0.02 to 1.00)
  in local hour 14, Europe/Stockholm, n_min 50. The tests save it as
  `<BASELINE_DIR>/1/proximity/<id>.json` and write its manifest with the
  file's SHA-256 at run time, so line endings on checkout do not matter.
- `added-tracks.jsonl`: two overlapping Human tracks of camera 1 (X25 and X26
  of 46-293), 1/64 apart, in records hour `2026-10-01T12`. Before #1292 the
  statistical run published them as a proximity pair; Long dwell counts both
  as 30 s stays.
- `published.jsonl`: two proximity events published before #1292, with both
  tracks, the minimum distance and the percentile rank (ADR 0015).
