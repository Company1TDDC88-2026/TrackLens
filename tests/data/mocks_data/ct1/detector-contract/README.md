# Tests for #158

Target: [#158](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/158). Test issue: [#194](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/194). Branch: `194-test-detector-contract`, based on `origin/main` commit `9bbf9c6`.

Requirements: IF-006; ADR 0007; existing API/clip compatibility

All supplied event payloads and generated media are fictional. Tests extend existing component files. Missing-feature assertions have the target issue marker and a strict, assertion-only `xfail`; existing passing regressions stay active. Uncaught setup/process/database exceptions are not covered by the `xfail` marker.

| W-T ID | Function (planned entries explicitly marked below) | Folder/level | Recorded result | Assertion/scope |
|---|---|---|---|---|
| 41-285 | `test_41_285_canonical_id_fixed_vectors` | L1 store | xfail | Compare 18 approved/equivalent fixed examples with the shared helper; verify keyword-only calls and optional omission/null/empty handling. |
| 41-286 | `test_41_286_canonical_id_changes_with_identity` | L1 store | xfail | Compare nine before/after identity pairs to independent fixed IDs; expected values never use the helper. |
| 41-287 | `test_41_287_grid_detector_uses_shared_id` | L1 ct2 | xfail | Verify the grid producer emits the independent canonical ID for an existing fictional track. This asserts output, not which helper it calls. |
| 41-288 | `test_41_288_migration_adds_detector_fields` | L2 store | xfail | Apply all migrations to a new disposable PostgreSQL database; inspect detector, anomaly, schema_version and source_file columns. |
| 41-289 | `test_41_289_detector_payload_round_trip` | L2 api | xfail | Load rule/statistical files through PostgreSQL and verify list/feed/detail preserve supplied fields and hide internal source_file (six cases). |
| 41-290 | `test_41_290_both_detectors_for_one_track` | L2 api | xfail | Load both detectors for one track; verify insertion-order feed delivery when the later arrival has an earlier event_time. |
| 41-291 | `test_41_291_identical_reload_preserves_rows_and_clips` | L2 store | passed | Force an identical reread and preserve complete rows plus pending/ready/partial/unavailable clip metadata (four cases). |
| 41-292 | `test_41_292_missing_file_changes_nothing` | L2 store | passed | Remove an already-loaded file; retain its rows. |
| 41-293 | `test_41_293_invalid_snapshot_changes_nothing` | L2 store | xfail | Reject malformed JSON, a missing required event_time and an incomplete final line without changing rows/progress; report failure (three cases). |
| 41-294 | `test_41_294_reload_isolated_by_source_file` | L2 store | passed | Replace one source file while leaving every row from another source file unchanged. |
| 41-295 | `test_41_295_event_and_progress_commit_together` | L2 store | passed | Inject a real PostgreSQL progress-write failure; roll back event/progress together, then retry successfully. |
| 41-296 | `test_41_296_api_compatibility_with_detector_fields` | L2 api | passed | Preserve camera/class/event-type filters, nullable class, attributes and four clip states in the existing API. |
| 41-326 | `test_41_326_canonical_id_rejects_invalid_required_values` | L1 store | passed | Reject missing/null/empty required values (19 cases), including the former missing-optional vector with absent config_version. Updated for #1167 (ADR 0022 decision 5, 2026-11-26): `object_track_id-missing` and `object_track_id-null` removed, since a missing or null `object_track_id` is now a valid camera-level event; `object_track_id-empty` stays, since an empty string would collide with that event's hash. |
| 41-327 | `test_41_327_canonical_id_rejects_invalid_event_time` | L1 store | xfail | Reject four malformed timestamp strings and a datetime object (five cases). |

## Contract boundaries and pending confirmations

W-T 41-285/286 are now executable against the keyword-only `company1.store.event_id.event_id` interface confirmed by [CT1](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/158#note_660133) and the [architect](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/158#note_660175). This supersedes the earlier helper-interface block. Arguments are `camera_id`, `object_track_id`, `event_type`, `detector`, `zone_id`, `event_time`, `schema_version`, `config_version` and `baseline_id`.

Only `zone_id` and `baseline_id` may be omitted, null or empty. `object_track_id` may be omitted or null as well (a camera-level event with no track, ADR 0022 decision 5, #1167), but not empty: an empty string would collide with the missing-track hash, so it still raises. Every other field must be supplied with a non-null/non-empty value. The former `missing-optional` example is now error input in `event-id-invalid.json`, because `config_version` is required; its old hash is removed from the valid vectors. `event_time` must be a string exactly in UTC `YYYY-MM-DDThh:mm:ss.ffffffZ` form. W-T 41-326/327 check rejection; the decision does not prescribe an exception class or message, so the tests do not choose one. They first verify a valid call outside the rejection context so a missing/broken helper is not mistaken for successful validation.

The approved fixed IDs remain independent of application code. Eighteen positive cases include the approved examples, grid example and equivalent omitted/empty optional forms that reuse the same approved hashes. Nine before/after pairs cover identity changes. No expected ID is calculated with the helper. The test first checks that the declared module exists; only that known missing feature becomes an assertion/xfail, while broken imports inside an existing module remain errors.

The architect split delivery into helper/tests/§9.3 first, then producer adoption/frozen IDs/migration/loader/API. This tester follow-up implements no source code and closes no implementation issue. CT1 owns the §9.3 correction and implementation; CT2 review remains required for producer adoption/frozen IDs. W-T 41-287 continues to check canonical producer output only.

The anomaly fixture is an opaque fictional payload for preservation, not an agreed producer schema or UI explanation. UI labels/grouping, withdrawal delivery/presentation, clip transfer concurrency/crash recovery and legacy cutover are outside this executable package. #176/#180 producer mapping does not establish all-team approval. #192 has no tests by the developer's instruction; #193 is closed and excluded.

Existing #110 tests retain their issue markers and assertions, including the older hourly-file partial-line/bad-line behavior in W-T 41-36/41. Their applicability after the detector-snapshot cutover needs owner review; this package does not silently rewrite them to agree with the new contract. Fresh migration coverage checks schema only, not a data-clearing or clip-retention policy.

The helper confirmation is linked above. No approval of other contracts is inferred from it. Use the target issue above to link subsequent decisions. A complete file → API → browser test is separate blocked coverage until the publication, withdrawal-delivery and UI presentation/grouping contracts permit definite assertions.

## Reproduce locally

Use the repository's existing test environment, PostgreSQL service and FFmpeg/ffprobe; do not install another toolchain. From this worktree, with the existing Python environment active:

```bash
PYTHONPATH=src/main/python python -m pytest tests/python --issue 158 --runxfail --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --issue 158 --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --require-services --require-video
python -m ruff check src/main/python tests/python
python -m ruff format --check src/main/python tests/python
git diff --check
```

On 2026-10-08, the unwaived target run recorded **12 failed, 11 passed**, with no setup errors. The ordinary target run recorded **11 passed, 12 xfailed**. The full Python suite recorded **237 passed, 46 xfailed, four replay checks deselected**, with ten existing BasicAuth deprecation warnings and no skips/errors. Replay requires the separate `--run-replay` run and is not verified here. Ruff and whitespace checks pass. These are TDD results, not acceptance of the unimplemented feature.

Local ignored evidence: `reports/158-unwaived.log`, `reports/158-unwaived.xml`, `reports/python-suite.log`, `reports/python-junit.xml`. Per-test results are in `docs/test-report/01-test-report.md`.

## Helper follow-up verification (2026-10-08)

Follow-up branch: `194-test-event-id-helper`, based on main `11b5ef8` after all four test MRs merged. The old MR dependency chain is already resolved; it is not rewritten or reopened.

- New helper tests, `--runxfail`: **53 failed**, all at the assertion that the helper module is not implemented; no setup errors.
- New helper tests, normal run: **53 xfailed**.
- Issue #158 suite: **11 passed, 65 xfailed**.
- Full Python suite: **246 passed, 130 xfailed, four replay checks deselected**, no skips/errors and ten existing BasicAuth deprecation warnings.
- Ruff check/format check and Git whitespace checks: passed.

The earlier counts above record the original test package. Helper rejection/hash assertions can execute once CT1 supplies the module; today's expected failures do not prove an implemented helper complies. Local ignored evidence: `reports/event-id-unwaived.log/xml`, `reports/event-id-normal.log/xml`, `reports/issue-158.log/xml` and `reports/helper-full.log/xml`.

## Main integration / ID collision (MR !136)

Main `b89970c` uses 41-319/320 for deployment checks. The helper rejection tests are now **41-326/327**, with unchanged assertions and input. 41-285/286 retain their IDs. Both branches' report content is preserved.

After merging main: helper/deployment checks **23 passed, 53 xfailed**; full Python suite **269 passed, 130 xfailed, four replay checks deselected**, with no skips/errors. Ruff and whitespace checks pass. Evidence: `reports/conflict-targeted.log/xml` and `reports/conflict-full.log/xml`.

## Sprint-2 detector events (#326)

Used by W-T 42-113 and 42-114 (test issue #342). One fictional event per file,
built from the documented examples: `long_dwell.rule.jsonl` and
`forbidden_zone.rule.jsonl` from ADR 0016, section 5, and
`long_dwell.statistical.jsonl` from data model 02, section 2.9. The `event_id`
values were made once with `company1.store.event_id`; the config versions and
the baseline id are fictional 16-hex values.
