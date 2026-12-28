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
no separate lead or shepherd launch. Use [start and join](contracts/harness-adapter.md#start-and-join)
for every seat. Start join in the foreground with the normal stamp. Its callback is optional.

## Credit standard

Count a gate if the trusted planner can show which primary it launched, for which
item and head, what final text that run returned, that the pinned upstream model
ended its last answer with that same text, and exactly which masked bytes the
planner published. Require ordinary test output, tool events, files and replays
to be unable to supply a verdict. As on Claude Code and Codex, accept that a
determined process sharing the harness account can falsify the review inside that
run. Require a hard boundary around host state, credentials and other sessions.
This meets WUWEI's cooperative mistake-prevention standard. Anyone requiring proof
against hostile code impersonating its own reviewer should reject this design for
that workload.

[SECURITY.md](../../SECURITY.md#what-does-not-count) and [design §8](../../docs/design.md#8-hooks)
leave deliberate same-user record replacement open. Native hooks correlate the
launch and last report with account-root transcripts or rollouts. They can refuse
recognized commands, including obvious record edits. The box gives up those local
vetoes. It removes the affected host objects from reach instead.

| Code under test | Claude Code or Codex today | Boxed primary and required control |
|---|---|---|
| Print apparent assistant JSON | Ordinary tool output is distinct from a transcript turn. Replacing the transcript alone fails on Claude Code, because the report in the stop payload must equal the transcript's last report ([hook.py](../../cli/wuwei/hook.py#L237)). | Measured on v2.6.6 in the box: frames printed on tool stdout and stderr stayed tool output and the tool process inherited no protocol descriptor. Keep that as a live test per pin. |
| Change the record that is counted | The gate writes its own verdict file. A same-user process can change it before the hook hashes and attests it ([hook.py](../../cli/wuwei/hook.py#L318-L347)), or append a ledger row. | No verdict file, ledger or hook record is in reach. The planner writes the file from the captured text. |
| Answer in place of the model | No comparable path. The harness talks to its provider directly. | New and the cheapest forgery: the model endpoint inside the box is a local forwarder owned by the same user. Code can replace it and answer as the model. The harness then emits a genuine, well-formed final message with a clean stop. Measured. Stream checks cannot see it. Control: the [host relay digest](podman.md#the-two-verbs). |
| Write into the harness's output or drive its local server | Not needed today, the files above are easier. | Possible for a same-user process that opens the harness's output handle or reads the local server's credential from the process table. Same control: the digest. |
| Change session data | Same account can rewrite a transcript or rollout despite path guards. | Local store is disposable and unguarded. Changes may steer or corrupt the live run. Never import it, resume it or read it as proof. |
| Kill the harness | A lost stop or incomplete rollout fails proof. | Require clean exit, complete final stop and host teardown. Abort on signal, timeout, lost output or ambiguity. |
| Fake test results or instructions | Both can mislead the model even with real launch proof. | Independent fresh clones and probes limit carryover. A gate starts beside the clone, so instruction files in the pull request are data. A lying test can still induce PASS. No claim that a reported command ran honestly. |

The digest check: the host relay, outside the box, records the SHA256 of the text
of the last answer the upstream ended with `stop`. The planner counts a verdict
only if the hash of the captured final text equals it. A final text the pinned
model never produced through the relay therefore earns nothing, whichever way it
entered the stream. The fake model was run against it and earned nothing. A
write to the output handle fails the same comparison and was only run mid-stream.

What remains open, deliberately. Code under test can still talk to the model
through the relay itself and try to make the real model emit the text it wants
as the last answer, and then also place that text in the stream. That takes two
cooperating steps aimed at this design, and its content is still bound to the
launched role, item and head. Code can also mislead an honest reviewer, exhaust
the allowance or make the run fail. None of that is prevented. The claim is only
that an accident, a stray print or a single local trick cannot produce a
counted verdict.

The box keeps the host ledger, real verdicts, other sessions, home, agent
sockets and publication keys away from code that currently shares a host account.
It cannot keep supplied material from the model relay. Treat everything inside as
disclosable. If ordinary output can become a frame on some pin, disable credit
there until the harness isolates its output descriptor from tools.

Named later upgrade, not in the first release: run **all** repository execution
and helpers under a second user inside the box, with no access to the harness's
store, process handles, local server credential, forwarder or output channel,
and repeat these controls. That closes the remaining paths instead of detecting
them. It needs a privileged broker inside a box that today drops every
capability, and splitting just the shell missed a helper in A2, so it is a
design of its own. ACP alone adds no such proof.

## Selection and admission

Use [the planner's own harness](spec.md#seat-harness-selection). H2 supplies
host identity. No config lookup or switching. Keep existing native routes.
At `guards.pre_tool` require a string Bash command before dispatch, unchanged,
without coercion or echoing invalid input ([Q2](https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868)).

Use the [literal start arguments](contracts/harness-adapter.md#start-and-join).
H3a binds the root `execute.before` to the command. S3 adds the digest of
`.wuwei/briefs/ID` (private regular file up to 1,000,000 bytes, ASCII letters, digits, underscores
and hyphens in ID). S3 requires its own live entry stamp, reads that file
once without following links and checks the same digest. Keep the exact bytes
for delivery. Require one matching role and item. Reuse `hook.launch_problem`
with Agent-shaped input for item, holder, builder lane, promise, acceptance and
gate quotes. Under the plan lock recheck holds and reserve the job before
dispatch. Include pending admissions in duplicate and holder checks through
launch or abandonment. Apply approval and andon to builders. Gates skip
the lane check. Unreadable proof stops admission.

Resolve O/N against the item and allowed repositories. For builders verify the
assigned non-default branch (the lowercase item ID) and starting SHA.
Git checks the branch name. A slash in a builder ID is valid. Only gates need
a single filename component. Reject any child branch in the matching refs.
Known limit: that lookup cannot see an existing parent such as `op` for `op/42`.
Git can still refuse creation at publication.
Use the remote tip, or the default branch tip for a new branch. Bind that SHA
as the bundle base and record the destination tip or absence separately.
For gates require the same head repository and resolve the branch to the item's pushed PR head and take
the review base from its merge base with the target branch. Require matching
full OIDs. S3 binds the plan item and brief by digest. S4 binds the selected
data and rendered config before
[host preparation and launch](contracts/harness-adapter.md#host-command).

### S2 tool table

For all five primaries intersect [reviewed grants](../../agents/allowlist.json)
with this table in `seat.py`. Require all four names and exact schemas on every
model request. Refuse an unsupported profile. The shipped table pins the
protocol and event schema. Host-specific digests belong to B1.

| Reviewed grant | OpenCode v2.6.6 tool | In the box |
|---|---|---|
| Read | `read` | Read files |
| Glob | `glob` | List matching paths |
| Grep | `grep` | Search contents |
| Bash | `shell` | Run probes, write files and commit locally |

Omit native write and edit tools, including the shared worktree permission
(A1), subagents, questions, dynamic plugins, MCP and remote tools. Auto-approve
only inside the box. Even an inspection request needs confinement. A shell can
perform arbitrary local actions. A missing grant cannot silently narrow the test.

As built, `seat.profile(plugin, role)` also requires each role's reviewed `Write`
grant, and `Edit` for the builder. Both are done through `shell`, so neither
becomes an OpenCode tool. A missing, repeated or extra grant refuses the profile.
The four gates may also use `/tmp/work` and the files below it, which the
reference box sets aside for their probes. Every other action is denied.

## Job lifetime

OpenCode can move a long shell call to the background without an exit code
([E](research.md#e-long-shell-calls-and-final-text)). Give the job its own
lifetime. S3 creates the private folder and holds the job lock before recording
`seat.admitted` with a four-hour deadline. Spawn failure closes the reservation. A matching
`seat.started` replaces its hold. A stop or unconfirmed row ends it.
S7 stores the private job inputs and starts one worker in a new OS session with standard streams detached.
Pass only private job inputs and an already locked job descriptor. Close the
starter's copy after spawn. Return the ID without waiting for the seat. No
inherited shell pipe, call token, shared daemon or planner lock held during work.
If the ID message is lost, recover the ID from the recorded admission.

The worker holds an exclusive Linux `flock` through S4-S5 until it atomically
records success or failure. The runner records `seat.stopped` on a verified
exchange or `seat.unconfirmed` on failure. Only `seat.ready` after staging
makes a result joinable. Never pass that descriptor on to the host. A short join
checks the matching admission and terminal record under the planner lock.
With no terminal record, try the job lock without blocking. Contention before
the deadline means running. Acquisition means the worker died without a result.
Recheck terminal state after acquisition to cover a concurrent finish. Missing
state, expired deadline or uncertain ownership fails closed. Reconcile abandoned
jobs on join or the next launch for that item. Record one stop for a started
job abandoned before a run terminal row. Invalidate late output and discard
expired candidates.
B1 bounds orphan lifetime independently. A PID or elapsed time alone cannot prove liveness.

S4 checks both installed digests at admission and before each verb. It binds
the rendered role and provider config and the assignment JSON by digest.
The worker supplies a private jobs root. S4 uses umask 077 for both verbs.
The two verbs share 1,800 seconds
and 16 MiB of combined output. Each stdout line may use at most 1 MiB.
At READY retry a busy ledger lock under the same deadline. Send the brief
only after recording the start. Drain stdout and stderr independently.
On overflow, timeout, interruption or protocol failure close the exchange,
signal the host command, allow bounded teardown and reap it. Withhold credit
even if it later exits zero. B1 alone owns container teardown and its backstop.
`wuwei doctor` reuses the comparison and reports boxed seats qualified, missing
or stale with the failing component and a direction to rerun B1. Keep this line
separate from H3a's live hook status. Neither check substitutes for the other.

## Gate work

Render installed charter bodies via `agents.py`. S4 stages only the assigned
plan row, base, head and ref in `assignment.json`.
Replace host plan reads, publication, verdict file and hand-back directions
with supplied inputs, local commits for builders and one final text verdict for
sentinels. Preserve [common rules](../../charters/_gate.md), archive copies, delta
review, failure cases and mandatory reruns. Keep native renders unchanged.

- Arch measures affected budgets and dependencies and classifies Breaking.
- Quality inspects collected tests, reverses guards and reports kills and Simplicity.
- Security probes changed trust paths, runs applicable scanners and reports Trust.
- Goal names its own three risks before reading the builder summary, then probes
  both sets. S4 does not stage a separate summary.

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

1. Bind the start admission outside the box to the job, workspace, host,
   root session, start call, command, assignment, role, item, repository, ref,
   base, full head, input digests and qualification. At READY record
   `seat.started` with agent equal to job, role, session, item, head, box and
   requested model and effort. C1 events cannot confirm role, model, effort or
   provider resolution. The seat cannot edit the admission, ledger or real files.
2. Require the attached live stdout, one session, EOF, host exit zero and
   verified teardown. S5 selects the last `step_finish` with `reason:"stop"`
   after the last `background_wait`, or the last stop if there was no wait.
   Join only its ordered assistant text by `part.messageID` and `sessionID`.
   Earlier stops, reasoning, tool output and wake-ups supply no verdict.
   Reject missing post-wait stops, mixed sessions, malformed or ambiguous
   frames, unfinished or trailing work, empty answers, unknown or denied tools,
   tool errors and provider errors even on clean exit. A completed `shell`
   event with nonzero probe exit remains evidence for the reviewer to assess.
   Before masking, require the exact text SHA256 to match the host-only digest
   of this job's last upstream answer. A match cannot establish probe accuracy.
3. S7 stages the masked verdict or sealed bundle privately. The ready row
   binds the admission and byte digests. Join requires a normal command stamp
   and a finished job in the same workspace, host and session. Check the
   current target outside the planner lock. A GitHub outage leaves the job
   ready. Under the lock reread the job, reject an existing claim and check
   the target, assignment, qualification, deadline and staged bytes again.
   For a new builder branch, require that it still does not exist. Keep the
   admitted base even if the default branch advances. For an existing branch
   require the original tip. Check verdict shape, quotes and path availability
   before claiming. Create the private job's `claim` file exclusively with
   `ws.publish`. Only the creator may release. Compare the full clock with
   the deadline immediately before creation and again after readback because
   the process can pause during the filesystem call. Refuse a late result.
   The file consumes the job even without a row. Ledger timestamps and order
   cannot change the winner. Append `seat.claimed`. Wait for the ledger on
   this and later writes. S6 publishes the validated verdict from memory.
   For a builder exclusively copy both checked byte strings from memory to
   `released/work.bundle` and `released/report` before recording `seat.released`. Record `seat.unconfirmed` on failure where
   possible. Print `JOB VERDICT` or `JOB BUNDLE REPORT` with relative paths. Exit zero never means PASS.

   A short join handles the shell timeout without event proof, so only a decision to
   defend against hostile sessions would bring that proof back and require the separate
   account described in [ADR 0003](../../docs/adr/0003-opencode-guards-against-mistakes.md).
4. Mask secrets and canary before persistence. Recheck plan, assignment and current
   head. Require one strict verdict, unique headers, no path directive, exact Gate,
   Item, PR or repository and full Head, acceptance quotes under Probes, Breaking
   for arch and Trust for security. Compare to the bound launch. A forged matching
   statement can lie about the work, never choose a different target or file.
5. The planner alone derives `.wuwei/verdicts/<item>/<gate>-<sha7>.md`, with the
   first free suffix -2 through -998 on collision. Require a safe single item
   component. Extend `ws.atomic_write`'s rooted descriptor walk for exclusive
   publication, no links or replacement. Share [hook._finish](../../cli/wuwei/hook.py)
   validation and finish on those exact bytes. Require expected relative path and
   SHA256 on readback before recording role, agent, item, PR, gate, head, hash,
   verdict, confidence and `source=opencode`. Preserve ancestry, strict evidence,
   rewrite and supersession rules. OC-IDLE-WUWEI owns kept-report delivery and idle reminders. On
   failure record masked `seat.unconfirmed` where possible. A failed proof never adds another stop.
   Retry with a fresh job.

As built, S6 is `seat.publish(root, admitted, text, claim)`. The admission names the
file, so choose a suffix before the job runs, counting outstanding admissions
as occupied until expiry or `seat.unconfirmed`. If another writer takes that path before join, refuse before claiming. A crash
between writing and attesting leaves a file that no later boxed job overwrites or
adopts. S6 refuses text that masking would change, and text with terminal control
characters. S7 therefore masks before it calls S6. Where the platform has no
directory descriptors, as on Windows, S6 refuses to publish.

## Constitution and runtime budget

Count physical runtime lines of stdlib Python 3.11+ under `cli/wuwei/` and
the single JS forwarder in [#1396](https://github.com/taoq-ai/wuwei/pull/1396).
Keep seven keys. No WUWEI daemon or engine dependency. S4 is measured against main.
Other rows retain the original estimates. Share charter rendering, `hook.launch_problem`,
`ws.atomic_write` and the existing verdict finish.

| Item | Lines | Work included |
|---|---:|---|
| S1 Typed Bash | 2 | Refuse a missing or non-string command before dispatch |
| S2 Role profile | 40 | Share charter assembly 12, grant mapping and config render 28 |
| S3 Admission | 86 | Parse and check arguments and brief 22, launch and plan checks 18, resolve repo, base, head and destination 26, bind inputs and admission 20 |
| S4 Host exchange | 202 | Measured net including qualification, doctor, provider config, admission, staging, process groups and seat records |
| S5 Final message | 54 | Decode and validate frames and tools 28, track waits, session and final parts 24, compare upstream digest 2 |
| S6 Evidence | 74 | Gate and target validation 30, rooted exclusive publication and readback 20, shared finish and report 24 |
| S7 Job and join CLI | 84 | Detached worker and lock 24, private candidate and bundle sealing 24, terminal state and abandonment 20, short join and release (original estimate 16) |
| S8 Qualification | 0 | Integration tests, docs and charter changes |
| Seats total | 542 | One boxed route for all five roles |

B1a-d and B2a-b each add zero WUWEI lines. The administrator supplies and
versions that host implementation separately. Charge any helper shipped with
WUWEI to this count. H3a prices the call stamps and before digests. S7 includes the claim and release. H7c adds no separate event proof.

| Shared budget | Runtime lines | Left under 6,600 |
|---|---:|---:|
| Main at `3402d22b` | 6,278 | 322 |
| With S4 (+202) | 6,480 | 120 |
| With join, release and orientation (+171) | 6,651 | 51 over |

The original estimate was 5,104 including reserve. The owner approved a combined cap of **5,200** lines on 2026-12-22, replacing
4,800. The estimate with its reserve leaves 96 lines. At 4,800 only the planner
foundations would fit, without boxed builds or gate credit.

The owner raised the cap to **5,600** on 2026-12-23. After #1407 and #1410 the
runtime measures 4,897 lines. Two features outside this plan (#1400 and #1405)
had used the reserve. The open changes #1403, #1411 and #1412 add 154 and the steps
still to build are priced at 390, so the estimate is 5,441 with 159 left.

The owner raised the combined cap to **6,200** on 2026-12-24. The size test
counted 5,502 lines on main at `1ee7b17b`. The approved plan puts the total
at 5,600 with #1428 and #1429. It estimates another 390 lines for OpenCode,
120 for Codex and 45 for two safety fixes. That leaves about 45 lines after
the estimated 6,155. The plan reports that two audits found no more lines
to remove without losing a check.

The owner raised the combined cap to **6,600** on 2026-12-25. With S3 (138 lines)
the runtime measures 6,132 lines, and 6,251 with #1433 and #1434. The steps
still to build are priced at about 260 for OpenCode and 55 for two small fixes,
which puts the total near 6,570 with about 30 left. Since the last raise the call
stamp took 65 lines instead of 40, S3 138 instead of 86, Codex support 333
instead of 120 (with #1433) and the digest (#1436) another 106.

The owner raised the combined cap to **7,000** on 2026-12-28. With the join step
and main merged, the runtime measures 6,695 lines, 305 under the cap.

The checkout enforces 7,000. Keep the limit consistent across
the test, design, constitution and AGENTS.md. Document refusals and evidence in
design §§6-8 before enabling. Recount each build and stop before overrun.
Never remove boundary checks to fit. Roll back by disabling the profile and
reverting the build.
