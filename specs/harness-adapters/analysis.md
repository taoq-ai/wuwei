# Cross-artifact analysis

2026-12-22 · [Requirements](spec.md) · [Contract](contracts/harness-adapter.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Requirement | Design decision | Verification | Outcome |
|---|---|---|---|
| FR-001 | Raw two-word selection, typed Bash and one reader entry | R1-R2 lookup, rewrite, route corpus and renders | SC-001 |
| FR-002 | Deny first, sibling export and file-only Landlock | R2-R5 admission, kernel controls and live inventory | SC-002 |
| FR-003 | Arch constant, supplied measurements and planner publication | R3, R5-R6 final message, negative proofs and strict evidence | SC-003 |
| FR-004 | Native planner duties stay separate from the eight seat mappings | R1 replay and R6 delivery | SC-004 |
| FR-005 | Host isolation, bundle checks and planner publication doors | B1 disposable origin and invalid imports | SC-005 |
| FR-006 | Independent reader release, execution withheld | R1-R6 line counts, E1 combined controls | SC-006 |

## Consistency

The [2026-12-22 results](research.md#measurements-2026-12-22) separate three claims.
C1-C3 measured a restricted reader surface. They did not measure WUWEI attestation.
R6 must prove it. C4 measured a good bundle transfer. B1 must prove import refusal.
A4 measured specific decisions in a split layout. E1 must still establish channel
integrity when server state is writable by hostile code.

R1-R6 add an estimated 226 lines to 4,374. B1 and E1 add zero runtime lines.
The remaining 200 belong to the separate host design. No stage 2 dependency, credit
exception or cap increase is required. This review covers the design only.
