# Contract: OpenCode planner host

The citations refer to the [2026-12-22 measurements](../research.md) on v2.6.6.
Cooperative mistake prevention is the standard for OpenCode, Claude Code and Codex.
Keep repository rules, required reviews and separate credentials.
A process with the user's privileges can change local records or bypass the tools.

## Coverage

Refused means the live route can prevent execution. Detected only means the
observation cannot undo an effect. Unsupported means WUWEI grants no authority.

| Planner shape | Strength | Mapping and run |
|---|---|---|
| Session start and resume | detected only | `context` supplies SessionStart orientation, `compaction` restores it and the command requests doctor. OpenCode opens even without hooks [B1][b1], [D2][d2], [D5][d5] |
| Pre-tool door | refused | Await `execute.before` on raw calls and throw on denial, unreadable input or failure to judge [B2][b2], [D4][d4] |
| Pre-tool without plugin | detected only | The next CLI check warns. Direct calls can run silently [B2][b2], [D3][d3], [D4][d4] |
| Protected WUWEI actions without a fresh stamp | refused | The CLI itself withholds approval, intake and merge [D3][d3], [D4][d4] |
| Post-tool | detected only | `execute.after` maps result and status to PostToolUse. Never throw or ask for a retry [B4][b4], [D4][d4] |
| Seat launch | refused | Judge the shell call before it runs. Apply launch checks to recognized seat requests [B2][b2], [B6][b6], [D4][d4] |
| Native subagent as a credited seat | unsupported | Refuse that launch and child calls. A parent ID proves no role or verdict [B2][b2], [D4][d4] |
| Session stop reminder | detected only | Root `experimental.idle` can send one synthetic Stop reminder. No guaranteed quit hook [B3][b3] |
| Owner question in the UI | unsupported | Refuse the question tool. Local answers have no trustworthy author [B4][b4] |
| Owner question on GitHub | refused | [Watch][cli] rejects answers lacking the required GitHub evidence [B4][b4] |

## Admission

1. The owner types `opencode`, then `/wuwei-run`. The [command](../plan.md#installation)
   first requests a standalone `wuwei doctor` in the session shell. Surface the
   hooks line verbatim. On success it says `OpenCode doors checked for this call`.
   On failure show **WUWEI doors are OFF. No gate credit, auto-approval, GitHub
   intake or WUWEI merge. Check /plugins and rerun /wuwei-run.** Stop this pass.
   Print the warning in CLI output even when the plugin is absent. A missing CLI,
   missing command or no status means OFF too. Init prints that rule and the
   fallback instruction to ask the session to run the installed doctor directly.
2. Use the validated hook's host and session for hook work. For a CLI shell,
   `OPENCODE_SESSION_ID` or `OPENCODE=1` selects OpenCode before inherited
   `CLAUDE_CODE_SESSION_ID` or `CODEX_THREAD_ID`. Missing or malformed OpenCode
   ID means OFF, including when a native stamp exists. Ignore `AI_AGENT` and
   ancestry. Strip parent harness markers when starting a different seat.
   Reverse nesting without cleanup can therefore lose credit. Removing every
   marker defeats detection, as can any deliberate same-user forgery.
3. After a successful root `execute.before` judgment for a plain foreground
   `wuwei` invocation, write the local `hook-seen` cache entry immediately before
   returning success. Key by workspace, host and session. Store the tool call ID,
   timestamp and digest of the parsed argument vector after the executable.
   Use the existing shell parser and reject ambiguous matches for stamping.
   Use the installed executable or `wuwei`, one literal command at the workspace
   root. No stamp for compounds, wrappers, arbitrary shell activity, a child,
   a denied call or a different CLI. Refuse on unsafe cache path or write failure.
4. The Python CLI checks the matching slot at entry, independently of the plugin
   and model. Require a well-formed call ID, matching arguments and age from zero
   through five seconds. Clear on read under the existing lock. Clear a leftover
   on matching after. Never reuse the workspace-wide doctor timestamp. Qualify
   native doctor stamps by host and session too. Outside a session, report
   liveness unknown. A delayed permission prompt can require a fresh invocation.
   In [D4][d4] the CLI could read the stamp. Only the hooks independently
   know the call ID that joins before to after. A missed cleanup could briefly match an identical
   overlapping command. Serialize protected calls in the skill. No bearer token
   or second process mediates effects.
5. Without a match, warn on every session CLI invocation. Keep reads, ordinary
   planning and job inspection available. Disable the `auto` branch on both
   `plan add` (including batch) and `plan view`. Refuse `watch --shepherd`
   before dispatch. Skip answer intake on normal watch, `--record`, `--due`
   and `--wait`, including deferred writes in `_due`. Check the original stamp
   time again before applying queued replies. After expiry let a wait signal
   pending work for a new foreground watch. Never accept a local `--extend`
   as an owner answer. Run initial setup outside OpenCode. Refuse an in-session
   init without a match before it can import legacy approvals or attestations.
6. Loss becomes visible on the next WUWEI invocation, never by polling while
   idle. Direct Git or API operations may escape and gain no WUWEI check.
   Only a live hook judges direct merge and auto-merge requests or credits a
   gate. A check cannot recall an already dispatched operation. Keep earlier
   evidence, jobs, session and resume intact. Restore the plugin and run
   `/wuwei-run` again. A new checked call restores eligibility for that call.
   Never backfill an unwitnessed gate from history.

## Calls and doors

[The forwarder](../plan.md#forwarder) gets the session on every callback.
Require a matching session ID, root parent null or a valid child parent, absolute
session directory resolving to this workspace and, on tools, a call ID, known
tool and complete typed input. Use `location.directory` as cwd, never the plugin
process directory. Refuse conflicting working-directory overrides. Use session
and call IDs as `session_id` and `tool_use_id`. On lookup or validation error
refuse before, drop audit data afterward. No confirmation from a question event.

| Live input | Decision under [design §§7-8][design] |
|---|---|
| `shell.command` to Bash | Refuse unsafe refs, force, destructive or protection writes, unreadable door calls, leaks, fabricated hooks and unsafe PR create, ready, review and merge routes. Preserve verified host delegation. Refuse unresolved infrastructure asks and direct the owner to GitHub |
| `edit` and `write` to Edit and Write | Require path and old/new strings or content. Map path to `file_path`. Refuse protected records, transcripts and cache writes. Extend the same path checks on shell and file writes to `.opencode/`, `opencode.json` and `opencode.jsonc` |
| Direct MCP with `codemode:false` | Map only known unambiguous `<server>_<tool>` names to `mcp__server__tool` with original arguments. Apply leak, push and PR doors. Refuse opaque `execute`, unknown tools and ambiguous names |
| Read, glob, grep, skill | Pass recognized reads through the normal checks. No extra tool grants |
| Model drift, ceiling, missing reports, PR gaps | Detected only, via advice, masked traces and PostToolUse where evidence exists |
| Unseen programs and unhooked clients | Unsupported for refusal. Detect only surviving external evidence |

Before errors include a failed lookup, missing executable, timeout, unreadable
response or unknown decision. Log a masked reason where possible. After errors
cannot reverse the tool. A successful plan pass records `plan.session`.
Never run local answer confirmation on these events. Use the independent child
proofs below in place of a native parent transcript.

## Decisions

Use `owner-on-github` in `allow`, `WUWEI_OWNER` and a distinct authenticated
writer. Never enable them silently. Use `wuwei ask` and park the item.
[Watch][cli] matches `ask.posted` to a later answer at its target, excluding the
writer. Retain the author and URL. Ignore chat, permission clicks, synthetic
messages and local forms for every decision. Chat can give nonbinding context.

- `one-way:`, `trust:` and `owner review:` require an approving owner review on
  the asked and still current PR head.
- `plan:`, `goal:`, `scope:`, `infra:`, both `breaking:` questions and `exception:`
  use an unedited offered label plus question ID from the owner or an existing
  class-authorized respondent. Keep stale item, digest, exact gap, head and
  duplicate checks. A valid reply is applied once.
- With one login, keep it for the human. Give the planner a separate GitHub App
  writer, set `WUWEI_BOT_LOGIN` to its actual login if discovery fails, and have
  that writer open PRs needing the owner's review. Until then leave decisions
  pending or use a Claude Code planner with its existing confirmed answer route
  in local answer mode. Never relabel the same login. A local `wuwei answer`
  command is a later idea only. Existing live `auto-approve` policy still applies
  to eligible open goals, independently of human replies.

## Seats and stop

[B6][b6] supports background work and later readback. Apply shared seat selection,
lane, item, duplicate, andon, role and acceptance checks before recognized launches.
A shell can start other programs, which acquire no seat identity by naming a role.
For credited reviews require a direct foreground invocation and an untruncated
result with confirmed exit zero. Record the allowed before with call ID, time,
role, item, head and command and brief digests. Join once to a successful after
in the same workspace, host, session and call. Require the exact command and a
unique child whose first task matches the brief and whose final report matches
the observed result within that interval. A detached start is only a start. Missing
after, ambiguous output, lost proof or a bare result file leaves the gate open.

| Gate harness | Proof in addition to the parent join |
|---|---|
| Claude Code | `claude -p` with explicit new session ID and matching sentinel agent. Reuse [the native reader][hook] for account-root transcript, cwd, first brief, agent, time bounds and final assistant report |
| Codex | `codex exec` with structured output identifying a fresh root thread. Reuse the rollout checks for unique account path, cwd, first task, time, last own final answer and file writes. Require completion matching the result. No assumption of a Claude companion job |
| OpenCode | Use only the [separate seat design](../../harness-adapters/spec.md) when it can prove a protected verdict hand-off. The [C1 read-only run](../research.md#a-and-c) supplies report text only. Until then no OpenCode gate credit |

Qualify each completion shape before enabling it. Check exact final verdict line,
role, item, quotes, PR, head, timing, file hash and rewrite rules through
`_verdict_problem`. Keep a masked report once through `_keep_report`. Return it
via `deliver` at root Stop, never discard it on a before callback that cannot
display it. A hand-back, tool notification or partial stream is progress only.
On failed proof record masked `seat.unconfirmed` where possible. Never synthesize
a native SubagentStop or turn a local reply into a pass.

For a root planner with no running seat or background work, feed idle to Stop.
Use the existing board, day-end and changed-work checks. Bound synthetic
continuations to one per root session, including across resume. Record the hold
before sending. Ignore child, interrupted or uncertain idle. Never count synthetic
text as human activity or assume another planner's transcript establishes quiet.

## Ledger and verification

At [ws.record](../../../cli/wuwei/ws.py), include top-level `host` and `session`
before hashing every new row. Use `claude`, `codex` or `opencode` with the native
ID. For a plain terminal use `cli` and null, for indeterminate identity `unknown`
and null. Preserve `data.session` and item host fields for their existing meanings.
Use the pair for session-local lookups, reminder state and report delivery.
Keep the validated identity for the whole CLI invocation, including watch writes.
Keep shared plan locks, lane ownership and cross-session duplicate checks global.
Leave legacy rows unchanged and ineligible as liveness proof. `wuwei verify`
still checks previous hashes and row digests per clone, including new tags.
It cannot prove identity, missing events, uninterrupted enforcement or verdict
validity. Evidence still rechecks the head and file.

[design]: ../../../docs/design.md
[cli]: ../../../cli/wuwei/__main__.py
[hook]: ../../../cli/wuwei/hook.py
[b1]: ../research.md#b1
[b2]: ../research.md#b2
[b3]: ../research.md#b3
[b4]: ../research.md#b4
[b6]: ../research.md#b6
[d2]: ../research.md#d2
[d3]: ../research.md#d3
[d4]: ../research.md#d4
[d5]: ../research.md#d5
