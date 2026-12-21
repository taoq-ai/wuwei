# Feature Specification: WUWEI harness adapters

Branch `spec/harness-adapters` | 2026-12-21 | Proposed | G-22 | HARNESS-DESIGN-WUWEI | Full tier

A planner should be able to choose a harness for each seat without changing how WUWEI judges a
door or counts a verdict. This change specifies the first open-source mapping. It ships no runtime,
tests, second target or changes to the [research](research.md) from [#1391](https://github.com/taoq-ai/wuwei/pull/1391).

## User Scenarios & Testing

### US1. Start a guarded session (P1)

An operator needs to know whether a protected call can run before entrusting work to a new harness.
Test independently in a disposable repository with a local origin and a harmless control.

1. Given the same forbidden push on each supported shell route, when submitted, then the ref stays
   absent and the refusal names the right session. The harmless control runs once.
2. Given a missing plugin or a forwarder that ignores a denial, when starting work, then the real
   brief stays with the planner and the operator sees which check failed.
3. Given a malformed command or a patch with an unreadable destination, when submitted, then
   nothing executes and the diagnostic contains no raw arguments.

### US2. Mix planners and reviewers (P1)

A planner needs independent evidence before a passing gate can clear a gap. Test with one fixed
item and head, a real final report, then a different final line written to the session store.

1. Given a protected reviewer launch, when the complete report and verdict agree with the launch,
   then either existing planner can count that gate exactly once.
2. Given only a store, an interrupted run, a writable proof location or a mismatched role, when
   checking evidence, then no pass counts. A later store edit cannot replace the captured report.

### US3. Ask and finish safely (P2)

A planner needs to distinguish an answer from an approval. Replay a question and two idle turns
without launching a seat. An anonymous Yes grants nothing, a cancelled question stays unanswered,
and unchanged work produces at most one continuation.

## Clarifications

### Session 2026-12-21

- Which harness goes first? OpenCode v2.6.6. The [spike][spike] found no unique blocker.
  Qwen Code 0.30.9 is the fallback. Both blocked a forwarded push and held an ending session.
  Both ran a push with enforcement absent. Qwen's `onFailure: "block"` helps with command
  failures, but its headless record lacks a role. OpenCode also carries the child link.
- What counts as support? Only supervised launches meeting the [contract](contracts/harness-adapter.md).
  Bare invocations and native child histories cannot certify a target gate. Existing proof routes stay intact.

## Requirements

- FR-001 Map all eight shapes for three harnesses to the same decisions. Reuse role instructions,
  reviewed grants and existing model settings. Show unknown effort or resolved model as unmeasured.
- FR-002 Prove enforcement at every guarded start. Reject ambiguous protected inputs before dispatch,
  preserve refusal reasons and keep observational failures from blocking unrelated work.
- FR-003 Bind a gate to a planner-owned launch, completion and masked verdict. Require isolation
  from the seat and preserve item, head, acceptance, rewrite and replay checks.
- FR-004 Keep question validation separate from answer confirmation. Bound idle reminders and
  deliver the latest masked report once even when the planner uses a different harness.
- FR-005 Report coverage per route and keep both existing mappings stable. Price the implementation
  before changing the language or size limits.

### Key entities and edge cases

A call belongs to one run, session and tool invocation. A launch binds a role to a brief and item.
A report is seat-authored content. An attestation records what the planner verified. Concurrent
sessions, repeated call IDs, a missing final part and a later store rewrite must never join two runs.

## Success Criteria

- SC-001 All eight mappings have three entries. No existing route changes verdict or reason without review.
- SC-002 Zero real tasks start across the failed startup controls. Zero protected effects occur on
  malformed inputs or forwarding failures. Every valid control yields its expected decision.
- SC-003 One valid run produces one counted verdict. None of the negative proof cases counts.
- SC-004 Replaying answers and idle events produces zero unverified approvals or duplicate reminders.

## Assumptions

| Decision | Why | Revisit when |
|---|---|---|
| Start with supervised standalone runs on Linux. | The spike exercised a private process. A shared server can retain older hooks. | A different mode proves the same load, refusal and isolation controls. |
| Require a host-provided isolated seat for target attestation. | A same-user writer changed both histories. | A harness supplies independently verifiable launch and completion receipts. |
| Pin the harness, plugin and effective permissions for a run. | A stale startup check cannot cover reloads. | Per-call enforcement survives a live reload in fault tests. |
| Keep native child reports advisory and form answers unconfirmed. | Neither child history nor an anonymous reply proves its author. | Independent child completion or authenticated owner identity becomes available for that route. |
| Budget the forwarder with Python and keep one implementation of policy. | Moving code outside the counted tree would hide its cost. | Measured deletions fit the existing cap or a native command hook removes the shim. |

[spike]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
