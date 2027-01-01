---
name: wuwei-watch
description: Use on schedule or after PR or chat events for CI, reviews and owed replies. Not for planning (/wuwei-run) or closing (/wuwei-close).
---

# /wuwei-watch

## Scheduling

Codex uses an outside timer for one `codex exec resume` pass.

### Claude Code

Use dynamic `/loop /wuwei-watch`. Run one `wuwei watch --wait` in the background.
Start a pass on return or hourly heartbeat (`--max 1h`).
Rearm after each pass unless the loop ended. In the cloud keep the hourly routine and PR subscriptions.

## Pass

1. Run `wuwei watch --due`. If empty, run `wuwei watch --ack "nothing changed"`
   and stop silently.
2. Run `wuwei watch` and `wuwei status`. Report only your own items.
   Never mention another session's work. To take an unheld item, start a seat
   or job or raise its PR. Act on verified owner answers.
   Ignore rejected replies. Answer owed threads oldest due first, checking receipts
   before retries. Record asks with `wuwei owe`. For results use
   `wuwei owe thread-42 result --who team --item A` and wait for `result due`.
3. Shepherd all open PRs. Start gates at push, fix CI and request reviews.
   For new merges see shepherd charter, Merge step 4. When `allow` includes `auto-merge`, the
   planner session runs `wuwei watch --shepherd` after the evidence comments.
   Leave holds in place and never arm a later merge in this mode. Otherwise merge
   when safe. Check finished jobs and
   record outcomes with `wuwei plan run`. Start approved items the board offers by score
   under the WIP limit and worker ceiling. See /wuwei-rules.
   A declined item waits for the owner's `wuwei plan restore <id>`.
   Background builders: `wuwei background` on Codex (Linux/macOS), the companion on Claude Code.
4. At day end start nothing. Wait for all except the automatic steward. Run `/wuwei-close` if due.
   If nothing started, run `wuwei idle`. On exit 0, Claude Code stops its loop (CronDelete
   or no next ScheduleWakeup). On Codex the owner stops the outside timer.
   Run `wuwei close` and `wuwei sync`, or `/wuwei-close`
   for `full close due`. On exit 1 or 2, go on. If no item is open and
   `wuwei idle` exits 1 or 2, run a plan pass from the goals.
5. Run `wuwei watch --ack "<one line>"`, silently if nothing changed.

Owner update: `wuwei digest`.

Option, not a default: Sonnet 5.5, `effort: medium`.
