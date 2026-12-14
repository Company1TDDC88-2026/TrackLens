# #278 snapshot test package (test issue #303)

All camera, track and record data are fictional. No real camera recording,
network, database, staging cutover or production directory is used. Tests run
the existing `python -m company1.derivation.watch --once` in separate processes,
with explicit temporary CAMERA_CONFIG, RECORDS_DIR, DERIVED_DIR, RULES_DIR and
RAW_DIR. The saved rule uses the existing ConfigurationStore public interface.
Expected event content is supplied independently of detector/event-id helpers;
event ids and config versions are checked for stability, not exact encoding.
Each fixture record has a canonical fictional 16-hex record id and raw-store
reference. Before running the CLI rounds, the fixture calls the real existing
detector with the saved rule and compares its event projection with the
independent expected data. A mismatch raises RuntimeError outside the
assertion-only xfail scope, so invalid input cannot masquerade as missing
snapshot behavior. Each new test function carries its own issue(278) marker.

Sources: target #278 and data model 01 sections 9.4/9.8.

## Executable behavior

| W-T | Test | Coverage |
| --- | --- | --- |
| 42-36 | `test_42_36_publishes_complete_rule_snapshot` | Three receipt rounds (including same-hour append and hour rotation), new watcher processes with unchanged rule, no-input restart, redelivery, complete cumulative event sets and stable identities. |
| 42-39 | `test_42_39_snapshot_writer_does_not_write_hourly_files` | Fresh output directory, real CLI receipt across two hours, no new legacy hourly files and required snapshot publication. |

| 42-37 | `test_42_37_snapshot_replacement_is_atomic` | A reader at the exact replace of the snapshot sees the complete old file before it and the complete new file after it. |
| 42-38 | `test_42_38_failed_publication_preserves_snapshot` | An `OSError` at each of the four points before the replace keeps the snapshot bytes and the checkpoint and leaves no `.tmp`; a restart publishes both events once. |
| 42-76 | `test_42_76_snapshot_publication_flushes_and_syncs_in_order` | Write, flush, file fsync, replace, folder fsync, on the snapshot only. |
| 42-77 | `test_42_77_restart_after_publish_before_checkpoint_does_not_duplicate` | A crash after the replace and before the checkpoint, then a restart through the real CLI and a redelivery, leaves each event once and unchanged. |

`blocked-scenarios.json` gives the old and new event sets of the last four, by
zero-based index into `expected_results/ct2/issue-278-snapshots/events.json`.
Their inputs are records 0 and 1 from
`samples_data/ct2/issue-278-snapshots/cases.json`, with the same rule. The first
record goes through the real watcher to create the old snapshot. The file keeps
its name from when the watcher had no publication path.

Staging cutover, store clearing and backups are outside this package.
