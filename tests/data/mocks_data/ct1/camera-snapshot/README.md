# Tests for #173

Target: [#173](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/173). Test issue: [#195](https://gitlab.liu.se/tddc88-2026/company1/-/work_items/195). Branch: `195-test-camera-snapshot`, based on `origin/main` commit `9bbf9c6`.

Requirements: IF-005; FR-020 (#68), endpoint/storage contract in #173. No matching detailed requirement in docs/requirements; work from issue wording.

All supplied event payloads and generated media are fictional. Tests extend existing component files. Missing-feature assertions have the target issue marker and a strict, assertion-only `xfail`; existing passing regressions stay active. Uncaught setup/process/database exceptions are not covered by the `xfail` marker.

| W-T ID | Function (planned entries explicitly marked below) | Folder/level | Recorded result | Assertion/scope |
|---|---|---|---|---|
| 41-297 | `test_41_297_snapshot_get_stored_or_missing` | L2 api | xfail | Serve a stored JPEG without a video buffer; distinguish absent still and unknown camera (three cases). |
| 41-298 | `test_41_298_snapshot_post_replaces_stored_image` | L2 api | xfail | Extract the newest buffered segment; replace one stored JPEG and return/serve the new bytes. |
| 41-299 | `test_41_299_snapshot_post_rejects_unavailable_input` | L2 api | xfail | Reject unknown camera and empty/stale video, preserve the previous JPEG and match health/video errors (three cases). |
| 41-300 | `test_41_300_snapshot_cache_revalidation` | L2 api | xfail | Return no-cache, ETag and Last-Modified; a request with the old ETag after replacement receives the new image. |
| 41-301 | `test_41_301_snapshot_storage_is_atomic` | L2 api | xfail | Use the default snapshot directory; retain the previous JPEG when extraction produces partial output then fails (two cases). |
| 41-302 | `test_41_302_snapshot_cors_allows_post` | L2 api | xfail | Allow POST preflight and GET from the configured UI origin. |
| 41-303 | `test_41_303_snapshot_survives_clip_cleanup` | L2 api/video | xfail | Keep snapshots in a separate directory when files in the clips directory are removed. Does not exercise a cleanup service. |
| 41-304 | `test_41_304_snapshot_extracts_newest_segment` | L3 video | xfail | Use real FFmpeg and the public API with two synthetic segments; independently decode the returned JPEG and verify the newest green frame. |

## Contract boundaries and pending confirmations

The issue explicitly defines `<SNAPSHOT_DIR>/<camera_id>.jpg`, its default, routes, media type, cache headers, freshness errors and storage separation. There is no matching detailed local requirement beyond the referenced FR-020/IF-005 context; expected results come from #173. This package does not assert Configuration UI/grid compliance.

Level 2 tests mock the existing standard-library `subprocess.run` boundary for FFmpeg; no new application function signature is invented. If CT1 uses another process wrapper, adapt the mock boundary with the tester while retaining the endpoint/storage assertions. Level 3 W-T 41-304 uses real FFmpeg and independently decodes the response. Current failures occur at missing routes, so downstream extraction/atomic-write assertions have not yet executed against an implemented endpoint.

W-T 41-301 covers default storage and preservation after extraction fails with partial output; it does not prove crash durability or concurrent-reader atomicity. W-T 41-303 checks directory isolation only: no clip cleanup service exists to invoke. Once one exists, its interaction needs a service-level check. The red/green JPEG and H.264 MPEG-TS fixtures are generated solid colors at 64×48, with no camera recording, credentials or network access.

No owner confirmation is inferred from preparing fixtures or writing tests. Use the target issue above to link subsequent contract decisions. A complete file → API → browser test is separate blocked coverage until the publication, withdrawal-delivery and UI presentation/grouping contracts permit definite assertions.

## Reproduce locally

Use the repository's existing test environment, PostgreSQL service and FFmpeg/ffprobe; do not install another toolchain. From this worktree, with the existing Python environment active:

```bash
PYTHONPATH=src/main/python python -m pytest tests/python --issue 173 --runxfail --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --issue 173 --require-services --require-video
PYTHONPATH=src/main/python python -m pytest tests/python --require-services --require-video
python -m ruff check src/main/python tests/python
python -m ruff format --check src/main/python tests/python
git diff --check
```

On 2026-10-08, the unwaived target run recorded **13 failed, 0 passed**, with no setup errors. The ordinary target run recorded **0 passed, 13 xfailed**. The full Python suite recorded **226 passed, 47 xfailed, four replay checks deselected**, with ten existing BasicAuth deprecation warnings and no skips/errors. Replay requires the separate `--run-replay` run and is not verified here. Ruff and whitespace checks pass. These are TDD results, not acceptance of the unimplemented feature.

Local ignored evidence: `reports/173-unwaived.log`, `reports/173-unwaived.xml`, `reports/python-suite.log`, `reports/python-junit.xml`. Per-test results are in `docs/test-report/01-test-report.md`.
