# Frontend test migration: rules, grids and statistics

The Level 1 `ui-fast-test` job was verified with the full browser suite
in three GitLab runs before the browser reduction was pushed. The final
version includes both the fast tests and the reduced Level 2 browser suite. The fast tests use Vitest, jsdom and React Testing Library; only
HTTP responses are substituted for rule and statistics tests. Chromium still
owns layout, focus/input and cross-page integration. Expected TDD failures,
worker/shard counts and timeouts are outside this change.

## Traceability

For the parameterised rule scenarios, `(type, index)` is the original case
identity. Types are `wrong_direction`, `forbidden_zone`, `long_dwell`,
`tailgating` and `man_down`. Indices refer to the existing, ordered cases in
`enabled-rules.json`. The fast case titles preserve the matrix identity and
issue tags. Named W-T IDs remain in both test levels.

| Playwright case or cases | Issue / requirement | Assertion | Fast replacement and Chromium coverage |
| --- | --- | --- | --- |
| `read_failures_are_not_disabled_or_missing (type, 0..4)` (25) | #664, #697 / FR-115 | Unknown camera, unknown rule type, unclassified 404, server error and offline each show `Not loaded` for that rule | All 25 run against Admin with the real accessible description and production request/error handling. Keep one browser case per rule type, spanning unknown/unclassified responses, 500 and offline. |
| `failed_save_retains_backend_status_and_draft (type, 0..2)` (15) | #664, #697 / FR-115 | 422, 500 and offline report a failure, preserve the saved status and leave the edited fields/cells and unsaved state intact | All 15 exercise the editor, save and the production HTTP path; assert exactly one attempted PUT to the selected rule and that the actual draft survives. Keep one browser failure per rule type with visible messages. The browser mock's saved-store assertion remains in the retained cases. |
| `loading_and_explicit_missing_rule_remain_distinct`, `empty_grids_and_saved_enabled_flags_show_disabled`, Tailgating no-area/incomplete and Man down default cases | #664, #697 / FR-115 | Loading is distinct from missing; saved configuration decides status; unsaved defaults are separate | Cover the state matrix in Admin components; keep browser flows showing those states, editable defaults and successful save. |
| `camera_switch_keeps_confirmation_and_ignores_out_of_order_reads`, `late_save_cannot_replace_new_camera_status` and `successful_save_updates_status_and_a_later_edit_stays_unsaved_until_discarded` | #664, #697 / FR-115 | Delayed replies neither overwrite the selected camera's status nor erase newer edits | Exercise late reads across all five real rule implementations and late save against a newer draft. Keep the browser save/delete/reopen, confirmation and camera-switch sequences. |
| `42-142` | #106 / FR-021, FR-103; #274 / FR-104 for confirmation | Presets/default, row/column counts and zero-based index; grid aligns to still and marked cells keep equal sizing | Admin and CellGrid cover every preset (6×8, 12×16, 24×32). Keep browser geometry with the standard grid on a wide viewport and densest grid on a narrow viewport. Middle preset retains its component count/index check. `resolution-confirm.spec.js` keeps accept/cancel and preservation of the other editor; `grid-rendering.spec.js` retains rectangular image alignment. |
| `46-121` | #510 / FR-120 | Each detector shows every applicable input with the API label and help; the help starts closed and closes again | Render both real settings views for every applicable metadata key. Keep browser field wiring plus mouse and keyboard access to representative API help. |
| `46-372` with context from `46-371`, `46-374`, `46-375` | #518 / FR-085 | Below/equal/above `n_min`, inactive and missing baseline, correct deficit for the other detector | Test each original fixture in both production settings views, including exact equality for each detector and no warning for disabled detectors. Keep a browser case with one warning and the other view quiet, and existing browser scenarios for missing/disabled. |
| `46-512` | #674 / FR-084 | Both detectors use the browser zone with fixed display format, independent of locale; show known period endpoints and build time | Test the production formatter for all original locales and timestamps in separate Node processes, plus midnight/date boundaries and a half-hour zone. Component tests check each view's own fields and omit a partial period. Browser keeps a non-default locale in the Stockholm zone and both detector views. |

## Timing evidence and acceptance

Historical reference: [pipeline #269861](https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/269861/test_report),
commit `992152f3`, 16 November 2026. Its 441 browser cases reported 24:56
over both jobs, which ran concurrently for 13:16 and 12:52 including setup.
The log recorded 34.3 s for `42-142`, and 25.5 s, 28.2 s and 24.7 s for
`46-121`, `46-372` and `46-512`, respectively. This is a historical
reference; the app and tests changed before the migration base `666159d5`.

A targeted local baseline at `666159d5` (Chromium, 2 workers, Playwright JSON)
gave 114 cases and 70.0 s elapsed. The sums of individual test durations were
75.63 s for `enabled-rules.spec.js`, 10.57 s for `camera-still.spec.js` and
44.22 s for `statistics.spec.js`. These sums include concurrent tests and do
not add up to elapsed time. The separate reduction preview gave 84 cases and
57.5 s elapsed in one local run (52.75 s of case durations for rules, 9.24 s
for camera still and 45.08 s for statistics). All 30 omitted case titles are
present in the fast JUnit report; all retained browser outcomes match,
including two expected TDD failures. These local samples are not a CI speedup
claim.

1. Run the overlap branch in GitLab, and verify the original Playwright tests
   and `ui-fast-test` are green and the JUnit report appears in both GitLab
   Tests and the development overview. Archive the two `ui-results.json`
   artifacts, the fast JUnit file and the job timings for each run.
2. Repeat the overlap baseline three times on the same commit. After the
   overlap gate is green, apply the reduction and repeat three times with the
   same Playwright image, 2 shards and 2 workers per shard. Keep the cache and
   runner conditions comparable; alternate variants where possible after
   overlap is proven. Match pipeline source and changed inputs.
3. Summarise each spec separately by summing result durations across both
   JSON reports (including retries, if any), and compare counts and outcomes
   for unaffected cases. Validate that the fast job stays green in every run.
4. Compare the median wall time from the first UI shard start to the last
   shard finish using GitLab job timestamps; compare full pipeline time
   and any Level 1 delay from the fast job as well. Report queue time
   separately. Accept the reduction after coverage review and a shorter
   measured wait, with no added flakes or failures.

## Completed GitLab comparison

The base was synced with main `b326fa2b` before measuring. Pipelines
[#270475](https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/270475),
[#270476](https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/270476) and
[#270477](https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/270477)
used overlap commit `d44a8d8b`. Pipelines
[#270500](https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/270500),
[#270501](https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/270501) and
[#270502](https://gitlab.liu.se/tddc88-2026/company1/-/pipelines/270502)
used reduction commit `0f940e38`. All six used manual branch pipeline
context, two shards and two Playwright workers per shard. Runs in each
group overlapped on shared runners.

| Median measurement | Before | After |
| --- | ---: | ---: |
| Playwright span, first start to last finish | 893.47 s | 862.90 s |
| Browser job span, including setup and upload | 942 s | 909 s |
| Sum of Playwright durations over both shards | 1716.67 s | 1673.39 s |
| GitLab displayed pipeline duration | 1222 s | 1119 s |
| Fast frontend job, including setup and upload | 47 s | 49 s |

The observed browser-job wait improved by 33 s (3.5%). Shared runner load,
queueing and different shard start times limit conclusions from three
samples per variant. The fast job was included in both variants, so the
comparison measures the browser reduction after introducing fast coverage.

All six pipelines passed. Each run reported 89 passing fast tests in both
GitLab and the development overview. The browser count changed from 470
to 440. Comparison of the JSON reports found identical expected status,
outcome and attempt status for every retained case. All 30 removed titles
match passing Vitest case titles. The same 36 expected TDD failures remained.

The first Python Level 2 attempt in #270501 failed two existing dwell
tests while waiting ten seconds for initial events. Its retry on the same
commit passed. This retry may affect the pipeline duration for that run.
The Playwright jobs completed on their first attempt in every measurement.

The median sums of case durations over both shards changed as follows.

| Test file | Before | After |
| --- | ---: | ---: |
| `camera-still.spec.js` | 59.5 s | 50.9 s |
| `enabled-rules.spec.js` | 474.4 s | 301.9 s |
| `statistics.spec.js` | 383.3 s | 343.6 s |

Four temporary production-code mutations were caught by assertions in the
fast suite: incorrect read status, lost draft after failed save, wrong
equality at n_min and an off-by-one cell index. Production code was restored
and all 89 tests passed again. Local verification also passed 303 targeted
Python checks, 36 overview browser checks, 114 overlap browser cases, 84
reduced browser cases, six grid/confirmation cases, sharding and the
frontend production build.
