import { execFile } from "node:child_process"
import { statSync } from "node:fs"
const judged = globalThis[Symbol.for("wuwei.judged")] ??= new Set() // outlives a plugin reload: a moved session loads the plugin again
const said = globalThis[Symbol.for("wuwei.said")] ??= new Map() // last delivery per workspace and session, across reloads
const latest = globalThis[Symbol.for("wuwei.latest")] ??= new Map()
export default { id: "wuwei", async setup(ctx) {
  const calls = new Map()
  async function lookup(sessionID) {
    let timer
    const reply = await Promise.race([ctx.session.get({sessionID}),
      new Promise((_, reject) => { timer = setTimeout(reject, 30000) })]).finally(() => clearTimeout(timer))
    const s = reply?.data ?? reply
    if (reply?.error || !sessionID || s?.id !== sessionID || !s.location?.directory) throw Error()
    return s
  }
  async function send(kind, e, origin) {
    const {sessionID, id, agent, tool, input, codemode, status, result} = e
    const s = origin ?? await lookup(sessionID)
    const directory = s.location.directory
    if (kind === "idle" && (typeof ctx.session.synthetic !== "function" ||
        e.signal !== undefined && e.signal?.aborted !== false)) return ""
    const key = JSON.stringify([sessionID, id]), [token, original] = calls.get(key) ?? []
    if (kind === "after" && token) {
      calls.delete(key)
      if (input.command !== `export WUWEI_CALL=${token}; ${original}`) throw Error()
      input.command = original
    }
    const body = JSON.stringify({kind, sessionID, id, agent, tool, input, codemode, status, token,
      result, interrupted: e.interrupted, said: e.said, offer: e.offer, parentID: s.parentID ?? null, directory})
    const out = await new Promise((resolve, reject) => {
      const child = execFile("WUWEI_BIN", ["hook", "OpenCode"],
        {cwd: directory, timeout: 30000, signal: kind === "idle" ? e.signal : undefined, killSignal: "SIGKILL", maxBuffer: 1048576},
        (err, stdout) => err ? reject(err) : resolve(stdout))
      child.stdin.on("error", reject).end(body)
    })
    const r = JSON.parse(out)
    if (r?.kind !== kind || typeof r.text !== "string") throw Error()
    if (r.ok !== true && !(kind === "before" && r.ok === false && r.text)) throw Error()
    const known = [sessionID, directory]
    if (r.workspace !== false) known.forEach(k => judged.add(k))
    else if (kind === "before" && known.some(k => judged.has(k))) return "WUWEI doors are OFF. This session's workspace is gone. Restore .wuwei/config.toml or restart OpenCode."
    if ("token" in r) {
      if (kind !== "before" || tool !== "shell" || r.text || typeof r.token !== "string" || !/^[a-f0-9]{32}$/.test(r.token)) throw Error()
      calls.set(key, [r.token, input.command])
      input.command = `export WUWEI_CALL=${r.token}; ` + input.command
    }
    return kind === "idle" ? r : r.text
  }
  await ctx.tool.hook("execute.before", async e => {
    const reason = await send("before", e).catch(() => "WUWEI doors are OFF. Hook failed.")
    if (reason) throw Error(reason)
  })
  const audit = fn => e => fn(e).catch(() => { try { console.warn("WUWEI audit unavailable") } catch {} })
  await ctx.tool.hook("execute.after", audit(e => send("after", e)))
  await ctx.session.hook?.("experimental.idle", audit(async ({sessionID, interrupted, signal}) => {
    const ticket = {}
    latest.set(sessionID, ticket)
    const s = await lookup(sessionID)
    const directory = s.location.directory
    const origin = {parentID:s.parentID, location:{directory}}
    const {text, offer, state, daily} = await send("idle", {sessionID, interrupted, signal}, origin)
    if (!text || !offer || latest.get(sessionID) !== ticket || directory !== s.location.directory) return
    const key = JSON.stringify([directory, sessionID])
    const last = said.get(key), day = new Date().toDateString()
    if (last?.offer === offer && (last.day === day || Date.now() < last.until)) return
    for (const [path, stamp] of Object.entries(state)) {
      if ((statSync(path, {bigint:true, throwIfNoEntry:false})?.ctimeNs.toString() ?? null) !== stamp) return
    }
    if (signal?.aborted) return
    const note = {offer, day}
    said.set(key, note) // no await between checking, counting and sending
    await ctx.session.synthetic({sessionID, text})
    if (!daily) note.until = Date.now() + 7 * 86400000 // same lifetime as Stop's work cache, even if confirmation fails
    await send("idle", {sessionID, interrupted:false, said:text, offer}, origin)
  }))
  const compact = new Set()
  await ctx.session.hook?.("compaction", async e => { compact.add(e.sessionID) })
  await ctx.session.hook?.("context", audit(async e => {
    const text = await send(compact.delete(e.sessionID) ? "compact" : "context", {sessionID:e.sessionID})
    if (text) e.system.push({type:"text",text})
  }))
}}
