# Feature Specification: WUWEI harness adapters

Branch `spec/harness-adapters` | 2026-12-21 | Proposed | G-22 | HARNESS-DESIGN-WUWEI | Full tier

## Seat harness selection

The owner starts the planner in Claude Code or Codex, the only supported hosts in this change.
SessionStart reports the host to `/wuwei-run`. Host detection returns `unknown` for OpenCode.
The host environment determines what is installed and signed in.
Availability alone never selects a seat. No seat, including the planner or lead, chooses per item.

1. In `.wuwei/config.toml`, the owner can pair a model row with an independent harness row.
   For example, under `[models]`, `"builder full" = "Opus 5.5 high"` can coexist with
   `"harness builder full" = "use claude"`. Set `"harness <role>[ <tier>]"` to exactly
   `"use claude"`, `"use codex"` or `"use opencode"`. The two words survive unrelated config
   writes by WUWEI 5.12.0. Only planners that implement D6 honor the choice.
   The runtime checks role plus effective model tier first, then role alone. A malformed match
   stops launch. A model row without a harness row leaves the harness unspecified.
2. Only when both harness rows are absent does the planner read the owner's role instructions
   in `.wuwei/standards.md` for a default. Without one, use the detected host. The runtime
   never parses these prose rules. They cannot override a configured default or relax a door.
3. Only an explicit owner rule in standards naming the role, source, missing capability and
   alternate configured harness can redirect a refused launch. For example, “If OpenCode lacks
   the primary mode for sentinel-arch, use Codex for that role.” The planner records the switch
   on the item before retrying. Ambiguous instructions or an unavailable route without a
   matching rule leave the seat unlaunched.

Hosting the planner in OpenCode needs a separate design. An ACP client controls only the server
it launches. A session the owner opens needs WUWEI hooks inside it for session start and stop,
door checks and owner questions with verifiable answers. The ACP seat launcher does not depend
on that work.

Door and verdict rules stay the same. This first open-source mapping ships no runtime,
tests, second target or changes to the [research](research.md) from [#1391](https://github.com/taoq-ai/wuwei/pull/1391).

## User Scenarios & Testing

### US1. Start a guarded session (P1)

An operator needs to know whether a protected call can run before entrusting work to a new harness.
Test independently in a disposable repository with a local origin and a harmless control.

1. Given the same forbidden push on each supported shell route, when submitted, then the ref stays
   absent and the refusal names the right session. The harmless control runs once.
2. Given an incompatible server, mutable permissions or failed isolation, when starting work, then
   the planner withholds the brief and reports the failed check.
3. Given a malformed command or an unmapped write, when submitted, then
   nothing executes and the diagnostic contains no raw arguments.
4. Given a refusal, when the turn ends cancelled, then the next prompt carries the masked reason.
   A child request after the parent turn still meets the doors. A pending request gets no execution
   if the planner exits or stops answering.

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

- Which route goes first? Use a fresh OpenCode v2.6.6 ACP server per seat. The planner runs a
  stdlib Python ACP client. [A1-A6][acp] show full inputs before execution, single-call rejection,
  primary role selection, root text and late child requests. Headless ask auto-rejects even useful
  work and can exit zero [B][acp]. Qwen Code remains the fallback subject to the same controls.
- What counts? Only a supervised primary run meeting the [contract](contracts/harness-adapter.md).
  The planner attests from its live stream and writes its own protected ledger. Native child
  completion and owner identity remain unproved. Claude Code and Codex keep their proof routes.

## Requirements

- FR-001 Map all eight shapes for three harnesses to the same decisions. Reuse role instructions,
  reviewed grants and existing model settings. Show unknown effort or resolved model as unmeasured.
- FR-002 Check isolation, pinned ask policy and ACP capabilities before each brief. Reject ambiguous
  protected inputs before dispatch, preserve refusal reasons and keep observational failures from blocking unrelated work.
- FR-003 Bind a gate to a planner-owned launch, completion and masked verdict. Require isolation
  from the seat and preserve item, head, acceptance, rewrite and replay checks.
- FR-004 Keep question validation separate from answer confirmation. Bound idle reminders and
  deliver the latest masked report once even when the planner uses a different harness.
- FR-005 Report coverage per route and preserve existing valid inputs on both routes. Price the implementation
  before changing the size limit.
- FR-006 Apply [seat harness selection](#seat-harness-selection) before launch and record any
  capability switch without changing the item or granting credit.

### Key entities and edge cases

A call belongs to one run, session and tool invocation. A launch binds a role to a brief and item.
A report is seat-authored content. An attestation records what the planner verified. Concurrent
sessions, repeated call IDs, a missing final part and a later store rewrite must never join two runs.

## Success Criteria

- SC-001 All eight mappings have three entries. No existing route changes verdict or reason without review.
- SC-002 Zero real tasks start across the failed startup controls. Zero protected effects occur on
  malformed inputs or unanswered requests. Every valid control yields its expected decision.
- SC-003 One valid run produces one counted verdict. None of the negative proof cases counts.
- SC-004 Replaying answers and idle events produces zero unverified approvals or duplicate reminders.
- SC-005 A tier row wins over a role row and standards. With no harness row or instruction,
  the seat uses the host. A permitted retry leaves one switch record before fresh admission.

## Assumptions

| Decision | Why | Revisit when |
|---|---|---|
| One fresh server per seat on Linux. | [C][acp] demonstrated unprivileged Landlock separately. ACP under Landlock remains unmeasured until [release testing](tasks.md#gate-hand-off-release-test-d1-d4-a1-a3). | Another platform proves equivalent isolation. |
| Trust a pinned server with immutable effective ask rules. | A native allow can skip ACP. | A version passes the full release controls. |
| Only primary runs can earn credit. | [A4, A6][acp] did not capture child final text. | Child identity and final completion are independently bound. |
| Keep owner decisions on verified channels. | [Q5][spike] supplied no form answerer identity. | Authenticated replies become available. |
| Estimate stdlib Python only. | ACP supplies the measured veto points. | Recount at implementation against the approved cap. |

## Fable cross-check

Fable 5.2 at effort high. Both blocking findings and all seven advisories are resolved in the
[plan](plan.md). The tests there are release conditions for the two implementation items.

| ID | Resolution |
|---|---|
| F1 | Protect the planner's capture and ledger outside Landlock write grants. The database is corroboration only. |
| F2 | Check ACP and configuration on each launch. Remove the model challenge. |
| F3 | Map five measured pre-execution requests to refusals and identify unmeasured paths. |
| F4 | Refuse non-string Bash commands in shared pre_tool and add an array case to the route corpus. |
| F5 | Use `wuwei seat <harness>` and a table of launch, configuration and stream fields. |
| F6 | Reprice the Python implementation, remove TypeScript and give an ordered list of cuts. |
| F7 | Answer ACP once per request, keep reading after turns and carry refusal reasons forward. |
| F8 | Use unprivileged Landlock with signal scope. No second identity or namespace is required. |
| F9 | Use managed restrictions as a backstop. Pattern matching missed two tested forms. |

[acp]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7920048342
[spike]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
