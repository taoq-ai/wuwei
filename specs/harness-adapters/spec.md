# Feature Specification: WUWEI harness adapters

Branch `spec/harness-isolation` | 2026-12-22 | Proposed | G-22 | HARNESS-ISOLATION-WUWEI | Full tier

## Decision

Ship a Linux read-only reviewer first. The planner can ask another model to inspect a fixed
head through three tools, `read`, `glob` and `grep`. Only an architecture review can count.
A builder can work separately in a host-provided box and return commits. Keep reviewers
that run code on existing routes until a separate confinement test passes.

This corrects [#1393](https://github.com/taoq-ai/wuwei/pull/1393) before implementation.
Treat any code a seat's tools run, including helpers started on repository input, as hostile
to the approval channel. In the [2026-12-22 measurements](research.md#measurements-2026-12-22)
a protected ledger could still receive forged evidence and a rejected action could run.
A reviewer needs trustworthy attribution. A builder needs a safe way to return untrusted work.

## Seat harness selection

The owner starts the planner in Claude Code or Codex. These are the only planner hosts in
this change. Installation and login determine availability. The owner chooses the route.

1. In `.wuwei/config.toml` under `[models]`, pair an optional `"harness <role>[ <tier>]"`
   with exactly `"use claude"`, `"use codex"` or `"use opencode"`. For example,
   `"harness sentinel-arch full" = "use opencode"` leaves `"sentinel-arch full"` model
   advice independent. Check the effective model tier first, then the role alone. Stop on
   a malformed match. Two words survive a WUWEI 5.12.0 config rewrite.
2. With neither row present, the planner reads the owner's role default in
   `.wuwei/standards.md`, then defaults to its own host. Stop if that host is unknown.
   Runtime code never interprets prose or guesses from installed binaries.
3. Only an explicit standards rule naming role, source, missing capability and configured
   alternate permits a switch before work starts. Record the reason with the item's brief
   and repeat admission. A denied action or failed isolation check ends the attempt.
   Never fall through to a raw command, auto-approval or another harness.

## User Scenarios & Testing

### US1. Inspect a head from either planner

Given an admitted review, when a reader opens a source file next to project instructions,
then it gets file data and no automatic project instructions. Given a broader grant, a builder
request or missing Landlock, when the planner tries the same launcher, then it sends no brief.

### US2. Count a review

Given a primary `sentinel-arch` launch with planner measurements, when one complete verdict
matches that launch and the current head, then the planner writes and attests it once.
Given identical PASS text from goal, any other role, a saved stream or a box, then no gate
changes. A failed or partial run cannot replace a finding.

### US3. Return a build

Given a host box with no publication authority, when it returns a bundle, then the planner
can inspect a descendant of the assigned base before pushing the assigned branch. A wrong
base or extra ref leaves the destination unchanged. No box report counts as a review.

### US4. Request an executing gate

Given a quality or security gate that needs to run code, when a row selects OpenCode,
then the read-only launcher refuses the execution request. Until the separate proof exists,
only a capable existing route can satisfy the gate.

## Clarifications

### Session 2026-12-22

- Stage 1 uses headless `run` and file-only Landlock. A sibling export avoids instruction
  discovery after reads. Content the reviewer explicitly requests can still mislead it.
- Gate eligibility is a constant, `sentinel-arch` alone. The planner supplies the measurements
  required by the architecture and common gate charters. Goal needs live probes. Advice
  never clears a gap or creates a gate finding.
- Stage 2 has two independent paths. The box contract needs no WUWEI container runtime.
  The Agent Client Protocol (ACP) experiment for executing reviewers remains disabled.
  Neither path adds OpenCode planner support here.

## Requirements

- FR-001 Keep owner selection, shared charter text, reviewed grants and the Bash string
  check. Give each compatible reader harness one table entry.
- FR-002 Enforce the three-reader ceiling and the [launch profile](plan.md#reader-profile)
  before the brief. Document disclosure limits. No configuration can add execution.
- FR-003 Bind arch credit to planner measurements, launch, live completion and a
  planner-created masked verdict. Preserve strict evidence and replay rules.
- FR-004 Keep existing planner questions, answer proof and reminders. Map the eight event
  shapes and rate every [door](contracts/harness-adapter.md#door-coverage) by route.
- FR-005 Separate host isolation from bundle acceptance and normal publication checks.
- FR-006 Specify when to reconsider ACP. Price independent, testable changes within the
  shared runtime budget.

## Success Criteria

- SC-001 Tier, role, standards and host win in that order. Invalid Bash types never dispatch.
- SC-002 `test_read_only_tool_surface` sees exactly three readers on every request and no
  seat-directed write, execution, outside marker or injected instruction.
- SC-003 One valid arch run yields one attestation. All negative cases yield zero.
- SC-004 Replayed answers and idle events produce no unverified approval or duplicate reminder.
- SC-005 Only the validated tip reaches the normal push path. Zero box attestations.
- SC-006 Failed confinement controls leave execution disabled. Stage 1 fits alongside the host.

## Assumptions

| Decision | Why | Revisit when |
|---|---|---|
| Start with provider-cleared reviews on Linux. | C1-C3 measured these readers and the file boundary. Network and process secrets remain exposed. | Another platform proves equivalent isolation or a zero-tool profile passes separate tests. |
| Count only arch with planner measurements. | Architecture can inspect supplied results. Goal, quality and security require independent execution. | A tested executing route meets their charters. |
| Accept only work from a host box. | C4 returned commits without giving the builder push authority. | Import or relay controls fail, in which case disable the route. |
| Keep ACP for a later experiment. | A4 preserved full requests but still trusts a shared server. | The [reopening tests](plan.md#executing-reviewers) pass and a new estimate fits. |
| Retain existing planner hosts and verified owner channels. | B and D found mutable plugin state and unauthenticated answers. | A separate host design establishes its guarantees. |
| Share 4,800 lines from the post-#1394 baseline. | Both designs use the same runtime. | Recount at each build and adjust scope before shipping. |
