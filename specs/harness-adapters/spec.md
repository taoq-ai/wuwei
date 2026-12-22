# Feature Specification: WUWEI harness adapters

Branch `spec/harness-isolation` | 2026-12-22 | Proposed | G-22 | HARNESS-ISOLATION-WUWEI | Full tier

## Decision

The first release must take one full item from plan to confirmed merge in OpenCode.
Use [#1396](https://github.com/taoq-ai/wuwei/pull/1396) for the planner. Run the
builder and each primary sentinel (arch, quality, security and goal) in fresh
host-provided boxes. Each can run code. Only the planner publishes work and evidence.

This replaces the reader-first correction to [#1393](https://github.com/taoq-ai/wuwei/pull/1393).
There is one release, no separate stage 1 reader or stage 2 dependency. Remove the
Landlock launcher, supplied arch measurements and ACP approval service from the build.
The [measurements](research.md#measurements-2026-12-22) show why a shared approval
channel fails. The box needs no such channel. The [credit standard](plan.md#credit-standard)
states exactly what a maintainer must be willing to trust.

## Seat harness selection

The owner starts a supported planner. Installation and login determine availability.
The sibling supplies OpenCode host identity, decisions, hooks and the launch record.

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

### US1. Select and admit a seat

Given an approved item and a configured route, when the planner requests a primary,
then the runtime checks the brief and the qualified box before sending work. Given
a missing box, a wider tool list or a raw launch request, then refuse it.

### US2. Return a build

Given a builder on an assigned base, when its one bundle passes import and the
destination still matches at receive time, then the planner can publish that exact
tip and open a draft. Even a competing creation at the expected base stops the push.

### US3. Count an executing review

Given a fresh gate at the pushed head, when its live final verdict matches the
launch and the planner has confirmed completion, then publish and attest once.
Wrong identity, missing mandatory probe, missing parent proof or changed bytes
earn nothing. A builder returning the same text cannot count.

### US4. Finish in OpenCode

Given a full code change, when the planner records approval, builds, runs all four
independent gates and meets the ordinary evidence and review requirements, then
it can ready and merge that head without another harness or a gate waiver.

## Clarifications

### Session 2026-12-22

- A host administrator supplies the command and relay. WUWEI checks their qualified
  profile. A seat cannot supply an executable or enable an unboxed tool.
- Tools run automatically inside the box. A local command can destroy its own work.
  No owner question, host authority or trusted file crosses back with it.
- A reviewer runs its own probes. Unavailable dependencies and external services
  have [explicit limits](plan.md#gate-work). Use provider-cleared inputs only.

## Requirements

- FR-001 Preserve selection, reviewed grants, charter duties and typed Bash dispatch.
- FR-002 Require the [box contract](contracts/harness-adapter.md#host-command)
  for every OpenCode seat, with fixed tool inventories and no raw fallback.
- FR-003 Bind gate credit to the planner launch, live final text, successful parent
  join on OpenCode and exact planner-published bytes.
- FR-004 Preserve questions, answer proof and reminders. Map eight event shapes and
  [rate the doors](contracts/harness-adapter.md#door-coverage).
- FR-005 Check untrusted builds and enforce both fast-forward and expected old
  destination or absence in the receiving update.
- FR-006 Deliver the full OpenCode path within one shared runtime budget.

## Success Criteria

- SC-001 Tier, role, standards and known host win in order. Invalid Bash types never dispatch.
- SC-002 Every model request matches the qualified role inventory. Failed isolation
  before launch means no brief delivered. Later failure voids credit.
- SC-003 One valid launch per gate earns one matching attestation. Negative controls earn zero.
- SC-004 Replays give no approval, duplicate delivery or repeated idle reminder.
- SC-005 Only the checked descendant reaches the assigned branch. Both race windows close.
- SC-006 One full item merges on OpenCode with four current passes, normal CI and
  reviews, within the combined line cap.

## Assumptions

Start with Linux and a trusted host installation. The local C4 fixture measured
transport only. Require new [release checks](tasks.md#release-checks) for confinement,
provider routing, evidence and publication. Keep the route disabled wherever a
required control fails. Revisit a separate reader only for a demonstrated need for
non-executing seats. Reopen ACP only if per-call decisions become a requirement
and A4's outstanding integrity checks pass.
