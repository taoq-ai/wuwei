# Feature Specification: OpenCode as the planner's own harness

Branch `spec/harness-host` | 2026-12-22 | Proposed | G-22 | HARNESS-HOST-DESIGN-WUWEI | Full tier

“When I do /wuwei-run, it already runs in the harness I've chosen.”

Run `wuwei init --opencode` once in the workspace. Each day type `opencode` there,
then `/wuwei-run` in the OpenCode UI. The planner stays in that session. Claude Code,
Codex and OpenCode can all work on the same plan. This proposal ships no runtime.

## User Scenarios & Testing

### US1. Start a pass and tell when the doors work (P1)

1. Given the [installation](plan.md#installation), when the owner starts a pass,
   then the planner reports its own host and door status, reads its charter and runs
   `wuwei plan pass`. Repeat after compaction and resume. Check the same session ID.
2. Given a live plugin, when the planner tries a forbidden push, then the ref stays
   put. An allowed control executes once even if its after hook fails.
3. Given a silently disabled plugin, when the next WUWEI command runs, then it says
   the doors are off. No new gate credit, auto-approval, answer intake or WUWEI
   merge follows. A live second planner cannot turn that warning green.

### US2. Settle a question once (P1)

Given a parked item, replay a local Yes, an edited comment and a valid GitHub
answer twice. Only the valid answer counts, once. A moved head invalidates an
approval. With just the writer login, show how to set up a separate writer and
keep the decision pending. Previously approved work can proceed.

### US3. Keep the work through a plugin failure (P2)

Start a background review. Disable the plugin, read the result, restore the plugin
and resume. The session and job survive. A missing proof leaves the gate open.
A fresh, fully witnessed review counts once. Two idle events on unchanged work
produce at most one reminder.

## Clarifications

### Session 2026-12-22

- Use the same standard as Claude Code and Codex, [cooperative mistake prevention](../../SECURITY.md).
  No supervisor, launcher, receipts or dedicated workspace. WUWEI checks its own
  invocation independently of the model's claim. There is no continuous observer.
- [D3 and D4](research.md#d3) support a per-session check. OpenCode wins over
  inherited Claude markers. A missing stamp never selects another host.
- [D5](research.md#d5) distinguishes skill mentions from slash commands. Install a
  command file so the owner can type exactly `/wuwei-run`.
- Use [GitHub](contracts/planner-host.md#decisions) for decisions. Retain the owner's
  existing auto-approval policy on live calls. [Seat selection and isolation](../harness-adapters/spec.md)
  remain separate work, starting with read-only seats.

### Edge Cases

If project configuration is disabled, the command itself may disappear. Treat no
status as OFF. A missing hook cannot interrupt an idle session or stop a direct
shell operation. The [admission check](contracts/planner-host.md#admission) defines
the warning point, the short stale-stamp window and recovery.

## Requirements

### Functional Requirements

- FR-001 Install idempotently, preserve local edits and load the shared skill and
  charter in the chosen harness. Restore orientation after compaction.
- FR-002 Check the current shell call at CLI entry. On loss withdraw only credit
  and protected WUWEI operations. Keep jobs, history and resume.
- FR-003 Rate each [planner shape](contracts/planner-host.md#coverage) against a
  dated measurement. Refuse pre-execution errors and never retry a completed tool
  because of an audit error.
- FR-004 Keep all binding owner answers on the existing GitHub route.
- FR-005 Require independent seat evidence, deliver masked reports and bound idle reminders.
- FR-006 Record host and session on every new row, preserve old ledgers and state
  verification limits. Price and test the design per supported pin.

### Key Entities

A host and session identify the caller. A tool call adds a call ID. The workspace
shares items, GitHub question IDs and evidence. A child job retains its own identity.

## Success Criteria

- SC-001 One setup and the two inputs above start a pass. All six planner shapes
  have a cited rating. The live controls have zero forbidden effects.
- SC-002 Every [loss case](tasks.md#release) yields an OFF signal on the next check,
  zero protected effects without a fresh stamp and zero cancelled jobs.
- SC-003 No local answer grants authority. A valid GitHub answer survives replay once.
- SC-004 One report per proved completion, zero attestations on incomplete proof,
  no reminder loop and no cross-session credit in the mixed workspace test.

## Assumptions

| Decision | Why | Revisit when |
|---|---|---|
| Start on local Linux arm64 with OpenCode v2.6.6 | The December runs used this setup | Another pin or platform passes the release matrix |
| Use a plugin and a short stamp check at invocation | B2 shows silent loss and B5 shows a permission race | A supported hook supplies mandatory failure reporting or a shell call ID |
| Give OpenCode markers precedence and clean child environments | D3 found inherited Claude variables and hidden ancestry | A reliable nearest-host identifier exists |
| Keep GitHub decisions and a distinct writer | B4 found identical events for different respondents | A separate channel can bind an owner to the exact decision |
| Count only proved seat routes and reserve 230 lines for seats | B6 proves launch and C1 measures a read-only route | The revised seat contract and actual combined count land |
