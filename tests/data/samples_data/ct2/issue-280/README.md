# #280 restart scenarios (test issue #305)

`restart.json` contains fictional camera metadata, a saved Wrong way positive
control and two distinct completed person tracks that cross its cells. Both
also cross the former left-to-right default. W-T 42-47 invokes the real watcher
CLI twice in separate processes with all data directories explicitly isolated.
The absent and deleted variants must keep the rule absent and emit no events.
The watcher checks run in the project's Linux test environment: Windows cannot
import the production records reader's `fcntl` dependency. Verification results
and pipeline evidence belong in the test report and merge request respectively.

The storage contract of #279 and ADR 0016 now supports executable restoration
checks in `test_ct2_restore.py`. They reuse the fictional configurations in
`../issue-279-configurations.json` rather than duplicate those inputs.

| ID | Scenario | Coverage |
| --- | --- | --- |
| 42-45 | `saved_rules_survive_process_restart` | Save all three types for multiple cameras in process A, read in process B, and compare camera associations, grids, cells, dwell limits and versions. Evaluation of all types remains integration coverage. |
| 42-46 | `disabled_rules_remain_disabled_after_restart` | Save empty grid rules and restore them with unchanged camera associations, grids, empty cells and versions in another process. No-event detection is covered separately by existing detector tests 42-59 and 42-63. |
| 42-74 | `restarted_watcher_uses_restored_configuration` | Still specified, not executable coverage: the actual watcher's all-type evaluation depends on #283 and #286. This is broader integration coverage, not an additional implementation dependency of #280/FR-107. |

Existing #103 process restore and #172 saved-rule regressions are preserved.
The #172 test requiring an automatically saved default and its unused fixture
are superseded by W-T 42-47, following #280 and ADR 0016.
FR-107 uses the target issue's requirement text; the repository requirements
file does not yet contain FR-107. Storage and versions follow accepted ADR 0016.
