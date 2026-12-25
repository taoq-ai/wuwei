# Hooks: the sensei

A good teacher shows the form before the move, watches without commenting on every step, corrects
on the spot, and is strict where it matters. WUWEI's hooks play that role.

Claude Code and Codex use the five lifecycle hooks below. In [OpenCode](opencode.md),
`hooks/wuwei.js` forwards tool calls before and after execution. Start the planner
with `/wuwei-run` and check the doors there.

| Stage | When | What happens |
| --- | --- | --- |
| Teach | before a move | the session starts with the way of working, the Decisions and Done rules, where the planner charter, goals and standards are, and the planner board for planners; before `gh pr create`, the PR standard with a ready body |
| Watch | during | with telemetry enabled, tool calls are traced, silently |
| Correct | right after | a new PR is told what it still lacks; a one-way answer is turned into an ADR note |
| Stop | where it matters | the doors; a malformed verdict sent back; one reminder when the team tries to stop with work it can close |
| Stay quiet | when all is well | no notes, no reminders, a short report |

## The hooks

| Hook | Role |
| --- | --- |
| SessionStart | orientation within Claude Code's 10,000-character cap on hook context: the CLI path, the way of working, `_common.md` Decisions and Done, the paths of the planner charter, goals and `.wuwei/standards.md`, answers visible here from the last 7 days (those not recorded first, with their reason), the board with how many items it left out; at every start, compaction included. After a compaction the planner-charter line becomes a re-orientation: re-read the planner charter and the running skill's SKILL.md, re-arm `/wuwei-watch`, read `wuwei plan` and `wuwei status`, and keep `Item: <id>`, `wuwei plan run` and the ADR rule. Every session gets the andons. Only planners get a board and, for open work, the first line of the handover. |
| PreToolUse | the doors; the PR standard once per session before `gh pr create`; owner questions without a class sent back, and a question you answered in the last 7 days sent back with your answer; a seat launch for an item another live session holds sent back, naming that session |
| PostToolUse | a trace per call when telemetry is on; a `wuwei plan pass` (its command, or the CLI's `plan pass recorded` reply) marks the session a planner session (`plan.session`); what a new PR lacks; owner answers kept as `answer.pending`, then recorded as prompts, rulings, exceptions once the session transcript shows them (on the planner's next call, before its doors, since Claude Code writes the answer after the hook) |
| SubagentStop | every seat's stop recorded with its tokens and confidence; a sentinel's verdict linted and attested, masked for secrets and the canary first; only when the session transcript shows the seat's launch |
| Stop | in a planner session only, a reminder only when actionable work is new since the last one, naming only what changed; once to arm the watch for waiting work; never a loop |

For Codex, see [native launch and answer checks](codex.md). The following
`tool_result` and handback details apply to Claude Code.

**Why the transcript:** a hand-made hook call could otherwise write a ruling or a seat stop the owner never gave.
An answer or stop the transcript does not show is recorded as `answer.unconfirmed` or
`seat.unconfirmed` with the check that failed: at once, or for an answer once its tool_result row holds
a different answer to that question or no `toolUseResult` answers (its text never counts), or after 10
minutes with no row. Each question in a batch counts
on its own, and an answer that is not recorded never blocks the planner's Stop: its note comes on the
next tool call.
A session that ends before it confirms an answer leaves the answer's `answer.pending` row, which reads
as unconfirmed. An error while
the next call confirms an answer is a `hook.error`; the doors still judge that call.

**Seat reports outside auto mode:** Claude Code refuses SubagentHandback there, so SubagentStop keeps
each seat's last message under `.wuwei/reports/`, which syncs to the `wuwei/state` branch, so the
workspace canary and then every secret shape the guards know are replaced by `***` before it is
written. The planner's next tool call or Stop gives a kept
report once. When a task notification in the session transcript already holds that seat's result,
the hook gives a one-line pointer to the kept file instead of the text: a queued notification can
still be dropped (the kill-agents chord, an interrupt), so the planner always has a way to the report.

In a Claude Code cloud session, SessionStart also pulls the `wuwei/state` branch and Stop pushes what changed;
see [cloud sessions](cloud.md).

## Why hooks and not only skills

A skill works when the model chooses to load it, and that choice is where guidance fails: the
model is busy and the skill stays unread. A hook fires on the event whatever the model chose. So
the standards live once (in charters and skills), and hooks deliver them at the moment they apply.

Hooks see tool calls and lifecycle events, not intent. Guidance needed before the first tool call
stays in the charters and the session start.

## The Stop reminder

When the session tries to end its turn while there is work it can close now (a PR without a test,
an item without a PR), the Stop hook blocks once with at most ten lines of its own work. It never loops and never nags: while a seat this session started is still
running it stays silent (the seat's completion wakes the planner anyway; a seat a dead session left
without a stop does not count), the same set of gaps does not block twice,
waits (CI, the owner, plan approval, an andon) never count, a closed day is quiet, and a turn already
continued by a Stop hook always passes.

SessionStart previews a handover without claiming work. A new session first sees the note
on `wuwei plan pass`. A pass with a session ID claims one item on takeover.

Open items reach only a planner session: one that ran `wuwei plan pass` (the hook records its
session id as a `plan.session` row, read from the command or from the CLI's `plan pass recorded`
reply, so `$W plan pass` counts too) or launched a seat for an item.
Startup, resume and compaction show no board or open count to other sessions. A session sees its own
answers and those from sessions silent for 24 hours. This includes pending and unconfirmed
answers. Older records without a session are visible to everyone. Andons reach everyone.
Planners report only their own items. Use `wuwei status --all` for the whole workspace.

When only waiting work remains here and this session ran no watch pass in the last hour,
Stop asks once to arm `/wuwei-watch` on a schedule. It cannot see a check-in or PR subscription.
With no work of its own the session gets no work reminder. Watch and `/wuwei-run` handle planning
when the whole queue runs dry.

A live seat holds its item across lanes until the seat stops or reaches six hours.
Otherwise the last planner in the item's lane to plan or rescore it, start a seat, register a job
or session, record a run or raise its PR holds it. A child opening a PR alone cannot take it.
The workspace WIP limit counts builder seats for four hours, registered hosted builders,
open PRs and running jobs. The board cache lasts up to 60 seconds.
Changes to items, seats, PRs, replies and evidence in the ledger invalidate it sooner.

After 24 hours without a ledger entry, the next planner watch in the lane names all unheld items
once in score order. A later event naming the item allows another handoff if it remains unheld.
Start a seat or job or raise a PR to take an item. A registered job follows
the item. An unregistered job follows the launching session on its own host. Owed replies stay
shared in the lane and a receipt from any session can close one.

A launch whose brief names an item another live session holds is sent back. Builders need a
plain `Item: <id>` line. Gates use that line when present and otherwise take the full ID after the first
inline `Item:` through the end of the line. Other seats use the first `Item:` line
or, if there is none, the first inline `Item:`.

**Why:** it turns "honour the promise" into a habit without turning it into a trap.
