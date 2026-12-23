import { execFile } from "node:child_process"
const judged = globalThis[Symbol.for("wuwei.judged")] ??= new Set() // outlives a plugin reload: a moved session loads the plugin again
export default { id: "wuwei", async setup(ctx) {
  async function send(kind, e) {
    const {sessionID, id, agent, tool, input, codemode, status, result} = e
    let timer
    const reply = await Promise.race([ctx.session.get({sessionID}),
      new Promise((_, reject) => { timer = setTimeout(reject, 30000) })]).finally(() => clearTimeout(timer))
    const s = reply?.data ?? reply
    if (reply?.error || !sessionID || s?.id !== sessionID || !s.location?.directory) throw Error()
    const body = JSON.stringify({kind, sessionID, id, agent, tool, input, codemode, status,
      result, parentID: s.parentID ?? null, directory: s.location.directory, background: e.background?.length})
    const out = await new Promise((resolve, reject) => {
      const child = execFile("WUWEI_BIN", ["hook", "OpenCode"],
        {cwd: s.location.directory, timeout: 30000, killSignal: "SIGKILL", maxBuffer: 1048576},
        (err, stdout) => err ? reject(err) : resolve(stdout))
      child.stdin.on("error", reject).end(body)
    })
    const r = JSON.parse(out)
    if (r?.kind !== kind || typeof r.text !== "string" || "token" in r) throw Error()
    if (r.ok !== true && !(kind === "before" && r.ok === false && r.text)) throw Error()
    const known = [sessionID, s.location.directory]
    if (r.workspace !== false) known.forEach(k => judged.add(k))
    else if (known.some(k => judged.has(k))) return "WUWEI doors are OFF. This session's workspace is gone. Restore .wuwei/config.toml or restart OpenCode."
    return r.text
  }
  await ctx.tool.hook("execute.before", async e => {
    const reason = await send("before", e).catch(() => "WUWEI doors are OFF. Hook failed.")
    if (reason) throw Error(reason)
  })
  const audit = fn => e => fn(e).catch(() => { try { console.warn("WUWEI audit unavailable") } catch {} })
  await ctx.tool.hook("execute.after", audit(e => send("after", e)))
}}
