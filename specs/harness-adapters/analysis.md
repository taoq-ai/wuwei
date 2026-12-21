# Cross-artifact analysis

2026-12-21 · [Requirements](spec.md) · [Contract](contracts/harness-adapter.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Requirement | Contract or plan coverage | Implementation tasks | Outcome |
|---|---|---|---|
| FR-001 | Eight shapes, three columns, shared charter rendering | D1, D2, D5, A1 | SC-001 |
| FR-002 | Input and decision rules, door coverage, live admission | D2, D3, D4 | SC-002 |
| FR-003 | Planner write boundary, launch, stream and verified finish | A1, A2, A3 | SC-003 |
| FR-004 | Question identity, bounded idle, delivery | D5, A3 | SC-004 |
| FR-005 | Coverage diagnostics, three-way replay and counted sources | D1, D2, D4, A3 | SC-001, SC-002 |

## Findings and disposition

| ID | Conflict | Resolution |
|---|---|---|
| F1 | A loaded plugin can deny while a missing one silently permits. | D4 withholds the task until the same process proves rejection. D3 rejects transport failures. |
| F2 | A successful hook may be silent. Invalid input can be silent too. | D2 requires explicit success for this transport only. |
| F3 | The stream omits role and the store permits rewrites. | A1 binds role before launch. A2 reads live output. A3 writes proof outside seat authority. |
| F4 | A question result has no owner identity. | D5 leaves approvals pending even when an option matches. |
| F5 | The plan exceeds the runtime cap and requires a different language. | Keep current rules in force. A single owner ruling conditions implementation. |

All five requirements have tests assigned. No unresolved design inconsistencies. The live admission
and isolation controls remain implementation obligations. This review covers the design alone.
