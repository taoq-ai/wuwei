# Implementation Plan: OpenCode as the planner's own harness

`spec/harness-host` | 2026-12-22 | [Spec](spec.md) | [Contract](contracts/planner-host.md) | [Tasks](tasks.md)

## Summary

Keep OpenCode's normal UI. A small project plugin forwards calls to the existing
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
exception or process amendment is needed there. Before shipping runtime, reflect
the approved **combined** 4,800 cap in principle VI, AGENTS.md, [design §11](../../docs/design.md)
and the physical-line test in `tests/test_setup.py`. Update the Python-only wording
in AGENTS.md and §11 to include exactly one JS forwarder in the budget. Document the additional refusals in §§7-8 under III.
Keep II, IV, V and VII intact through evidence reuse, existing decision classes,
test first and least privilege. This proposal changes none of those files.

## Project Structure

The seven files here specify the change. Future code extends `cli/wuwei/setup.py`,
`__main__.py`, `ws.py`, `hook.py` and `guards.py`, with one template in the signed
release under `hooks/wuwei.js`. Reuse the [seat selection rules](../harness-adapters/spec.md#seat-harness-selection).
This design supplies `opencode` where that proposal currently returns `unknown`.
A role and tier override a role default, then owner standards apply, then the
current host. Record any explicitly authorized fallback. Leave unsupported seats
waiting. Never silently change the model or the planner.

### Installation

From a trusted installation, `wuwei init --opencode` runs normal workspace init
and adds only these project files beside the existing setup. Use rooted
`ws.atomic_write`, preflight all targets, refuse links or conflicting content,
skip identical bytes and allow a partial install to be rerun. Keep machine policy,
logins, owner instructions and OpenCode configuration untouched.

| File | Content |
|---|---|
| `.opencode/plugins/wuwei.js` | Forwarder below with the quoted placeholder replaced by the JSON string for the absolute installed `bin/wuwei` |
| `.agents/skills/<name>/SKILL.md` | Unchanged shipped skills from `skills/`, including `wuwei-run`, `wuwei-watch` and `wuwei-close` |
| `.opencode/commands/wuwei-run.md` | The prompt below with the same absolute executable shell-quoted for the first command |

```text
Run <executable> doctor alone first. Show the OpenCode hooks line to the owner.
If missing, failed or OFF, say "WUWEI doors are OFF" and stop this pass.
Load the wuwei-run skill and follow it here. Use GitHub for owner decisions.
Run each WUWEI command separately in the foreground and show any OFF warning.
```

Type `opencode`, then `/wuwei-run`. Skill mentions such as `@wuwei-watch` work
separately ([D5](research.md#d5)). Adapt the shared skill and planner charter to
use the host's decision route and seat capabilities. First run the normal plan
pass, read the charter, goals, standards, plan and board. Use the installed
charter path from SessionStart. Preserve `AGENTS.md`. The plugin supplies context
again after compaction, including directions to reread the active skill.

Print that project configuration must be enabled, how to check for OFF and the
[GitHub prerequisites](contracts/planner-host.md#decisions). Also print this
optional administrator advice for `/etc/opencode/opencode.json` as static text.
Replace both placeholders with the same managed plugin path. Never write there.
A folder alone is insufficient and load errors remain possible ([B2](research.md#b2)).

```json
{"plugins":["<managed-plugin-path>"],
 "policies":[{"action":"plugin.use","resource":"<managed-plugin-path>","effect":"allow"}]}
```

### Forwarder

Proposed complete template. Register before any executable lookup. Only the before
callback can veto. A callback error after execution emits a fixed diagnostic and
returns normally. The CLI gets JSON on stdin without shell interpolation.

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
No deletion credit. Reuse shared handlers and count seat selection and isolation
only in their own allocation.

| Item | Change | Python | JS | Total |
|---|---|---:|---:|---:|
| H1 | Init, flag, command, skills and printed advice | 24 | 0 | 24 |
| H2 | Caller identity, ledger tags and session keys | 15 | 0 | 15 |
| H3a | Issue and consume call stamps, expire leftovers, doctor | 17 | 0 | 17 |
| H3b | Guard immediate and deferred CLI effects | 10 | 0 | 10 |
| H4 | Forwarder and strict event dispatch | 15 | 36 | 51 |
| H5 | Payload mapping, config protection and decisions | 34 | 0 | 34 |
| H6 | GitHub routing and single-login warning | 5 | 0 | 5 |
| H7a | Adapt Claude Code transcript proof | 6 | 0 | 6 |
| H7b | Adapt Codex rollout proof | 8 | 0 | 8 |
| H7c | Persist parent completion and join once to qualified proofs | 16 | 0 | 16 |
| H8 | Context, reports and idle | 10 | 0 | 10 |
| H9 | Release, documentation and tests | 0 | 0 | 0 |
| Total | Planner host | 160 | 36 | 196 |

Use the post-#1394 planning baseline. 4,374 + 196 = 4,570. Add 228 lines
for [#1395](https://github.com/taoq-ai/wuwei/pull/1395), including candidate
staging and shared verdict publication. The combined estimate is 4,798
with two lines to spare under 4,800.
The checkout still tests 4,400. Recount at each step. If estimates slip, trim routes
before weakening proof or exceeding the combined cap. Roll back by removing only
unchanged generated files and reverting the implementation. Preserve the ledger,
existing jobs and local edits.
