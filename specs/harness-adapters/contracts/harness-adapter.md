# Harness adapter contract

Claude Code and Codex retain [native hooks](../../../cli/wuwei/hook.py) and
[doors](../../../docs/design.md#7-the-doors). The OpenCode planner uses
[#1396](https://github.com/taoq-ai/wuwei/pull/1396). The only new seat surface
is a boxed primary. There is no separate reader stage. References A1-E are
[dated observations](../research.md#measurements-2026-12-22). H below means the
[required host boundary](#host-command), P the [planner checks](../plan.md#attestation).
These requirements go beyond the measured C4 transport.

## Events, tools and results

| WUWEI shape | Claude Code | Codex | OpenCode seat |
|---|---|---|---|
| Session start | SessionStart including compact | Same hook, compact parity unmeasured | Fresh box, pinned agent, stdin brief, C1, H |
| Pre-tool door | PreToolUse on Bash, edits, MCP | Translate apply_patch including moved paths | Admission before launch, local auto mode without veto, C4, H |
| Post-tool | PostToolUse results and traces | Decode spawn and answer IDs | Tool events can invalidate completion, join releases independently of callbacks, C1, D4, E, P |
| Seat launch | Agent or Task, companion via Bash | Native spawn or external Claude print | Bound primary, target, job and box, H, P |
| Seat stop | SubagentStop checks launch, metadata and report | Rollout, fork, spawn pair and final answer | Live final message, upstream digest and host exit, C1, E, P |
| Session stop | Stop reminder for new work | Same Stop response | Box destroyed. No idle reminder yet. OC-IDLE-WUWEI owns idle and kept-report delivery, B3, H |
| Owner question | AskUserQuestion plus transcript | request_user_input unconfirmed | No questions, B4, H |
| Seat report | Hand-back or last assistant report | Last own final answer or verified external text | Gate text to planner or builder bundle, C1, C4, P |

Require string Bash input before shared dispatch ([Q2][first]). Preserve native patch,
question and answer proof. A typed label, anonymous reply or synthetic message
confers no approval. Preserve cancellation and at most one continuation per
unchanged work set. Native planners refuse mapped violations including protected
edits, invalid launches and invalid questions. Preserve branch protection delegation,
draft, CI wait, approval and scratch exceptions. Seat-only rules require identity.
See [design §§7-8](../../../docs/design.md#7-the-doors).

## Door coverage

“refused” prevents the stated effect at the named boundary. “not offered” means
absent from the harness tool list. “detected only” means no reliable veto and
detection only where evidence survives. Local shell equivalents remain possible
even for absent names. Separate the attempt inside the box from the real external
effect. Both columns cover the entire first release. No per-call ACP decision.

| Tool class or failed door | Boxed builder | Boxed gate (all four) | Evidence or required check |
|---|---|---|---|
| Read, glob or grep real home or planner state | refused | refused | C2, C4, H |
| Disclosure through permitted reads or model traffic | detected only | detected only | C2, C4, H |
| Local `shell` with unsafe arguments, edits or writes through shell | detected only | detected only | A1, C4, E, H |
| Native edit, write, patch or notebook tool | not offered | not offered | A1, H |
| Local Git force, default push, delete, unsafe options or unreadable command | detected only | detected only | C4, H |
| Actual remote push, force, deletion or default update from box | refused | refused | C4, H, [publication](#publication) |
| Merge with gaps, auto-merge or admin bypass at origin | refused | refused | C4, H |
| Early non-draft create, ready or draft reviewer request at origin | refused | refused | C4, H |
| Repo delete, numeric API writes, protected settings, refs, contents, merges or unsafe GraphQL at origin | refused | refused | C4, H |
| Registered MCP push, merge, create, ready or reviewer call | not offered | not offered | A1, H |
| Secret or canary in model request | detected only | detected only | C4, H |
| Host ledger, cache, canary, protected harness, plan, goals, config or state branch writes | refused | refused | A2, C4, H |
| Local fabricated hooks, restricted CLI actions or infrastructure commands needing consent | detected only | detected only | A2, C4, H |
| Invalid item, holder, builder lane, promise or acceptance, missing gate quotes as applicable | refused | refused | [admission](../plan.md#selection-and-admission), P |
| Invalid, repeated or misrouted owner questions | not offered | not offered | B4, [Q5][first], H |
| Worktree removal sharing edit permission | not offered | not offered | A1, H |
| Worktree creation, session tools, automation, classification, interrupt or web search | not offered | not offered | A1, H |
| Opaque Code Mode, unregistered MCP, skill, plugin or provider delegation | not offered | not offered | A1, A3, H |
| Subagent, late child tool, webfetch or unmapped tool | not offered | not offered | A1, A4, H |
| Background processes, local session mutation or misleading results | detected only | detected only | A2, [credit standard](../plan.md#credit-standard) |
| Wider profile, unproved confinement or unsupported launch | refused | refused | C1-C4, H |
| External network beyond model relay | refused | refused | C4, H |
| Invalid, missing or rewritten gate report | not offered | detected only | C1, A2, P |
| Credit without matching admission, saved job claim or exact file | refused | refused | D4, E, P |
| Seat ceiling, model drift, post-tool gaps or activity beyond mapped calls | detected only | detected only | C1, D3-D4, P |

## Start and join

Use two direct root calls in the same workspace and OpenCode session.

```text
wuwei seat opencode --role R --item I --repo O/N --ref BRANCH --head SHA --model M --effort E --brief ID
wuwei seat join JOB
```

The first call starts one bounded worker and prints the fresh job ID. It may move to the background. Neither its exit nor a later message earns
credit. Each join has a fresh call ID and stamp. It never waits for the worker.

| State at join | Output and exit | Effect |
|---|---|---|
| Worker still running within deadline | Running, nonzero | Try another short join later |
| Successful release | `JOB VERDICT` or `JOB BUNDLE REPORT` with workspace-relative paths, zero | One attestation or one bundle release |
| Unknown, dead without completion, failed, expired or consumed | Masked reason, nonzero | No credit or release |

Join uses the normal single-use command stamp. It verifies the target before
claiming the job. Retry on a temporary GitHub failure. Only the join that creates the
job's `claim` file exclusively can release. The file consumes the job even
if the process dies before appending `seat.claimed`. Exit zero means released and
never means PASS. A completed review can say FIX. No callback grants credit.
See [job lifetime](../plan.md#job-lifetime) and [attestation](../plan.md#attestation).

## Host command

Host setup sets `WUWEI_BOX` to an absolute, host-owned installation directory.
B1 alone writes `qualified.json` there after the suite passes. WUWEI compares
its command and profile SHA256 values with the installed `box` and
`profile.json` and requires the supported protocol and role. The profile pins
the image, helpers, models, endpoint and policy. Missing, unsafe, unreadable,
stale or changed inputs disable the route. Recheck at use. No project override,
eighth key or qualification by CLI. Invoke the fixed executable by direct argv
in a clean environment and trusted cwd with extra descriptors closed.

Use these two argv forms in the host's private jobs root.

```text
box prepare <job> <role> <repository> <base> <head> <brief-sha256> <config> [<data>]
box <job> <profile> <role> <head> <model>
```

1. S3 checks the ref and head repository on GitHub. S4 passes
   `https://github.com/O/N.git` for the admitted O/N, fresh 32-hex job, primary, full OIDs,
   brief digest and private input directories by argument. S2 renders config
   from installed charters. S4 stages [assignment data](../plan.md#gate-work)
   in `assignment.json`. Bind these trees by
   relative names and content digests. Never send the brief itself at preparation.
   Compare the exact argv, including the resolved source, with the frozen
   admission before dispatch. Refuse missing or changed inputs.
   B1 creates the job exclusively, fetches the specified source and checks base
   history and head. Stage an independent remote-free clone on `work`, verified
   config and data, private relay and empty builder-only output. Omit links in
   mount paths, Git alternates, hooks, live checkouts, unrelated refs, parent
   config, credentials and planner state. No seat-selected paths.
2. Require prepare exit zero for that exact argv. S4 compares the private job
   metadata (role, base, head, brief digest) and staged config and data with
   admission. Bind the source by the checked prepare invocation, never by SHA
   alone. Launch only that fresh job once with the matching profile digest and
   model setting for the requested model and effort. B1 preflights
   the runtime, image, limits and relay. Require one trusted
   `READY <job> <profile> seat-<job>` before accepting stdin. S4 checks the tuple,
   records the launch and only then sends the bounded, digest-checked brief.
   Before the harness reads the brief, the box checks its own mount table
   and stops on a difference. No raw harness invocation.
3. Run a fresh unprivileged box with read-only root, private processes, temp,
   home, XDG storage and work copy. No privileges, device grants, host sockets
   except the dedicated model relay, agent forwarding, shared cache, host network,
   MCP, publication or provider credentials. No reachable destinations beyond
   that relay. The host authenticates upstream over verified TLS, restricts route,
   model, data policy, request size, time and spend, and refuses overrides,
   redirects, proxying, unspecified fallbacks and key reflection. Code can spend
   the job allowance and disclose supplied data through this endpoint.
4. After READY return only the attached run's JSON lines on stdout. Separate
   diagnostics, never log raw prompts, frames or secrets. Exit zero only on
   successful run and verified teardown of the whole box. Bound both streams,
   resources, output files and lifetime externally, including on client loss.
   On SIGTERM or SIGHUP the host command stops the container and relay,
   verifies removal and exits unsuccessfully. B1 enforces a hard lifetime
   even on abrupt process loss. S4 only signals and reaps the command.
   The host records the SHA256 of the last complete upstream stop answer in
   the fresh host-only job file `final` for [S5](../plan.md#attestation).
   Hash the exact UTF-8 content in order without trimming or normalization. Reject
   missing, incomplete or ambiguous answers. Keep it outside every mount.
   No in-band success marker. Gate output is final text alone. Only builders get
   a separate empty output area for one bundle. No box has access to a claim,
   attestation, publication command or planner verdict path.

See the [plain Linux implementation](../podman.md) and [release tests](../tasks.md#release-checks).
A host runtime can supply the same command. No WUWEI container dependency.

## Boxed builder

Bind assignment and expected destination before launch. After verified shutdown
seal one nonempty regular file named `work.bundle` (up to 64 MiB) in private
read-only storage for join. Reject extra files, links and special files. After creating the claim file,
copy the checked bundle and masked report from memory to `released/work.bundle`
and `released/report` before recording release. Verify the digest again. Treat every byte as untrusted. Never accept checkout files,
configuration, hooks, verdicts or publication instructions.

The host importer uses a disposable bare repository seeded with the assigned base,
clean Git config, no hooks, replacements, checkout, filters or recursive fetch.
Require `git bundle verify`, exactly one `git bundle list-heads` entry named
`refs/heads/work`, a no-tags fetch of only that ref into a temporary ref, and
`git fsck --strict`. Require the advertised OID to equal the fetched commit and
a strict descendant of the base. Reject missing prerequisites and unrelated
history. Inspect every imported commit, message, tree entry (empty trees included),
rename source and diff for scope, protected files and secrets, including changes
reverted later. Bound import resources. Fail closed without touching live refs. No builder gate credit.

## Publication

Recheck assignment, base, expected destination and planner doors. Publish the exact
checked OID to one fully qualified assigned non-default branch by ordinary guarded
Git. Require a strict fast-forward from the expected tip if present. No force
options, plus refspecs, deletion or bypass of [git_push](../../../cli/wuwei/guards.py#L266-L272).
A last read followed by plain push alone loses a race even on creation at the base.

Use a clean disposable publishing repository with a trusted mandatory executable
`pre-push` hook. Pin Git, the sole remote URL, hook bytes and effective hooks path.
Bind expected values outside the bundle. Require exactly one proposed update in
the hook's stdin. Match local OID, destination and **advertised old OID** to the
binding, using forty zeros only for expected absence. Reject an empty update too.
The hook checks the advertisement in this push. Git must send that same old OID
with the update and the receiver must compare it under the ref lock and change
the ref atomically only on equality. Require a qualified receiver with that
behavior. Any intervening creation, deletion or move to a different value aborts
even if fast-forwardable. This checks values, not a change away and back.

Withhold publication if the mandatory hook, transport or receiving comparison
cannot be established. Require successful status for that update and confirm the
published head before opening or updating the draft. On ambiguous outcome inspect
the remote before any new attempt. Preserve normal gates, CI, reviewer, owner,
ready and merge rules. [Local replay](../research.md#publication-replay) covers
the two race windows. Transport success alone proves no review.

[first]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
