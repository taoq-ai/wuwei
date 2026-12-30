# Running on Codex

WUWEI runs on OpenAI Codex from the same repository, with the same CLI, hooks, charters, skills and
evidence. Codex reads Claude-style plugins (`.claude-plugin/plugin.json`, `skills/`,
`hooks/hooks.json`) and runs Claude-style lifecycle hooks with the same events and output shapes, so
there is no second plugin to keep in step.

Automatic checkpoints are unavailable on Codex. Use the close skill for a retro.

## Install

```sh
codex plugin marketplace add taoq-ai/wuwei
codex plugin add wuwei@wuwei
```

From the workspace root, use the full path to the installed CLI:

```sh
/path/to/wuwei/bin/wuwei init --codex
```

That writes what a Codex plugin cannot carry:

- the eight role agents as `.codex/agents/<role>.toml`, with the charters as their instructions;
- WUWEI's doors as exec-policy rules in `.codex/rules/wuwei.rules` (force pushes, admin merges and
  repository deletion forbidden; infrastructure applies and destroys prompted).

WUWEI always refuses `gh pr merge --admin`. Eligible default-branch pushes, direct writes and
merges defer to GitHub when WUWEI verifies
a PR requirement and rules without bypass. A CLI merge must name the PR by GitHub URL or
specify its repository with `-R` or `--repo` in a plain command.

## Check setup

Run `wuwei doctor` inside Codex. There, `wuwei init --codex` gives the same
warnings. Outside a session, setup only lists what to check. Neither command
edits Codex settings.

- If WUWEI's PreToolUse hook has not fired in this Codex session in the last
  two minutes, review the five WUWEI hooks in `/hooks` and approve those you
  trust. Review changes again after upgrades.
  A recent PreToolUse call cannot prove that all five hooks are approved.
- If project trust is unconfirmed, review the workspace first. Trust lets Codex
  load its project settings, agents and rules. If you want that, start Codex in
  this folder and accept its trust prompt. Doctor looks for a trusted entry for this folder in
  `$CODEX_HOME/config.toml` (normally `~/.codex/config.toml`). A missing,
  unreadable, malformed or oversized file (over 1 MiB) leaves trust unconfirmed.
- Doctor tries to create and remove one empty temporary file in Git's common
  directory. Use the reported path for a linked worktree. Writing there lets
  commands change Git metadata, including branches shared by other worktrees.
  Doctor writes nothing through a link, so it does not check a linked `.git`.
- Doctor reads `CODEX_SANDBOX_NETWORK_DISABLED` without making a connection.
  An absent flag cannot guarantee that a specific host is reachable.

### Scope sandbox access to this project

First check that the trusted project's `.codex` directory is separate from
`CODEX_HOME` and that their config files do not point to the same file.
If they coincide, every workspace using that home inherits the grants.
Separate the home and files before adding any grants.

In the trusted project's `.codex/config.toml`, change a read-only
`sandbox_mode` to `"workspace-write"` if you want to allow workspace edits.
Check the mode again after trusting a project, when local settings take effect.
If a permissions profile controls access, review that profile too.
Only add the grants you need. Network access allows **all outbound connections**,
including destinations beyond the code host.

```toml
sandbox_mode = "workspace-write"
sandbox_workspace_write.writable_roots = ["/absolute/path/to/workspace/.git"]
sandbox_workspace_write.network_access = true
```

Keep `sandbox_mode` at the top level above every table. Put new dotted keys
there too. If you already have a `[sandbox_workspace_write]` table, edit
`writable_roots` and `network_access` inside it instead. Keep existing roots.
On Windows, workspace-write settings have no effect without the Windows
sandbox. To enable it, add `windows.sandbox = "elevated"` above every table
or set `sandbox = "elevated"` in an existing `[windows]` table.

## Schedule a watch pass

Codex has no in-session scheduler. WUWEI installs no timer. From the workspace
root, use cron, a systemd user timer or launchd on macOS to resume the planner
once per tick. Set `SESSION` to its thread ID and keep the single quotes so the
shell passes the dollar sign through.

```sh
codex exec -s workspace-write resume "$SESSION" '$wuwei-watch Run one scheduled watch pass now. End with one line.'
```

The timer runs outside Codex. The pass needs workspace writes for its ledger
and cache. A local check can run offline. Enable network access as above for
GitHub and sync, and allow writes to the relevant Git directories for Git
updates. Use the same account, lane and trusted hooks as the planner.

Keep the prompt exact. Idle ignores only that text alone during a live
`exec` turn. Attachments, a changed prompt or missing attribution count
as owner activity for 20 minutes. The owner stops the outside timer on
idle exit 0.

If idle reports an unknown Codex rollout, check the planner account's
default session storage. Restore missing or damaged files from backup
and check read access. For a file over 16 MiB, leave the session quiet
for more than 21 minutes and retry. Idle allows a minute for file clock
rounding before skipping older files. The owner quiet period remains
20 minutes. Resuming the session updates the file time. If a file
stays unavailable, use the host's own quiet time and check for running
work before closing manually.

## Background builders

On Linux and macOS, use a trusted Git worktree under the WUWEI workspace.
Put the installed WUWEI bin directory and Codex on PATH. Use a fresh private
directory for each job on a local disk that supports file locks. Keep both
files out of Git. The examples use that directory as the working directory
inside the worktree. Write the whole brief to `brief.md`, including
`Role: builder`, `Item: I-1`, the builder instructions and the worktree path.
Ask for the absolute HANDOFF.md path at the end or a final question ending in
`?`. Tell the builder to avoid MCP tools.

First register the approved item in the planner's normal sandbox.

```sh
wuwei background job.json --item I-1
```

Only after registration succeeds, request approval to run this one command
outside the planner's sandbox, in the same directory.

```sh
wuwei background job.json < brief.md
```

The planner's sandbox can make the Codex home read-only. A shell background
job can also die with the shell. WUWEI starts a separate session and feeds
the brief to `codex exec -` on stdin. The builder uses its own Codex settings.
WUWEI changes no settings and grants no permissions. Check the project
access above if the task needs Git writes or network access.

Run `wuwei status --all` even after the planner exits. Until launch, the
job says escalation was refused or the launch never ran. Leave the private
job file alone while the job runs. The supervisor holds a lock until it
records a result. If only the supervisor dies, the board says the worker
stopped even though the builder may still finish. Check the worktree
before retrying with a fresh filename. The launch waits up to two seconds
for the job lock. If a board read ends sooner, the launch proceeds. A second
launch while the builder still holds the lock waits two seconds, then exits
with `job is running or stayed locked, nothing started`. A timeout leaves the
file unchanged. The board still shows the original job or the initial failure.

The board shows completion, the handoff path, a question or the last
200 characters of the masked error. Even when GitHub is unreachable,
the board includes the registered job, including a companion job.
On success, WUWEI treats stdout as the answer in `result.rawOutput`.
This assumes only the builder writes to stdout. A process it leaves behind
can add to the answer during the short drain period. After that, it cannot
delay the result and may lose later output.
An empty answer counts as completed. On failure the record holds stderr,
which may include the settings banner, brief and progress, or stdout if
stderr is empty. Treat the file as sensitive. WUWEI keeps up to the last
8 KiB and drops a partial first word.

If the supervisor catches an exception while running the builder, it tries
to record the error and then stops its whole process group, even if the
write fails. A normal builder exit leaves any remaining processes alone.

On Windows use a native builder while the session stays open. The detached
launcher is unavailable. Existing Claude Code companion jobs still work
with `wuwei plan run I-1 --job <file>`.

## Hook launchers

Codex runs hooks through your login shell (`$SHELL -lc`) on macOS and
Linux, and through `cmd.exe` on Windows, where it reads each hook's `commandWindows` entry:
`bin/wuwei.cmd`. That entry tries `WUWEI_PYTHON`, then `py -3`, then `python`, and needs Python
3.11 or newer, as `bin/wuwei` does. The login shell may put an older `python3` first, so if every
call is refused with "WUWEI needs Python 3.11 or later", set `WUWEI_PYTHON` to a 3.11 or later
interpreter where Codex starts, or install one as `python3.12` or `python3.13`. Run `wuwei init --codex` again after an upgrade too; `wuwei doctor`
warns while the role files differ from the charters.

## What maps to what

| Claude Code | Codex | How WUWEI reads it |
| --- | --- | --- |
| `Bash` | `Bash` (shell and exec) | the same command guards |
| `Write`, `Edit` | `apply_patch` | the files the patch adds, updates, deletes or moves to; the ledger stays protected |
| `Agent` with `subagent_type` | `spawn_agent` with a known `agent_type` and successful `agent_id` or `task_name` | a running seat; the Stop hook stays quiet while it runs |
| `AskUserQuestion` | `request_user_input` | the same owner classes, confirmed from the session’s `verified_answer` row |
| `mcp__server__tool` | `mcp__server__tool` | the same leak and merge doors |
| SubagentStop | SubagentStop | attested only with protected native launch, identity and latest own report proof |
| `.claude/settings.json` rules | `.codex/rules/*.rules` | written by `wuwei init` and `wuwei init --codex` |

Inspect the active `spawn_agent` schema before dispatch. Supply `agent_type` only when supported;
a task name or role words in the message cannot supply a role. A successful identity without a
known explicit role is recorded as `seat.unconfirmed`, with a role-capability diagnostic.
Malformed or missing identities produce `hook.error` and no running seat. The adapter reads
object results and JSON object strings, preserving legacy `agent_id` and native `task_name`.
Native task paths keep the harness value; stops match them within their session.

For builders and gates, check which version the planner uses.

* With v2, name the task with a fresh prefix, two underscores and the plan ID in
  lowercase with each punctuation mark replaced by an underscore. For `APP-27`,
  use `build__app_27`, `quality__app_27` and `retry2__app_27`. If two plan IDs
  give the same ending, WUWEI refuses the encrypted launch. Keep the item, role,
  head and quoted acceptance lines in the brief. Ask the gate to repeat
  `Item: APP-27` and `Head: <full lowercase commit SHA>` on separate lines in its
  final report before `Verdict file: <path>`. WUWEI can check the acceptance
  quotes in the verdict's Probes section only after the encrypted launch.
  WUWEI cannot read a sealed brief, so the task suffix, report and verdict must
  agree on the item, and the report and verdict must agree on the head.
* With v1, put a plain `Item: APP-27` line in the message. For a gate include
  `Role: sentinel-quality` (or its actual role), `Head: <full lowercase commit SHA>`
  and the acceptance quotes. Include the verdict file line in the final report.

In readable native briefs and reports, put each Item, Role or Head on a
line with a colon and one value. A list entry or a two-column table row also
counts, with or without outer pipes. Table values must be planned items,
known roles or hexadecimal commit IDs. The head must be a full SHA to count.
You can emphasize the field, its name or its value with italics, bold or
backticks. Repeated values must agree, including those in fenced examples.
Block quotes and sentences in findings state no fields.

Name only your own verdict file on one plain line `Verdict file: <path>`
outside code fences. The line can be followed by other text.

Model and reasoning effort survive normalization. `asked` and `effort`
record the request; a brief's `Model:` line can name it when the schema has no override fields.
`model` records only a supplied provider-resolved child model, else `unmeasured`. The report shows
those settings separately from the launching parent's turn metadata and the requested fork policy.
A parent's model cannot measure a child's model. This telemetry does not attest a launch, stop or
verdict.

`wuwei init --codex` writes native role `model` and `model_reasoning_effort` defaults from the
[model table](models.md). Role files use the standard tier. Existing owner `models` rows override
the mapped table: role-and-standard before role alone. Regenerate after changing rows; doctor
uses the same configured comparison. The owner session keeps its settings.

Inspect the active tool schema before selecting an item's tier per call. Some surfaces omit
model overrides, and full-history forks can require inheritance. State the requested policy in the
brief when an override is unavailable. Explicit `fork_turns=all` records `fork policy: inherit`,
which describes the request; actual child resolution stays unmeasured without provider metadata.
The models page documents the deterministic catalog mapping and owner precedence. The mapping is
WUWEI policy, with delivery outcomes still unmeasured.

## Gates on Codex

Start each native Codex gate fresh with `fork_turns: "none"` (v2) or `fork_context: false` (v1).
If Codex reports its thread limit, start the next gate as soon as one finishes.

A gate counts only when WUWEI attests its verdict. Claude Agent seats use hand-back or SubagentStop.
Native Codex gates count only with protected parent/child proof from the account's default
`.codex/sessions` root. WUWEI checks the child's first metadata, parent, role and
UUID against the stop. Direct calls need the matching call and result in the parent
record. Code mode needs both spawn hooks with the same nested call ID and the
child's opening brief. WUWEI checks the parent's corresponding spawn event
except in legacy v1 history, where Codex drops that event.
V1 returns the child ID. V2 returns its canonical task path. WUWEI excludes inherited
history and compares the delivered brief or encrypted token to the launch. Only the child's last own assistant `final_answer` report counts. The real
SubagentStop supplies completion; any later available `task_complete` must agree. A missing or
mismatched record stays `seat.unconfirmed`.

The hook transport also uses the observed `collaborationspawn_agent` name. The spawn result may be
a JSON string containing `task_name`. A stop UUID maps to that canonical path only after proof.
Child `recorded_model` and `recorded_effort` come from its own `turn_context` after the fork and
before its report. These fields appear on the stop and attestation; they describe recorded child
settings, not provider resolution. Missing settings remain `unmeasured`.

A Codex planner using code-mode `exec` runs a Claude Code sentinel in two
Bash calls. Codex records the shell launch as a completed `CommandExecution`
inside an `event_msg` of type `item_completed`. The second call asks WUWEI to
check that record.

Choose a fresh lowercase UUID and replace the example UUID in both commands.
Run the launch from the WUWEI workspace root. Codex's `workspace-write` sandbox
may block writes to `~/.claude` or network access. If so, the planner runs
this command with approved escalation or from a Codex session outside the
sandbox. Keep the launch in the planner's rollout. Claude's own permissions
must allow the review and the verdict write.

```sh
claude -p --agent wuwei:sentinel-quality --session-id 11111111-2222-4333-8444-555555555555 'Role: sentinel-quality
Item: I-1
Review the draft at its head. Write the verdict and end with Verdict file: <path>.'
```

Use exactly this flag order and spacing. Keep the `wuwei:` prefix
so Claude loads the plugin sentinel. Every user and assistant turn must record
the workspace root as its `cwd`. Any `agent-setting` row must name that same
qualified sentinel.
Pass one inline brief quoted with Python's `shlex.quote`, with one column-one
`Role:` matching the agent and an `Item:` line. Set the working directory on
the shell tool. A `cd … &&` prefix, `timeout`, extra flags, substitutions or
trailing commands leave the launch unconfirmed.

Wait for Claude to finish. In a separate Bash call from the same planner, run

```sh
test -s ~/.claude/projects/*/11111111-2222-4333-8444-555555555555.jsonl
```

The launch itself can give an unconfirmed note on code-mode hosts.
The check triggers a fresh read of the rollout. WUWEI requires exactly
one successful `CommandExecution` for `/bin/bash -lc` with that launch.
Its time window must contain the Claude turns. If the check ran early,
repeat it after completion.

On hosts that record an `exec_command` function call directly, the launch's
Bash PostToolUse hook can attest from the matching call ID and exact command
without the second call.

For either record, the account must have one matching Claude transcript. The
first user message must equal the brief and the last assistant text must include
a plain `Verdict file: <path>` line. WUWEI checks the verdict against the role and item,
records the reviewed head and hash with `source` set to `claude`, and keeps
the report. A mismatch gives the planner a masked one-line reason. Run a fresh
gate if the host omitted the launch or transcript.

A Claude planner can also run a companion gate. Launch it with Bash. Use exactly one
`Role: sentinel-<gate>` line starting in column one and an `Item: <id>` line. Include the gate instructions in that brief.
For example, the command can start like this, with the instructions in the same argument.

```sh
node /plugin/scripts/codex-companion.mjs task --background --write 'Role: sentinel-quality
Item: I-1
Review the current draft and end your report with the Verdict file line.'
```

You can replace the quoted brief with `"$(cat /absolute/path/brief.md)"`. Use a plain
absolute path and keep the file unchanged through the read. WUWEI reads the current file
without executing shell code and removes trailing newlines as Bash does. The resulting text
must match both the job request and the first task in the rollout exactly. For inline briefs
only, Codex may omit one final newline. The launch takes `--background` and optional
`--write`, `--model <name>` and `--effort <level>` in any order before the prompt.

In that same planner session, run `node /plugin/scripts/codex-companion.mjs result <job-id>`
or `status <job-id>` through Bash. Use the installed script path. Both calls can start with
`cd <worktree> &&`. After the launch prompt, you can add `2>&1`, pipe to `tail` (with
`-N` or `-n N` for a line count), or combine them as `2>&1 | tail -1`.
Reads can use `--json`, pipe through `2>&1 | tail -40` or use
`C=/plugin/scripts/codex-companion.mjs; (cd /work && node $C result <job-id> 2>&1 | tail -25)`.
The PostToolUse hook matches the launch to the job id in its Bash result.
It checks the completed task, session, request and thread in the account's
`.claude/plugins/data/codex-openai-codex/state` and reads the matching rollout under
`.codex/sessions`. After any initial harness context the first user message must be the brief.
The last assistant final answer must include a plain `Verdict file: <path>` line. The file's modification
time must be at or after the job start. If the rollout records writes or patches, it must
show a successful write to that path. The verdict must match
the gate and item and pass the usual shape, head and rewrite checks. The attestation records
`source` as `companion` and WUWEI keeps the report.

The attestation takes `recorded_model` and `recorded_effort` from the last turn context
before the report, falling back per field to the job request and then the job record.
A subagent read cannot attest. Another session's job, a builder mentioning a gate, an edited
brief or missing proof stays unconfirmed. The planner sees a masked reason on one line.
A running job's status poll is silent. Read again after completion.

Native reports reuse the existing latest-valid report store and atomic claims. Ordinary canonical
IDs stay unchanged. Credential/canary-bearing IDs use a stable SHA256 key at launch and verified
stop, keeping distinct seats separate. Report filenames hash the persisted key; notification
comparison maps the raw canonical sender to the same key. Only an exact native final-answer notification with the matching
author, recipient, report body and a suitable timestamp suppresses repeated delivery.

A brief for a seat on Codex tells it not to use MCP tools. Codex can deny an MCP call without
asking, and a seat treats any denied call as a blocker, so one denial can stop a sound review.

In Plan mode, use `request_user_input`. WUWEI checks each answer against the session,
turn, call and question in Codex's own record. Messages and script output never count.
Codex writes no `verified_answer` row when `guardian_approval` is off. WUWEI also
cannot confirm answers from a fork or a record that starts after ordinal zero.
Give each question its own ID. A pick with a note records the full answer and
approves nothing.
If only `request_user_input_async` is available, set `WUWEI_OWNER` to the owner's GitHub
login. Sign `gh` in under a different login because WUWEI ignores the writer's own
replies. Post with `wuwei ask` and continue approved work. `wuwei watch` reads the reply.
Codex can do this without adding `owner-on-github` to `allow`.

**Why:** the process is the product, not the harness. The same evidence, doors and questions hold
whichever agent does the work, and a team can run both without two rule books.
