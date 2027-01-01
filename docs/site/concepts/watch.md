# Work in progress

Open work should keep moving without you nudging it: PRs with a red check or an unanswered review,
a question in a Slack thread, a stale branch. WUWEI does this with a watch pass and owed replies.

## The watch pass

`/wuwei-watch` checks the work you hold in this lane. Report only your items, never another session's.

In Claude Code, `wuwei watch --due` can flag a [checkpoint](the-day.md#checkpoints)
for the pass without waking `--wait` or spending the daily offer.

1. Owed replies, oldest due first, answered in their own thread.
2. New asks from the connected chat and tracker tools, recorded as owed replies.
3. Open PRs, as the shepherd charter says: CI, conflicts, threads, reviewers, stale branches, merges
   (or auto-merge while only CI runs).
4. One line recorded (`wuwei watch --ack` after `wuwei watch --due`). Nothing changed means nothing is said.

**Why:** a team that only moves when you ask is not autonomous. The watch is the habit of checking
on your own work, done on a clock instead of on your memory.

## Flow: finish before starting

Starting work feels like progress; finishing it is progress. Too many items open at once means
none of them closes, and too many seats at once slows every turn. So the planner works a Kanban
limit, as advice:

- **WIP limit, default 4.** An item is in progress while it has an open PR, a running builder or a
  running Codex job. A new item starts only while fewer than four are in progress across the
  workspace. Fix rounds, gates, shepherd work and merges on open PRs always come first.
- **Seat ceiling, default 8.** The planner aims for at most eight seats in a session.
- **You decide.** Ask for more and the planner tells you the cost once (slower turns, rate limits
  sooner, more notifications in the session), then does it. It records your number as a dated
  `WIP limit: <n>` or `Seat ceiling: <n>` line in `.wuwei/standards.md`, which holds until you
  change it. These limits are advisory.
- **The numbers learn.** At an automatic checkpoint or a manual close the steward measures peak live seats, peak items in
  progress, starts against merges per day, and tool-call duration by live seat count. It
  re-derives the WIP limit by Little's law (merges per day times PR lead time) and the ceiling
  from where tool calls slow down, and proposes a change with those numbers.

The session removes its clean, idle worktree and local branch when it makes or sees a merge,
if safe. It names what stays and why. At the latest, `/wuwei-close` checks every PR worktree
the session made, including unplanned PRs. It also removes clean parked or dropped worktrees,
stops its tasks and clears finished seats' scratch folders.
It reports cache size and names other processes once without killing them.

**Why:** a smaller batch in flight finishes sooner, and a limit you can see is one you can change.

## Who runs it

The harness or a scheduler runs the pass. There is no watch daemon.
Use `wuwei watch --due` for one check or `wuwei watch --wait` to wait for work.
[OpenCode](opencode.md) checks tool calls only. Run watch in the foreground.

In Codex, [use an outside timer](codex.md#schedule-a-watch-pass) to resume the planner.

| Where | How |
| --- | --- |
| Claude Code on your machine | `/loop 20m /wuwei-watch` in the session |
| Claude Code cloud | an hourly routine running `/wuwei-watch` in the workspace repository, and a GitHub PR subscription on each open PR so reviews and CI wake the session between passes |

Hooks fire only in a running session. In Claude Code and Codex the Stop hook
reminds the planner once about new actionable work, including owed replies.
A confirmed send closes the reply it answers. A watch session is a planner session once it runs a
plan pass or launches a seat for an item. Until then its Stop stays quiet (see [hooks](hooks.md)).

A planner can collect an answer for a parked item in its lane once the holder goes silent.
The watch reopens the item and names it alongside other unheld work in score order.
A move or restoration also allows a fresh handoff. The handoff itself never claims the item.
Start a seat or job or raise a PR to take an item. Use `plan run --reason` only for operations
work because it changes the item to a run.

## Owed replies

`wuwei owe <thread link> "<what was asked>" --who <name> --within 4h` records that someone is
waiting. It sits on the board as `reply owed to <name> in <thread>, due <time>`, and as `overdue`
once past due. When the team sends a message into that thread through a connected tool, the
post-call hook reads the send tool's result. A receipt (`ok` true, a message `ts`, a message link,
a permalink or an `html_url`) closes the reply by itself: the evidence is the send, not someone
remembering to tick a box. An explicit failure (`isError` true or `ok` false) leaves the reply open.
A result with neither keeps it open and adds `sent via <tool> without a delivery receipt` to its
board line: read the thread back before any retry, then close it with `wuwei plan done <id>`.

For a result promised after work, use `wuwei owe thread-42 "Post the rollout result" --who team --item A`.
The board shows `waiting on A` while A is open, parked or missing. The deadline still
counts toward overdue totals. Watch wakes for the result when A is done (including
after a merge) or dropped. Look for `result due` in `wuwei status`.

WUWEI checks the plan when it processes a matching receipt. A progress receipt
processed earlier never counts. A send made before completion can count if its hook
runs afterwards. Without a receipt, read the thread before retrying. To close without
a result, run `wuwei plan done <reply-id>` and ask the owner the exact `scope:`
question in the refusal. Only the owner's verified answer counts here. A scope delegate
cannot release the promise. Use exactly `Yes` or `Yes (Recommended)`. Other labels,
punctuation and added conditions leave the promise open.
A closed reply of this kind stays closed. Record a new promise with `wuwei owe`.

With `owner-on-github`, ask without an item so the question does not park the work.
Offer exactly Yes and No. Copy the full `scope:` question into
`wuwei ask "<question>" --repo <repo> --option Yes --option No --recommend No`.

The report shows replies owed, closed, open and overdue, and the median response time.

## Review requests

When `.wuwei/standards.md` names where the team asks for reviews (`Review requests: Slack
#eng-reviews`), every ready PR the team raises owes one post there with its link. Until a send
naming the PR is recorded, or someone other than the author has reviewed it, the PR carries
`review not requested in <place>` on the board, and the Stop hook reminds the planner in Claude Code and Codex.
It is a duty, not a safety gap: it never holds the merge. A post made outside the session is
recorded with `wuwei sent owner/repo#n <link to the post>`. A 0.34 workspace's `review_channel`
becomes that line on upgrade.

PRs raised by hand count too. An open PR by the session's identity on a configured repository,
opened in the last seven days with no plan link, shows on the board as `unplanned` with its gaps,
so it is shepherded like any other.

**Why:** a PR nobody was asked to review waits silently; asking is part of raising it.

**Why:** people waiting on an answer are the work in progress that hurts most when forgotten, and
the easiest to forget, because no CI turns red when a question goes unanswered.
