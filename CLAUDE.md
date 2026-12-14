@AGENTS.md

# Claude Code specifics

All project rules are in `AGENTS.md` (imported above). Only Claude-specific notes go here.

- Use **plan mode** for step 3 of the session workflow (plan before editing).
  Leave plan mode only after the developer approves the plan.
- Never commit `.claude/settings.local.json` (personal permissions). The
  shared `.claude/settings.json` counts as shared config: ask before changing it.

## Raw-store operations (#154)

- Raw metadata is stored at `<RAW_DIR>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl`,
  with the exact camera-config host and the computer's UTC arrival hour.
  Camera timestamps do not select files; clock rollback keeps the latest file.
- Invalid JSON is retained under the host's `_unparseable` folder. Messages
  without a topic use `_other`. Do not rename or rewrite raw recordings.
- The watcher follows the configured host only. Its checkpoint records the
  host, filename and byte offset; old checkpoints require a verified migration.
  Follow [the migration procedure](docs/deployment/README.md#raw-store-layout-and-migration-154)
  or replay into a new output directory. Never guess the historical host.
