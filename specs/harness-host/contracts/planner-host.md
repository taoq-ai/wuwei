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
| Post-tool | detected only | `execute.after` maps result and status to PostToolUse. A move to background reports a running shell. Never throw or ask for a retry [B4][b4], [D4][d4], [E1][e1] |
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
3. After allowing one direct WUWEI command in the root session, Python issues
   a fresh `secrets.token_hex(16)` in its before reply. First write a local
   `hook-seen` entry keyed by workspace, OpenCode session and token, with call
   ID, issue time and digest of literal argv after the executable. Use the
   existing parser, require workspace root and the installed executable or
   `wuwei`. Never stamp compounds, wrappers, ambiguous input, children, denied
   calls or other programs. Require foreground execution except for the
   [seat start](#seats-and-stop). Refuse unsafe paths and write failures.
   The [forwarder](../plan.md#forwarder) sends `export WUWEI_CALL=<token>; <command>`
   in that shell alone. The export keeps the original command visible to OpenCode
   permission rules. Never set a session-wide variable.
4. At entry pop the variable before starting children. Under the existing
   lock consume only its slot once. Require the exact token format, valid
   call ID, session and argv match and age 0 through 5 seconds. Never search
   by arguments or accept a doctor timestamp. Clear matching leftovers on
   completion and prune expired entries on issuance. An [early callback][e1]
   for a running start must leave its entry available until use or expiry.
   Parallel calls have distinct slots. A missed after cannot lend a stamp to
   an untagged retry. The token correlates calls and offers no protection
   against deliberate same-user forgery. A delayed permission prompt can
   require a new invocation.
5. Without a match, warn on every OpenCode CLI invocation. Keep reads, ordinary
   planning and job inspection available. Withhold seat admission and release.
   Disable the `auto` branch on both `plan add` (including batch) and
   `plan view`. Refuse `watch --shepherd` before dispatch. Skip answer intake
   on normal watch, `--record`, `--due` and `--wait`, including deferred writes
   in `_due`. Recheck the original issue time before each queued write. On
   expiry warn OFF and leave replies pending.
   Let a wait signal work for a new checked watch. Never accept a local `--extend`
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
| `edit` and `write` to Edit and Write | Require path and old/new strings or content. Map path to `file_path`. Refuse protected records, transcripts and cache writes. Extend the same path checks on shell and file writes to `.opencode/`, `opencode.json`, `opencode.jsonc` and the user's `.config/opencode` |
| Direct MCP with `codemode:false` | Map only known unambiguous `<server>_<tool>` names to `mcp__server__tool` with original arguments. Apply leak, push and PR doors. Refuse opaque `execute`, unknown tools and ambiguous names |
| Read, glob, grep, skill | Pass recognized reads through the normal checks. No extra tool grants |
| Model drift, ceiling, missing reports, PR gaps | Detected only, via advice, masked traces and PostToolUse where evidence exists |
| Unseen programs and unhooked clients | Unsupported for refusal. Detect only surviving external evidence |

Before errors include a failed lookup, missing executable, timeout, unreadable
response or unknown decision. Log a masked reason where possible. After errors
cannot reverse the tool. A successful plan pass records `plan.session`.
Never run local answer confirmation on these events. Use the independent child
proof below in place of a native parent transcript.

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

Every seat uses the planner's own harness in this release. Under OpenCode use
the qualified boxed OpenCode route in [#1395](https://github.com/taoq-ai/wuwei/pull/1395).
Leave unsupported roles waiting. [B6][b6] showed that Claude Code and Codex
can run as children, but either can exceed the ten-minute foreground limit too.
Defer both routes (H7a and H7b). Shell output alone confers no seat identity.
The [C1 read-only run](../research.md#a-and-c) supplies report text only.

Use two separate shell calls, each with its own [stamp](#admission).

```text
wuwei seat opencode --role R --item I --repo O/N --ref BRANCH --head SHA --model M --effort E --brief ID
wuwei seat join JOB
```

1. Start admits the request, starts the job and prints its job ID. In
   `execute.before`, hash the literal argv and private brief. Require the CLI to
   match those bytes and the start call ID from its consumed stamp. Check
   role, item, lane, duplicate work, andon, acceptance and target as in #1395.
   Before dispatch, record admission against the job with workspace, host, root
   session, start call ID, time, command and brief digests and the fields above.
   The worker can run past ten minutes even if the start moves to the [background][e1]. Its
   callback, exit and any later notification earn nothing. Keep admission
   when cleaning up the stamp. Recover a lost job ID from that record.
   Stage the masked candidate privately.
2. Join is a short foreground call in the same root session. While the job
   runs, report that and exit nonzero without consuming the job. On successful
   completion, return the bounded job ID and digest receipt and exit zero.
   A failed, expired, unknown or consumed job exits nonzero. Neither CLI call
   publishes a verdict, grants credit or releases a builder bundle.
3. H7c saves the join's `execute.before` before the CLI runs and persists
   the matching successful `execute.after` before release. Match workspace,
   host, root session, join call ID, exact command and [assignment][d6].
   Require a consumed join stamp and [foreground completion][e1]. Both
   `status` and `result.metadata.status` must be `completed`. Require
   `result.metadata.truncated` false and both `result.metadata.exit` and
   `result.output.exitCode` zero. Match the single receipt in `result.output.output`
   to the admitted job ID and the digest of one verified result from #1395.
   The receipt read must fall within the join call. The job runs after
   admission and may finish before the join begins.
4. Under the planner lock H7c alone consumes the proof once per job, even on
   concurrent joins. Recheck the target and qualification. Dispatch #1395's
   verdict publication or builder bundle release only on success. A missing
   admission, failed write, missing join callback, backgrounded join, expired
   candidate or mismatch leaves the gate open and the bundle private.
   Discard expired or orphaned candidates. On failed completion proof require
   a fresh job and record masked `seat.unconfirmed` where possible.

For a gate, the planner supplies the path internally after exclusive publication
and readback of the masked verdict. Use
[`hook._finish`][hook] as the single `attest` writer. Check role,
item, quotes, PR, head, timing, file hash and rewrite rules. Keep top-level
planner `host` and `session`. In `data`, bind `agent` to the job in `seat.started`
and `source` to `opencode`. Record `role`, `gate`, `item`, `pr`, full `head`,
relative `path`, `sha256`, `verdict` and `confidence` with the existing model,
effort and finding fields. Builders earn no gate credit.
Keep a masked report once through `_keep_report`. Return it via `deliver` at
root Stop. After the one idle continuation, return new reports in the next
root context. Never discard a report on a before callback that cannot display it.
A hand-back, tool notification or partial stream is progress only. Never
synthesize a native SubagentStop or turn a local reply into a pass.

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
New report versions and pending answers use a host and a dot before the session ID, so their names cannot match older files.
For an older delivery, count each native host with a tagged row, its own transcript on disk or the current call for that ID.
Only a sole host can claim it. If both qualify, neither gets it and the board names the session.
An untagged seat stays held and active once, counting toward both native ceilings and never OpenCode's.
A `prompt` row settles an answer when it has the same tool ID and either the same host and session, or the same question with the same answer, whatever its age.
Record only the answers no `prompt` row settles, each question of a batch on its own.
The latest pending row of a host and session stands for its tool ID.
List it as unrecorded until a `prompt` row settles each answer it carries or a later `answer.unconfirmed` row names that tool ID, question and answer. For a row without answers, match the tool ID and listed questions.
Among rows without a host the tool ID alone decides, as before.
Leave those rows unchanged. `wuwei verify`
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
[e1]: ../research.md#e1
