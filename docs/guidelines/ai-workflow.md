# Working with an AI agent

### Author: Kasper Andréasson
### Version: 0.1

How we use AI coding agents in this project: what to install, how to connect it
to GitLab, and how a normal work session runs from issue to merge.

Applies to everyone writing code.

## Part 1 — Getting started

### 1 Install the agent in VS Code


**Claude Code (Anthropic)**
1. In VS Code, open the Extensions view (`Ctrl+Shift+X` / `Cmd+Shift+X`).
2. Search for "Claude Code" and install it. Check the publisher is **Anthropic**
3. Open the panel and sign in with your account.

**Codex (OpenAI)**
1. Extensions view → search "Codex" → install the official OpenAI extension.
2. Sign in with your account.

### 2 Connect the agent to GitLab

1. Install glab on your computer (https://gitlab.com/gitlab-org/cli/#installation exactly how varies for mac/windows/linux).
2. Create a Personal Access Token in gitlab: User settings →  Access → Personal access tokens
   → Generate a token either legacy or fine-grained token, check scopes `api` and `write_repository`.
3. Run: glab auth login --hostname gitlab.liu.se
   Paste the token when prompted, accept the defaults.
4. Check: glab auth status, then glab issue list

If u struggle with this u can probably ask your AI to help u out step by step or someone who has done this.

## Part 2 — A normal work session

### Step 1 — Start a fresh chat and take an issue

Start a **new chat for each issue**. Context from an unrelated task makes the
agent drift and re-use assumptions that no longer hold.

Ask the agent to read the issue and assign you to it in GitLab. If the agent
cannot reach GitLab, assign yourself in the browser and paste the issue text
into the chat.

Before starting, check nobody else is on it. An issue already assigned or marked
*In Progress* is not yours to take.

### Step 2 — Sync and branch out

Do this before you start working.

1. Pull the latest version of the branch you intend to work on.
2. Branch out from this target branch.
3. Confirm you are on it (`git status`) before you let the agent touch anything.

### Step 3 — Plan before any code is written

Ask the agent to confirm it can see the issue, then plan **in chat, with editing
off** (Claude Code plan mode, Cursor Ask/Plan mode). Nothing may be created or
edited during this step.


### Step 4 — Approve the plan, then let it work

When the plan is right, tell it to execute. It will ask permission for file
edits and terminal commands.

Read each request before accepting. Approving edits outside the issue's scope,
or in another team's folder, is how conflicts and duplicate code get in. Do not
turn off approvals to save time.

Note that this step and the previous one is sort of manual, you will have to do your
best to understand the issue and the agent's plan.

### Step 5 — Steer while it works

Longer tasks need input along the way: When the agent asks, decide, or check the issue
and the requirements and come back to it. Do not answer "yes, whatever" to keep
it moving.

If it goes in the wrong direction, stop it and re-plan. Letting a bad direction
run and fixing it afterwards costs more than restarting.

### Step 6 — Review before you commit

The issue is not always done when the agent says it is done. Check yourself: 
ask it to list what it has changed, whats new etc and make sure that the actual 
issue is solved before you commit and push.

The agent can write the commit message, but read it first. You are the author of
this code and you answer for it in review.

Return to **Developer_GitLab_Workflow.md** and follow up where you left off.


### Step 7 — Green pipeline, then review

If the pipeline fails, paste the failing job log into the same chat and fix it
with the agent. Then push again; the pipeline re-runs.

This is more or less how working with an agent will happen, the exact formalia such as branch-naming,documentation,testing,commits etc... will be specified later and also be written in `AGENTS.md`´
so we dont really need to do that much manually.

## What is in `AGENTS.md` and what is your job

`AGENTS.md` is the rules file the agent reads automatically by itself: search before writing,
extend before creating, no speculative code, delete what you replace, ask before
migrations and shared config, doc rules, test commands. Essentially the workflow for the agent. You do not need to retype any of that in the chat.

But agents do not always follow their instructions, and an agent asked to check
its own work will usually say it is fine. Which means you will have to review manually and check what the agent is producing.

