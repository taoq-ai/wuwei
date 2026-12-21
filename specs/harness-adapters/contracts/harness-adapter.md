# Harness adapter contract

The boundary is the call to `hook.handle(root, event, payload)`. Claude Code supplies the current
shape, `hook.codex()` translates Codex and the OpenCode entry translates a tagged v2.6.6 payload.
These are functions over existing dictionaries. Keep vendor names out of guard and verdict policy.
Current behavior follows [hook.py](../../../cli/wuwei/hook.py) and [design §§7-8](../../../docs/design.md#7-the-doors).
Q numbers link to the [2026-12-21 experiment][spike]. “Proposed” identifies a bridge still to test.

## Events, tools and results

| WUWEI shape | Claude Code | Codex | OpenCode v2.6.6 |
|---|---|---|---|
| Session start | `SessionStart(cwd, session_id, source)` returns orientation, including compact. | Same registered hook and context output. No compact parity assumed. | Proposed launcher sends SessionStart once on first root `sessionID`, before releasing the task. Include orientation in the task. No native start or compact assumed. [Q4, Q6][spike] |
| Pre-tool door | `PreToolUse` with `Bash.command`, Write/Edit/MultiEdit.file_path, NotebookEdit.notebook_path or `mcp__*` arguments. | Same Bash shape when supplied. `apply_patch.command` becomes Edit.file_paths including moves. No general shell alias in the mapper. | `ctx.tool.hook("execute.before", …)` forwards tool, args, agent and session. Map `shell`, `edit`, `write`, `patch` below. Throw on refusal. [Q1-2][spike], [tools][tools] |
| Post-tool | `PostToolUse(tool_use_id, tool_response)` includes Bash stdout, Agent.agentId, answers. Trace and return context. | Same event. Decode spawn result and answer IDs before post processing. | Proposed correlated completed tool part from the stream to PostToolUse. Map stdout only if present and typed. Errors stay errors. [Q4-5][spike] |
| Seat launch | Agent or Task with `subagent_type, prompt, description, model, effort`. External companion via Bash job. | `spawn_agent` or `collaborationspawn_agent` maps agent_type, message, task_name, reasoning_effort and agent_id or task_name result. External Claude print via Bash. | Primary route uses `run --standalone --format json --agent <role>`. Native `subagent{agent,description,prompt}` maps to Agent, result sessionID to agentId. [Q4, Q6][spike], [tools][tools] |
| Seat stop | `SubagentStop` checks parent tool use, child metadata and last report. | `SubagentStop` checks rollout, fork, spawn pair, role and final answer. | Proposed launcher joins root stream, normal idle and successful exit. Native child idle and parent synthetic `childID,agent,state` are observations only. [Q3-4][spike] |
| Session stop | `Stop(stop_hook_active)` returns block and reason for new work. | Same Stop response. | `experimental.idle{sessionID,background[]}` calls Stop for the planner. `ctx.session.synthetic` carries a reminder. No idle on failure or interruption. [Q3][spike] |
| Owner question | `AskUserQuestion.questions[]`. Match tool_use_id and transcript toolUseResult.answers before recording. | `request_user_input` maps question IDs and answers to question text. Unconfirmed. | `question.questions[{header,question,options[{label,description}],multiple?}]` returns `state.metadata.answers: string[][]`. No answerer identity. Headless cancels. [Q5][spike] |
| Seat report | SubagentHandback.message or last assistant text at stop. Mask and keep for delivery. | Child's last own final_answer or verified external final text. Match native notification before suppressing delivery. | Last complete root assistant text in launcher stream. No agent name there. Child background result and database text can corroborate only. [Q4][spike] |

Use the trusted launch context for workspace, planner versus seat and role. A seat always has
`agent_type` and `agent_id`. Missing or conflicting identity cannot default to planner. Distinguish
actor from the requested child role. Require stable nonempty session and invocation IDs for joins.
Key by launch ID, sessionID and call ID. Never pair by arrival order, text or the latest session.
A missing post correlation costs a trace or confirmation, never retroactive permission.

### Input and decision rules

- Decode one object, reject duplicate keys and conflicting aliases. Validate before `door()` or
  `codex()` can coerce values. `shell.command` must be a nonblank string. A list, null or object
  is a refusal and a masked shape error. Q2's array passed silently. Resolve a string `workdir`
  against the known cwd for guard evaluation without changing the trusted workspace root.
- Map write/edit `path` to file_path. Require a complete `patchText` parse and check every add,
  update, delete, move source and destination as file_paths. Reject empty, partial or ambiguous lists.
  Preserve raw paths for existing spelling checks. Reject any unclassified effectful tool or changed
  schema before execution. Pure reads with known shapes pass to normal audit.
- Preserve the full object for mapped MCP calls including server, operation, repository, branch,
  PR number, draft boolean and reviewers where applicable. Reject missing required fields or wrong
  types. Disable unverified bridges, nested execution (`execute`), side-effecting extensions and
  provider delegation in the guarded profile. A new tool needs a mapping and a refusal fixture.
- Map launches through `launch_problem` before dispatch. Deny seat questions. Unknown target roles cannot start as
  WUWEI seats. Capture requested model and effort separately from measured values.
- Keep existing stdout semantics for Claude Code and Codex. For OpenCode require exactly one
  correlated JSON reply on exit 0. Python emits explicit `pass` only after a successful no-decision
  check, `note` with context, or `deny` / `ask` from hookSpecificOutput.permissionDecision with
  masked reason. Pass leaves native restrictions intact. An ask needs a real permission prompt.
  Without one, throw. A Stop block carries its own reason. Never parse prose as a decision.
- For pre-tool, throw on deny, timeout, nonzero exit (including 2), signal, spawn or decode error,
  wrong event or ID, unknown decision and empty output. Today `hook.main` can be silent on invalid
  JSON or missing workspace. Silence cannot authorize. Keep normalized inputs for handler errors,
  close on classification failure and any protected check error, including question checks.
  A known non-door handler error records `hook.error` and passes. Post and idle faults only warn.
  A failed ledger append never reverses denial. Mask secrets and canary before clipping any output.

### Door coverage

“Refused” requires blocking before execution when a check fails or cannot read protected evidence.
“Detected only” depends on visible evidence and includes unmapped Codex shapes. Target coverage
applies after [admission](../plan.md#admission). Q1-2 exercised the push end to end.
Retain existing branch protection delegation, draft, CI wait, approval and scratch rules from §7.

| Door or observation | Claude Code | Codex | OpenCode |
|---|---|---|---|
| Force push, default ref push/delete, unsafe Git options and unreadable door commands | refused | refused on Bash | refused on shell [Q1-2][spike] |
| Merge or auto-merge with gaps, admin bypass | refused | refused on mapped routes | refused [tools][tools] |
| Non-draft create, ready transition, early draft reviewer request | refused | refused on mapped routes | refused [tools][tools] |
| Repository deletion, numeric API writes, protected settings, refs, contents, merges and forbidden or unreadable GraphQL | refused | refused on Bash | refused [tools][tools] |
| MCP push, merge, create, ready and reviewer operations | refused | refused on mapped MCP | refused, disable unmapped transport [tools][tools] |
| Secret or canary in network or MCP arguments | refused | refused on mapped routes | refused [tools][tools] |
| Ledger, cache, canary, protected harness trees and fabricated hook calls | refused | refused | refused [tools][tools] |
| Seat writes to plan, goals, config or state branch, restricted CLI actions and record access | refused | refused with seat identity | refused [Q1][spike] |
| Invalid item, lane, concurrent holder, builder promise or acceptance, missing gate quotes | refused | refused for identified launches | refused [Q4][spike] |
| Invalid, repeated or misrouted owner questions | refused | refused | refused [Q5][spike] |
| Infrastructure writes needing consent | refused without consent | refused without consent | refused when no confirmed prompt [tools][tools] |
| Invalid gate hand-back before completion | refused when retryable | detected only after completion | detected only, no credit [Q4][spike] |
| Model departure, seat ceiling, post-tool gaps, missing or rewritten final report | detected only | detected only | detected only [Q4][spike] |
| Outside the hooked process, unobserved aliases or direct store writes | detected only if evidence survives | detected only if evidence survives | detected only if evidence survives [Q2, Q4][spike] |

For questions, validate the entire batch before display. Match question count, index and string
lists exactly. Never infer identity from labels, free text or the form API. Keep cancelled,
declined and answered outcomes distinct, as in [MCP elicitation (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25/client/elicitation).
Record anonymous replies as `answer.unconfirmed`. Use existing verified owner channels for rulings, such as the opt-in `owner-on-github` route.
For planner idle, consume at most one continuation per unchanged work set and session, mark the
synthetic turn active, never count it as human, and never inject into a child or interrupted run.
Use the [planner's capture](../plan.md#attestation) for a gate even if a native report looks identical.

[spike]: https://github.com/taoq-ai/wuwei/issues/1363#issuecomment-7918989868
[tools]: https://opencode.ai/docs/tools/
