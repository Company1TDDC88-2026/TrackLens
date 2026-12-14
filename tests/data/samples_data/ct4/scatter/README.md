# Sudden scatter fixtures (CT4)

All tracks and camera settings are fictional. The JSON fixtures store times
as offsets from an explicit UTC origin. Matching baselines use the camera
local hour of that origin.

The Python tests use the production store, API, record writer/reader,
pairing window, statistical run and loader where those interfaces already
exist. The new detector is pending on main. The calls to
`tests/python/ct4_scatter_support.py::require` identify proposed adapter
boundaries for the detector unit and runtime tests. Align the adapter with the
actual public/observable surface when implementing each issue. Missing hooks
raise `MissingScatter`. An assertion failure in a present hook is a test failure.

- #1128–#1130 propose the completed-track adapter, candidate lifecycle and
  speed/acceleration callables. A candidate carries camera, fixed origin,
  moment and its distinct members.
- #1131–#1133 propose observed baseline samples and reported origins next to
  the committed cursor. Baseline readings project 24 hour lists and their
  manifest metadata. Tests compare actual output against independent values.
- #1134 and #1138 propose the canonical producer handoff. The production
  producer's JSONL goes through the real loader and API.
- #1136–#1137 propose read-only activation-history and baseline access for
  fixtures. The camera baseline route and its readiness are tested over HTTP.
  The exact Scatter status envelope should follow the existing statistics
  endpoint convention and be aligned with CT4 before enabling the tests.
- #1142 uses the Gathering response convention for settings parameters and
  levels. Python and the browser share the approved default values in
  `tests/data/mocks_data/ui/sudden-scatter-defaults.json`, an input watched by
  both CI suites.
- #1231 scores speed in body heights per second. The frame fixtures' boxes
  are 0.125 image heights tall, so their expected speeds are the earlier
  image-unit speeds × 2688 / (0.125 × 1512), and `speed_floor` 1.4 and 0.7
  equal the earlier `a_min` 0.1 and 0.05. The track fixtures' boxes are 1/64
  image width tall (× 64). `saved_with_a_min.json` is a camera settings file
  saved before `speed_floor` replaced `a_min`.

## Boundary cases

The expected values in `tests/data/expected_results/ct4/scatter/decisions.json`
follow the [proposals in the review of !709](https://gitlab.liu.se/tddc88-2026/company1/-/merge_requests/709#note_721222).

| Test | Issue | Decision |
| --- | --- | --- |
| 48-CT4-67 | #1129 / FR-365 | When a new member joins and the previous members remain in range, the old candidate ends at its last intact moment before the join (offset 0 in the fixture). |
| 48-CT4-68 | #1133 / FR-311 | The spatial radius and time limit are both inclusive. A repeat on either boundary is suppressed when it also meets the other limit. |
| 48-CT4-69 | #1134 / FR-312 and FR-313 | The representative is the accelerating member with the smallest track ID. |
