# Camera status files

Used by W-T 42-123 to 42-125 (#324, test issues #345 and #368). Each entry is the body
of a fictional `<STATUS_DIR>/<camera_id>.json` as capture writes it. The tests
add `camera_id` and an `updated_at` relative to the time of the test, so a
file can be fresh (just written) or stale (over 15 s old).

| Entry | Meaning |
|---|---|
| `connected` | The camera answered its subscription at `since` |
| `refused` | The camera answered with HTTP 401 at `since` |
| `stopped` | Capture was stopped cleanly at `since` and no longer refreshes the file |
