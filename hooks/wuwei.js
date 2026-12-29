import { execFile } from "node:child_process"
const judged = globalThis[Symbol.for("wuwei.judged")] ??= new Set() // outlives a plugin reload: a moved session loads the plugin again
const said = globalThis[Symbol.for("wuwei.said")] ??= new Map() // last day and text per session, across plugin reloads
export default { id: "wuwei", async setup(ctx) {
  const calls = new Map()
  async function send(kind, e) {
    const {sessionID, id, agent, tool, input, codemode, status, result} = e
    let timer
    const reply = await Promise.race([ctx.session.get({sessionID}),
      new Promise((_, reject) => { timer = setTimeout(reject, 30000) })]).finally(() => clearTimeout(timer))
    const s = reply?.data ?? reply
    if (reply?.error || !sessionID || s?.id !== sessionID || !s.location?.directory) throw Error()
    if (kind === "idle" && (typeof ctx.session.synthetic !== "function" ||
        e.signal !== undefined && e.signal?.aborted !== false)) return ""
    const key = JSON.stringify([sessionID, id]), [token, original] = calls.get(key) ?? []
    if (kind === "after" && token) {
      calls.delete(key)
      if (input.command !== `export WUWEI_CALL=${token}; ${original}`) throw Error()
      input.command = original
    }
    const body = JSON.stringify({kind, sessionID, id, agent, tool, input, codemode, status, token,
      result, interrupted: e.interrupted, said: e.said, parentID: s.parentID ?? null, directory: s.location.directory})
    const out = await new Promise((resolve, reject) => {
      const child = execFile("WUWEI_BIN", ["hook", "OpenCode"],
        {cwd: s.location.directory, timeout: 30000, signal: kind === "idle" ? e.signal : undefined, killSignal: "SIGKILL", maxBuffer: 1048576},
        (err, stdout) => err ? reject(err) : resolve(stdout))
      child.stdin.on("error", reject).end(body)
    })
    const r = JSON.parse(out)
    if (r?.kind !== kind || typeof r.text !== "string") throw Error()
    if (r.ok !== true && !(kind === "before" && r.ok === false && r.text)) throw Error()
    const known = [sessionID, s.location.directory]
    if (r.workspace !== false) known.forEach(k => judged.add(k))
    else if (kind === "before" && known.some(k => judged.has(k))) return "WUWEI doors are OFF. This session's workspace is gone. Restore .wuwei/config.toml or restart OpenCode."
    if ("token" in r) {
      if (kind !== "before" || tool !== "shell" || r.text || typeof r.token !== "string" || !/^[a-f0-9]{32}$/.test(r.token)) throw Error()
      calls.set(key, [r.token, input.command])
      input.command = `export WUWEI_CALL=${r.token}; ` + input.command
    }
    return r.text
  }
  await ctx.tool.hook("execute.before", async e => {
    const reason = await send("before", e).catch(() => "WUWEI doors are OFF. Hook failed.")
    if (reason) throw Error(reason)
  })
  const audit = fn => e => fn(e).catch(() => { try { console.warn("WUWEI audit unavailable") } catch {} })
  await ctx.tool.hook("execute.after", audit(e => send("after", e)))
  await ctx.session.hook?.("experimental.idle", audit(async ({sessionID, interrupted, signal}) => {
    const text = await send("idle", {sessionID, interrupted, signal})
    const key = new Date().toDateString() + text
    if (!text || said.get(sessionID) === key || signal?.aborted) return
    said.set(sessionID, key) // no await between checking, counting and sending
    await ctx.session.synthetic({sessionID, text})
    await send("idle", {sessionID, interrupted: false, said: text})
  }))
  const compact = new Set()
  await ctx.session.hook?.("compaction", async e => { compact.add(e.sessionID) })
  await ctx.session.hook?.("context", audit(async e => {
    const text = await send(compact.delete(e.sessionID) ? "compact" : "context", {sessionID:e.sessionID})
    if (text) e.system.push({type:"text",text})
  }))
}}
