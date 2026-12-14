# CT2 #279: contract-first TDD

**Test delivery ready for review:** 29 xfail; zero skips.
First red stage: 29 contract failures and 0 behaviour failures.
The user clarified that tests define the agreed interfaces and implementation
comes afterwards. Missing production code therefore produces intentional red
assertions, rather than blocking the test delivery.

Contract: [ADR 0016](https://gitlab.liu.se/tddc88-2026/company1/-/blob/16ed9b11c809c4fe141cdf672b077aeeff13429c/docs/decisions/0016-rule-configurations-per-camera-and-type.md), explicitly adopted by the user.
ADR 0016 is Accepted on the current main. CT2 chose the modules
`company1.derivation.configured_forbidden_zone` and
`company1.derivation.configured_long_dwell`, with the ADR-named functions.
Exact pending CT1 error-envelope/missing-GET/repeated-DELETE/unknown-type status
choices are not invented; core saves/reads/deletes and invalid HTTP 422 are tested.

| W-T | Function | Normal run | Contract red | Behaviour red |
|---|---|---|---:|---:|
| 42-40 | `test_42_40_saving_one_rule_preserves_other_rules` | 1 xfail | 1 | 0 |
| 42-41 | `test_42_41_grids_are_independent_and_may_overlap` | 1 xfail | 1 | 0 |
| 42-42 | `test_42_42_empty_grid_selections_are_saved_disabled` | 2 xfail | 2 | 0 |
| 42-43 | `test_42_43_invalid_rule_save_preserves_previous` | 11 xfail | 11 | 0 |
| 42-44 | `test_42_44_dwell_max_seconds_boundaries_are_validated` | 3 xfail | 3 | 0 |
| 42-73 | `test_42_73_invalid_save_names_the_invalid_input` | 11 xfail | 11 | 0 |

The real store is isolated in a fixture. The test body asserts the ADR method signatures before calling the methods needed by this issue and checking files, versions and events. Save/event tests do not require the deletion contract. Signature binding failures become the explicit RuleContractNotImplemented assertion, without hiding unrelated call-time TypeError. HTTP tests make real TestClient requests; missing declared PUT routes return actual HTTP 404 and raise that same contract assertion. Detector tests resolve the chosen production modules on invocation and assert their presence before calling the real function. No detector algorithm or fake success result is supplied by a test adapter. Broken imports inside an existing module, absent dependencies, KeyError and other unexpected runtime failures are not accepted by the AssertionError-only xfail markers.

Strict xfail is temporary during test-first delivery. The implementation issue removes its own xfail markers in its first commit, then implements the declared contract and behaviours until the tests pass. A contract-red result verifies the interface expectation and current absence; downstream algorithm assertions are specified but have not yet been reached. This distinction does not require waiting for implementation to review or merge the tests.

```sh
python -m pytest tests/python --issue 279 --collect-only -q
python -m pytest tests/python --issue 279 --runxfail -ra
python -m pytest tests/python --issue 279 -ra
```

The normal run passes or reports strict xfail. `--runxfail` deliberately exits
nonzero and exposes the expected contract/behaviour assertion failures, with
no collection errors or skips. Inputs live in issue-scoped samples_data files;
expected values are independent of production code. Writes use temporary paths.
The #282 loader case requires the isolated test database after its producer
and store contracts exist; it writes real dispatcher output to test JSONL and
calls the real loader. Watcher publication is tested separately in #278.

Production code, dependencies, CI and requirements are unchanged. Existing
Sprint 1 regressions remain for migration by their implementation issues.

Both API fixture cameras (1 and 2) are explicitly listed in CAMERA_CONFIG. This follows the accepted ADR: every rule route returns 404 for an unconfigured camera, so valid-save tests must register their fictional cameras.

Latest sync verification on main 16ed9b1: baseline 478 passed, 140 xfailed; combined 481 passed, 208 xfailed. Both have the same existing CT3 W-T 41-262 warning failure, no skips, and 4 replay tests deselected. Targeted save/event checks were rerun after limiting their contract assertions to save/get. ADR 0016 is now Accepted; expected values are unchanged.
