# Tests for #190

Target: [#190](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/190). Test issue: [#196](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/196). Branch: `196-test-event-withdrawal`, based on `origin/main` commit `9bbf9c6`.

Requirements: IF-006; FR-011; ADR 0007; data-model sections 9.5/9.7

All supplied event payloads and generated media are fictional. Tests extend existing component files. Missing-feature assertions have the target issue marker and a strict, assertion-only `xfail`; existing passing regressions stay active. Uncaught setup/process/database exceptions are not covered by the `xfail` marker.

| W-T ID | Function (planned entries explicitly marked below) | Folder/level | Recorded result | Assertion/scope |
|---|---|---|---|---|
| 41-305 | `test_41_305_migration_adds_nullable_withdrawn_at` | L2 store | xfail | Apply all migrations to a new disposable PostgreSQL database; inspect nullable timestamp-with-time-zone withdrawn_at. |
| 41-306 | `test_41_306_reload_withdraws_only_missing_file_events` | L2 store | xfail | Reload a reduced or empty valid snapshot; retain missing rows/clips, set withdrawal timestamps, preserve retained/other-source rows (two cases). |
| 41-307 | `test_41_307_withdrawn_event_and_clip_remain_accessible` | L2 api | xfail | Retain withdrawn rows and their served clip in list/feed-from-zero/detail, including withdrawn_at (three cases). |
| 41-308 | `test_41_308_polling_client_receives_withdrawal` | L2 api | not run | Deliver a withdrawal to a polling client that has already advanced its cursor. Await CT1 feed design and CT4/requirements sign-offs. |
| 41-309 | `test_41_309_withdrawn_id_reappearance` | L2 store | not run | Specify what happens when the same withdrawn ID reappears. Await an owner decision. |
| 41-310 | `test_41_310_withdrawal_transaction_and_retry` | L2 store | not run | Verify withdrawal/feed/progress transaction and retry once the feed design defines definite expected outcomes. |

## Contract boundaries and pending confirmations

W-T 41-308/309/310 remain blocked coverage, with no executable placeholders or invented cursor/reappearance outcomes. Required confirmations are CT1's feed change/cursor and transaction design, the same-ID reappearance policy, and CT4/requirements sign-offs for withdrawal/session behavior. No confirmation links have been recorded; add the owners' issue-note/design links before writing these assertions.

W-T 41-307 reads the feed from cursor zero. It checks a withdrawn event's representation/access, not delivery to an already-open UI. No browser/session notification assertion is claimed. Fresh migration coverage checks the new column only, not legacy-data deletion or clip-retention policy. #192 is excluded by developer instruction; closed #193 is not reopened.

The current package is partial and must not be used to mark all of #190 Ready for dev. Approval of the listed blocked contracts is required to finish its planned coverage.

No owner confirmation is inferred from preparing fixtures or writing tests. Use the target issue above to link subsequent contract decisions. A complete file → API → browser test is separate blocked coverage until the publication, withdrawal-delivery and UI presentation/grouping contracts permit definite assertions.

## Reproduce locally

Use the repository's existing test environment, PostgreSQL service and FFmpeg/ffprobe; do not install another toolchain. From this worktree, with the existing Python environment active:

```bash
PYTHONPATH=src/main/python python -m pytest tests/python --issue 190 --runxfail --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --issue 190 --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --require-services --require-video
python -m ruff check src/main/python tests/python
python -m ruff format --check src/main/python tests/python
git diff --check
```

On 2026-10-08, the unwaived target run recorded **6 failed, 0 passed**, with no setup errors. The ordinary target run recorded **0 passed, 6 xfailed**. The full Python suite recorded **226 passed, 40 xfailed, four replay checks deselected**, with ten existing BasicAuth deprecation warnings and no skips/errors. Replay requires the separate `--run-replay` run and is not verified here. Ruff and whitespace checks pass. These are TDD results, not acceptance of the unimplemented feature.

Local ignored evidence: `reports/190-unwaived.log`, `reports/190-unwaived.xml`, `reports/python-suite.log`, `reports/python-junit.xml`. Per-test results are in `docs/test-report/01-test-report.md`.
