# Harness adapter contract

Claude Code and Codex retain [their hooks](../../../cli/wuwei/hook.py) and
[existing doors](../../../docs/design.md#7-the-doors). Stage 1 is a supervised
headless run. The planner owns admission and completion. There is no per-read ACP veto,
tool trace, corrective turn or independent confirmation of model settings.

A1-D5 refer to [measurements on 2026-12-22](../research.md#measurements-2026-12-22).
Linked references on #1363 concern earlier tests. Ratings state the required boundary
for each route. Measurements of harness behavior alone cannot certify WUWEI integration.

## Events, tools and results

| WUWEI shape | Claude Code | Codex | OpenCode stage 1 |
|---|---|---|---|
| Session start | SessionStart orientation, including compact | Same hook, compact parity unmeasured | Fresh standalone process in empty directory with brief on stdin, C1-C3 |
| Pre-tool door | PreToolUse with Bash, edits or MCP arguments | Same on Bash, translate apply_patch including moved paths | Fixed deny-first inventory and file profile before launch, no callback, C1-C2 |
| Post-tool | PostToolUse results and traces | Decode spawn and answer IDs | Tool errors invalidate completion even at exit 0, C1 |
| Seat launch | Agent or Task, companion via Bash | Native spawn or external Claude print | Planner binds primary, argv, brief and reviewed grants, C1 |
| Seat stop | SubagentStop checks launch, metadata and last report | Check rollout, fork, spawn pair and final answer | Planner checks live stream, EOF and exit, C1 |
| Session stop | Stop reminder for new work | Same Stop response | Process ends, only planner runs reminders, C1, B3 |
| Owner question | AskUserQuestion plus transcript answer proof | request_user_input remains unconfirmed | No questions, C1, B4, [Q5][first] |
| Seat report | Hand-back or last assistant report | Last own final answer or verified external text | Only matching final message text, C1, [Q4][first] |

Share `guards.pre_tool` for mapped Bash inputs. A missing or non-string command is
refused before coercion, including arrays ([Q2][first]). No change to native patch
translation, question validation or answer proof. A typed label or anonymous reply
cannot approve anything. Preserve cancellation and at most one continuation per
unchanged work set. Never infer human input from a generated message.

## Door coverage

On the existing planner side, Claude Code and Codex refuse mapped Bash and MCP door
violations, protected edits, invalid identified launches and invalid questions. Seat-only
rules need seat identity. Keep branch protection delegation, draft, CI wait, approval
and scratch exceptions. Claude Code can refuse a retryable gate hand-back. Invalid
reports discovered after completion, model drift and activity outside hooks are detected
only where evidence survives. See [design sections 7 and 8](../../../docs/design.md#7-the-doors).

“refused” means prevented before effect at the stated boundary. “not offered” means
absent from that surface. “detected only” means no reliable veto, with detection only
if evidence survives. It promises no complete audit. A reader row describes a prohibited
request, not a ban on reading the export. The builder column covers the box before
import. Local commands there are auto-approved. The executing reviewer column describes required
ACP behavior after E1, unshipped today. Stage 1 refuses all executing launches.

| Tool class or failed door | Stage 1 reader | Stage 2 boxed builder | Stage 2 executing reviewer | Evidence |
|---|---|---|---|---|
| Read, glob or grep of planner state or real home | refused | refused | refused | C1-C2, C4, A2, A4 |
| Data exposed through permitted system reads or model traffic | detected only | detected only | detected only | C2, C4, A4 |
| Shell, edit or write outside grants or with invalid arguments | not offered | detected only | refused | C1, C4, A1, A4, [Q2][first] |
| Force or default push, delete, unsafe Git options or unreadable door command | not offered | detected only | refused | C1, C4, A4, [A1-A2][acp] |
| Merge with gaps, auto-merge or admin bypass | not offered | detected only | refused | C1, C4, A4, [A1-A2][acp] |
| Early non-draft create, ready or draft reviewer request | not offered | detected only | refused | C1, C4, A4, [A1-A2][acp] |
| Repo delete, numeric API writes, protected settings, refs, contents, merges or unsafe GraphQL | not offered | detected only | refused | C1, C4, A4, [A1-A2][acp] |
| Registered MCP push, merge, create, ready or reviewer call | not offered | not offered | refused | C1, C4, A1, A4 |
| Secret or canary in a mapped network or MCP call | not offered | detected only | refused | C1, C4, A4 |
| Host ledger, cache, canary, protected harness, plan, goals, config or state branch writes | not offered | refused | refused | C1-C2, C4, A2-A4 |
| Fabricated hooks, restricted CLI actions or infrastructure writes needing consent | not offered | detected only | refused | C1, C4, A4 |
| Invalid item, holder, builder lane, promise or acceptance, missing gate quotes as applicable | refused | refused | refused | C1, C4, A3, [A3][acp], planner admission |
| Invalid, repeated or misrouted owner questions | not offered | not offered | not offered | C1, B4, [Q5][first] |
| Worktree removal sharing edit permission | not offered | detected only | refused | C1, C4, A1 |
| Worktree creation, session tools, automation, classification, interrupt or search | not offered | detected only | not offered | C1, C4, A1 |
| Opaque Code Mode, unregistered MCP, skill, plugin or provider delegation | not offered | detected only | not offered | C1, C3-C4, A1, A3 |
| Unauthorized subagent or late child call | not offered | detected only | refused | C1, C4, A4, [A6][acp] |
| Native patch, notebook, webfetch, other web and unmapped tools | not offered | detected only | not offered | C1, C4, A1, A4 |
| Wider profile, unproved confinement or unsupported launch | refused | refused | refused | C1-C4, A2-A4 |
| External network beyond model relay | detected only | refused | detected only | C2, C4, A4 |
| Invalid, missing or rewritten gate report | detected only | not offered | detected only | C1, C4, A2, [Q4][first] |
| Seat ceiling, model drift, post-tool gaps or activity beyond mapped calls | detected only | detected only | detected only | C1, C4, A2, D3-D4 |

For the reader, only `read`, `glob` and `grep` take data. None writes a file or runs
seat-supplied code. Scope `external_directory` to the sibling export and enforce
[the file profile](../plan.md#reader-profile) even if path matching fails. Proc is
kernel-readable. Test the actual inventory and effects in
[`test_read_only_tool_surface`](../tasks.md#stage-1-release-tests). An unexpected tool
event invalidates evidence after the fact. There is no opportunity to veto that event.

[Planner capture](../plan.md#attestation) is the sole source for the new arch gate.
The planner records the requested role, model and effort and writes the file. A clean
exit without the matching stop text, a mutable database, a model path, goal advice
and builder output all earn zero credit.

## Boxed builder

The planner checks item, lane, holder, promise, acceptance and existing build holds
before delegation. Bind repository, assigned non-default branch, full starting commit
and expected destination tip or absence in trusted planner state. No seat config
selects a box. The host must implement the following contract separately.

1. Run the entire harness auto-approved in an ephemeral, unprivileged box. C4 used
   rootless Podman with a read-only root, no capabilities, no new privileges and only
   loopback. Provide a disposable remote-free clone, private scratch and isolated output.
   No host state, home, agent sockets, MCP registrations, publication credentials or
   network except a host-controlled relay to one model endpoint. A key placed inside
   is readable.
   The host owns relay authentication, resource limits, teardown and isolation tests.
2. Return one Git bundle advertising only `refs/heads/work`. Stop the box before taking
   a bounded regular file from the output area without following links. Treat every byte
   as untrusted. Never import a checkout, config, hooks, reports, refs named by prose or
   a verdict. Local commands have no WUWEI veto. Network and credential isolation keep
   a command in the box from publishing to the real origin.
3. The host import routine works for the planner in a disposable bare repository seeded
   with the assigned base. Use clean Git config, no hooks, no checkout and no recursive
   fetch. Require `git bundle verify`, check `git bundle list-heads` for exactly that
   ref, fetch only it without tags to a temporary ref and check object integrity with
   `git fsck --strict`. Verify the advertised OID is the fetched commit. Require a strict
   descendant of the assigned base. Inspect the complete range, changed paths and diff,
   including rename sources, for scope, protected files and secrets before accepting.
   Reject ambiguity, failed checks or missing prerequisites without changing live refs.
4. The planner rechecks assignment, base and destination, imports only the checked tip
   and uses normal guarded Git to push that exact commit to the assigned branch. Stop
   on drift. No force or default push. Normal draft, head gates, CI, reviewer, owner,
   ready and merge requirements apply. Bundle verification checks transport and history.
   It grants no gate credit. C4 measured a good fetch only. B1 tests the refusals.

## Deferred ACP boundary

Keep the planner client and bridge outside [A4 confinement](../plan.md#executing-reviewers).
Require full raw input before execution. Map shell command and resolved cwd to Bash,
edit path and both strings to Edit, write path and content to Write, registered explicit
MCP arguments to the named MCP tool, and subagent role and prompt to Agent. Use only
planner-configured MCP with `codemode:false`. Deny `execute` and any shared grant
whose other actions cannot be refused. Bind requests to the authorized job, session,
tool call and request IDs. A late child needs a verified parent and child identity.
Keep draining after the parent ends. No delegated gate credit.

Call the existing PreToolUse hook for each mapped request. Select the unique offered
allow-once option on a valid pass. Reject once on denial, missing consent, ambiguous
input or unreadable door evidence. Never persist permission. Stop if no safe reply,
on timeout or on channel loss. Require independent effect checks. A veto over a shell
string cannot constrain earlier approved code. A4 has yet to establish trustworthy
completion under those conditions.

[first]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
[acp]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7920048342
