# Specification analysis: codex-job-attest

Reviewed spec.md, plan.md, tasks.md and checklists/requirements.md against the item,
the design and constitution principles II, V, VI and VII.

## Findings

| ID | Category | Severity | Location(s) | Summary | Recommendation |
|----|----------|----------|-------------|---------|----------------|
| A1 | Ambiguity | MEDIUM | spec.md, hook.py | A builder can mention a sentinel and echo a verdict path | Resolved in T007. Only one explicit gate role qualifies |
| A2 | Coverage | MEDIUM | plan.md, hook.py | A literal file substitution hides the prompt and a piped read missed the hook | Resolved in T008 and T009. Compare the current file argument with both records and recognize the planner's read forms |
| A3 | Consistency | MEDIUM | docs/design.md, SECURITY.md | The earlier design excluded companion gates and omitted both account stores | Resolved in T010. Document the proof and same-user trust limit |

No open findings.

## Coverage

| Requirement Key | Has Task? | Task IDs | Notes |
|-----------------|-----------|----------|-------|
| US1 completed gate counts once | yes | T001, T003, T008 | Replay, evidence, retained report, CLI forms and settings |
| US2 incomplete proof grants no credit | yes | T002, T004, T007, T009 | Role, session, launch, file, rollout, verdict and masked reason |
| US3 existing seats and guard decisions | yes | T005, T006, T010 | Claude and native stops retain their proof. Compare route decisions and reasons |

## Constitution alignment

The hook reads evidence after the call. No new refusal, configuration key or runtime
dependency is needed. Tests exercise hook.handle with synthetic account records.
Same-user writes to all records remain outside the audit's protection.
