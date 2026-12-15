# Specification analysis: hybrid-gates

Reviewed the scenarios, plan, tasks and checklist against the owner's request,
design sections 6 and 8 and constitution principles II, V, VI and VII.

## Findings

| ID | Category | Severity | Location(s) | Summary | Recommendation |
|----|----------|----------|-------------|---------|----------------|
| A1 | Identity | HIGH | hook.py | A prior Claude transcript could name the same item | Resolved in T004. Bind session, command, timestamps and first turn |
| A2 | Coverage | MEDIUM | tests/test_hybrid_gates.py | Some rollouts record completed shell events | Resolved in T003 and T004. Verify the execution window and exit status on a later check |
| A3 | Consistency | MEDIUM | docs/design.md | The evidence contract omitted the fourth route | Resolved in T008. Describe both proofs and the same-user limit |

No open findings.

## Coverage

| Requirement Key | Has Task? | Task IDs | Notes |
|-----------------|-----------|----------|-------|
| US1 Claude gate counts once | yes | T001, T003, T004, T006 | Both rollout shapes and effective evidence |
| US2 failed proof stays unconfirmed | yes | T002, T005, T006 | Identity, role, time, final turn, file, masking and rewrite |
| US3 existing routes retain credit | yes | T001, T007, T008 | Native stops, companion job and guard differential |

## Constitution alignment

The hook reads existing records after a tool call. It adds no permission or
refusal. The synthetic fixtures exercise the decision through hook.handle.
A live provider run remains outside this test matrix.
