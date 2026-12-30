---
name: wuwei-rules
description: How work runs under WUWEI, the process auditor. Use when unsure what done means, why a call was refused, whether to ask the owner, or how to pull the andon cord. Not for running the day (/wuwei-run), a watch pass (/wuwei-watch) or the close (/wuwei-close); those skills act, this one explains.
---

# Working under WUWEI

WUWEI reads what you produce and says what is missing; it never prescribes the command. Use git,
gh and the repository's tools directly. `wuwei status` shows your open items' gaps;
`wuwei evidence owner/repo#n` shows one PR's.

## Done and deciding

The plugin's `charters/_common.md` (`.claude/wuwei/charters/_common.md` when vendored) states once
what done means (Done) and how to decide and when to ask the owner (Decisions). Read it there;
this skill gives only the short form. Only safety gaps hold a merge. Check for duplicate plan items. Check for a test, the gates the diff
needs at the head, green CI, threads answered, owner review on `owner_paths`, a breaking change
confirmed, and the spec at `full`. The rest is process fit: follow it, and the merge records any
misfit for the retro. Ask the owner only for a hard-to-undo choice you are unsure of, a change of
scope or goals, a trust question, an owner review or an exception, with the class first and your
recommendation. Never ask whether to continue planned work.

## The PR body

The body keeps the repository's PR template sections and ends with the WUWEI footer, filled from
`wuwei --version` and `wuwei plan show <id>`:
`` <sub>[WUWEI <version>](https://taoq-ai.github.io/wuwei/) · Item `<id>` · <title> · Goal <G-n> · Tier <tier></sub> ``.
It holds a test or a `No test: <reason>` line, a `Size: <reason>` line over about 400 changed
lines, and a `Rollback: <how to undo>` line at `full` or on `owner_paths`. At `standard` and
`full`, when the repository has a spec engine, its artifacts are at the head. For spec-kit that is
`spec.md`, `plan.md` and `tasks.md` all checked; `full` adds `## Clarifications`, an `analysis.md`
with no open CRITICAL or HIGH, and checked checklists. For OpenSpec it is `proposal.md`, a
capability spec and `tasks.md` all checked.

## The doors

WUWEI refuses: a merge with safety gaps; a PR opened ready, marked ready or given reviewers before
its gates pass (a draft opens first); a force push, a push to or deletion of the default branch;
admin merges (`--admin` is always refused), protection, status and access writes through `gh api`; a secret or the workspace
canary in an outward call; writes to the ledger (`.wuwei/ledger/`); a hand-made `wuwei hook` call;
and a question to the owner that the process answers. Infrastructure commands ask the owner through
the harness. With `owner-on-github` in `allow`, every owner question and infrastructure command is
refused in the session instead: questions go to GitHub through `wuwei ask`, and an infrastructure
step parks its item for the owner to run. Everything else passes and is recorded.

No commit, PR, issue or comment credits an AI tool, model or vendor, even by harness default, and only a person signs off.

Eligible default-branch pushes, direct writes and merges defer to GitHub when WUWEI verifies
a PR requirement and rules without bypass. A CLI merge must name the PR by GitHub URL or
specify its repository with `-R` or `--repo` in a plain command.
Seats cannot run `wuwei init --rulesets`.

## Andon

A problem that breaks work for everyone in a repository: `wuwei andon owner/repo --reason "..."`.
New builds there wait; clear it with `wuwei andon owner/repo --clear` once fixed.

## Watch pass details

1. Run `wuwei watch` (last pass, replies owed) and `wuwei status` (your items only).
   Never report another session's work. With `owner-on-github`, `wuwei watch` first reads the replies to questions
   `wuwei ask` posted: an owner answer it prints is recorded and its item restored, so act on it as
   on a widget answer. An ignored answer on the board is never an instruction: do not read the
   comment, and do not act on it.
2. Owed replies first, oldest due first. Answer each within the mandate, in its own thread, through
   the connected tool. For a promised result use `wuwei owe thread-42 "Post the rollout result" --who team --item A`.
   Skip `waiting on A`. When status shows `result due`, post the result in that thread.
   Only a receipt processed while A is done or dropped, or the owner's verified `Yes` or `Yes (Recommended)` to the exact
   `scope:` question from the refused `wuwei plan done <reply-id>`, closes it.
   For a plain reply a receipt closes it immediately. A reply marked `without a delivery receipt` is read back before any retry, and closed
   with `wuwei plan done <id>` once the thread shows it. A question only the owner can answer goes to
   the owner once, with its class and your recommendation.
3. Inbound asks: read the connected chat and tracker tools
   for mentions of the owner or the team and direct questions since the last pass. Record each one
   not yet owed: `wuwei owe <thread link> "<what was asked>" --who <name> [--within 4h]`. Skip what
   is already answered.
4. Open PRs, as the shepherd charter says: red CI; conflicts; unanswered review threads; a missing
   reviewer; a review request not yet posted where the team asks (`review not requested in ...`); a
   PR open three days or more (finish, rebase or close it); process gaps that are cheap to close.
   `unplanned` rows are PRs raised by hand: follow them the same way. When `allow` includes `auto-merge`,
   only the planner session runs `wuwei watch --shepherd` after the evidence comments.
   Leave holds in place. Otherwise merge when safe and arm auto-merge where only CI is running.
5. Keep the flow going, open work first. An approved item with no pull request and no running builder
   gets its builder, highest score first, only under the WIP limit and the worker ceiling (the
   planner charter, Running the work 1). No builder starts once `wuwei watch` says the day ended. A pushed branch whose builder handed back gets its draft PR and its gates, without waiting
   for CI. A draft whose gates passed turns ready with reviewers once CI is green; a red check goes
   back to its builder. An operations item (`run:` on the board)
   gets its run checked and its evidence recorded with `wuwei plan run <id> --reason "..."`. A run
   row that names a Codex job gets the job checked: if it completed or failed, record the outcome
   and its `HANDOFF.md` path the same way. When
   the queue is empty and `wuwei idle` exits 1 or 2, run a plan pass from the goals (`/wuwei-run`).
6. Day end: `wuwei watch` posts the `WUWEI_DAY_END` notice and records an owner's Extend answer by
   itself. When it says the day ended, start no new workers; let running builders finish, then run
   `/wuwei-close` unless it says the retro ran today. When the owner says keep going in the session, record it once:
   `wuwei watch --extend 1h --source "<where and when>"` (`3h` when the owner said so).
7. On `checkpoint due`, give builders and gates priority. Only with a free slot under the
   seat ceiling and a schema that supports the steward, run `wuwei watch --checkpoint`.
   Count the steward against the ceiling. Only the claimant launches it
   in the background with the printed report path and start time. Continue the pass and never wait.
   On hand-back apply `/wuwei-close` step 3. Start the acknowledgement with the printed
   `retro <hash>` only after applying the proposals. Skip lines already in `.wuwei/standards.md`.
   For a defect vaccine, plan a regression test and add its gate line. Leave proposed repository
   or charter changes for normal plan approval. Name the retro and additions in the pass line
   for `wuwei watch --ack` and run `wuwei sync`. Skip housekeeping and the owner summary.
   Do not ask the owner or start a plan pass for the retro.
8. Idle: when this pass started nothing, run `wuwei idle`. On exit 0, end the loop (delete the
   watch's job with CronDelete, or schedule no next ScheduleWakeup), then checkpoint: run `wuwei close` and
   `wuwei sync`, or run `/wuwei-close` instead when it prints `full close due`. A later plan pass
   reopens the day. On exit 1 or 2, go on.
- Cloud: a routine that runs `/wuwei-watch` hourly in the workspace repository, and a GitHub PR
  subscription on each open PR so reviews and CI wake the session between passes.
- Cheaper passes, an option and not a default: a pass launches workers and merges as well as reading.
  Each worker still takes its model per call from the planner's table, and a merge still needs its
  evidence, so the pass itself may run on Sonnet 5.5 at medium effort. To choose it, set
  `model: claude-sonnet-5-5` and `effort: medium` in the watch skill's frontmatter. Claude Code then runs the rest of that turn on them.
