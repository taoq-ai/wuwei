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
| Protected WUWEI actions without a matching call stamp | refused | The CLI itself withholds approval, intake and merge [D3][d3], [D4][d4], [D6][d6] |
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
2. For hooks use the validated event host and session. For CLI calls use
   [D3][d3] markers in order. Presence of `OPENCODE_SESSION_ID` or `OPENCODE=1`
   selects OpenCode even with inherited native markers. A missing or malformed
   OpenCode ID means OFF. Otherwise use `CLAUDE_CODE_SESSION_ID` or
   `CODEX_THREAD_ID` for the native caller, unknown for conflicting markers
   and CLI for a plain terminal. Ignore `AI_AGENT` and ancestry. Identification
   alone never validates a planner for seat credit.
   Only OpenCode gets steps 3-6. Claude Code and Codex keep their existing
   doctor and action policies, including automatic approval, intake and merge.
   Launch nested harnesses with outer markers stripped in either direction,
   including `WUWEI_CALL`. When starting either native planner inside OpenCode,
   clear all OpenCode markers first. Without cleanup the two directions can
   look identical. An unmanaged mixed shell therefore selects OpenCode and
   may report OFF. Stripping every marker can defeat detection.
3. After allowing a single direct root foreground WUWEI command, Python issues
   a fresh `secrets.token_hex(16)` in its before reply. First write a local
   `hook-seen` entry keyed by workspace, OpenCode session and token, with call
   ID, issue time and digest of literal argv after the executable. Use the
   existing parser, require workspace root and the installed executable or
   `wuwei`. Never stamp compounds, wrappers, ambiguous input, children, denied
   calls or other programs. Refuse unsafe paths and write failures.
   The [forwarder](../plan.md#forwarder) prefixes only that command with
   `WUWEI_CALL=<token>` ([D6][d6]). Never set a session-wide variable.
4. At entry pop the variable before starting children. Under the existing
   lock consume only its slot once. Require the exact token format, valid
   call ID, session and argv match and age 0 through 5 seconds. Never search
   by arguments or accept a doctor timestamp. Clear matching leftovers on
   after and prune expired entries on issuance. Parallel calls have distinct
   slots. A missed after cannot lend a stamp to an untagged retry. The token
   correlates calls and offers no protection against deliberate same-user
   forgery. A delayed permission prompt can require a new invocation.
5. Without a match, warn on every OpenCode CLI invocation. Keep reads, ordinary
   planning and job inspection available. Disable the `auto` branch on both
   `plan add` (including batch) and `plan view`. Refuse `watch --shepherd`
   before dispatch. Skip answer intake on normal watch, `--record`, `--due`
   and `--wait`, including deferred writes in `_due`. Recheck the original issue
   time before each queued write. On expiry warn OFF and leave replies pending.
   Let a wait signal work for a new foreground watch. Never accept a local `--extend`
   as an owner answer. Run initial setup outside OpenCode. Refuse an in-session
   init without a match before it can import legacy approvals or attestations.
6. Loss becomes visible on the next unchecked WUWEI invocation, never by polling while
   idle. Direct Git or API operations may escape and gain no WUWEI check.
   Only a live hook judges direct merge and auto-merge requests or credits a
   gate. A checked call can finish past five seconds. Expiry governs entry
   and queued intake. It cannot recall a dispatched operation or set the seat
   completion deadline. Keep earlier evidence, jobs, session and resume intact.
   Restore the plugin and run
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

For credit, persist the allowed foreground launch with workspace, host, session,
call ID, time, role, item, head, command and brief digests. For `wuwei seat`,
hash the private brief before dispatch and require the checked CLI to match
those bytes and the call ID from its consumed stamp. Bind the exact assignment
separately ([D6][d6]).

Persist the matching successful `execute.after` post-tool record before granting
credit. Match workspace, host, root session, call ID and command. Require
confirmed zero exit, a complete untruncated result and one child matching the
brief and result within the interval. Under the planner lock consume this pair
once. A detached start, missing after, failed persistence,
ambiguous proof or a result file alone leaves the gate open.

When the planner is hosted in OpenCode, `wuwei seat` reports only and writes no
attestation. For [#1395](https://github.com/taoq-ai/wuwei/pull/1395) it stages
the masked candidate privately and returns only a bounded job and digest receipt.
Match both to the captured job and post-tool output before publishing a verdict
or releasing a builder result. Discard expired or orphaned candidates.
Builders earn no gate credit.

Both native child proofs and the staged seat route use [`hook._verdict_problem`][hook]
as the single `attest` writer after the join. Keep top-level planner `host` and
`session`. In `data`, bind `agent` to the job in `seat.started` and `source` to the
child harness (`opencode` for #1395). Record `role`, `gate`, `item`, `pr`, full
`head`, relative `path`, `sha256`, `verdict` and `confidence` with the existing
model, effort and finding fields.
A missing after leaves zero new `attest` rows even if the child succeeded.

| Gate harness | Proof in addition to the parent join |
|---|---|
| Claude Code | `claude -p` with explicit new session ID and matching sentinel agent. Reuse [the native reader][hook] for account-root transcript, cwd, first brief, agent, time bounds and final assistant report |
| Codex | `codex exec` with structured output identifying a fresh root thread. Reuse the rollout checks for unique account path, cwd, first task, time, last own final answer and file writes. Require completion matching the result. No assumption of a Claude companion job |
| OpenCode | Require the qualified boxed seat capture and exclusive publication in #1395. The [C1 read-only run](../research.md#a-and-c) supplies report text only |

Qualify each completion shape before enabling it. Require the exact final verdict
path line for native reports. For #1395 the planner supplies the path internally
after exclusive publication and readback of the masked bytes. Check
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
[d6]: ../research.md#d6
