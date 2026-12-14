# Event-store input

`event.json` is the representative event from the existing #110 loader tests.
The helper preserves the original per-test IDs, timestamps and explicit overrides.
These fixtures verify loading/progress/deduplication contracts, not the ten-minute
capacity requirement by themselves.
