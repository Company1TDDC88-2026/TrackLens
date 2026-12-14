# AGENTS.md

Rules for AI coding agents (Claude Code, Codex, Cursor, ...) working in this
repository. Read this file fully before doing anything. The human developer is
responsible for all code you produce, so when in doubt: stop and ask.

Human-facing versions of these rules:
- `docs/guidelines/Developer_GitLab_Workflow.md`
- `docs/guidelines/ai-workflow.md`

## 1. Project

The system analyses **metadata** from an Axis camera, not the video itself.

```
Axis camera --WSS--> Metadata capture (WebSocket, token refresh)
                       ├─ frame.v1      (continuous)
                       └─ object_track  (on track end)
                             ↓
                     Raw store (replayable capture)
                             ↓
   Baselines ──────> Derive and score (events, features, anomalies)
   (per camera/hour)         ↓
                     Event store ──> Operator UI
Axis camera --RTSP--> Video stream ────────^  (never enters the pipeline)
```

- Video (RTSP) must never enter the metadata pipeline. Only metadata is stored and processed; the one exception is the Blocked camera view check, which decodes single frames from the video buffer in memory and keeps only numbers ([ADR 0024](docs/decisions/0024-visual-check-of-the-camera-view.md)).
- Architecture: `docs/architecture/` (`01-architecture-notebook.md`). If a change
  does not fit the architecture, stop and ask instead of working around it.
- Requirements: the system specification, `docs/system-specification/`.
  Together with the issue, this defines what the system must do.
  - Never invent requirements.
  - If the issue contradicts a requirement, or a requirement is missing or
    ambiguous, stop and ask the developer.
  - If `docs/system-specification/` has nothing relevant yet, work from the
    issue alone and say so in your plan.

## 2. Repository map and ownership

| Path | Contents |
|------|----------|
| `src/` | Application source code |
| `tests/` | Automated tests |
| `tests/python/level1/` … `level3/` | Python tests per pipeline level in `scripts/test.yml` |
| `tests/data/samples_data/` | Realistic example input |
| `tests/data/mocks_data/` | Mock responses for external systems (camera, DB, APIs) |
| `tests/data/simulations_data/` | Larger or unusual scenarios, load, event sequences |
| `tests/data/expected_results/` | Expected outputs to compare against |
| `docs/system-specification/` | System specification: requirements, user stories, constraints, interfaces |
| `docs/` (other) | architecture, decisions (ADRs), deployment, design, guidelines, testing |
| `scripts/` | Automation scripts, and `test.yml` (the test pipeline) |
| `.gitlab/` | CODEOWNERS, issue and MR templates |
| `.gitlab-ci.yml` | CI/CD pipeline |
| `changelog.md` | Changelog |

- Every folder has an owner in `.gitlab/CODEOWNERS`. Stay inside the scope of
  the issue you are working on. Do not edit files in another owner's area
  unless the issue requires it, and say so explicitly when it does.

## 3. Session workflow

For tester sessions, follow section 10 instead.

One chat = one issue. If the developer brings up an unrelated task, suggest a new chat.

1. **Take the issue.** Read it with `glab issue view <n>`. If it is already
   assigned to someone else or marked *In Progress*, stop and tell the developer.
   If GitLab is unreachable, ask the developer to paste the issue text.
   Then read the requirements in `docs/system-specification/` that the issue relates to.
2. **Sync and branch.**
   ```bash
   git switch main
   git pull origin main
   git switch -c <issue#>-<short-description>   # e.g. 101-login
   git status                                     # confirm the branch
   ```
3. **Plan before editing.** Explain what you will change, which files are
   affected, and which requirements the change addresses. Make no edits and run no write commands until the developer
   approves the plan.
4. **Execute** the approved plan. If the plan turns out to be wrong, stop and
   re-plan with the developer instead of improvising.
5. **Report.** When done, list every changed and new file, what the change
   does, and how it was verified (which tests you ran and their result).
   "Done" means the issue's acceptance criteria and the related requirements
   are met, not only that the code compiles.
6. **Check understanding.** Before asking to push, ask the developer 3 short
   questions about this change: what it does, why it was done this way, and
   how it was tested or what could break. Ask one at a time. If an answer is
   wrong or missing, explain the right answer briefly. This does not block
   the push.
7. **Commit, push, MR:** see sections 4 and 8.
8. **Pipeline failures:** read the failing job log (`glab ci view` /
   `glab ci trace`, or the log the developer pastes), fix on the same branch,
   and push again (after asking).

## 4. GitLab and git permissions

| Allowed without asking | Ask first | Never |
|---|---|---|
| Read issues, MRs, pipelines, job logs | `git push` | Merge an MR |
| `git fetch`, `git pull` | `glab mr create` / `glab mr update` | Commit or push to `main` |
| Create a branch | Assign issues or change labels | Force-push (`--force`) |
| `git add`, local `git commit` | Post comments on issues/MRs | Delete branches (local or remote) |
| `git status`, `git diff`, `git log` | Rebase or reset shared history | Commit secrets or `.env` files |

## 5. Code rules

- **Search before writing.** Look for existing functions, modules and
  utilities before adding new ones.
- **Extend before creating.** Prefer changing an existing file over adding a new one.
- **No speculative code.** Only implement what the issue asks for: no
  "might be useful later" functions, options or abstractions.
- **Delete what you replace.** No dead code, commented-out code or duplicate implementations.
- **Match the surrounding code:** naming, formatting, comment density, structure.
- **Ask before touching shared config**, even when the change looks small:
  - `.gitlab-ci.yml`, `scripts/test.yml`
  - `Dockerfile`, `docker-compose.yml`
  - database schemas and migrations
  - `.gitlab/CODEOWNERS`, `AGENTS.md`, `CLAUDE.md`
  - dependency files (adding or upgrading packages)

## 6. Documentation rules

- When behaviour, setup or interfaces change, update the matching file in `docs/`.
- Do not edit `docs/system-specification/` unless the issue explicitly asks for it.
  Requirements change through the team, not as a side effect of code.
- Add a line under `## Unreleased` (Added / Changed / Fixed) in `changelog.md`,
  at the end of that subsection. Never edit other lines.
- Significant technical decisions (choice of library, storage, protocol,
  data format) get an ADR in `docs/decisions/`: one file per decision stating
  context, decision and consequences. Suggest it; don't make the decision yourself.
- Test data must be fictional or anonymized. Never commit real camera
  recordings or production data.

### Test plan

See also "Version handling" in the test plan.

- Every MR that changes `docs/test-plan/` also raises its version by 0.1 in
  `docs/test-plan/00-index.md`. Do this yourself, without being asked, the
  first time you edit `docs/test-plan/` on a branch:
  - `version`: the version on `main` plus 0.1 (`git show
    origin/main:docs/test-plan/00-index.md`), e.g. 1.6 to 1.7.
  - `subtitle`: `"Version <version>"`. `date`: today (`YYYY-MM-DD`).
  - Later edits on the same branch keep that version and only set `date` to
    today. After updating the branch from `main`, the version is again
    `main` plus 0.1.
  - Never change `author`: it is fixed to the three test plan owners.
- After the merge, tag the merge commit `tespla-v<version>` (annotated, ask
  first). The tagger name becomes the Author in the PDF's revision history,
  so it must be exactly one of the test plan's `author` names: Erik
  Andreasson, Johan Hultgren or Hugo Waller. Check it with `git var
  GIT_COMMITTER_IDENT`. If it is anything else (an account name, an empty
  or machine name), ask the tester which of the three they are and tag with
  `GIT_COMMITTER_NAME="<name>" git tag -a ...`.

## 7. Testing

### Commands

> **TODO:** fill in once the tech stack is merged into `main`. Until then,
> **ask the developer** how to build and run tests. Do not guess or install
> new tooling.

```bash
# setup: python3.12 -m venv .venv && . .venv/bin/activate && python -m pip install -e '.[capture,test]'
# build / compile:   TODO
# unit tests:        python -m pytest tests/python/<level>/<component>/   (or: python -m pytest tests/python --issue <n>)
# lint:              python -m ruff check src/main/python tests/python && python -m ruff format --check src/main/python tests/python
# database tests:    docker compose up -d, then python -m pytest tests/python/level2/<api|store>/<file>.py
#                    (once: python -m pip install -e '.[capture,store,api,test]')
# UI tests (a page): cd tests/frontend && npx playwright test --project=mock level2/<file>.spec.js
```

### Rules

- Every change that affects behaviour needs new or updated tests in `tests/`.
- Before reporting the work as done, run **only the tests that cover what
  you changed**: their test file or folder, or `--issue <n>`. For the UI, run
  only the spec files of the page you changed.
- **Do not run the whole suite locally**: no bare `python -m pytest` and no
  full Playwright run. The GitLab pipeline runs every test on the MR.
- Start Docker/PostgreSQL only when the tests you run need the database
  (`tests/python/level2/api/`, `tests/python/level2/store/`). Without it those
  tests skip locally, which is fine. Install packages once, not before every run.
- Report which tests you ran and their result, honestly.
- Tester sessions (section 10) still run the full suite.
- Tests map to the pipeline levels in `scripts/test.yml`:
  - Level 1 (every MR push and push to main): unit, lint, compile
  - Level 2 (every MR push and push to main): contract checks, small
    integration; the mocked UI tests only when their `ui-paths` change
  - Level 3 (merge to main): integration, AI schema review
  - Level 4: manual human test
- Put test input under `tests/data/` in the matching folder, not inside test code.

## 8. Commits and merge requests

- **Commits:** short, imperative, and referencing the issue.
  Example: `Add token refresh to metadata capture (#42)`.
  Never commit unrelated changes in the same commit.
- **Merge request** (only after the developer approves the push):
  - Source: the issue branch. Target: `main`.
  - Use the template `.gitlab/merge_request_templates/default.md`.
  - Include `Closes #<n>`.
  - Not a draft, unless the developer asks for one.
  - Write concrete "how to test" steps, so a tester can test it independently.
  - Do not pick approvers. CODEOWNERS approval rules handle that.
- **Rejected MR** (pipeline, tester or reviewer): fix on the same branch and
  push to the same MR. Never open a new branch or MR for the fix unless asked.

## 9. Security

- Never commit tokens, passwords, API keys, kubeconfigs or `.env` files.
  Use `.env.example` with dummy values.
- `AI_API_KEY` and `GITLAB_TOKEN` exist only as masked GitLab CI variables.
  Never print them or write them to files.
- If you find a secret in the repo, stop and tell the developer.

## 10. Tester sessions

Use this workflow instead of section 3 when the developer says the session is
about writing tests for an issue (TDD: tests are written before the code).

1. **Read the target issue** (`glab issue view <n>`) and the requirements it
   relates to. If it is not labelled *Test needed*, stop and ask.
2. **Create the test issue** (ask first): title `Test: #<n> <issue title>`,
   description with `Relates to #<n>`, the planned W-T IDs and requirement
   codes. Assign it to the tester running the session and move it to
   *In progress* (ask first).
3. **Branch** from an up-to-date `main`: `<test-issue#>-test-<short-description>`.
4. **Plan** (plan mode): list each test with W-T ID, name, level folder and
   requirement. Wait for approval.
5. **Write the tests**
   - Folder: `tests/python/level<1-3>/<component>/`, in an existing file for
     that component if there is one.
   - W-T ID: `<week>-CT<core team>-<number>` (Week-CoreTeam-Test), e.g.
     `46-CT3-12`: the week the test is written, your core team, and the next
     free number for that week and core team. Existing IDs without a core
     team (e.g. `46-354`) stay as they are.
   - Name: `test_<week>_ct<core team>_<number>_<name>()`, e.g.
     `test_46_ct3_12_token_refresh()`.
   - Markers: `@pytest.mark.issue(<n>)` with the *target* issue number, and
     `@pytest.mark.xfail(reason="#<n> not implemented yet")`.
   - Test data in `tests/data/`, never inside test code.
   - Only edit `tests/` and the test report (step 7). Never write code in `src/`.
6. **Verify locally**
   - `python -m pytest tests/python --issue <n> --runxfail`: the new tests fail because
     the feature is missing, not because of a mistake in the test.
   - `python -m pytest`: the full suite is green (new tests show as xfail).
   - `ruff check` and `ruff format --check` pass.
7. **Add each test to the test report** `docs/test-report/01-test-report.md`:
   one row per test in the table of the test's week, with W-T ID, test
   function name (with a zero-width space after each `_`, as in the
   existing rows, so the PDF wraps it), target issue `#<n>`, requirement
   codes and Status `xfailed`. Do not list
   tests in the test plan, and do not add verification logs to the report:
   commands and results go in the MR description.
8. **Report, check understanding, commit, push, MR** as in sections 3, 4
   and 8. The MR closes the test issue (`Closes #<test-issue>`), not the
   target issue.
9. **After the merge** (ask first): add the W-T IDs to the target issue and
   change its label from *Test needed* to *Ready for dev*.

Developers: removing `xfail` for issue `<n>` is the first commit on the
issue branch. In the same MR, set those tests' Status to `xpassed` in
`docs/test-report/01-test-report.md`. Never remove `xfail` from another
issue's tests, and never change a test to make it pass.

The report's `xpassed` is not pytest's XPASS. It means the `xfail` marker
is removed and the test passes. A test that pytest reports as XPASS (still
marked `xfail` but passing) is never written as `xpassed`: remove the
marker in the issue's branch first. No agent writes `xpass` or `XPASS` in
the report.

## 11. Creating issues

Follow `docs/guidelines/GitLab_Issue_Creation_Guidelines.md` (title, template,
rules). Ask the developer before running `glab issue create`.

## 12. Admin UI: adding an event's settings

Several teams add events to `src/frontend/src/pages/Admin.jsx` (and the files
split from it) in parallel. Write so that merges stay trivial:

- Touch only your own event. Never edit, rename, reorder or reformat lines
  that belong to another event or to shared code, even if they look wrong.
  Tell the developer instead.
- Put your event's rule hook and settings component in its own file under
  `src/frontend/src/pages/admin/`, as `LongDwell.jsx`. Don't scatter helpers
  through other files.
- Your event's module also exports its state for the Event list (as
  `longDwellState`), and its rule hook has `deleteRule()` that answers `null`
  or the error message, so the rule states (#697) and Clear all rules (#671)
  include your event.
- Shared lists (`EVENTS` and the `INFO.Event` text in `admin/shared.jsx`, the
  unsaved-changes list in `chooseCamera`, and the `states` and `rulesOf` maps
  in `Admin.jsx`): add exactly one new line for your event, at the end, with
  a trailing comma (in `INFO.Event`: ending in `{" "}`). Never rewrite an
  existing line to fit yours in.
- Never add your event to a line that already lists other events (e.g. a
  `a ? x : b ? y : z` chain). If you would have to, stop and ask.
- Write comments about your event next to your own code. Don't edit shared
  comments that list events.
- No reformatting: the diff contains only lines your feature needs. Check
  with `git diff --stat` before committing.
- Before pushing, merge `origin/main` into the branch and resolve conflicts
  by keeping both sides' entries.
- A statistical detector (FR-084, #674): add one entry for it at the end of
  `DETECTORS` in `src/frontend/src/pages/StatisticsSettings.jsx`, keyed by
  its baseline `feature`, with `status: "Statistical <event label>"` so the
  baseline status names it. `Admin.jsx` chooses the feature with an event
  chain (`detector={eventType === "long_dwell" ? … }`): don't add to it, ask
  as above.
