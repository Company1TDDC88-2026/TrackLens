# Bag handover dispatcher adapter and state (#1011)

Fictional frame.v1 streams for FR-347 (#1002) and FR-345 (#1000), used by
`tests/python/level2/ct3/test_ct3_bag_handover_runtime.py` and
`tests/python/level1/ct3/test_ct3_bag_handover_state.py` (test issue #1101).

`frames.jsonl` holds 20 raw camera messages tagged with `camera_id`, in
capture order: ten frames per camera, 0.2 s apart, from
2026-11-23T10:00:00Z. Each camera sees one person (score 0.9) who carries a
bag on every frame. The two persons are on different cameras and never meet,
so the real rule can never report a bag handover in these streams.
`camera_1.json` and `camera_2.json` are the camera configs.

`scenarios.json` gives:

- `completion`: the stand-in rule reports its result on this frame of this
  camera (zero-based index within the camera's frames).
- `split`: the number of rows written before a restart, or fed before an
  export.
- `resets`: the three reset causes of the #832 interface.
- `configuration_version`: the `version` of the stand-in configuration. The
  other values are the FR-344 defaults in
  `tests/data/expected_results/ct3/bag-handover-defaults.json`.
