# Cross-artifact analysis

2026-12-21 · [Requirements](spec.md) · [Contract](contracts/harness-adapter.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Requirement | Contract or plan coverage | Implementation tasks | Outcome |
|---|---|---|---|
| FR-001 | Eight shapes, three columns, shared charter rendering | D1, D2, D3, D5, A1 | SC-001 |
| FR-002 | Input and decision rules, door coverage, live admission | D2, D3, D4 | SC-002 |
| FR-003 | Rendered verdict path, planner write boundary, launch, stream and verified finish | D1, D4, A1, A2, A3 | SC-003 |
| FR-004 | Question identity, bounded idle, delivery | D5, A3 | SC-004 |
| FR-005 | Coverage diagnostics, three-way replay and counted sources | D1, D2, D4, A3 | SC-001, SC-002 |
| FR-006 | Host detection, configuration precedence, planner fallback and switch record | D6 | SC-005 |

## Evidence limits

The [nine cross-check findings](spec.md#fable-cross-check) are resolved in the design.
The [ACP spike](https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7920048342)
measured the permission boundary and local write isolation separately. D4 tests them together.
A1-A3 must prove the planner can count a primary gate without accepting a child report, a
database rewrite or a second completion. No existing gate gets a new source of credit in this PR.

Each requirement has tests assigned. The owner approved the 4,800-line Python budget on 2026-12-21.
There are no unresolved design inconsistencies.
