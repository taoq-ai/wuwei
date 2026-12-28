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

For this release each seat uses its planner's harness. An OpenCode planner
starts only boxed OpenCode primaries. Keep existing native routes unchanged.
[Host identity and call checks](https://github.com/taoq-ai/wuwei/pull/1396)
come from the planner. Unknown host, missing capability, failed admission or
unqualified box leaves the work waiting. Never switch on failure. Defer harness
lookup and switching to a later item. Model and effort advice still apply.

## User Scenarios & Testing

### US1. Start a seat on the planner's harness

Given an approved item and a known planner, when the planner requests a primary,
then the runtime checks the brief and the qualified box before sending work. Given
a missing box, a wider tool list or a raw launch request, then refuse it.
Given a long job, when start returns or moves to the background, then retain
its admission and report its ID. Only a separate foreground join with a single-use stamp
can release a result by exclusively creating the job's `claim` file before expiry. Its completion callback is optional. A running job returns nonzero and can be joined later.
A dead job without completion fails and needs a fresh start.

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

- FR-001 Require same-harness seats, reviewed grants, charter duties and typed Bash dispatch.
- FR-002 Require the [box contract](contracts/harness-adapter.md#host-command)
  for every OpenCode seat, with fixed tool inventories and no raw fallback.
- FR-003 Bind gate credit to the recorded start, live final text, successful foreground
  join on OpenCode and exact planner-published bytes.
- FR-004 Preserve questions, answer proof and native reminders. Map eight event shapes and
  [rate the doors](contracts/harness-adapter.md#door-coverage).
- FR-005 Check untrusted builds and enforce both fast-forward and expected old
  destination or absence in the receiving update.
- FR-006 Deliver the full OpenCode path within one shared runtime budget.
  The owner approved the [6,600-line cap](plan.md#constitution-and-runtime-budget) on 2026-12-25 and raised it to 7,000 on 2026-12-28.

## Success Criteria

- SC-001 No harness switch or dispatch of invalid Bash input.
- SC-002 Every model request matches the qualified role inventory. Failed isolation
  before launch means no brief delivered. Later failure voids credit.
- SC-003 One proved join per gate earns one matching attestation. Negative controls earn zero.
- SC-004 Replays give no approval or duplicate release. OpenCode has no idle
  reminder yet. OC-IDLE-WUWEI covers reminders and kept-report delivery.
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
