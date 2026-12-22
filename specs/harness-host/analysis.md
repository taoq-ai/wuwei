# Cross-artifact analysis

2026-12-22 · [Spec](spec.md) · [Contract](contracts/planner-host.md) · [Plan](plan.md) · [Tests](tasks.md)

| Requirement | Design coverage | Tasks | Outcome |
|---|---|---|---|
| FR-001 | Command file, skill mentions, charter and host selection | H1, H2, H8 | SC-001 |
| FR-002 | Per-session stamp, CLI warning and effect checks | H2, H3, H7 | SC-002 |
| FR-003 | Cited coverage, synchronous refusal and nonthrowing audit | H4, H5, H8 | SC-001, SC-002 |
| FR-004 | GitHub decisions, single-login setup and replay | H3, H6 | SC-003 |
| FR-005 | Seat proof, delivery and bounded reminder | H7, H8 | SC-004 |
| FR-006 | Mixed ledgers, verification, budget and live matrix | H2, H9 | SC-002, SC-004 |

## Consistency review

- B1 and D5 distinguish skill discovery from the command that starts the pass.
  The host supplies the missing OpenCode identity to [seat selection](../harness-adapters/spec.md).
- B2 and D1-D4 show why a session can keep working without doors. The CLI
  independently checks the current invocation. No idle alarm is promised.
  An already running call can finish. Missing evidence cannot earn new credit.
- B4 rules out local answers. Configured auto-approval remains separate. H3
  covers both immediate and deferred watch writes and H6 checks attribution.
- B6 proves launch and readback. C1 supplies read-only output. Neither alone
  proves a verdict. H7 requires a matching parent call and independent child proof.
- [The estimate](plan.md#complexity-tracking) fits the approved combined cap
  with 230 lines for the parallel seat work. The current line test still needs
  the approved update. This design adds zero runtime lines.

No unresolved design findings. The live checks qualify future implementations.
