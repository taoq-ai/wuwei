# Feature Specification: count gates across Claude and Codex

**Feature branch**: `feat/hybrid-gates`
**Item**: WUWEI-HYBRID-GATES, tier full

## The promise in my words

The planner can choose Claude or Codex for each gate. A valid review counts
once on any of the four routes. A forged verdict earns no credit.

## User scenarios and testing

1. A Codex planner runs a Claude Code sentinel. The launch, transcript and
   verdict agree. The gate closes in evidence and rereading it keeps one attestation.
2. A record is missing, belongs to another run or disagrees with the verdict.
   The planner receives one masked line and the gate stays open.
3. A Claude planner uses a native seat or a Codex companion job, or a Codex
   planner uses a native seat. Each accepts the same valid verdict and rejects
   a verdict that claims a different gate.

## Clarifications

### Session 2026-12-15

- Q: Which combinations count? A: The owner asked for Claude-only, Codex-only
  and hybrid gates. Both directions of hybrid work count.
- Q: How do we identify a Claude run? A: Give the launch a fresh session UUID.
  Its first user turn must match the inline argument. The single column-one
  role must match the requested sentinel.
- Q: What if Codex records only completed commands? A: After completion the
  planner checks that transcript with `test -s`. The hook reads the command
  and its time window from the rollout. The test result supplies no evidence.
- Q: Which head counts? A: Record the strict verdict's head. The existing
  evidence reader decides whether the pass applies to the PR.

## Requirements and success criteria

Exercise all four routes through hook.handle with matching and forged files.
The Claude gate uses its last assistant text, stores a masked report, and
records the verdict hash, head, gate, item, session identity and source.
A rewrite invalidates the file. Guard decisions and reasons stay unchanged.

## How this fails

A quoted role, an old transcript, a forged payload, an unfinished tool turn
or a changed file can misattribute a review. Require independent records and
reject ambiguity. Same-user writers can still replace the records together.

## Assumptions

Use the default account stores, a direct shell launch in the documented
form, and clocks on the same host. A different schema needs a verified
fixture before the hook can count it.
