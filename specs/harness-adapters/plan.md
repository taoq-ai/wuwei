# Implementation Plan: WUWEI harness adapters

Branch `spec/harness-adapters` | 2026-12-21 | [Spec](spec.md) | [Research](research.md) | [Tasks](tasks.md)

[Fable cross-check](spec.md#fable-cross-check) records a resolution for each of F1-F9.

## One process per seat

Follow [seat harness selection](spec.md#seat-harness-selection) on both planners.

- At planner SessionStart, report `claude` or `codex` in orientation from the resolved
  `transcript_path` under `ws.PROJECTS` or `ws.SESSIONS`, respectively. Otherwise match
  `session_id` to a nonempty `CLAUDE_CODE_SESSION_ID` or `CODEX_THREAD_ID`. Require a unique
  match or report unknown. This hint supplies a default only and proves no identity.
- The charter tells the planner to call `wuwei config --harness <role> <tier>` using the
  model advice tier. Read `ws.raw_config` before filtering. Check the tier key, then the role
  key. On the first match, validate the entire two-word value and return the harness name
  without `use `. Reject a malformed match. Return `unset` only if both keys are absent.
- Keep both `ws.py` filters unchanged. WUWEI 5.12.0 drops single-word values on rewrite but
  preserves `"use claude"`. Its model readers look up exact role keys and ignore the
  `harness ` prefix. Ordinary model rows still split at the last whitespace for effort.
- On `unset`, the planner applies standards, then the host. Stop if the needed default is
  unknown. Use existing native or cross-harness routes for Claude Code and Codex. Only OpenCode
  uses `wuwei seat opencode` with a brief on stdin.
- The charter directs the planner to apply a matching capability rule only before work starts.
  A door denial or failed isolation never qualifies. Before a retry run
  `wuwei plan switch <id> --reason "<role> <from> to <to> because <capability>"`.
  The CLI checks the item and nonblank reason and appends an item-linked `seat.switch` ledger
  note with the masked reason. Leave plan state and run evidence untouched. The note records
  the planner's decision. The runtime neither judges the prose rule nor reroutes launches.
  If recording fails, stop. Repeat all admission checks on the alternate route.

The planner-side Python 3.11+ stdlib ACP client in `cli/wuwei/seat.py` starts a fresh server
over private stdio, checks each request through [the existing hook](../../cli/wuwei/hook.py)
and retains the stream in memory until completion.
No daemon, TypeScript plugin, new configuration key or second policy engine.

Use one dictionary in `seat.py`. Qwen Code, Goose and Gemini can add entries after the same
[contract](contracts/harness-adapter.md) tests. Ship only this entry. Bind role at launch even
if the server omits it from later updates.

| Per-harness data | OpenCode v2.6.6 |
|---|---|
| Executable, version, argv, config roots and policy format | Pinned absolute binary, `opencode acp`, isolated home and config, wildcard ask with narrower denies |
| Role rendering and config selectors | Primary charter name via `mode`, model via `model`, effort via `effort` [A3][acp] |
| Tool names, argument aliases and child identity | `toolCall.name`, `rawInput`, [five mappings](contracts/harness-adapter.md#input-and-decision-rules), `_meta["opencode/child-session"]` [A1, A6][acp] |
| Update, text, completion and usage fields | `sessionUpdate`, `agent_message_chunk` with `content.text`, `tool_call_update.status`, prompt result `stopReason` and `usage` [A1, A4][acp] |

Reuse charter assembly in `agents.py` and render reviewed primary roles into planner-controlled
config before launch. Apply existing model settings or explicit selections. Narrow native tools
to reviewed grants. If grants cannot be represented separately, withhold the broader capability.
Record requested and confirmed settings separately. Provider resolution remains unmeasured.

### Gate output

Give the path paragraph under “The verdict” in `charters/_gate.md` a native and a confined
variant. D1 selects exactly one during charter assembly. Keep the verdict format and review
rules shared. Claude Code and Codex retain the absolute workspace instructions byte for byte.
For an OpenCode primary, replace the entire paragraph, including the native retry instructions.
Render the following with the launch values filled in before sending the brief.

> Use `write` once to create `.wuwei/verdicts/<item>/<gate>-<sha7>.md` relative to the seat
> checkout. Leave existing files untouched. End your report with this exact line:
>
> `Verdict file: .wuwei/verdicts/<item>/<gate>-<sha7>.md`

Before D1 renders the role, A1 derives the path from the bound item, gate and first seven
characters of the head SHA. Require a single safe item component without whitespace. If the
planner already holds that name, use the next free suffix (`-2.md` through `-998.md`) in both
places. Abort if no name is available. Bind the path to the job and pin the empty item directory
under the fresh seat checkout. Use that checkout as the ACP session's working directory.
Only a fresh launch can retry a failed hand-off. A brief cannot override the path.

## Admission

1. Check the planner's proposed Agent launch through `hook.handle` (item, lane, holder, promise,
   acceptance and gate quotes). Bind the run to the authorized brief and role. Start only the
   pinned executable under the [Landlock profile](#attestation). Pass no publication or planner
   state credentials. Close unrelated descriptors and isolate stderr from the protocol.
2. Require immutable effective `{"action":"*","resource":"*","effect":"ask"}` for every enabled
   tool, including child tools, with native denies for ungranted or unmapped operations. Exclude
   auto approval, saved grants, plugins, project overrides and reloads that could widen access.
   Require a release-tested configuration with those sources disabled or outside write grants.
   Refuse unsupported layouts. A config option list alone cannot certify permission precedence.
   Put specific denies after the wildcard because the last matching rule wins. Managed
   [policies][policy] can further restrict access. [D][acp] blocked two prefix matches
   but allowed a trailing force flag and a Git directory option. Patterns cannot replace guards.
3. Before sending the brief, require successful ACP `initialize` (protocol 1), `session/new` for
   the expected cwd with a fresh sessionId, and the expected primary role, model and effort in
   `configOptions`. Select them with `session/set_config_option` and verify effective values
   after changes. A subagent-only role is ineligible [A3][acp]. Abort on drift, mismatch, restart,
   error or timeout. Record the masked reason. Never reuse admission or fall back to raw launch.
4. Reject any tool request before admission. Send orientation and the brief in the first
   `session/prompt`. Route each `session/request_permission` through the
   [decision rules](contracts/harness-adapter.md#input-and-decision-rules).
   Only `allow_once` can release a pending ask. Use `reject_once` for refusals, never
   `allow_always`. Without a client answer the pending tool cannot run. [A5][acp] saw no
   effect on stdin close or after 45 seconds of silence. Terminate on timeout.
   Longer waits and a stalled reader were unmeasured. Admission needs no plugin handshake,
   force-push challenge or model turn.
5. Keep the read loop independent of prompt completion. Queue each masked refusal for the next
   prompt on that root, identifying the child when applicable. [A2][acp] returned only a generic
   decline and `cancelled`. Allow one corrective prompt per distinct refusal within the run
   deadline. Stop on repeats or external cancellation. Never attest a cancelled turn.

[A6][acp] observed parent `end_turn` before a child's request. Keep serving requests until
all authorized work finishes or the run deadline expires. Track outstanding launches from approval,
even before a child ID appears. Require explicit correlated completion to clear each one. If the
server supplies no reliable terminal event, cancel and reap at the deadline, report incomplete
and give no credit. Never infer completion from silence. Disable native delegation for counted
gates and launch each reviewer as its own primary seat. Do not mix child text into a root report.

## Attestation

The counted record is the planner's `attest` append in `.wuwei/ledger/<clone>.jsonl`, derived
from its own launch, ACP capture and checked verdict. The seat supplies the report and verdict
content. Only the planner can bind them to a run and append the record.

### Why the seat cannot write the record

Run a small stdlib `ctypes` launcher in the child before exec. Probe Landlock (ABI 8 measured,
require the tested rights including truncate, refer and signal scope), set no-new-privileges,
install filesystem restrictions plus signal and abstract socket scopes, then exec the server.
Any setup failure exits before exec. No root, user namespace or PID namespace is required.
[C][acp] found namespace creation unusable on the test host.

- Grant writes only to a fresh seat checkout including its empty verdict output, scratch and
  isolated writable runtime data. Keep the planner checkout, code, config, ledger, state and
  other seats outside every writable tree. Reject overlaps, aliases and inherited write handles.
  Grant only necessary reads and execution, including runtime access to `/proc`, `/sys` and
  `/run/systemd/resolve`. Never grant a writable ancestor of protected state.
- [C, layout A][acp] allowed the same user's unsandboxed writes. With the state directory a
  read-only sibling, append, overwrite, truncate, create, mkdir, link, delete and rename of
  files or the directory failed. OpenCode itself failed to append or create there while writing
  successfully in its workspace. Layout B allowed writes under a writable parent despite a
  read-only child rule. Landlock grants add together.
- Signal scope denied both signal zero and TERM to an outside process. Reading its environment
  failed. Process names and command lines remained visible, chmod succeeded and networking was
  unrestricted. This protects local record contents against the confined seat. It cannot prove
  availability, prevent remote writes or stop an unconstrained same-user process. Exclude
  access to outside writers and never import seat-controlled state or sync history as proof.
- OpenCode needs a writable database. [Q4][first] rewrote a completed report and the API served
  the change. SQLite, API and export are cross-checks only. Today's Claude Code and Codex routes
  correlate same-user transcripts or rollouts with launches and reports. OpenCode requires stricter
  local write isolation. Existing routes keep their current guarantees.

Trust the pinned server for framing and attribution. Landlock does not authenticate stdout.
Require that tools cannot inherit or reopen the ACP pipes or inject protocol frames. Test this
before enabling credit. [C][acp] ran headless OpenCode under Landlock and A tested ACP separately.
ACP under Landlock and descriptor isolation are unmeasured. Withhold credit until D4 and the
[live gate hand-off](tasks.md#gate-hand-off-release-test-d1-d4-a1-a3) pass for the pinned release.

### Record and verification

1. Before spawn bind a fresh job ID, planner session, harness, executable, cwd, repository, PR,
   full head, role, item, brief digest and acceptance quotes. On admission bind the process handle,
   root session and confirmed settings. Record `seat.started`. Never take authority from tool data.
2. Accept only bounded ordered frames for that run. Assemble text chunks from the last successful
   root prompt, excluding prior turns, thoughts and tool results. Require one unambiguous final
   verdict line, matching `end_turn`, no pending calls, then close stdin and require EOF and clean
   exit. Reject truncation, foreign roots, child activity on a gate or conflicting evidence.
   A database disagreement holds credit if checked. A database match cannot repair missing proof.
3. Match the last line exactly to the [rendered line](#gate-output). A2 opens the bound filename
   under the pinned seat directory, never a path chosen by the report. Require one fresh regular
   file. Reject traversal, symlinks, multiple hard links or changes during read. The planner masks
   the snapshot and atomically creates the same relative path under its own workspace root.
   Reject any collision or symlink without overwriting. Never reopen the seat path as evidence.
4. Share the verified finish of `_external_gate`, `_verdict_problem`, `_keep_report` and `ws.record`.
   A3 passes the planner root and matched line to the shared check. Validate and hash the masked
   planner copy. Match gate, item, repo/PR, head and verbatim probes. Preserve ancestry and rewrite
   checks. Store the planner-relative path as `attest.path` so `evidence.verdicts` reads and
   checks the same bytes under the planner root.
   Record `source=acp`, harness, job as agent, both sessions, role, launch and masked report digests,
   gate, item, head, PR, verdict path, sha256, decision and confidence. Serialize completion per
   job, deduplicate retries, record `verdict.rewritten` for changed content and deliver the masked
   report once. Record `seat.stopped` on completion. Failed proof yields masked `seat.unconfirmed`
   and no credit. A poll or replay cannot manufacture a completion.

## Constitution and runtime budget

The design changes no runtime. Implementation retains stdlib Python, seven keys, existing door
policy and test-first delivery. Count physical lines in `cli/wuwei/*.py` as in `tests/test_setup.py`.
Estimates include replacement code. Removals refer to 632f6056.

| Task | Added | Removed | Net | Basis |
|---|---:|---:|---:|---|
| D1 Role and profile | 36 | 4 | 32 | Share agents.py:22-24,38 charter assembly |
| D2 Translation and shared validation | 60 | 1 | 59 | Replace guards.py:675 coercion with typed dispatch |
| D3 ACP loop and replies | 102 | 0 | 102 | 87-line probe less logging and flags, plus strict framing, correlation and deadlines |
| D4 CLI, admission and isolation | 95 | 0 | 95 | 37 for launch and config checks, 58 for the 34-line Landlock probe plus layout and error checks |
| D5 Lifecycle | 25 | 0 | 25 | Reuse hook events and reminder state |
| D6 Seat selection and switch | 31 | 1 | 30 | 8 for host detection, 12 for CLI lookup and validation, 11 for recording and replacing guards.py:36 |
| A1 Launch binding | 26 | 0 | 26 | Reuse D4 process and profile |
| A2 Capture and import | 42 | 0 | 42 | Reuse D3 reader and atomic writes |
| A3 Verified finish | 45 | 12 | 33 | Extract hook.py:490-501 brief and verdict checks |
| Total | 462 | 18 | 444 | Python only |

4,348 + 444 = 4,792. The owner approved raising the cap from 4,400 to 4,800 on 2026-12-21,
leaving 8 lines. D1 selects the charter paragraph within role rendering. A1 binds the filename
using the existing next-free rule in `hook.py`. A2 already budgets for a checked snapshot and
A3 reuses planner-relative lookup. The hand-off needs no additional runtime task.
Count each task again before merge. Cut in order if needed, first optional database comparison,
then extra doctor detail beyond supported/unsupported and the failure reason, then optional
usage summaries. These cuts carry no advance savings. If still over, defer shipment. Preserve
validation, refusal delivery, child handling and isolation. Roll back by reverting adapter commits.

[acp]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7920048342
[first]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
[policy]: https://opencode.ai/docs/permissions/
