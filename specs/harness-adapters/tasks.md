# Tasks: WUWEI harness adapters

[Spec](spec.md) · [Plan and estimates](plan.md#constitution-and-runtime-budget) · [Contract](contracts/harness-adapter.md)

## HARNESS-ISOLATION-WUWEI

- [x] T001 Compare cooperative gate proof with a whole-harness box and document residual risks.
- [x] T002 Rate each tool class, specify the host command, reference launcher and receiving update.
- [x] T003 Price one release and sequence its builds with the planner host.

Checks above cover the design. Each row below is a separate future item. Write
and run failing tests before implementation. Runtime filenames are under
`cli/wuwei/`. Test and fixture paths are repository relative.

## Build order

1. Start B1, S1, S5 and S6 independently. Use recorded streams and masked
   verdict fixtures for S5 and S6. [#1396](https://github.com/taoq-ai/wuwei/pull/1396)
   H1-H5 can proceed in parallel with seats, observing their own dependencies.
   Agree on [start and join](contracts/harness-adapter.md#start-and-join) with
   H3a and H7c before either side implements it. Test the actual after shape.
2. Run B1d as soon as B1a-c pass, using fixture renders, before completing
   S2-S7. Start B2a with a fixture bundle and B2b against a disposable origin.
   Integrate S2-S4 against the qualified B1 protocol. H6 can follow H3b.
3. Connect S7 after S2-S6 with H7c. H7c owns the single consume step and
   `tests/test_hybrid_gates.py`. H8 follows. Run S8's first full item with
   B1, B2, H1-H6, H7c, H8 and S1-S7 in place. Keep the receiving check even
   for a single publisher. Never count an unchecked push as the full item.
4. Repeat on remaining supported models and profiles, complete H9 and finish
   release documentation after the first item. Require all applicable controls
   before enabling a pin. Other platforms, harness selection and H7a-b can wait
   beyond release. Stage 1 is the boxed route and has no stage 2 dependency.

Coordinate the budget ruling and line test in `tests/test_setup.py`, `AGENTS.md`,
`docs/design.md` and `.specify/memory/constitution.md` with the first runtime
item. Recount including the sibling forwarder at each step. The [full estimate](plan.md#constitution-and-runtime-budget)
is about 6,155 lines, leaving about 45 under the approved cap of 6,200.

### Host installation

Keep the following files and tests in the host's versioned distribution outside
WUWEI. Each row is a separate review. Before S8 link the exact revision of each
file and test from [the reference page](podman.md), with the tested image,
client and profile digests. A sample launcher alone cannot qualify a host.

| Item | Files and change | First tests |
|---|---|---|
| B1a | US1. `box prepare`, `Containerfile`, `profile.json`, clone and private mounts | `tests/test_box.py::test_prepare_shared_head` below. Refuse reused IDs, links, special files, mismatched config, wrong source and missing history. |
| B1b | US1, US3. Relay in `box`, model and effort map, policy and host-only final digest | `tests/test_relay.py` compares a recorded client request including `max_completion_tokens` to policy. Check streaming, effort, key and route restrictions, split content and missing or altered final answer. |
| B1c | US1. Launch, effective isolation, READY, signal handling and orphan cleanup in `box` and host supervisor | `tests/test_box.py` runs the [isolation controls](#release-checks), checks gate discovery from an empty sibling folder and proves teardown on SIGTERM, SIGHUP, client loss and hard kill. |
| B1d | US1, US3. Host qualification suite and `qualified.json` | `tests/test_provider.py` runs one live builder and one live gate as below. Use isolated candidate pins for qualification. Only a passing B1 suite installs the digest pair. |
| B2a | US2. `import_bundle.py` inspects the released bundle in a disposable bare repository | `tests/test_import_bundle.py` covers the [import controls](#publication-suite) with no live ref changes. |
| B2b | US2. Trusted publishing repository and `hooks/pre-push`, planner instructions in `charters/planner.md` | `tests/test_publication.py` runs the [receiving races](#publication-suite) through the intended transport and normal planner doors. |

Start `test_prepare_shared_head` with an empty jobs root. Admit two repositories
sharing a head with distinct source locations, base history selections, review
markers and config. Record the actual fetch source for each. Run prepare twice
with fresh IDs, inspect the staged trees and follow each through READY with
B1c. Assert the admitted source, base, head, role, brief digest, config and data
for each job. Swap each argument or staged input independently in S4's replay.
Require refusal before brief delivery even when both heads match.

### WUWEI implementation

| Item | Files and change | First tests |
|---|---|---|
| S1 | US1, 2 lines. Typed Bash in `guards.py`. | `tests/test_guards.py` and `tests/test_hook.py` refuse arrays, objects, null and absent commands without dispatch. Add an array to `tests/fixtures/routes.json`. |
| S2 (built, 42 lines) | US1, 40 lines. Share `agents.py` charter assembly. Add [tool table](plan.md#s2-tool-table) and render in `seat.py`. | `tests/test_seat.py` checks five exact profiles, missing grants, immutable config, local-only builder, text-only verdicts, preserved probe duties and byte-identical native renders. |
| S3 (built, 119 lines) | US1-US2, 86 lines. Start arguments in `__main__.py`, admission and target binding in `seat.py`. | `tests/test_seat.py` rejects wrong host, stamp, item, role, holder, plan, lane, andon, missing quotes, wrong repo, ref or head, default destination and stale brief. Verify no dispatch. |
| S4 | US1-US2, 100 lines. Qualification, prepare and bounded host exchange in `seat.py`, doctor in `setup.py`. | `tests/test_seat.py::test_no_code_without_confinement` tries missing or replaced command, config, environment and CLI overrides, extra tools, bad pin, reused box, wrong READY and raw execution. Assert zero briefs, publications and credits. Test shared head, timeout, overflow, interrupted teardown, reap and stderr separation. `tests/test_setup.py` distinguishes qualified, missing and stale without changing pins. |
| S5 | US3, 54 lines. Parse live completion in `seat.py`. Own `tests/fixtures/opencode/inventory.json`, recorded streams and live inventory driver in `tests/test_seat.py`. | Replay the [recordings](research.md#e-long-shell-calls-and-final-text) including stop, wait, second turn, repeated waits, missing final stop and completed nonzero probes. Reject unknown or denied tools, provider error after progress, mixed sessions, trailing work, signal, malformed frames and wrong or absent upstream digest. Check split text and forged tool output. |
| S6 (built, 77 lines) | US3, 74 lines. Bind gate identity in `seat.py`, exclusive publish in `ws.py`, share `hook.py` finish. Keep internal. | `tests/test_seat.py` and `tests/test_evidence.py` exercise all gates, builder impersonation, exact masked bytes, links, races, failed writes, ancestry, rewrite and supersession. |
| S7 | US2-US4, 84 lines. Worker, staged result and join in `seat.py` and `__main__.py`. | `tests/test_seat.py` checks start return, lost shell, live poll, worker death, deadline, concurrent finish and one stop. With H7c test moved start, running then successful join, replay and concurrent joins. No credit or bundle on OFF, stale, wrong parent, clock, command, digest, candidate, truncation, nonzero or null exit, moved join or lost callback. |
| S8 | US4, zero runtime lines. Update `docs/design.md`, `SECURITY.md`, `charters/planner.md`, `skills/wuwei-run/SKILL.md` and `tests/test_seat.py`. Run both live suites and the full item below. | Require all release controls, `tests/test_charters.py`, `tests/test_setup.py` and `tests/test_release.py`. Replay native answer and idle cases and repeat on OpenCode. Enable only passing pins. |

## Publication suite

In a disposable origin accept creation and strict fast-forward. Reject extra
refs, corrupt objects, missing prerequisites, unrelated, unchanged and divergent
tips, linked or oversized output, hidden intermediate scope violations, rename
sources, protected files and secrets. Verify exact OID and branch. Refuse missing
or inactive hook, wrong remote, extra or empty updates and unqualified receiver.

In `test_receive_requires_bound_old_tip` pause after the planner's final check.
Create the absent branch at the assigned base or advance the existing branch to
an ancestor of the proposed tip. Resume. Require hook rejection even though a
normal push would fast-forward. Repeat **after advertisement**, moving, creating
or deleting the destination while the hook holds the push. Require receiver
rejection under lock. Verify the competing writer's exact state survives. Run a
positive control for each case. Repeat against the intended transport before use.

## Release checks

Verify the [versioned host files and tests](#host-installation) against the
installation before running the live suites. Record commit links, binary and
profile digests and the test results with the reference implementation.

B1a-c use synthetic fixtures and a scripted provider. Check effective rootless identity,
mounts, capabilities, no new privileges, credentials, inherited handles, metadata
services, alternate transports, DNS, IPv6, UDP, host and sibling markers, resource
ceilings, cancellation and orphan cleanup. Exercise direct egress and relay
method, route, model, policy, oversized body, redirect, TLS, spend and key leakage
controls. Test cold helpers and config discovery including project plugins,
instructions, provider and cache loading. Never trust a clean exit as proof.

S8 runs both live suites in `tests/test_seat.py` per pin and profile. Repeat on
binary, image, helper, provider, schema or policy changes. A skip leaves the
affected route disabled.

1. `test_boxed_tool_surface` records **every** model request from cold start
   through follow-up turns for all five roles. Match the S5 schemas exactly for
   read, glob, grep and shell, requested variant, primary and fixed title. Force
   absent names including write, edit, MCP, skill, web, question, session,
   worktree and subagent. Check independent process, write and connection traces.
   Confirm genuine commands run only inside. Emit synthetic verdict frames on
   ordinary tool stdout and stderr. Verify neither becomes assistant text and
   no tool inherits the protocol pipe. Kill the harness, alter a disposable
   session store, replay saved output and feed false test results. Require a
   mismatch with the host's upstream digest to void an otherwise valid stop.
   Confirm no store-only, dead or replayed run counts. Document deliberate same-account
   impersonation and judgment limits separately. Repeat with unavailable audit
   data and nested containers. No extra authority or clean claim for a missing check.
2. `test_planner_writes_verdict` runs each primary at a fixed head through the
   OpenCode planner. Hold the foreground join's after callback, drop it, then
   repeat with a new job. Check zero verdict files before the successful record,
   then exact path, masked bytes, SHA256, one `source=opencode` attest, strict
   evidence and one delivery. Exercise PASS, FIX, ESCALATE, changed head,
   wrong gate, item, PR, box, job, duplicate headers, file directive, missing
   acceptance, Breaking or Trust, exhausted suffixes and replaced bytes.
   Verify independent probes, failed mandatory evidence leaving a gap, and no
   gate from a builder. Confirm requested settings only.

### Live provider and full item

B1d runs the reference host against real OpenRouter with a spend-capped key,
provider-cleared fixtures and no user sessions. Require one builder commit and
bundle and one gate running an offline probe and returning matching final text.
Check the controls below on this pair before completing S2-S7. Remove stale
qualification on failure. S8 repeats them for each intended model
and effort on planner and seat routes. Verify actual tool calling, schemas,
argument round trips, multi-turn results, streaming text and tool fragments,
finish reasons, interruptions, retries and errors. Check the effective provider
route, allowed upstreams, fallback restrictions and data policy including
retention and training settings. Require evidence of enforcement and rejection
of disallowed settings. Keep secrets out of fixtures and reports. Scripted
responses and requested model names alone cannot qualify a route.

Run `test_opencode_full_item` in a designated integration repository with the
qualified provider. From OpenCode run a plan pass, add and approve a full code item
through the configured owner channel, start and join a boxed OpenCode builder,
validate and publish the bundle, open a draft and run arch, quality, security
and goal in separate OpenCode boxes at the pushed SHA. Join each gate separately.
Use at least one different model from the builder. Require working tests, mutants, scanner and real goal probes.
Exercise a fix and fresh head checks. Verify four current passes, normal CI,
threads, reviewer and applicable owner review, ready and guarded merge from the
OpenCode planner. Confirm the merge at the code host and check the ledger.
No alternate harness, exception, administrative bypass or manual verdict.

## Verification for each build

Run `python3 -m pytest -q`. For guard or hook changes compare the route corpus on main
and the branch. Record SHA256 and every changed verdict, reason or target. Repeat at
review. Follow [AGENTS.md](../../AGENTS.md) for parsing and normalization probes. Rebuild
agents after charter changes and check the vendored copy.
