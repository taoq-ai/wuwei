# Harness adapter contract

The boundary is the call to `hook.handle(root, event, payload)`. Claude Code supplies the current
shape, `hook.codex()` translates Codex and the planner translates ACP requests.
These are functions over existing dictionaries. Keep vendor names out of guard and verdict policy.
Current behavior follows [hook.py](../../../cli/wuwei/hook.py) and [design §§7-8](../../../docs/design.md#7-the-doors).
Q numbers cite the [first spike][spike]. A-D cite the [ACP spike][acp]. Target behavior is
proposed. The references identify the observed inputs and effects available to implement it.

## Events, tools and results

| WUWEI shape | Claude Code | Codex | OpenCode v2.6.6 via ACP |
|---|---|---|---|
| Session start | `SessionStart(cwd, session_id, source)` returns orientation, including compact. | Same registered hook and context output. No compact parity assumed. | After admission map the fresh `session/new` result to SessionStart once. Send orientation with the first prompt. Compact parity unmeasured. [A3][acp] |
| Pre-tool door | `PreToolUse` with `Bash.command`, Write/Edit/MultiEdit.file_path, NotebookEdit.notebook_path or `mcp__*` arguments. | Same Bash shape when supplied. `apply_patch.command` becomes Edit.file_paths including moves. No general shell alias in the mapper. | Map `session/request_permission` by toolCall.name and rawInput. Return one selected option before execution. [A1-A2][acp] |
| Post-tool | `PostToolUse(tool_use_id, tool_response)` includes Bash stdout, Agent.agentId, answers. Trace and return context. | Same event. Decode spawn result and answer IDs before post processing. | Join completed or failed `tool_call_update` by toolCallId for PostToolUse. Trace typed output if present. An in_progress update can precede permission. [A1-A2][acp] |
| Seat launch | Agent or Task with `subagent_type, prompt, description, model, effort`. External companion via Bash job. | `spawn_agent` or `collaborationspawn_agent` maps agent_type, message, task_name, reasoning_effort and agent_id or task_name result. External Claude print via Bash. | Launch a primary via `session/set_config_option` for mode, model and effort. Map a nested subagent request to Agent. [A1, A3, A6][acp] |
| Seat stop | `SubagentStop` checks parent tool use, child metadata and last report. | `SubagentStop` checks rollout, fork, spawn pair, role and final answer. | Verify root prompt response, clean server shutdown and planner capture. Child completion unmeasured. [A4-A6][acp] |
| Session stop | `Stop(stop_hook_active)` returns block and reason for new work. | Same Stop response. | Use root `stopReason` and usage for turn end. Keep answering late requests. Only the existing planner runs Stop reminders. [A4, A6][acp] |
| Owner question | `AskUserQuestion.questions[]`. Match tool_use_id and transcript toolUseResult.answers before recording. | `request_user_input` maps question IDs and answers to question text. Unconfirmed. | Disable seat questions. ACP owner identity unmeasured. The earlier form lacked identity and headless rejected questions. [Q5][spike], [B][acp] |
| Seat report | SubagentHandback.message or last assistant text at stop. Mask and keep for delivery. | Child's last own final_answer or verified external final text. Match native notification before suppressing delivery. | Collect root `agent_message_chunk` text on the planner pipe. For gates require the [rendered relative verdict line](../plan.md#gate-output). Child final text unmeasured and mutable history insufficient. [A4, A6][acp], [Q4][spike] |

For a confined primary, `Verdict file: .wuwei/verdicts/<item>/<gate>-<sha7>.md` names a file
relative to the seat checkout. The planner binds the exact name at launch, including any retry
suffix. Only the planner copies the masked bytes to that relative path under its own root and
records the checked path and hash in `attest`. The [handoff under Landlock](../tasks.md#gate-hand-off-release-test-d1-d4-a1-a3)
is unmeasured. Require it to pass before counting ACP gates.

### Input and decision rules

The planner owns the workspace root, role, `agent_type` and `agent_id`. Bind every seat call
to the job, session and toolCallId. Use the JSON-RPC request ID for its reply. Reject duplicate
keys, stale IDs, conflicting aliases and unexpected types. Never pair by arrival order or title.
Use [A1][acp] inputs as follows.

| ACP name and rawInput | PreToolUse payload and checks |
|---|---|
| shell {command, cwd or workdir, timeout, background} | Bash.command with the actual working directory resolved against launch cwd. Preserve command spelling. Reject blank commands and ambiguous directories. |
| edit {path, oldString, newString} | Edit.file_path with both complete strings as old_string and new_string. |
| write {path, content} | Write.file_path and content. Validate paths and preserve spelling for guards. |
| server.tool {arguments of the tool} | Map the registered pair to mcp__server__tool with the full object as tool_input. Check operation, owner, repo, branch, PR, draft boolean and reviewers where applicable. |
| subagent {agent, description, prompt} | Agent.subagent_type, description and prompt. Validate the requested role and run launch_problem as for a primary. Keep caller identity separate. |

Refuse a non-string `Bash.command` in shared `guards.pre_tool` before conversion on **every**
route. Replace the coercion with a type check and typed dispatch (two or three lines).
[Q2][spike] let an array through. Keep Claude Code and Codex output formats and the existing
Codex patch mapping. Unmeasured ACP patch, notebook, nested execution and provider delegation
stay disabled. A new effectful shape needs a complete mapping and live refusal control.

Send recognized read requests through the same hook as reads. Reject unknown tool names.
Resolve guard inputs against the seat checkout while reading policy and evidence from the
trusted planner root. Reject a cwd that cannot be matched to the authorized workspace.

A child still uses the parent sessionId. Check `toolCall._meta["opencode/child-session"]`
(id, parentID, depth, title) and the child ID prefix on toolCallId against an authorized launch
[A6][acp]. Title cannot establish role. If no unique match exists, reject. Keep reading after
parent end_turn. Never promote an unidentified child to planner.

For every valid request call `hook.handle(root, "PreToolUse", payload)` in the planner. Reject
unmappable calls before dispatch. Preserve existing deny, ask, note and audit behavior.

- A normal return with no decision or a note on a validated call selects `allow_once`. Deny,
  ask without confirmed consent, invalid input, an unknown decision or protected check failure
  selects `reject_once`. Treat hook errors on known non-doors as today. A record failure cannot
  reverse a denial. Mask secrets and the canary before clipping diagnostics or storing reasons.
- Select the unique offered optionId by kind, never by position. Reply to that request with
  `result.outcome = {outcome:"selected", optionId}`. Never select `allow_always`. If a safe reply
  is impossible, close the pipe and terminate. Missing input, timeout or protocol failure grants
  nothing [A5][acp]. Post-tool and reminder errors only warn.
- Rejection returns “The user declined this tool call” and cancels that turn [A2][acp]. Put the
  masked WUWEI reason in the next prompt for the same run. Keep child reasons with the parent
  and identify the originating call. A rejection never supplies a human answer.

### Door coverage

“Refused” is the required pre-execution result for a failed check on an admitted route.
“Detected only” requires surviving evidence. [A1-A2][acp] measured tool classes and effects,
including an unchanged origin, unapplied edit, absent file and empty MCP log. [A6][acp] blocked
a launch and a late child shell. The spike used direct ACP decisions. Individual WUWEI rules,
real GitHub MCP operations and policy precedence under overrides still need D2-D4 controls.
Keep §7 branch protection delegation, draft, CI wait, approval and scratch exceptions.

| Door or observation | Claude Code | Codex | OpenCode via ACP |
|---|---|---|---|
| Force push, default ref push/delete, unsafe Git options and unreadable door commands | refused | refused on Bash | refused on shell [A1-A2][acp] |
| Merge or auto-merge with gaps, admin bypass | refused | refused on mapped routes | refused on shell and mapped MCP [A1-A2][acp] |
| Non-draft create, ready transition, early draft reviewer request | refused | refused on mapped routes | refused on shell and mapped MCP [A1-A2][acp] |
| Repository deletion, numeric API writes, protected settings, refs, contents, merges and forbidden or unreadable GraphQL | refused | refused on Bash | refused on shell [A1-A2][acp] |
| MCP push, merge, create, ready and reviewer operations | refused | refused on mapped MCP | refused on mapped MCP, probe tool measured [A1-A2][acp] |
| Secret or canary in network or MCP arguments | refused | refused on mapped routes | refused on shell and mapped MCP [A1-A2][acp] |
| Ledger, cache, canary, protected harness trees and fabricated hook calls | refused | refused | refused on edit, write and shell [A1-A2][acp] |
| Seat writes to plan, goals, config or state branch, restricted CLI actions and record access | refused | refused with seat identity | refused on edit, write and shell using launch identity [A1-A3][acp] |
| Invalid item, lane, concurrent holder, builder promise or acceptance, missing gate quotes | refused | refused for identified launches | refused before primary prompt or subagent dispatch [A3, A6][acp] |
| Invalid, repeated or misrouted owner questions | refused | refused | refused by disabling seat questions, ACP question transport unmeasured [B][acp], [Q5][spike] |
| Infrastructure writes needing consent | refused without consent | refused without consent | refused on shell without consent [A1-A2][acp] |
| Invalid gate hand-back before completion | refused when retryable | detected only after completion | detected only at root completion, no credit [A4][acp] |
| Model departure, seat ceiling, post-tool gaps, missing or rewritten final report | detected only | detected only | detected only [A3-A4][acp], [Q4][spike] |
| Outside the hooked process, unobserved aliases or direct store writes | detected only if evidence survives | detected only if evidence survives | detected only if evidence survives [Q4][spike], [C-D][acp] |

The planner keeps existing question validation and verified owner channels. A matching label
or anonymous form answer remains `answer.unconfirmed`. Distinguish cancellation from decline.
For planner idle consume at most one continuation per unchanged work set and session. Never
count a generated prompt as human input or resume interrupted work. Only the
[planner's capture](../plan.md#attestation) can support an ACP gate.

[spike]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
[acp]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7920048342
