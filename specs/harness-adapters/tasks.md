# Tasks: WUWEI harness adapters

[Spec](spec.md) · [Plan and estimates](plan.md) · [Contract](contracts/harness-adapter.md)

## Phase 1. HARNESS-DESIGN-WUWEI

- [x] T001 Resolve the target and assumptions in `spec.md` against [research](research.md) and the [spike](https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868).
- [x] T002 Map three harnesses, failure behavior and write authority in `contracts/harness-adapter.md` and `plan.md`.
- [x] T003 Price and sequence both implementation items below. Check traceability in `analysis.md` and `checklists/requirements.md`.

Only design work is checked here. The following tables are backlogs for separate items. Each row
starts with a failing test, run for the stated reason before implementing the smallest change.
Paths are repository-relative. IDs match the line estimates in the plan.

## Phase 2. HARNESS-DOORS-WUWEI

After owner approval, align `AGENTS.md`, `.specify/memory/constitution.md`, `docs/design.md` and
the physical-line test in `tests/test_setup.py`. Count the one shipped shim once. Without approval
the current limits stand.

| ID | Story and implementation | Tests and expected results |
|---|---|---|
| D1 | US1. Add `--opencode` in `cli/wuwei/__main__.py`, render from `charters/` in `cli/wuwei/agents.py` and install roles, shim and restrictions in `cli/wuwei/setup.py`. | `tests/test_setup.py`, `tests/test_codex.py` check eight bodies, grant narrowing, settings preserved, no Claude side effects, repeat init, conflict and drift. |
| D2 | US1. Normalize and reply in `cli/wuwei/hook.py` beside `codex()`. Feed existing `cli/wuwei/guards.py` checks. | `tests/test_hook.py`, `tests/test_guards.py` replay `tests/fixtures/harness-adapters.json` through handle and stdin. Compare three decisions, reasons and masked rows. Deny list commands, invalid cwd, partial moves, wrong roles, malformed MCP, unknown tools and unreadable evidence. |
| D3 | US1. Register and forward in `hooks/opencode.ts` per contract. | `tests/test_opencode.py` exercises the installed plugin with a stub hook. Throw on missing binary, exit 1/2, signal, timeout, empty, malformed or miscorrelated reply and unsupported ask. Permit a real harmless call. |
| D4 | US1. Add supervised startup in `cli/wuwei/__main__.py` and `cli/wuwei/opencode.py` and live coverage diagnostics in `cli/wuwei/setup.py`. | `tests/test_opencode.py` runs pinned root and child controls with a disposable origin. Prove refusal and row, then no task release on missing, broken or swallowing plugin, stale nonce, changed config or permission-only denial. Check no real ref changed. |
| D5 | US3. Route start, completed parts, questions, idle and one-time delivery in `cli/wuwei/hook.py` and D3 callbacks. | `tests/test_hook.py`, `tests/test_opencode.py` cover out-of-order results, missing IDs, anonymous and cancelled answers, repeats, child idle, stop recursion, interruption and masked audit failure. |

## Phase 3. HARNESS-ATTEST-WUWEI

| ID | Story and implementation | Tests and expected results |
|---|---|---|
| A1 | US2. Bind planner launch, job, profile, argv, role and brief before release in `cli/wuwei/opencode.py` and `cli/wuwei/__main__.py`. | `tests/test_opencode.py` requires a real isolated host case. Seat can write its output but cannot create, append, rename or replace planner evidence, reach its handles or change the launch. Same-user and unavailable isolation get no credit. |
| A2 | US2. Join ordered parts, idle, process completion and isolated verdict import in `cli/wuwei/opencode.py`. | `tests/test_opencode.py` rejects mixed sessions, tool text as final, truncation, nonzero exit, stale output, links and mismatched store. Rewrite SQLite after capture and verify the original row stays unchanged. Store alone never counts. |
| A3 | US2. Share the external finish in `cli/wuwei/hook.py` using `cli/wuwei/ws.py` records and existing `cli/wuwei/evidence.py` readers. | `tests/test_companion.py`, `tests/test_codex.py`, `tests/test_evidence.py` and `tests/test_opencode.py` check both planner directions, strict gate, item, head, repo, quotes, changed path, masking, concurrent replay and exactly one counted pass and report. |

## Dependencies and verification

D1 and D2 fixture work can proceed independently. D3 uses D2, D4 needs D1 and D3, D5 uses D4.
Demonstrate US1 before granting any credit. A1 builds on D4, A2 needs A1 and D5, A3 needs A2.
Keep the target disabled for credit until the live isolation and stream cases pass.

For each implementation item run `python3 -m pytest -q`. For hook or guard changes run
`tests/fixtures/routes.json` on main and the branch, publish its SHA256 and every changed verdict,
reason or target. Repeat at review. Follow [AGENTS.md](../../AGENTS.md) for parsing and
normalization probes, including network and infrastructure checks. Refresh the vendored copy
and verify parity. Repeat live controls on harness upgrades.
