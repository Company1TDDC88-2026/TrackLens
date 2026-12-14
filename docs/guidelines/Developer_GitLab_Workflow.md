## Developer Guide – GitLab Workflow

### Author: Isak Kälvegren
### Version: 1.0

**Purpose:** This guide describes the standard workflow for taking an Issue from the GitLab Issue Board, developing the Issue, and creating and merging a Merge Request once the pipeline is green.

If you develop with an AI agent, also read **ai-workflow.md**. The agent follows `AGENTS.md`, which contains the same rules as this guide.

### Workflow at a glance

```text
Issue Board: pick an Issue labelled "Ready for dev"
    ↓
Assign yourself, change the label → In progress
    ↓
Create Issue branch from main
    ↓
First commit: remove xfail from the Issue's tests
    ↓
Develop + commit + run the affected tests
    ↓
Update docs and changelog.md
    ↓
Merge main into the branch, push
    ↓
Create Merge Request (not draft, Closes #<n>)
    ↓
Green pipeline
    ↓
Merge it yourself
```

## 1. Navigate to the Issue Board

The Issue Board is where you can see the current state of all Issues.
In GitLab:
- Open the project.
- In the left-hand menu, select **Plan**.
- Select **Issue boards**.

## 2. Choose and assign an Issue

The project works test-first (see the Test Plan, "Overall Workflow"):

| Label | Meaning |
|---|---|
| **Test needed** (red) | The testers have not written the tests yet. Do not start. |
| **Ready for dev** (yellow) | The tests exist and their W-T IDs are in the Issue description. You may start. |
| **In progress** (blue) | Someone is working on it. Do not take it. |

1. Choose an Issue labelled **Ready for dev** that is not assigned to anyone.
2. Open the Issue and find **Assignees** in the right-hand sidebar.
3. Select **Assign yourself**.
4. Change the label to **In progress**, on the board or in the sidebar.
5. Read the requirements in `docs/system-specification/` that the Issue refers to. Together with the Issue, they define what you must build. If the Issue and a requirement disagree, ask before you start.

## 3. Create a new branch from main

**Do not develop directly on main.** `main` is protected, and every Issue is developed on its own branch.

### Step 1 – Get the latest main

```bash
git switch main
git pull origin main
```

### Step 2 – Create the Issue branch

**Branch name = Issue number + short description.**

```bash
git switch -c 101-login
git status          # confirm that you are on the new branch
```

Examples:
- `101-login`
- `102-user-profile`
- `203-fix-login-error`

The Issue number at the start matters: on branches named `<issue#>-...` the pipeline job `python-issue-test` runs the Issue's tests.

## 4. Develop the Issue

### First commit: remove xfail

The testers have already written the Issue's tests and marked them `xfail`. In the **first commit** on the branch:

- Remove `@pytest.mark.xfail(...)` from the tests marked `@pytest.mark.issue(<n>)` with your Issue number.
- Set those tests' Status to `xpassed` in `docs/test-report/01-test-report.md` (in the same MR).

Never remove `xfail` from another Issue's tests, and never change a test to make it pass. If you think a test is wrong, talk to the testers.

### Commits

- Short, imperative, and referencing the Issue: `Add token refresh to metadata capture (#42)`.
- One subject per commit. Do not mix in unrelated changes.
- Add files by name (`git add <file>`) rather than `git add .`, so that local files (`.env`, `.claude/settings.local.json`, reports) are not committed by mistake.
- Never commit tokens, passwords or `.env` files.

### Tests

- Every change that affects behaviour needs new or updated tests in `tests/`.
- Run the tests that cover your change, for example:

  ```bash
  python -m pytest tests/python --issue 101
  python -m ruff check src/main/python tests/python
  python -m ruff format --check src/main/python tests/python
  ```

- You do not need to run the whole suite locally: the pipeline runs every test on the MR. Setup and the database, API and UI tests are described in `tests/README.md`.

### Documentation

- When behaviour, setup or interfaces change, update the matching file in `docs/`.
- Add one line under `## Unreleased` (Added / Changed / Fixed) in `changelog.md`, at the end of that subsection, with the Issue number. Do not edit other lines.
- Do not edit `docs/system-specification/` unless the Issue asks for it.

### Shared files

Ask the owner (see `.gitlab/CODEOWNERS`) before you change shared configuration: `.gitlab-ci.yml`, `scripts/test.yml`, `Dockerfile`, `docker-compose.yml`, database migrations, dependency files, `AGENTS.md` and `CLAUDE.md`.

### Push

```bash
git push -u origin 101-login     # first push
git push                         # later pushes
```

A push to a branch without an MR starts no pipeline. The pipeline starts when the MR exists.

## 5. Make sure the Issue is ready

Before creating the Merge Request:
- The Issue's acceptance criteria and related requirements are met.
- The Issue's tests pass without `xfail`, and you ran the tests that cover your change.
- Docs and `changelog.md` are updated.
- The branch is up to date with `main`:

  ```bash
  git fetch origin
  git merge origin/main
  # resolve any conflicts, run the tests again, then:
  git push
  ```

- You know how the functionality should be tested.

## 6. Create the Merge Request

Go to:

**Code → Merge requests → New merge request**

### 1. Select the correct branches

Source: `101-login` → Target: `main`

### 2. Remove "Mark as draft"

If the work is ready to be tested by the pipeline and merged, remove Draft status.

### 3. Merge Request title

The title should describe the functionality, for example:
- Add login functionality
- Fix crash when the camera token expires

### 4. Merge Request description

The **default** template (`.gitlab/merge_request_templates/default.md`) is filled in automatically. Fill in every section:

| Section | What to write |
|---|---|
| **Description** | What was changed and why. |
| **Related Issue** | `Closes #101`. This connects the MR to the Issue and closes the Issue when the MR is merged. |
| **Type of Change** | Tick the matching boxes. |
| **Testing** | Which tests you ran and their result, and concrete steps so that a tester can test the change independently. |
| **Checklist** | Tick each item that is true. |
| **Reviewer Notes** | Anything a reader of the MR should look at extra carefully. |

Example **Testing** section:

```md
Ran `python -m pytest tests/python --issue 101`: 4 passed.

1. Open the login page.
2. Enter a valid email and password and click Login.
3. Verify that the dashboard opens.
4. Enter an invalid password and verify that an error is shown.
```

### 5. Approval and merge

At present, nobody approves Merge Requests manually. The tests and the pipeline are the approval: the testers' tests for the Issue are part of the pipeline, so a green pipeline shows that the change does what the Issue asks for.

- When the whole pipeline is green, **you merge the MR yourself**.
- GitLab blocks the merge while the pipeline is failing.
- Do **not** select approvers or reviewers. The Approver and Reviewer fields can be ignored.
- If you want someone to look at the change before you merge, ask them in the MR. Wait for their answer before merging.

### 6. Final Merge Request checklist

#### Branch
- I am merging from the Issue branch into `main`.
- `main` is merged into the branch and the conflicts are resolved.

#### Draft
- Mark as draft is disabled.

#### Issue
- The description contains `Closes #<n>`.
- The Issue is labelled **In progress**.

#### Description
- I explained what changed.
- I explained which tests I ran and how to test the change.

#### Merge
- The whole pipeline is green.
- I merge the MR myself.

## 7. What happens after the Merge Request is created?

```text
Merge Request
    ↓
CI/CD: Level 1–2 on every push, Level 1–3 on MRs to main
    ↓
Green pipeline = approved
    ↓
The developer merges
    ↓
main (Issue closed through "Closes #<n>")
```

## 8. Merge Request rejected by pipeline or tester

A Merge Request may be rejected if the implementation does not meet the project's quality requirements. Rejection is a normal part of the development process.

### General rule

A rejected MR must never be merged into `main`.

1. Read the feedback from the pipeline or tester.
2. Fix it on the **same branch**.
3. Commit and push. The existing MR updates automatically, and the pipeline runs again.
4. Repeat until the pipeline is green and the feedback is addressed.

Do **not** create a new branch or MR unless explicitly asked to.

```bash
git switch <existing-branch>
# make changes
git add <changed files>
git commit -m "Fix validation of empty password (#101)"
git push
```

---

### Scenario 1: Pipeline failure

The pipeline failed because of build errors, failed tests, lint or format errors, or other automated checks.

If you use an AI agent, follow **ai-workflow.md** step **7 — Green pipeline, then review**.

**Action:**

- Open the failed job in the MR and read its log.
- Fix the problem on the branch. Do not change or remove a test to make it pass.
- Commit and push the corrections.
- Verify that the pipeline becomes green.

The MR must not be merged until all required pipeline stages pass.

---

### Scenario 2: Tester rejects the change

The implementation works technically but does not satisfy the expected functionality, for example a requirement implemented incorrectly, a behaviour that differs from the Issue, or unhandled edge cases.

**Action:**

- Read the tester's feedback.
- Correct the implementation.
- Push updates to the same branch.
- Ask the tester to test again.

---

### Scenario 3: Comments on the change

Someone comments on the MR that the change does not meet project standards, for example unclear structure, missing documentation, performance concerns, or a violation of the architecture (`docs/architecture/`).

**Action:**

- Address the comments and resolve each thread.
- Push corrections.
- Merge only when the comments are resolved and the pipeline is green.

## 9. Summary

1. Open the Issue Board.
2. Choose an Issue labelled **Ready for dev**.
3. Assign yourself and change the label to **In progress**.
4. Read the related requirements.
5. Update local `main` and create the Issue branch.
6. First commit: remove `xfail` from the Issue's tests.
7. Develop, commit and run the affected tests.
8. Update docs and `changelog.md`.
9. Merge `main` into the branch and push.
10. Create the Merge Request: Issue branch → `main`, not draft.
11. Fill in the template, including `Closes #<n>` and how to test.
12. Fix failures and feedback on the same branch.
13. When the whole pipeline is green, merge the MR yourself.

### Golden rule

**Issue = what needs to be done.
Branch = the Issue you are implementing.
Merge Request = how your changes are approved and merged.
Labels = where the Issue is in the workflow.**
