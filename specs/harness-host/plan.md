# Implementation Plan: OpenCode as the planner's own harness

`spec/harness-host` | 2026-12-22 | [Spec](spec.md) | [Contract](contracts/planner-host.md) | [Tasks](tasks.md)

## Summary

Keep OpenCode's normal UI. A small plugin in the user's OpenCode folder forwards calls to the existing
Python doors. The OpenCode CLI call consumes a single-use stamp. The ledger
identifies the caller and GitHub supplies owner answers. [B2, B5 and D1-D6](research.md) explain why
a second client, a permission veto and periodic probes add little here.

## Technical Context

Python 3.11+ standard library, OpenCode v2.6.6 on local Linux arm64, one JavaScript
file loaded by the harness. No build, package, new process owner, server credential,
added config key or resident service. Use the existing cache, locks and ledger.
Test with pytest, a stub plugin context, fake GitHub and a real terminal per pin.

## Constitution Check

[Principle I](../../.specify/memory/constitution.md) governs `cli/`, which stays
stdlib Python. The dependency-free harness file lives outside it. No language
exception or process amendment is needed there. The approved 5,600 cap (2026-12-23) covers this
design and [#1395](https://github.com/taoq-ai/wuwei/pull/1395).
Before shipping runtime, reflect the agreed cap in principle VI, AGENTS.md, [design §11](../../docs/design.md)
and the physical-line test in `tests/test_setup.py`. Update the Python-only wording
in AGENTS.md and §11 to include exactly one JS forwarder in the budget. Document the additional refusals in §§7-8 under III.
Keep II, IV, V and VII intact through evidence reuse, existing decision classes,
test first and least privilege. This proposal changes none of those files.

## Project Structure

The seven files here specify the change. Future code extends `cli/wuwei/setup.py`,
`__main__.py`, `ws.py`, `hook.py` and `guards.py`, with one template in the signed
release under `hooks/wuwei.js`.
In this release every seat uses the planner's own harness. A missing capability
leaves the seat waiting. Defer H7a (Claude Code) and H7b (Codex) under OpenCode,
including their long-call proofs. Keep existing native planners unchanged.

### Installation

From a trusted installation, `wuwei init --opencode` runs normal workspace init
and adds only these files beside the existing setup: the forwarder in the user's
OpenCode folder, the rest in the project. Use `ws.atomic_write` rooted at each
target's own folder, preflight all targets, refuse links or conflicting content,
skip identical bytes and allow a partial install to be rerun. Keep machine policy,
logins, owner instructions and OpenCode configuration files untouched.

| File | Content |
|---|---|
| `~/.config/opencode/plugins/wuwei.js` | Forwarder below with the quoted placeholder replaced by the JSON string for the absolute installed `bin/wuwei` |
| `.agents/skills/<name>/SKILL.md` | Unchanged shipped skills from `skills/`, including `wuwei-run`, `wuwei-watch` and `wuwei-close` |
| `.opencode/commands/wuwei-run.md` | The prompt below with the same absolute executable shell-quoted for the first command |

The forwarder stays outside every working tree ([B7](research.md#b7)), and one file
serves every workspace of that user. Where no workspace is found the hook passes the
call, and the forwarder refuses it for a session or folder judged before. Write it to
the folder OpenCode reads (`OPENCODE_CONFIG_DIR`, else `XDG_CONFIG_HOME/opencode`,
else `~/.config/opencode`) and refuse when `guards.opencode_path` does not protect
both that folder and the installed file, or when the file resolves inside the
workspace. Rerun init after an upgrade: a forwarder that names a missing executable
refuses every OpenCode call of that user, in any folder.

```text
Run <executable> doctor alone first. Show the OpenCode hooks line to the owner.
If missing, failed or OFF, say "WUWEI doors are OFF" and stop this pass.
Load the wuwei-run skill and follow it here. Use GitHub for owner decisions.
Run each WUWEI command separately and show any OFF warning. A seat start may
continue in the background. Use a short foreground wuwei seat join JOB for its receipt.
```

Type `opencode`, then `/wuwei-run`. Skill mentions such as `@wuwei-watch` work
separately ([D5](research.md#d5)). Adapt the shared skill and planner charter to
use the host's decision route and seat capabilities. First run the normal plan
pass, read the charter, goals, standards, plan and board. Use the installed
charter path from SessionStart. Preserve `AGENTS.md`. The plugin supplies context
again after compaction, including directions to reread the active skill.

Print how to check for OFF and the
[GitHub prerequisites](contracts/planner-host.md#decisions). Then print which of these
two installs the user has, and the managed file below as static text. Never write it.

| Install | What holds |
|---|---|
| The user's folder alone | WUWEI refuses a direct edit of OpenCode's settings and plugins. Git, a script or code that a project loads at start can still switch the forwarder off ([B7](research.md#b7)) |
| Installed by root, as below | The settings and files planted in the project and the user's folder did not switch the forwarder off ([B8](research.md#b8)). A session that works against the doors still can: it can write OpenCode's own database, or replace, restart or bypass the service, because its shell runs as the same account |

The second install needs all four parts. Only root can write any file or folder named here.

1. `/etc/opencode/opencode.json` as below, readable by the service's account, with the
   same absolute plugin path twice. The path is a folder that holds the forwarder as
   `index.js`. Name each provider in use with its settings, and pin its `package` and
   the `package` of each of its models. Use only packages built into OpenCode, such as
   `@opencode/ai/providers/openai-compatible`: it loads any other from the user's cache
   without a check. OpenCode's own provider (`opencode`) cannot be used here, because
   its account names the server it takes settings from.
2. `opencode serve` started by root's service manager as an ordinary account, never as
   root, from a folder that root owns, never from the project. Clients connect with
   `--server` and a password.
3. The `opencode` program, the WUWEI CLI that the forwarder names and its Python belong
   to root. The service's `PATH` holds only folders that root alone can write, because
   the CLI takes the first `python3.x` it finds in any of them.
4. In that service, `OPENCODE_DISABLE_PROJECT_CONFIG=1`, `XDG_CONFIG_HOME` set to a
   read-only folder that already holds an empty `opencode` folder, and
   `OPENCODE_MODELS_PATH` set to a model file that root owns (`{}` when the managed file
   names every model). The project's OpenCode skills and `AGENTS.md` then stop loading,
   so the managed file names the instructions to read.

`OPENCODE_DB=:memory:` in the service also closes the database, and OpenCode then loses
its session history at each restart. It is left out for that reason
([ADR 0003](../../docs/adr/0003-opencode-guards-against-mistakes.md)).

```json
{"plugins": ["<managed-plugin-path>"],
 "policies": [{"action": "plugin.use", "resource": "*", "effect": "deny"},
              {"action": "plugin.use", "resource": "<managed-plugin-path>", "effect": "allow"},
              {"action": "provider.use", "resource": "*", "effect": "deny"},
              {"action": "provider.use", "resource": "<provider>", "effect": "allow"},
              {"action": "integration.use", "resource": "*", "effect": "deny"},
              {"action": "integration.use", "resource": "<provider>", "effect": "allow"}],
 "providers": {"<provider>": {"package": "<package>", "models": {"<model>": {"package": "<package>"}}}}}
```

The managed file without the other three parts still loads code from some project
settings. A plugin that fails to load leaves the doors open ([B2](research.md#b2)), so
check the doctor's hooks line after each start.

### Forwarder

Proposed complete template. `hooks/wuwei.js` is the source once it exists: render
that file. Register before any executable lookup. Only the before callback can veto.
A callback error after execution emits a fixed diagnostic and returns normally. The
CLI gets JSON on stdin without shell interpolation.

```js
import { execFile } from "node:child_process"
export default { id: "wuwei", async setup(ctx) {
  async function send(kind, e) {
    const {sessionID, id, agent, tool, input, codemode, status, result} = e
    const reply = await ctx.session.get({sessionID})
    const s = reply?.data ?? reply
    if (reply?.error || !sessionID || s?.id !== sessionID || !s.location?.directory) throw Error()
    const body = JSON.stringify({kind, sessionID, id, agent, tool, input, codemode, status,
      result, parentID: s.parentID ?? null, directory: s.location.directory, background: e.background?.length})
    const out = await new Promise((resolve, reject) => {
      const child = execFile("WUWEI_BIN", ["hook", "OpenCode"],
        {timeout: 30000, killSignal: "SIGKILL", maxBuffer: 1048576},
        (err, stdout) => err ? reject(err) : resolve(stdout))
      child.stdin.on("error", reject).end(body)
    })
    const r = JSON.parse(out)
    if (r?.kind !== kind || r.ok !== true || typeof r.text !== "string") throw Error()
    if (r.token !== undefined && (kind !== "before" || tool !== "shell" || r.text ||
        typeof r.token !== "string" || !/^[a-f0-9]{32}$/.test(r.token))) throw Error()
    if (r.token) input.command = `WUWEI_CALL=${r.token} ${input.command}`
    return r.text
  }
  await ctx.tool.hook("execute.before", async e => {
    const reason = await send("before", e).catch(() => "WUWEI doors are OFF. Hook failed.")
    if (reason) throw Error(reason)
  })
  const audit = fn => e => fn(e).catch(() => { try { console.warn("WUWEI audit unavailable") } catch {} })
  await ctx.tool.hook("execute.after", audit(e => send("after", e)))
  for (const kind of ["context", "compaction"]) await ctx.session.hook(kind, audit(async e => {
    e.system.push({type: "text", text: await send(kind, e)})
  }))
  await ctx.session.hook("experimental.idle", audit(async e => {
    const text = await send("idle", e)
    if (text) await ctx.session.synthetic({sessionID: e.sessionID, text})
  }))
}}
```

Dispatch `hook OpenCode` before the native malformed-input and no-root exits.
Validate [the envelope](contracts/planner-host.md#calls-and-doors) in Python.
Use the shared pre-tool decision directly so an exception cannot become an empty
native pass. Emit one JSON object with matching `kind`, `ok: true` and string
`text` only after a successful decision. For before, empty text permits a pass
or note. Nonempty text is a masked refusal, including an unresolved ask. A failure
to judge produces no success object. Audit-only stderr does not change a decision.
Only a stamped pass includes `token`. Apply the assignment to that shell input
alone ([D6](research.md#d6)). Match the exact prefix on after against the saved
launch before comparing the original command. Remove it before tracing.
Mask secrets and canary before clipping diagnostics. No raw envelope in records.
For other events return context or reminder text, otherwise an empty string.
Qualify session lookup, event fields, CLI transport and timeouts on the real pin.

## Complexity Tracking

Estimated net physical runtime lines by [review item](tasks.md). Count the JS
source once, check generated parity and charge all Python, including setup text.
No deletion credit. #1395 owns job admission, execution, private staging,
the join CLI and shared verdict publication. H7c alone consumes the proof.

| Item | Change | Python | JS | Total |
|---|---|---:|---:|---:|
| H1 | Init, flag, command, skills and printed advice | 24 | 0 | 24 |
| H2 | Caller identity, ledger tags and session keys | 15 | 0 | 15 |
| H3a | Call stamps, expiry and doctor (17), command and brief digests, early callbacks (8) | 25 | 0 | 25 |
| H3b | Guard immediate and deferred CLI effects | 10 | 0 | 10 |
| H4 | Forwarder and strict event dispatch | 15 | 36 | 51 |
| H5 | Payload mapping, config protection and decisions | 34 | 0 | 34 |
| H6 | GitHub routing and single-login warning | 5 | 0 | 5 |
| H7a | Claude Code seat under OpenCode, deferred | 0 | 0 | 0 |
| H7b | Codex seat under OpenCode, deferred | 0 | 0 | 0 |
| H7c | Persist join records (12), match admission, child and receipt (20), consume once and dispatch release (14) | 46 | 0 | 46 |
| H8 | Context, reports and idle | 10 | 0 | 10 |
| H9 | Release, documentation and tests | 0 | 0 | 0 |
| Total | Planner host | 184 | 36 | 220 |

After #1394 the base is 4,378 lines. With this host alone the estimate is
4,598. Reserve 10% of each addition, 22 lines here and 44 for the seats.

| Shared budget | Estimate | Margin | With margin |
|---|---:|---:|---:|
| Base | 4,378 | 0 | 4,378 |
| Planner host | 220 | 22 | 242 |
| Seats (#1395) | 440 | 44 | 484 |
| Total | 5,038 | 66 | 5,104 |

The estimate with its margin fits the approved combined cap of 5,200 lines
(2026-12-22, replacing 4,800), leaving 96. The owner raised it to 5,600 on
2026-12-23; the [seat plan](../harness-adapters/plan.md#constitution-and-runtime-budget) holds the recount.
The checkout tests 5,600. Recount at each step. If estimates slip, trim routes
before weakening proof or exceeding the combined cap. Roll back by removing only
unchanged generated files and reverting the implementation. Preserve the ledger,
existing jobs and local edits.
