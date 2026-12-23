# Research: OpenCode planner host

Measurements from 2026-12-22, harness spike 3, OpenCode v2.6.6 (checksum verified),
Linux arm64. Isolated home and configuration, scripted local model, real TUI in a
pseudo-terminal for interactive checks. Headless checks used scripted tool calls.
The runs below measured OpenCode. The proposed WUWEI integration still needs the
[release check](tasks.md#release).

## B1

The model and skill menu saw project and home `.claude/skills` and project `.agents/skills`.
Only `.opencode/commands/*.md` supplied the tested slash commands. Claude command files
did nothing. Disabling Claude compatibility removed its sources. With both instruction
files present only `AGENTS.md` reached the model. Alone, `CLAUDE.md` worked. Plugin
`context` text reached every request. After `/compact`, the compaction hook ran and
context, instructions and skill names returned on the next request.

## B2

Throwing from `tool.hook("execute.before")` prevented shell, edit, write, MCP, subagent
and child shell effects. Code Mode exposed both the outer program and inner MCP call.
The run used a probe tool. Each supported provider still needs a control.

| Change | Effect and visible signal |
|---|---|
| Syntax error or setup exception | Tool ran. Footer reported a plugin failure |
| File removed, project configuration disabled or plugin excluded | Tool ran silently |
| Session changed project settings during use | Even a global plugin disappeared on reload without warning |

Managed tool deny and forced ask beat project allow. A managed folder alone was insufficient.
An explicit managed plugin entry plus matching managed `plugin.use` allow survived project
overrides. Load errors can still open the door. The test redirected the binary's managed
path to scratch. [B8](#b8) repeats it with the real `/etc/opencode`.

## B3

`session.hook("experimental.idle")` plus `session.synthetic` held the UI twice. The model
received the text, the visible transcript omitted it. No intrinsic bound was demonstrated.
Interrupted turns and child holds remain unmeasured.

## B4

The plugin saw questions before execution, form creation and reply events with ID, session
and answer, then `execute.after` with answers in metadata. A typed answer and a same-user
programmatic reply produced indistinguishable events. The stored tool part and plugin
log were mutable. Neither identifies the owner.

## B5

The normal UI could attach to a separately started server. A second client observed
events and rejected a prompt early. When it waited six seconds, Enter won and the
call ran. Killing the server owner disconnected the UI. Losing a separate observer
left the UI in charge. Same-user API access remained possible. Owning the server
costs the session on failure and still leaves the need for pre-tool hooks.

## B6

Background shell calls launched Claude print, Codex exec and a confined OpenCode ACP
seat. A later turn read the results. Claude and Codex needed clean environments and
the logged-in home. Native background shell also woke the planner with a result
message. A wake-up alone proves neither successful completion nor verdict authorship.

## B7

Same pin, an isolated home and a scripted local model, with a force push against a
local origin as the probe.

| Where the forwarder is | Loaded in | Against a project configuration that excludes it or denies `plugin.use` |
|---|---|---|
| `.opencode/plugins/` in the project | run | off |
| `plugins/` in the user's folder | run, UI and a background service started elsewhere | off |
| A `plugins` entry in the user's file or in `OPENCODE_CONFIG` | run | off |
| A `plugins` entry in `OPENCODE_CONFIG_CONTENT` | run | survives the exclusion, not the deny |

A configured entry loaded as a folder with an `index.js` and did nothing as a file.
Against a project plugin with its ID the user's copy won. A user `plugin.use` allow
beat a project deny. `OPENCODE_DISABLE_PROJECT_CONFIG=1` closed both and removed the
project's skill and `AGENTS.md` from the request. A nested repository's `.opencode`
and `opencode.json` did not load in a session at the workspace root. A running
service dropped the user's plugin within two seconds of the file leaving and loaded
it again on its return.

With the project file listed in `.git/info/exclude`, Git 2.43 kept it through
`clean -fd`, `stash -u` and `add -A` with `stash`. `clean -fdx`, `stash -a` and
`add -f` with `stash` removed it. A checkout or merge of a branch that tracks the
same path replaced it without a message.

## B8

On 2026-12-23, same pin on Linux arm64, one container per case with no network, the real
`/etc/opencode` mounted read-only, a scripted model and a force push against a local
origin as the probe. Settings that try to switch the forwarder off were planted in the
project and in the user's folder, before the start and again during the session.

| Managed file | Result |
|---|---|
| None | off |
| A `plugins` entry | survives an exclusion, not a deny |
| The entry and a `plugin.use` allow for its path | survives both. Another plugin with the same ID replaces it, and other plugins still load |
| The entry, a deny of every other plugin and the allow | holds against every plugin planted. Other settings and files read at start can still load a project's code |
| The same, with providers limited and their packages pinned | holds against the settings tried, except a package named on a model. Files read from the start folder still can |
| The same, with models pinned too, project configuration off, a read-only user configuration folder and a service started from root's own folder | held with that set planted at once, before the start and during the session. A review then found more ways in, below |
| The last row started from the project folder | off |
| The four parts of [the plan](plan.md#installation) | held against that set and the five ways named next, planted together. Not against OpenCode's own database and provider account, below |

Each of these moved the origin before the plan covered it: a configuration source added
from inside the session, a model catalogue row in OpenCode's own database after a restart, a Python
anywhere on the service's `PATH` that the user can write, a WUWEI CLI or a service account
that lets a session rewrite the install, and a package kept in the user's cache.

Two more moved it with the four parts in place, with and without a restart. A script wrote
other rows into OpenCode's own database, so that the allowed provider took a cached remote
configuration. With `OPENCODE_DB=:memory:` those rows and every way above, planted
together, were refused through four pushes and a restart. The other needs OpenCode's own
provider (`opencode`): its account names the server it takes settings from, also with the
database in memory. The plan rules that provider out.

Ordinary shell calls work with the four parts. They do not stop a session that acts
against its own account: it moved the origin by taking over the service's address,
removing the workspace marker and restarting the service, changing the libraries OpenCode
unpacks in its temporary folder, and starting a second OpenCode. No OpenCode setting
closes these.

A provider that is signed in by account is locked out by the allow line, because its
policy name then carries the account's ID. OpenCode answers that no model is available.

Not measured: the service's memory, a managed file its account cannot read, and other
versions or platforms.

## A and C

- A1-A4 measured ACP for a launched seat. Some actions skipped permission requests
  and Code Mode obscured arguments. Simple confinement left local replies and frames
  forgeable. Separating the bridge and filtering server access helped on this pin,
  with launch behavior that lacks a stable interface. No interactive planner
  interception was demonstrated.
- C1 exposed just read, glob and grep with standalone JSON output and deny-first
  permissions. Tool errors could exit zero. Require a clean exit and final text for
  the message of the last `step_finish` with reason `stop`. Provider failures and
  interrupts could leave no usable result. Role, model and effort came from launch.
- C2-C3 found that file confinement blocked an escaping link. Omit links as well.
  The runtime needed process metadata access. Reading inside a nested export loaded
  its instructions even with project configuration disabled. A sibling export beside
  an empty launch folder avoided that injection. Network and credential limits remain.
- C4 produced a verified Git bundle from a rootless, offline builder with a model
  relay. Import policy, resource limits and a production endpoint remain unproved.
  This grants no builder capability to the [seat design](../harness-adapters/spec.md).

## D1

A location-scoped `GET /api/plugin` showed active, failed (syntax or setup), or absent
(deleted, excluded or disabled). Live removal changed active to absent. It needs the
server address, credentials and directory. A standalone server had no registration.
Keep this diagnostic out of the runtime.

## D2

A deliberately refused canary ran in all missing-plugin cases and stopped in the live
control, including after compaction, restart with resume and in a child. It tests one
moment and requires a separate invocation. Keep it as a release control.

## D3

OpenCode shells carried `OPENCODE=1` and `OPENCODE_SESSION_ID`. Claude Code supplied
`CLAUDECODE` and `CLAUDE_CODE_SESSION_ID`, Codex supplied `CODEX_THREAD_ID`. OpenCode
started from Claude Code kept both sets and the old `AI_AGENT`. Process ancestry
was hidden in the Codex sandbox. Environment presence identifies a host, with
precedence needed for nesting. Two additional standalone runs using the D6
setup supplied a synthetic Claude Code session ID or Codex thread ID at launch.
Each survived alongside the OpenCode markers. Neither run launched a native
planner inside OpenCode. Test that direction with and without cleanup.

## D4

Before supplied `sessionID`, `id`, `messageID`, `agent`, `tool`, `codemode`, `info` and
`input`. The plugin fetched `parentID` and `location.directory` with
`ctx.session.get({sessionID})`. A child's parent matched the root. Raw inputs included
shell command, write path and content, edit path and old/new strings, direct MCP
arguments and subagent agent, description and prompt.

A stamp written before execution was readable in that very shell with the call ID
and matching session. The shell had no demonstrated independent call ID variable.
Throwing in `execute.after` reported a failed tool despite a completed write.
The [forwarder](plan.md#forwarder) therefore throws only before execution.

## D5

One duplicate skill appeared, with the description from `.agents/skills` winning
over `.claude/skills`. The TUI offered `@dup` and no `/dup`. Use a project command
file for `/wuwei-run`. Plugin command registration was untested.

## D6

On 2026-12-22 a second Linux arm64 run used the checksum-verified v2.6.6 release,
`run --standalone --auto`, a local scripted model and a temporary CLI. For two
identical shell commands, changing `e.input.command` in `execute.before` to prefix
an environment assignment on the first put the value in that process alone.
`execute.after` saw the prefixed command and original call ID. The JSON tool
event still showed the original input. No separate environment API was needed.

With the [forwarder](plan.md#forwarder) and a stamp stub, an identical process
without the token saw OFF both before and after the checked process consumed
its stamp. Both checked entries passed. Skipping consumption and failing the
after callback left a stamp. An identical untagged shell call within one second
still saw OFF. A six-second delay before checking gave OFF, a six-second hold
after entry left a simulated reply pending, and a fresh call passed. In ten
parallel pairs of distinct arguments against the stub in one session, all 20
entries passed and all 20 replays failed.

These controls simulated missing issuance and cleanup. They measured neither
live removal during overlap nor WUWEI writes, UI prompt timing, seat credit or
a latency distribution. Repeat with the installed CLI in the [release matrix](tasks.md#release).

## E1

On 2026-12-22, a 135-second shell command on v2.6.6 moved to the background
at the default 120 seconds in both the interactive UI and standalone run.
`execute.after` fired once, at the move. Its status was `completed`, yet
`result.metadata.status` was `running`, `metadata.exit` was absent and
`result.output.exitCode` was null. The later exit 3 reached `shell.exited`
and a synthetic message. Neither produced a second after callback.
Explicit `background: true` gave the same early callback.

Beside two background jobs a short foreground call returned its full receipt,
completed metadata and zero in both exit fields. A control exiting 3 also had
outer status `completed`, with 3 in both fields. These shell controls explain
why the [seat contract](contracts/planner-host.md#seats-and-stop) requires a
separate join. The installed seat commands still need [qualification](tasks.md#release).
