# Tasks: WUWEI harness adapters

[Spec](spec.md) · [Plan and estimates](plan.md#constitution-and-runtime-budget) · [Contract](contracts/harness-adapter.md)

## HARNESS-ISOLATION-WUWEI

- [x] T001 Compare reader, boxed builder and executing gate boundaries against the [measurements](research.md#measurements-2026-12-22).
- [x] T002 Rate the doors and specify the evidence, import and release checks.
- [x] T003 Split the builds and reconcile their estimates with the shared cap.

Checks above cover the design. Each row below is a separate future item. Write and run
the failing tests first. Verify the failure before implementing. Runtime paths refer to
`cli/wuwei/`. Keep the launcher unavailable until the complete stage passes.

## Stage 1. Read-only seats

Build R1-R6 in order. Stage 1 has no B1, E1 or planner-host dependency. Coordinate the
approved budget update once in `tests/test_setup.py`, `AGENTS.md`, `docs/design.md` and
`.specify/memory/constitution.md`. Recount net physical lines at each step.

| Item | Change | First tests |
|---|---|---|
| R1 | US1, 15 lines. Add raw lookup in `__main__.py`, selection instructions in `charters/planner.md` and typed Bash dispatch in `guards.py`. | `tests/test_setup.py` checks tier, role, malformed and unset. `tests/test_guards.py` and `tests/test_hook.py` refuse arrays, objects, null and absent commands without dispatch. Add an array to `tests/fixtures/routes.json`. |
| R2 | US1, 34 lines. Share `agents.py` charter assembly. Add the pinned row, grant intersection and static profile in `seat.py`. | `tests/test_seat.py` checks exact policy order globally and per role, disabled helpers, clean environment, no write instructions or added grant. Compare both native renders byte for byte. |
| R3 | US1, 50 lines. Prepare internal CLI arguments, admission and literal export. | `test_no_code_without_confinement` rejects builder, executing roles, wider grants and unknown profiles via config, environment and CLI. Reject wrong item, holder, quotes, ref, digest or provider before spawn. Test raw blobs against attributes, links, gitlinks, collisions and unsafe paths. |
| R4 | US1, 24 lines. Install the fixed Linux file profile in the child. | In a disposable tree test every failed setup step, missing ABI, read-only inputs, private writes and denied real-home and state reads. Require zero brief deliveries on failure. |
| R5 | US1-US2, 36 lines. Add timed run, private pipe and final-text selection. | Simulate multiple messages, split text, denied tool with exit 0, unknown tool, mixed sessions, malformed stream, missing stop, tool output posing as text, provider error after progress, signal, cancellation and timeout. Only a complete success returns text. |
| R6 | US2, 67 lines. Bind launch and measurement data, extend `ws.py` for exclusive publication, share `hook.py` finish checks and expose the command. | Test only arch reaching the writer. Replay wrong identities, missing or stale measurements and every other role. Check strict evidence, ancestry, rewrite, concurrent names and one delivery. Run both live tests below before release. |

For R1, exercise `wuwei config telemetry off` with both the current writer and a 5.12.0
fixture. The tier row, a conflicting role row and a multiword model setting must survive.
Compare model advice, doctor and status with a model-only control. Replay planner selection
through conflicting standards, standards alone and host alone. Require a matching explicit
rule and brief note before retry. A malformed match, failed isolation or door denial never
switches. Replay owner answers and idle events on both planners.

### Stage 1 release tests

Run in `tests/test_seat.py` with the pinned binaries and a scripted provider. Repeat for
each supported provider profile and each change of binary, schema or policy. A skipped
or failed control keeps that entry disabled. Never run these probes on user sessions.

1. `test_read_only_tool_surface` records every model request from an empty cache. Require
   exactly `read`, `glob`, `grep` with expected schemas. Confirm role text, brief on stdin,
   requested variant and no title call. Check successful reads, first grep and glob.
   Force absent names including shell, edit, write, skill, execute, MCP, worktree, session,
   web, questions and subagent. Check markers and process, write and connection traces,
   independently of status. Include LSP-triggering files, `.gitattributes`, project config,
   plugins, skills and root and nested instruction files. Require no automatic export
   content in the first request or instructions after reading beside a nested file.
   Use inert markers distinct from the supplied diff. No download, Git invocation,
   unexpected helper, extra endpoint, seat-supplied execution or seat-directed write.
   Test traversal, search options and a test-only outside link. Open the harness path
   rule in a separate control to prove Landlock still hides state and home. Reproduce
   proc visibility and binary refusal with synthetic data.
2. `test_planner_writes_verdict` runs both planners on a fixed head with measured inputs.
   Check no file before planner publication, then exact masked bytes and SHA256, one
   `source=opencode` attest, one strict evidence result and one report. Check requested
   settings only. Remove the export and replay. No new credit. Exercise FIX and PASS,
   supersession, changed head, duplicate headers, path directives, missing Breaking or
   acceptance, links, collisions, occupied names, interrupted writes and database edits.
   Goal PASS and a forged arch header on an advisory run produce no file or attestation.

## Independent host integration

B1 (US3, zero runtime lines). Publish the [box contract](contracts/harness-adapter.md#boxed-builder)
and conformance fixtures. The host tests no publication credentials, host mounts or
external connections beyond the model relay, including TLS and key handling, and enforces
resource limits. Against a disposable origin accept one valid descendant. Reject linked
or oversized output, corrupt objects, missing prerequisites, extra refs, unrelated or
unchanged tips, scope violations and a moved destination. Check no live ref changes
on rejection. A normal push meets the planner's doors. Box reports never count.

## Deferred execution

E1 (US4, zero runtime lines). Research only. Repeat [A4](plan.md#executing-reviewers)
with shell, server helper and MCP controls. Verify no competing approval, forged frame,
outside preview disclosure or protected write. Test cache and provider loading, higher
priority config, database event forgery, saved permissions and reload. Test sockets,
alternate transports, allowed-port services, proxies, DNS and UDP. Measure residuals.

Require full input including cwd for shell, edit, write, explicit MCP, subagent and late
child shell. Use independent markers and a disposable origin to verify zero effects on
reject, silence or lost client and exactly one on allow once. Repeat after previously
approved work. Check worktree aliases, opaque arguments, late requests and child identity.
Repeat the live attribution test with the actual executing gate requirements. Any failure
keeps execution disabled. Request upstream attach support and return with measurements
and a fresh estimate before proposing a build.

## Verification for each build

Run `python3 -m pytest -q`. For guard or hook changes compare the route corpus on main
and the branch. Record SHA256 and every changed verdict, reason or target. Repeat at
review. Follow [AGENTS.md](../../AGENTS.md) for parsing and normalization probes. Rebuild
agents after charter changes and check the vendored copy.
