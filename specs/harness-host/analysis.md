# Cross-artifact analysis

2026-12-22 · [Spec](spec.md) · [Contract](contracts/planner-host.md) · [Plan](plan.md) · [Tests](tasks.md)

| Requirement | Design coverage | Tasks | Outcome |
|---|---|---|---|
| FR-001 | Command file, skill mentions, charter and host selection | H1, H2, H8 | SC-001 |
| FR-002 | Single-use call stamp, CLI warning and effect checks | H2, H3a, H3b, H7c | SC-002 |
| FR-003 | Cited coverage, synchronous refusal and nonthrowing audit | H4, H5, H8 | SC-001, SC-002 |
| FR-004 | GitHub decisions, single-login setup and replay | H3b, H6 | SC-003 |
| FR-005 | Seat proof, exclusive claim file, report paths and orientation | H7c, H8 | SC-004 |
| FR-006 | Mixed ledgers, verification, budget and live matrix | H2, H9 | SC-002, SC-004 |

## Consistency review

- B1 and D5 distinguish skill discovery from the command that starts the pass.
  Each seat stays on its planner's harness. H7a and H7b are deferred.
- B2 and D1-D6 show why a session can keep working without doors. The CLI
  checks the token only under OpenCode. Native policy stays unchanged. No idle alarm is promised.
  An already running call can finish. Missing evidence cannot earn new credit.
- B4 rules out local answers. Configured auto-approval remains separate. H3b
  covers both immediate and deferred watch writes and H6 checks attribution.
- B6 proves launch and readback. C1 supplies read-only output. Neither alone
  proves a verdict. [E1](research.md#e1) shows why H7c alone consumes
  the proof once per job. Gate credit and bundle release require the recorded
  admission, verified child result and exclusive creation of the claim file by a stamped join.
  Release does not depend on a completion callback.
- [The estimate](plan.md#complexity-tracking) adds 220 lines and 22 for margin
  to the 4,378 base. Including 440 seat lines and 44 for their margin brings
  the total to 5,104. The approved
  combined cap is 7,000 (2026-12-28; 6,600 on 2026-12-25). This design adds zero runtime lines.

No unresolved design findings. The live checks qualify future implementations.
