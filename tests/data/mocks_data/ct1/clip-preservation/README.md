# Tests for #191

Target: [#191](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/191). Test issue: [#197](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/197). Branch: `197-test-clip-preservation`, based on `origin/main` commit `9bbf9c6`.

Requirements: IF-006; FR-008/FR-009 evidence; data-model section 9.6

All supplied event payloads and generated media are fictional. Tests extend existing component files. Missing-feature assertions have the target issue marker and a strict, assertion-only `xfail`; existing passing regressions stay active. Uncaught setup/process/database exceptions are not covered by the `xfail` marker.

| W-T ID | Function (planned entries explicitly marked below) | Folder/level | Recorded result | Assertion/scope |
|---|---|---|---|---|
| 41-311 | `test_41_311_replacement_inherits_matching_clip` | L2 store | 3 passed; 9 xfail | For a unique match on the six agreed detection fields, inherit status/path/start without renaming across config/schema/baseline changes and four clip states (12 cases). |
| 41-312 | `test_41_312_different_detection_does_not_inherit_clip` | L2 store | passed | Changing any one of camera, track, event type, detector, zone or time prevents inheritance (six cases). |
| 41-313 | `test_41_313_ambiguous_clip_match_stays_pending` | L2 store | xfail | An ambiguous match stays pending and logs ambiguity. |
| 41-314 | `test_41_314_referenced_clip_is_never_overwritten` | L3 video | xfail | Run the real clip service/FFmpeg against a destination already referenced by another row; preserve the original bytes and reference. |
| 41-315 | `test_41_315_api_preserves_inherited_clip_path` | L2 api | xfail | Expose and serve the inherited original clip path through the API. |
| 41-316 | `test_41_316_clip_transfer_concurrency_and_recovery` | L3 video/store | not run | Verify loader/clip-service concurrency and crash recovery after CT1 specifies the transaction/recovery contract. |

## Contract boundaries and pending confirmations

W-T 41-316 is blocked until CT1 completes the loader/clip-service concurrency and crash-recovery contract. Record the owner confirmation link before creating executable expectations. #190 is a feature dependency; its feed/reappearance/sign-off gaps are not resolved by these tests. CT2's grid zone/time semantics remain an owner decision; fixed fixtures isolate the stated six-field match without guessing how a grid-rule edit changes event time.

W-T 41-311's three pending-clip cases and the six mismatch cases in 41-312 pass today. Those passes alone do not establish positive transfer. Nine non-pending inheritance cases, ambiguity logging, inherited API path and actual overwrite protection fail as expected. The Level 3 overwrite test reproduced changed bytes in an already-referenced clip file; it does not prescribe the new filename strategy.

The fixtures are generated solid-color MPEG-TS; the test creates its MP4 from that input with FFmpeg. All event data is fictional. Transfers check exact database metadata and unchanged file bytes; no rename or alternative output policy is invented. This is a partial package, not complete concurrency/recovery coverage or all-team approval.

No owner confirmation is inferred from preparing fixtures or writing tests. Use the target issue above to link subsequent contract decisions. A complete file → API → browser test is separate blocked coverage until the publication, withdrawal-delivery and UI presentation/grouping contracts permit definite assertions.

## Reproduce locally

Use the repository's existing test environment, PostgreSQL service and FFmpeg/ffprobe; do not install another toolchain. From this worktree, with the existing Python environment active:

```bash
PYTHONPATH=src/main/python python -m pytest tests/python --issue 191 --runxfail --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --issue 191 --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --require-services --require-video
python -m ruff check src/main/python tests/python
python -m ruff format --check src/main/python tests/python
git diff --check
```

On 2026-10-08, the unwaived target run recorded **12 failed, 9 passed**, with no setup errors. The ordinary target run recorded **9 passed, 12 xfailed**. The full Python suite recorded **235 passed, 46 xfailed, four replay checks deselected**, with ten existing BasicAuth deprecation warnings and no skips/errors. Replay requires the separate `--run-replay` run and is not verified here. Ruff and whitespace checks pass. These are TDD results, not acceptance of the unimplemented feature.

Local ignored evidence: `reports/191-unwaived.log`, `reports/191-unwaived.xml`, `reports/python-suite.log`, `reports/python-junit.xml`. Per-test results are in `docs/test-report/01-test-report.md`.
