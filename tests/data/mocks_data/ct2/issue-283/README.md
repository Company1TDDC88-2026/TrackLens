# CT2 #283: ADR 0016 test code

Current status (2026-11-02): **8 passed**, 4 named functions. The xfail
markers were removed when #283 was implemented.

Contract: [ADR 0016](https://gitlab.liu.se/tddc88-2026/company1/-/blob/f01c16e8ffc9cc84a0adc5c610c895998f9d67eb/docs/decisions/0016-rule-configurations-per-camera-and-type.md), explicitly selected by the user.
Its formal document status is still Proposed. The user-selected ADR supersedes
earlier conflicting assumptions; requirements and production code are not edited.

Inputs are the issue-scoped files under `tests/data/samples_data/ct2/`.
`scenarios.json` maps the cases, contracts, source files and observed results.
Expected values in `tests/data/expected_results/ct2/issue-283.json` are independent
of production functions. Version/id vectors use the documented SHA-256 recipes.
All data is fictional; writes use isolated temporary paths.

| W-T | Function | Observed cases |
|---|---|---|
| 42-55 | `test_42_55_completed_person_track_reaches_each_enabled_rule` | 1 passed |
| 42-56 | `test_42_56_incomplete_or_non_person_tracks_are_not_evaluated` | 3 passed |
| 42-57 | `test_42_57_receipt_uses_saved_configuration` | 1 passed |
| 42-58 | `test_42_58_disabled_and_other_camera_rules_are_not_evaluated` | 3 passed |

The dispatcher `company1.derivation.rules.evaluate_track` is exercised with a read-only saved-configuration stub. The stub supports the current one-argument lookup and the ADR per-type lookup, and implements no detection or enablement logic. Spies delegate to the real Wrong way detector. W-T 42-57 uses the real ConfigurationStore to verify receipt-time saved changes with Wrong way, including an unsaved edit and an older third track; it supports the existing and ADR store signatures without emulating storage. All eight #283 cases reach their behaviour checks.

Run from the repository with its Python 3.12 test environment:

```sh
python -m pytest tests/python --issue 283 --collect-only -q
python -m pytest tests/python --issue 283 --runxfail -ra
python -m pytest tests/python --issue 283 -ra
```

The #282 loader case needs the isolated test database and `--require-services`
after its producer/store prerequisites are available. Never count database skips
as integration success. No sleeps, physical cameras, fake detectors or production
adapters are used. Existing Sprint 1 regressions remain until implementation MRs
make the explicitly required requirement migrations.
