# Vehicle dispatcher and recovery (#868)

`scenarios.json` selects existing fictional frame.v1 streams and independent
expected event projections from `vehicle-exit-entry-862` through `-867`.
The source fixtures are reused without changing their contents. The manifest
also records zero-based completion-frame indices, restart split points, a
defaults-file reset change, invalid defaults and publication failure points.

The sources are #868, FR-273 (#814), ADR 0021 decisions 4 and 7, and the
US-035 work description dated 2026-11-16 (D5 and cases 1–23). These sprint 4
requirements are not yet in the checked-in system specification.

| US-035 cases | Integration coverage |
|---|---|
| 1–13, 15, 18–22 | 47-CT3-114: exit, ordinary entry, moving/passing/forgotten cars, pass-by people, edges, minimum duration, class latches/confidence, nearest vehicle, camera isolation and delayed entry. Each no-event case runs its qualifying control in a separate runtime. |
| 1, 2, 18 / FR-273 | 47-CT3-115: inspect the actual snapshots after every supplied frame, including the first completing frame. TrackEnded is not required for exit; timeout entry and delayed entry retain the person's earlier event time. |
| Defaults-only configuration | 47-CT3-116: no rule is saved under RULES_DIR; the real defaults still produce an event. |
| 16 | 47-CT3-117: missing/invalid defaults suppress output and log the reason; valid defaults produce the positive control. |
| 17 | 47-CT3-118: both complete payloads survive publication, including independently calculated configuration hashes and event IDs. |
| 14 | 47-CT3-119: trigger resets through a changed defaults file, backwards frame time or a removed cursor file. Compare dispatcher returns as well as snapshots, so publisher deduplication cannot hide a repeated adapter decision. Fresh people and the other camera remain positive controls. |
| 23 | 47-CT3-120: a fresh runtime resumes an active exit, explicit/timeout entry, or waiting second-entry candidate. Compare with an uninterrupted run, check the completing frame and restart again after publication. |
| 14 | 47-CT3-121: recover both exit and entry history, then feed new qualifying frames for the same person, a fresh person and the other camera. |
| ADR 0021 recovery | 47-CT3-122: terminate before/after the first real event-file replacement. A fresh runtime publishes both exact committed pending events once, acknowledges them and survives another restart. |

The harness normalises all selected input before adapter discovery. It uses
the production package discovery path, frame reader, empty ConfigurationStore,
publisher and checkpoint files. It never substitutes a synthetic detector or
patches a detector method. Restart means a new FrameRulesRuntime using the
same frame buffer and DERIVED_DIR, the restart contract of #832/#834.
Only os.replace is wrapped for the two process-termination injections.

No database, running camera, video, wall-clock waiting or staging deployment
is needed. The tests are in `tests/python/level2/ct3/` so they run on MR pushes.
They carry issue(868) and a narrow xfail marker for the pending vehicle/runtime
contract; malformed fixtures, imports, output container types and an injection
that never fires are ordinary failures.

Run `python -m pytest tests/python --issue 868 --runxfail` to expose the missing
behavior, or omit `--runxfail` for the TDD run. The developer removes these
xfail markers in the #868 implementation branch and updates the nine rows in
the test report as required by AGENTS.md.
