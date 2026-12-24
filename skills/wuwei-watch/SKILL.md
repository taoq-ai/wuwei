---
name: wuwei-watch
description: One WUWEI watch pass over work in progress. Use on a schedule, when a PR or chat event wakes the session, or to check CI, reviews and owed replies. Not for planning (/wuwei-run) or the checkpoint and retro (/wuwei-close).
---

# /wuwei-watch

## Scheduling

Codex uses an outside timer for one `codex exec resume` pass.

### Claude Code

Use dynamic `/loop /wuwei-watch`. Run one `wuwei watch --wait` in the background.
Start a pass when it returns, including at the one-hour heartbeat (`--max 1h`).
Rearm after each pass unless the loop ended. In the cloud keep the hourly routine and PR subscriptions.

## Pass

1. Run `wuwei watch --due`. If empty, run `wuwei watch --ack "nothing changed"`
   and end silently with no further reads.
2. Run `wuwei watch` and `wuwei status`. Report only your own items.
   To take an unheld item, start a seat
   or job or raise its PR. Act on verified owner answers.
   Ignore rejected replies. Answer owed threads oldest due first, checking receipts
   before retries. Record new inbound asks with `wuwei owe`.
3. Follow the shepherd charter for open PRs, including unplanned ones. Start gates at
   push, fix red CI and request reviews. When `allow` includes `auto-merge`, the
   planner session runs `wuwei watch --shepherd` after the evidence comments.
   Leave holds in place and never arm a later merge in this mode. Otherwise merge
   when safe as usual. Check finished jobs and
   record outcomes with `wuwei plan run`. Start approved builders by score only
   under the WIP limit and worker ceiling. See /wuwei-rules, Watch pass details.
   For background builders use `wuwei background` on Codex (Linux/macOS) or the Claude Code companion, as in the planner charter.
4. Past day end start no new work. Let workers finish and run `/wuwei-close` if due.
   If nothing started, run `wuwei idle`. On exit 0, Claude Code stops its loop (CronDelete
   or no next ScheduleWakeup). On Codex the owner stops the outside timer.
   Then run `wuwei close` and `wuwei sync`, or `/wuwei-close`
   for `full close due`. On exit 1 or 2, go on. When no item is open in the plan and
   `wuwei idle` exits 1 or 2, run a plan pass from the goals.
5. Run `wuwei watch --ack "<one line>"`. If nothing changed, record that silently.

Optional, not a default: Sonnet 5.5 with `effort: medium` for the pass.
