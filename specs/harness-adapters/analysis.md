# Cross-artifact analysis

2026-12-22 · [Requirements](spec.md) · [Contract](contracts/harness-adapter.md) · [Plan](plan.md) · [Tasks](tasks.md)

| Requirement | Design decision | Verification | Outcome |
|---|---|---|---|
| FR-001 | Same harness, typed Bash and shared charters | S1-S3 corpus, renders and host checks | SC-001 |
| FR-002 | Qualified prepare and launch for every primary | B1, S2-S5, S8 live inventory and isolation | SC-002 |
| FR-003 | Admission, live text, upstream digest, join and exclusive planner file | H7c, S5-S8 negative proofs, strict evidence and delivery | SC-003 |
| FR-004 | Native doors preserved, OpenCode planner joins the call | S1, H1-H9, S7-S8 replay | SC-004 |
| FR-005 | Untrusted bundle, strict ancestry and old-value check at receive | B2 disposable origin races and S8 publication | SC-005 |
| FR-006 | One release shared with the planner host | S8 full item and combined count | SC-006 |

## Acceptance mapping

1. The [door table](contracts/harness-adapter.md#door-coverage) rates both shipped
   seat classes. Local attempts and remote effects have separate rows.
2. Stage 1 is the boxed route. Every role can run code and write files inside
   the box with `shell`. `test_boxed_tool_surface`
   proves the exact four-name inventory on each request and checks actual effects.
3. [Attestation](plan.md#attestation) binds the start admission to the foreground
   join records, role, item, head and planner-selected file. A malicious same-account
   process can still falsify content inside its own review.
4. No stage 2 tasks exist. `test_no_code_without_confinement` covers refusal
   before brief delivery. The host command and sibling join are release dependencies.
5. The [combined estimate](plan.md#constitution-and-runtime-budget) is 5,038
   plus a reserve of 66 before the build. The recount of 2026-12-23 is 5,441, within the
   combined cap of 5,600 lines the owner approved that day.
   On 2026-12-24 the owner raised the combined cap to 6,200 lines
   on 2026-12-25 to 6,600
   and on 2026-12-28 to 7,000.
6. `test_opencode_full_item` requires a confirmed merge after a real build and
   all four gates in OpenCode. A docs-only item would miss the execution proof.

This is a design review. [C4](research.md#c-headless-seats) showed transport.
The [Git replay](research.md#publication-replay) exercised a local ref transaction.
Neither qualifies the integrated host, relay, provider, importer or evidence writer.
