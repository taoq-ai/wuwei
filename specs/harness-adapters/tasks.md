# Tasks: WUWEI harness adapters

[Spec](spec.md) · [Plan and estimates](plan.md) · [Contract](contracts/harness-adapter.md)

## Phase 1. HARNESS-DESIGN-WUWEI

- [x] T001 Resolve the target and assumptions in `spec.md` against [research](research.md) and both spikes ([first](https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868), [ACP](https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7920048342)).
- [x] T002 Map three harnesses, failure behavior and write authority in `contracts/harness-adapter.md` and `plan.md`.
- [x] T003 Price and sequence both implementation items below. Check traceability in `analysis.md` and `checklists/requirements.md`.
- [x] T004 Resolve F1-F9 in [spec.md](spec.md#fable-cross-check) and revise the evidence boundary and budget.

Only design work is checked here. The following tables are backlogs for separate items. Each row
starts with a failing test, run for the stated reason before implementing the smallest change.
Paths are repository-relative. IDs match the line estimates in the plan.

## Phase 2. HARNESS-DOORS-WUWEI

The owner approved 4,800 lines on 2026-12-21. Align `AGENTS.md`, `.specify/memory/constitution.md`,
`docs/design.md` and the physical-line test in `tests/test_setup.py` in this phase.

| ID | Story and implementation | Tests and expected results |
|---|---|---|
| D1 | US1. Share charter bodies in `cli/wuwei/agents.py`. Select the [verdict instructions](plan.md#gate-output) in `charters/_gate.md` by harness. Render primary roles, reviewed grants and immutable ask policy in `cli/wuwei/seat.py`. | `tests/test_setup.py`, `tests/test_codex.py` and `tests/test_seat.py` check role text, no grant widening, no changed native output and refusal on conflicting config. |
| D2 | US1. Map shell, edit, write, MCP and subagent requests in `cli/wuwei/seat.py` for `cli/wuwei/hook.py`. Replace Bash coercion in `cli/wuwei/guards.py` pre_tool with a 2-3 line type check and dispatch. | `tests/test_hook.py` replays `tests/fixtures/harness-adapters.json` through handle on all routes for each door, comparing verdicts, masked reasons and rows. Reject bad cwd, missing arguments, unknown tools and unreadable evidence. Add an array command with verdict refusal to `tests/fixtures/routes.json`. In `tests/test_guards.py` use JSON for unique keys and test IDs and send that row through pre_tool, since direct bash skips validation. Test null, object and missing command too. |
| D3 | US1. Implement bounded ACP stdio, pending IDs, permission dispatch and child tracking in `cli/wuwei/seat.py`. | `tests/test_seat.py` uses a fake server with shuffled options, interleaved calls and a late child under the parent ID. Verify only allow_once or reject_once, no fall-through on malformed frames, duplicate IDs, wrong child, lost pipe, missing option, stalled reader or timeout. |
| D4 | US1. Expose `wuwei seat <harness>` in `cli/wuwei/__main__.py`. Add the per-harness table, Landlock launcher and ACP handshake in `cli/wuwei/seat.py`. Report coverage in `cli/wuwei/setup.py`. | `tests/test_seat.py` withholds the brief on unsupported ABI, writable policy, auto approval, stale grants, failed initialization or wrong mode, model or effort. Run live controls below. |
| D5 | US3. Map SessionStart and PostToolUse, queue masked reasons and keep planner Stop behavior in `cli/wuwei/seat.py` and `cli/wuwei/hook.py`. | `tests/test_hook.py` and `tests/test_seat.py` check a cancelled turn followed by the reason once, repeated refusals, external interruption, anonymous answers, child events after end_turn, incomplete drains, audit faults and reminder recursion. |
| D6 | US1. Add 30 net lines for [seat selection](plan.md#one-process-per-seat). Detect the host in `cli/wuwei/hook.py`, implement two-word harness lookup and switch recording in `cli/wuwei/__main__.py` and cover switch in `cli/wuwei/guards.py` alongside other planner writes. Teach `charters/planner.md` the lookup, prose fallback, route and retry rules. | `tests/test_hook.py` checks both roots, environment fallback and unknown host. `tests/test_setup.py` and `tests/test_codex.py` check tier over role, unset, malformed matches without fallback and unchanged multiword models. `tests/test_plan.py` checks one masked note, unchanged item and no write for missing item or blank reason. `tests/test_guards.py` refuses a seat's switch. |

For D6 in `tests/test_setup.py`, run `wuwei config telemetry off` through both the current
writer and a fixture pinned to the 5.12.0 read, filter and rewrite path. Start each with the
[example rows](spec.md#seat-harness-selection) and a conflicting role default. Verify telemetry
changed, all three TOML values survived and `wuwei config --harness builder full` still returns
`claude`. Compare released model advice, doctor and status with a model-only control.

Replay a D6 planner launch with conflicting config and standards, then remove config,
then remove the standards default. Check the chosen routes in order. With a matching rule,
simulate a missing primary mode and verify the item note precedes fresh admission. Repeat
without the rule, with failed isolation and with a failed note write. Expect no retry in each
case. This exercise checks charter use separately from runtime tests.

ACP under Landlock is unmeasured. For D4 run each pinned ACP release under Landlock with a
disposable origin, stub programs and a logging MCP fixture. For each of the five classes require a
request with complete raw input, a refusal with zero effects and a harmless control running once.
Include late child shell, both argument orders missed by the config rule, exit and silence
while awaiting permission,
and attempts to widen permissions via role, project config, reload and persisted decisions.
Test unmapped tools stay disabled. Do not send a probe on ordinary launches.

## Phase 3. HARNESS-ATTEST-WUWEI

| ID | Story and implementation | Tests and expected results |
|---|---|---|
| A1 | US2. Bind the verdict path before rendering a gate. Bind planner, brief, role, job, repository, head and root session around D4 admission in `cli/wuwei/seat.py`. | `tests/test_seat.py` on a real Linux host compares unrestricted and confined same-user writes. Permit seat output. Deny ledger append, truncate, create, link, rename, planner signal and access to planner handles. Reject a writable ancestor, inherited write handle or tool access to ACP descriptors. |
| A2 | US2. Capture root chunks and completion in `cli/wuwei/seat.py`. Import one masked verdict snapshot via `cli/wuwei/ws.py`. | `tests/test_seat.py` rejects mixed roots, child text, tool output, cancelled or partial turns, pending work, failed exit, stale files, traversal, links, collisions and mismatched cross-checks. SQLite alone earns nothing. A later rewrite cannot change the planner record. |
| A3 | US2. Share the external finish in `cli/wuwei/hook.py` using `cli/wuwei/ws.py` records and existing `cli/wuwei/evidence.py` readers. | `tests/test_companion.py`, `tests/test_codex.py`, `tests/test_evidence.py` and `tests/test_seat.py` cover both planners, gate, item, head, repo, PR, quotes, hash, rewrite, masking and simultaneous retries. Require one counted pass and one report on success, none on failed proof. |

### Gate hand-off release test (D1, D4, A1-A3)

In `tests/test_seat.py`, run the pinned ACP server under Landlock for each planner (Claude Code
and Codex) in separate fixtures. For all four sentinels, render D1 for a fixed item and head.
Check the target gives only the seat-relative write path and matching final line. Compare both
native renders with their unchanged absolute instructions. Run the arch PASS case with a free
name and again with the original name occupied. In the latter case require `-2.md` in both
rendered paths and leave the original bytes intact.

1. Have the confined primary use `write` at the rendered path with the required quotes and
   `Breaking: no`. Confirm the planner file is absent. Capture the exact rendered final line
   from the root stream through clean exit. Feed that report and file unchanged through A2 and A3.
2. Remove the seat checkout. Check the planner copy against the masked bytes and the sole
   `source=acp` attest row's path and SHA256. Require exactly one PASS from
   `evidence.verdicts(..., strict=True)` and one delivered report per planner, even after replay.
3. In fresh cases substitute the native absolute line, omit the item, swap the head or plant a
   destination after launch. Require no attestation and no overwrite. Repeat A1's isolation
   checks from a real tool in the same profile, including attempts to reopen the ACP pipes or
   inject a frame. Any failure or skipped live control keeps credit disabled.

## Dependencies and verification

D1 and D2 fixture work can proceed independently. D3 uses D2, D4 needs D1 and D3, D5 uses D4. Run D6 with D4 before release.
Demonstrate US1 before granting any credit. A1 builds on D4, A2 needs A1 and D5, A3 needs A2.
Keep the target disabled for credit until the live isolation and stream cases pass.

For each implementation item run `python3 -m pytest -q`. For hook or guard changes run
`tests/fixtures/routes.json` on main and the branch, publish its SHA256 and every changed verdict,
reason or target. Repeat at review. Follow [AGENTS.md](../../AGENTS.md) for parsing and
normalization probes, including network and infrastructure checks. Refresh the vendored copy
and verify parity. Repeat live controls on harness upgrades.
