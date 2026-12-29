# Feature Specification: OpenCode as the planner's own harness

Branch `spec/harness-host` | 2026-12-22 | Proposed | G-22 | HARNESS-HOST-DESIGN-WUWEI | Full tier

“When I do /wuwei-run, it already runs in the harness I've chosen.”

Run `wuwei init --opencode` once in the workspace. Each day type `opencode` there,
then `/wuwei-run` in the OpenCode UI. The planner stays in that session. Claude Code,
Codex and OpenCode can all work on the same plan. The first Linux release requires
the end-to-end OpenCode pass. This proposal ships no runtime.

## H8 idle reminder (OC-IDLE-WUWEI)

An OpenCode planner with open work of its own gets one reminder for that
work, and another only when the work changes. A child, an interrupted or
uncertain idle, or a missing workspace produces no message and no record
of a send. Each join returns a report path even when the reports together
exceed the hook reply limit.

Two live forwarders for one session can each send once. Two planners
that reach day end together can each get the notice. A crash between
sending and recording can cause one repeat. If sending throws, that
forwarder skips the same reminder for the rest of the day. After seven
quiet days, the same work can prompt one more reminder.

| Place | Search | Next effect |
|---|---|---|
| Forwarder | `session.hook` | Check cancellation, remember the text and send it in one step |
| CLI | `def stop` | Offer text on two matching reads and record only an exact confirmation |
| Release | `def join` | Print each checked report path on the tool channel |
| Native reports | `_keep_report` | Require native stop or transcript evidence unavailable to OpenCode |

## User Scenarios & Testing

### US1. Start a pass and tell when the doors work (P1)

1. Given the [installation](plan.md#installation), when the owner starts a pass,
   then the planner reports its own host and door status, reads its charter and runs
   `wuwei plan pass`. Repeat after compaction and resume. Check the same session ID.
2. Given a live plugin, when the planner tries a forbidden push, then the ref stays
   put. An allowed control executes once even if its after hook fails.
3. Given a silently disabled plugin, when the next WUWEI command runs, then it says
   the doors are off. That unchecked call grants no gate credit, auto-approval,
   answer intake or WUWEI merge. A live second planner cannot turn that warning green.

### US2. Settle a question once (P1)

Given a parked item, replay a local Yes, an edited comment and a valid GitHub
answer twice. Only the valid answer counts, once. A moved head invalidates an
approval. With just the writer login, show how to set up a separate writer and
keep the decision pending. Previously approved work can proceed.

### US3. Keep the work through a plugin failure (P2)

Start a review that runs past ten minutes. Join while it runs and see a nonzero
exit with running status. Disable the plugin, inspect the job, restore the plugin
and resume. The session and job survive. A missing join record leaves the gate
open. A stamped join releases a checked review once, even if its callback is lost.

## Clarifications

### Session 2026-12-22

- Use the same standard as Claude Code and Codex, [cooperative mistake prevention](../../SECURITY.md).
  No supervisor, special launcher or dedicated workspace. WUWEI checks its own
  invocation independently of the model's claim. There is no continuous observer.
- [D3](research.md#d3) identifies OpenCode and [D6](research.md#d6) binds a
  single-use token to a shell call. Apply the stamp rule only to OpenCode.
  Keep native planner behavior unchanged. A missing stamp never changes hosts.
- [D5](research.md#d5) distinguishes skill mentions from slash commands. Install a
  command file so the owner can type exactly `/wuwei-run`.
- Use [GitHub](contracts/planner-host.md#decisions) for decisions. Retain the owner's
  existing auto-approval policy on live calls.
- Every seat uses its planner's harness in this release. No switching or fallback.
  [#1395](https://github.com/taoq-ai/wuwei/pull/1395) specifies seat isolation.

### Edge Cases

If project configuration is disabled, the command itself may disappear. Treat no
status as OFF. A missing hook cannot interrupt an idle session or stop a direct
shell operation. The [admission check](contracts/planner-host.md#admission) defines
the warning point, the five-second entry limit and recovery.

## Requirements

### Functional Requirements

- FR-001 Install idempotently, preserve local edits and load the shared skill and
  charter in the chosen harness. Restore orientation after compaction.
- FR-002 Check the OpenCode call token at CLI entry. On loss withdraw only credit
  and protected WUWEI operations. Keep jobs, history and resume.
- FR-003 Rate each [planner shape](contracts/planner-host.md#coverage) against a
  dated measurement. Refuse pre-execution errors and never retry a completed tool
  because of an audit error.
- FR-004 Keep all binding owner answers on the existing GitHub route.
- FR-005 Under OpenCode require recorded start admission and a checked result.
  The stamped [join](contracts/planner-host.md#seats-and-stop) must exclusively create the
  job’s `claim` file before release, independently of its callback. Print the verdict
  path or the bundle and masked report paths. Keep report contents out of orientation
  and idle messages. Repeat a reminder only when the work changes.
- FR-006 Record host and session on every new row, preserve old ledgers and state
  verification limits. Price and test the design per supported pin.

### Key Entities

A host and session identify the caller. A tool call adds a call ID. The workspace
shares items, GitHub question IDs and evidence. A child job retains its own identity.

## Success Criteria

- SC-001 One setup and the two inputs above start a pass. All six planner shapes
  have a cited rating. The live controls have zero forbidden effects.
- SC-002 Every [loss case](tasks.md#release) yields an OFF signal on the next check,
  zero protected effects on unchecked OpenCode calls and zero cancelled jobs.
- SC-003 No local answer grants authority. A valid GitHub answer survives replay once.
- SC-004 One report path per successful join, zero attestations on incomplete proof,
  no premature bundle release or cross-session credit in the mixed workspace test.
  Two concurrent idle events and a resume give one reminder for unchanged
  work. New gaps get a new reminder. An aborted idle records no send.

## Assumptions

| Decision | Why | Revisit when |
|---|---|---|
| Start on local Linux arm64 with OpenCode v2.6.6 | The December runs used this setup | Another pin or platform passes the release matrix |
| Bind each stamp to one command with a token | B2 shows silent loss and B5 shows a permission race | A supported hook supplies mandatory failure reporting or a shell call ID |
| Give OpenCode markers precedence and clean child environments | D3 found inherited Claude variables and hidden ancestry | A reliable nearest-host identifier exists |
| Keep GitHub decisions and a distinct writer | B4 found identical events for different respondents | A separate channel can bind an owner to the exact decision |
| Keep seats on the planner's harness | B6 proves launch and readback only | Another harness passes the full start and join controls |
