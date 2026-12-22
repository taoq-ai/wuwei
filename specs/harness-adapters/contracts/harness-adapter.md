# Harness adapter contract

Claude Code and Codex retain [native hooks](../../../cli/wuwei/hook.py) and
[doors](../../../docs/design.md#7-the-doors). The OpenCode planner uses
[#1396](https://github.com/taoq-ai/wuwei/pull/1396). The only new seat surface
is a boxed primary. There is no separate reader stage. References A1-D5 are
[dated observations](../research.md#measurements-2026-12-22). H below means the
[required host boundary](#host-command), P the [planner checks](../plan.md#attestation).
These requirements go beyond the measured C4 transport.

## Events, tools and results

| WUWEI shape | Claude Code | Codex | OpenCode seat |
|---|---|---|---|
| Session start | SessionStart including compact | Same hook, compact parity unmeasured | Fresh box, pinned agent, stdin brief, C1, H |
| Pre-tool door | PreToolUse on Bash, edits, MCP | Translate apply_patch including moved paths | Admission before launch, local auto mode without veto, C4, H |
| Post-tool | PostToolUse results and traces | Decode spawn and answer IDs | Tool events can invalidate completion, parent after required on OpenCode, C1, D4, P |
| Seat launch | Agent or Task, companion via Bash | Native spawn or external Claude print | Bound primary, target, job and box, H, P |
| Seat stop | SubagentStop checks launch, metadata and report | Rollout, fork, spawn pair and final answer | Live final message and host exit, C1, P |
| Session stop | Stop reminder for new work | Same Stop response | Box destroyed, planner alone handles idle, B3, H |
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
| Local shell with unsafe arguments, edits or writes through shell | detected only | detected only | A1, C4, H |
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
| Credit without matching launch, post-tool proof on OpenCode or exact file | refused | refused | D4, P |
| Seat ceiling, model drift, post-tool gaps or activity beyond mapped calls | detected only | detected only | C1, D3-D4, P |

## Host command

The administrator installs one trusted executable at the absolute path configured
by host setup in `WUWEI_BOX`. Require the installed, qualified command digest and
profile from the release table. An override can select no other bytes. Use direct
argv, clean environment, trusted cwd and closed extra descriptors. No shell command
string, project setting, eighth key or model-supplied flags. WUWEI trusts the host
installation to enforce isolation. A string printed by an arbitrary command proves
nothing. Disable on missing pin, stale qualification, unsupported host or mismatch.

1. Invoke `<command> <job> <profile> <role> <head> <model>` with fresh hex job,
   profile digest, enumerated primary, full OID and allowlisted model including
   variant. Stage only a provider-cleared, remote-free independent clone at that
   commit with needed base history, pinned config and selected review data under
   the job. No linked Git directory, alternates, hooks, live checkout, parent
   config, unrelated refs, credentials, planner state or private session files.
   Host setup maps jobs to private directories. No user-chosen mount paths.
2. Host preflights the qualified runtime, image, limits, relay and exact mounts.
   Return one line `READY <job> <profile> <box-id>` on a private pipe before
   accepting stdin. Verify the tuple and record the launch before sending the
   bounded brief. Never run the harness outside the box. Missing isolation or
   launch proof aborts before delivery.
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
   No in-band success marker. Gate output is final text alone. Only builders get
   a separate empty output area for one bundle. No box has access to a receipt,
   attestation, publication command or planner verdict path.

See the [plain Linux implementation](../podman.md) and [release tests](../tasks.md#release-checks).
A host runtime can supply the same command. No WUWEI container dependency.

## Boxed builder

Bind assignment and expected destination before launch. After shutdown and parent
confirmation take one bounded regular `work.bundle` without following links from
the isolated output. Reject extra files, links and special files. Copy to private
immutable storage. Treat every byte as untrusted. Never accept checkout files,
configuration, hooks, verdicts or publication instructions.

The host importer uses a disposable bare repository seeded with the assigned base,
clean Git config, no hooks, replacements, checkout, filters or recursive fetch.
Require `git bundle verify`, exactly one `git bundle list-heads` entry named
`refs/heads/work`, a no-tags fetch of only that ref into a temporary ref, and
`git fsck --strict`. Require the advertised OID to equal the fetched commit and
a strict descendant of the base. Reject missing prerequisites and unrelated
history. Inspect every imported commit, message, path, rename source and diff for
scope, protected files and secrets, including changes reverted later. Bound import
resources. Fail closed without touching live refs. No builder gate credit.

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
