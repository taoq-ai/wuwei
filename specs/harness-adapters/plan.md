# Implementation Plan: WUWEI harness adapters

Branch `spec/harness-isolation` | 2026-12-22 | [Spec](spec.md) | [Contract](contracts/harness-adapter.md) | [Tasks](tasks.md)

## One release

Use the [planner host](https://github.com/taoq-ai/wuwei/pull/1396) and one boxed
seat route. The planner runs outside the seat boxes. Use a new box for every build,
gate and retry, including arch. All four sentinels can measure the actual head.
The reader stage would add a second launcher yet still leave three gates missing.
C1-C3 remain [historical controls](research.md#measurements-2026-12-22). There is
no read-only seat to configure or advertise. No Landlock or ACP prerequisite.

For the first item use the single-item path in the run skill. The OpenCode planner
reads the goal and requirement, writes the scored promise and acceptance with
`plan add`, shows `plan view` and uses H6 for approval. It handles draft, checks,
review requests and guarded merge itself. Document this path in S8 so it needs
no separate lead or shepherd launch. Override background builder instructions
for this route only. A foreground join is required.

## Credit standard

Count a gate if the trusted planner can show which primary it launched, for which
item and head, what final text that run returned and exactly which masked bytes it
published. Require ordinary test output, tool events, files and replays to be unable
to supply a verdict. As on Claude Code and Codex, accept that a determined process
sharing the harness account can falsify the review inside that run. Require a hard
boundary around host state, credentials and other sessions. This meets WUWEI's
cooperative mistake-prevention standard. Anyone requiring proof against hostile
code impersonating its own reviewer should reject this design for that workload.

[SECURITY.md](../../SECURITY.md#what-does-not-count) and [design §8](../../docs/design.md#8-hooks)
leave deliberate same-user record replacement open. Native hooks correlate the
launch and last report with account-root transcripts or rollouts. They can refuse
recognized commands, including obvious record edits. The box gives up those local
vetoes. It removes the affected host objects from reach instead.

| Code under test | Claude Code or Codex today | Boxed primary and required control |
|---|---|---|
| Print apparent assistant JSON | Ordinary tool output is distinct from a transcript turn. A same-user writer can replace the record. | A flat merged pipe would be weaker. Require captured tool stdout and stderr as tool data, no inherited protocol descriptor, no terminal and independent live framing tests. Deliberately reopening a process handle or using an internal server may still forge a turn (A2). |
| Change session data | Same account can rewrite a transcript or rollout despite path guards. | Local store is disposable and unguarded. Changes may steer or corrupt the live run. Never import it, resume it or read it as proof. |
| Kill the harness | A lost stop or incomplete rollout fails proof. | Require clean exit, complete final stop and host teardown. Abort on signal, timeout, lost output or ambiguity. A deliberate forgery followed by a clean stop remains possible. |
| Fake test results or instructions | Both can mislead the model even with real launch proof. | Independent fresh clones and probes limit carryover. A lying test can still induce PASS. No claim that a reported command ran honestly. |

The box also keeps the host ledger, real verdicts, other sessions, home, agent
sockets and publication keys away from code that currently shares a host account.
It cannot keep supplied material from the model relay. Treat everything inside as
disclosable. If ordinary output can become a frame, disable credit until the harness
isolates its output descriptor from tools. For stronger attribution isolate **all**
repository execution and helpers under a separate account with no access to the
harness store, process handles, control sockets or output channel, and repeat the
controls. Splitting just Bash missed a helper in A2. ACP alone adds no such proof.

## Selection and admission

Implement [selection](spec.md#seat-harness-selection) with `wuwei config --harness <role> <tier>`
in `__main__.py`. Inspect `ws.raw_config` before filtering. Return the matched name
without `use `, `unset` only for two absent keys, error for malformed input. Leave
model advice and all seven keys intact. The planner reads standards. H2 owns host
identity. D3 rules out guessing from inherited markers. Preserve existing routes.
At `guards.pre_tool` require a string Bash command before dispatch, unchanged,
without coercion or echoing invalid input ([Q2](https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868)).

Use a direct foreground `wuwei seat opencode` call with a planner-prepared brief
in a private planner file and explicit role, item, repository, branch or PR,
full commit and requested model and effort. Pass a safe brief ID as a literal
argument. H7 hashes the file before dispatch. S3 reads it once without following
links, checks that digest and sends those same bytes after READY. Reuse
`hook.launch_problem` with Agent-shaped input for item, holder, builder lane,
promise, acceptance and gate quotes. Require one matching role and item, safe
components, current plan, authorized repository and independently resolved ref.
Apply build holds including approval, duplicate work and andon before dispatch.
For builders bind assigned non-default branch, base and old tip or absence.
For gates require a pushed head. No reviewer lane check. Unreadable proof stops.

One table in `seat.py` pins the [host command](contracts/harness-adapter.md#host-command)
protocol, approved profile digests, role mapping and event schema. Intersect
[reviewed grants](../../agents/allowlist.json) with exactly `read`, `glob`, `grep`,
`bash` for all five roles. Bash covers edits in the disposable clone. Omit native
write and edit tools, including the shared worktree permission (A1). No subagents,
question tool, dynamic plugins, MCP, remote tools or arbitrary argv. Auto-approve
only inside the box. A shell can perform any local action regardless of tool names.
Require the wire inventory even with auto mode. If the pin widens it, withhold that
profile until fixed. No bare executable fallback, even for an inspection request.

## Gate work

Render installed charter bodies via `agents.py`. Supply the plan extract, standards,
goal, review target, base, diff context and applicable repository requirements as
data. Replace host plan reads, publication, verdict file and hand-back directions
with supplied inputs, local commits for builders and one final text verdict for
sentinels. Preserve [common rules](../../charters/_gate.md), archive copies, delta
review, failure cases and mandatory reruns. Keep native renders unchanged.

- Arch measures affected budgets and dependencies and classifies Breaking.
- Quality inspects collected tests, reverses guards and reports kills and Simplicity.
- Security probes changed trust paths, runs applicable scanners and reports Trust.
- Goal names its own three risks before reading the builder summary, then probes
  both sets. Stage the summary as a separate input for later reading.

Preinstall pinned dependencies, scanner and dated advisory snapshot in the image
where adequate. Record versions and freshness. A live dependency audit or nested
container probe gets no extra egress, privileged mode or host engine socket. Report
unavailable checks as unmeasured with reason and impact. Follow charter-permitted
skips only. If mandatory evidence is missing, withhold PASS, leave the gap and
retry in a qualified profile or use independently verified head-bound CI evidence
only where the requirement allows it. A required independent run still needs that
run. The reviewer and planner check coverage against the brief. Text lint cannot
prove coverage. Never silently reroute a failed launch.

## Attestation

The authoritative record is the planner's `attest` row in
`.wuwei/ledger/<clone>.jsonl`. Only primary `sentinel-` roles in `verdict.GATES`
qualify. No builder, nested session or command run inside a box can issue that row.

1. Bind fresh job, planner host, workspace, session and call, admitted role, item,
   repo, PR or branch, full head, plan and brief digests, command, box ID and
   profile digest outside the box. Record `seat.started` with agent equal to job,
   role, session, item, head, box and requested model and effort. C1 events cannot
   confirm role, model, effort or provider resolution. No identity from prose.
2. Capture only that job's live stdout, stderr separate. Require the host's matching
   completion, EOF, exit zero and one session. Join ordered text parts for the last
   completed assistant message by `part.messageID` and `sessionID`, ending in
   `step_finish` with `reason:"stop"` (C1). Ignore reasoning, tools and earlier
   messages. Reject malformed, mixed, empty, ambiguous or unfinished streams, late
   work, unexpected tools, failed tool events and provider errors even at exit zero.
   A probe's expected negative result can be reported by a successful tool call.
   Bound time and bytes. Cancel, reap and remove private state on every exit.
3. On an OpenCode planner, H7 in #1396 owns the parent join. The foreground CLI
   can only stage a masked candidate in private planner storage and return a bounded
   job and digest receipt. The before record binds command and brief digests.
   Require a persisted successful `execute.after` post-tool record for that same
   root workspace, host, session, call, command and time interval, with untruncated
   matching receipt and confirmed zero exit. Check one child and candidate against
   both records. Consume once under the planner lock **after** the record exists.
   No file publication, seat credit, bundle release or attestation in the CLI,
   on a before stamp alone or on a detached start. Missing after, expired or reused
   join, failed callback or digest mismatch leaves no credit. Discard orphaned
   candidates. Use the existing native parent proof on other supported hosts only
   after separate qualification. Never downgrade an unknown host to native.
4. Mask secrets and canary before persistence. Recheck plan, assignment and current
   head. Require one strict verdict, unique headers, no path directive, exact Gate,
   Item, PR or repository and full Head, acceptance quotes under Probes, Breaking
   for arch and Trust for security. Compare to the bound launch. A forged matching
   statement can lie about the work, never choose a different target or file.
5. The planner alone derives `.wuwei/verdicts/<item>/<gate>-<sha7>.md`, with the
   first free suffix -2 through -998 on collision. Require a safe single item
   component. Extend `ws.atomic_write`'s rooted descriptor walk for exclusive
   publication, no links or replacement. Share [hook._verdict_problem](../../cli/wuwei/hook.py#L297-L357)
   validation and finish on those exact bytes. Require expected relative path and
   SHA256 on readback before recording role, agent, item, PR, gate, head, hash,
   verdict, confidence and `source=opencode`. Preserve ancestry, strict evidence,
   rewrite and supersession rules. Keep one masked report for H8 delivery. On
   failure record masked `seat.unconfirmed` where possible. Pair every started job
   with one `seat.stopped` on completion or abandonment, including failed proof.
   Retry with a fresh job.

## Constitution and runtime budget

Physical lines, stdlib Python 3.11+ under `cli/wuwei/` and the sibling's single JS
forwarder counted once. Seven keys. Coordinate the approved 4,800 cap change from
4,400 in the test, design, constitution and AGENTS.md once. Document seat refusals
and evidence in design §§6-8 before enabling. No WUWEI daemon or container engine.

| Item | Added | Removed | Net | Basis |
|---|---:|---:|---:|---|
| S1 Selection and Bash | 16 | 1 | 15 | Raw lookup and typed dispatch |
| S2 Role profile | 29 | 2 | 27 | Shared render, table and exact grants |
| S3 Admission | 37 | 0 | 37 | CLI, launch checks, target and builder binding |
| S4 Box transport | 35 | 0 | 35 | Pinned command, bounded exchange, abort and completion |
| S5 Final message | 30 | 0 | 30 | JSON validation, session and stop selection |
| S6 Evidence | 63 | 3 | 60 | Strict binding 26, exclusive write 14, shared finish 20 net |
| S7 Parent integration | 24 | 0 | 24 | Stage candidate, compare receipt, consume on H7 join |
| Seats total | 234 | 6 | 228 | One route for builder and all four gates |

Base 4,348 + 26 for #1394 = 4,374. Round 2 was 4,374 + 226 readers + 196 host
= 4,796, with **one** shared margin of four. Replacing readers removes the 24-line
Landlock profile and 22-line export plus reader-specific measurement handling.
S3 includes 10 for builder assignment and return binding. S4-S7 share the
transport and receipt handling. The 60 lines for S6 cover all four gates.
Host provisioning, relay, bundle validation and Git publication fixtures
(B1-B2) and release runs (S8) add zero WUWEI runtime lines. They remain required
host work. H1-H9 include the parent event join, charged only to #1396.

New combined estimate 4,374 + 228 + 196 = **4,798**, one shared margin of two.
Recount after each item including any shipped helper. These are targets, not
measurements. Reuse existing code or stop before exceeding the cap. Never remove
boundary checks to fit. Roll back by disabling the profile and reverting the build.
