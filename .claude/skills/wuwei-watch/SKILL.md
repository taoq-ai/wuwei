---
name: wuwei-watch
description: Use on schedule or after a PR or chat event to check CI, reviews and owed replies. Not for planning (/wuwei-run) or closing (/wuwei-close).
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
   Never mention another session's work. To take an unheld item, start a seat
   or job or raise its PR. Act on verified owner answers.
   Ignore rejected replies. Answer owed threads oldest due first, checking receipts
   before retries. Record asks with `wuwei owe`. For results use
   `wuwei owe thread-42 result --who team --item A` and wait for `result due`.
3. Follow the shepherd charter for open PRs, including unplanned ones. Start gates at
   push, fix red CI and request reviews. When `allow` includes `auto-merge`, the
   planner session runs `wuwei watch --shepherd` after the evidence comments.
   Leave holds in place and never arm a later merge in this mode. Otherwise merge
   when safe. Check finished jobs and
   record outcomes with `wuwei plan run`. Start approved builders by score only
   under the WIP limit and worker ceiling. See /wuwei-rules, Watch pass details.
   Background builders: `wuwei background` on Codex (Linux/macOS), the companion on Claude Code.
4. On `checkpoint due` with room and steward support, follow `wuwei watch --checkpoint`.
   If nothing started, run `wuwei idle`. On exit 0, Claude Code stops its loop (CronDelete
   or no next ScheduleWakeup). On Codex the owner stops the outside timer.
   Then run `wuwei close` and `wuwei sync`, or `/wuwei-close`
   for `full close due`. On exit 1 or 2, go on. When no item is open in the plan and
   `wuwei idle` exits 1 or 2, run a plan pass from the goals.
5. Run `wuwei watch --ack "<one line>"`, silently if nothing changed.

Owner update: `wuwei digest`.

Option, not a default: Sonnet 5.5, `effort: medium`.
