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

Start B1 immediately to expose isolation or provider blockers. Run B2 after B1.
In parallel build S1-S6 in order and [#1396](https://github.com/taoq-ai/wuwei/pull/1396)
H1-H7. Agree on the S7 receipt with H7 before implementing either. Join at S7
after S6 and H7. Finish H8-H9 and S8 with both host controls passing. Ship only
after S8. No earlier reader milestone or later execution dependency.

| Item | Files and change | First tests |
|---|---|---|
| B1 | US1, US3. Turn [podman.md](podman.md) into a qualified host installation. Add host-owned `box`, `Containerfile`, `profile.json` and `tests/test_box.py` outside WUWEI. | In that suite run the isolation and relay controls below with a scripted provider. Prove a builder commit and a real offline gate probe. Fail missing controls before the brief. |
| B2 | US2. Host-owned `import_bundle.py`, trusted `hooks/pre-push` and `tests/test_import_bundle.py`. Planner instructions in `charters/planner.md`. | Run the disposable [publication suite](#publication-suite). Verify unchanged live refs on rejection and ordinary planner doors on success. |
| S1 | US1, 15 lines. Raw lookup in `__main__.py`, selection in `charters/planner.md`, typed Bash in `guards.py`. | `tests/test_setup.py` covers tier, role, malformed and unset. `tests/test_guards.py` and `tests/test_hook.py` refuse arrays, objects, null and absent commands without dispatch. Add an array to `tests/fixtures/routes.json`. |
| S2 | US1, 27 lines. Share `agents.py` charter assembly. Add pinned table and grant intersection in `seat.py`. | `tests/test_seat.py` checks five exact profiles, immutable config, local-only builder, text-only verdicts, preserved probe duties and byte-identical native renders. |
| S3 | US1-US2, 37 lines. Internal arguments in `__main__.py`, admission and target binding in `seat.py`. | `tests/test_seat.py` rejects wrong item, role, holder, plan, lane, andon, missing quotes, wrong repo, ref or head, default destination and stale brief. Verify no dispatch. |
| S4 | US1-US2, 35 lines. Add bounded host exchange and cleanup in `seat.py`. | `tests/test_seat.py::test_no_code_without_confinement` tries missing or replaced command, config, environment and CLI overrides, extra tools, bad pin, reused box, wrong READY and raw execution. Assert zero briefs, publications and credits. Test timeout, overflow, interrupted teardown and stderr separation. |
| S5 | US3, 30 lines. Parse live completion in `seat.py`. Own `tests/fixtures/opencode/inventory.json` and the live inventory driver in `tests/test_seat.py`. | In `tests/test_seat.py` replay split text, multiple turns, forged tool text, denied or unknown tool at exit zero, provider error after progress, missing stop, mixed sessions, trailing work, signal and malformed frames. Only complete live output qualifies. |
| S6 | US3, 60 lines. Bind gate identity in `seat.py`, exclusive publish in `ws.py`, share `hook.py` finish. Keep internal. | `tests/test_seat.py` and `tests/test_evidence.py` exercise all gates, builder impersonation, receipt-independent writer unit cases, exact masked bytes, links, races, failed writes, ancestry, rewrite and supersession. |
| S7 | US2-US4, 24 lines. Stage by job in `seat.py`, join H7 in `hook.py`, wire foreground CLI in `__main__.py` behind qualification. | `tests/test_hybrid_gates.py` and `tests/test_seat.py` check no credit or released bundle before recorded after, then one result. Reject replay, detached, stale, OFF, wrong parent, clock, command, digest, candidate, truncation, nonzero exit and lost callback. |
| S8 | US4. Update `docs/design.md`, `SECURITY.md`, `charters/planner.md`, `skills/wuwei-run/SKILL.md` and `tests/test_seat.py`. Run both live suites and the full item below. | Require all release controls, `tests/test_charters.py`, `tests/test_setup.py` and `tests/test_release.py`. Enable only passing pins. |

Coordinate the approved budget update once in `tests/test_setup.py`, `AGENTS.md`,
`docs/design.md` and `.specify/memory/constitution.md` with the first runtime item.
Recount physical lines including the sibling forwarder at each step.

For S1 round-trip `wuwei config telemetry off` through current and 5.12.0 writers
with conflicting harness rows and multiword model settings. Compare model advice,
doctor and status to a model-only control. Replay conflicting standards, host alone,
unknown host and explicitly authorized switches. No switch after a denial.
Replay answer and idle cases on existing planners and again on OpenCode in S8.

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

B1 uses synthetic fixtures, no user sessions. Check effective rootless identity,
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
   read, glob, grep and bash, requested variant, primary and fixed title. Force
   absent names including write, edit, MCP, skill, web, question, session,
   worktree and subagent. Check independent process, write and connection traces.
   Confirm genuine commands run only inside. Emit synthetic verdict frames on
   ordinary tool stdout and stderr. Verify neither becomes assistant text and
   no tool inherits the protocol pipe. Kill the harness, alter a disposable
   session store, replay saved output and feed false test results. Confirm no
   store-only, dead or replayed run counts. Document deliberate same-account
   impersonation and judgment limits separately. Repeat with unavailable audit
   data and nested containers. No extra authority or clean claim for a missing check.
2. `test_planner_writes_verdict` runs each primary at a fixed head through the
   OpenCode planner. Check zero files before the successful post-tool record,
   then exact path, masked bytes, SHA256, one `source=opencode` attest, strict
   evidence and one delivery. Exercise PASS, FIX, ESCALATE, changed head,
   wrong gate, item, PR, box, job, duplicate headers, file directive, missing
   acceptance, Breaking or Trust, exhausted suffixes and replaced bytes.
   Verify independent probes, failed mandatory evidence leaving a gap, and no
   gate from a builder. Confirm requested settings only.

### Live provider and full item

OpenRouter is unmeasured. Use provider-cleared fixtures for each intended model
and effort on planner and seat routes. Verify actual tool calling, schemas,
argument round trips, multi-turn results, streaming text and tool fragments,
finish reasons, interruptions, retries and errors. Check the effective provider
route, allowed upstreams, fallback restrictions and data policy including
retention and training settings. Require evidence of enforcement and rejection
of disallowed settings. Keep secrets out of fixtures and reports. Scripted
responses and requested model names alone cannot qualify a route.

Run `test_opencode_full_item` in a designated integration repository with the
qualified provider. From OpenCode run a plan pass, add and approve a full code item
through the configured owner channel, launch a boxed OpenCode builder, validate
and publish the bundle, open a draft and run arch, quality, security and goal
in separate OpenCode boxes at the pushed SHA. Use at least one different model
from the builder. Require working tests, mutants, scanner and real goal probes.
Exercise a fix and fresh head checks. Verify four current passes, normal CI,
threads, reviewer and applicable owner review, ready and guarded merge from the
OpenCode planner. Confirm the merge at the code host and check the ledger.
No alternate harness, exception, administrative bypass or manual verdict.

## Verification for each build

Run `python3 -m pytest -q`. For guard or hook changes compare the route corpus on main
and the branch. Record SHA256 and every changed verdict, reason or target. Repeat at
review. Follow [AGENTS.md](../../AGENTS.md) for parsing and normalization probes. Rebuild
agents after charter changes and check the vendored copy.
