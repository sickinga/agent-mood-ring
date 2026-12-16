// Clawd 64 • local OpenCode plugin. install.py fills the two absolute paths.
import { createHash } from "node:crypto"
import { spawn } from "node:child_process"

const python = __CLAWD_PYTHON__
const bridge = __CLAWD_BRIDGE__
const key = Symbol.for("clawd64.usb.v1")
const hash = id => createHash("sha256").update(String(id)).digest("hex").slice(0, 20)
const active = s => /[BTWR]/.test(s)
const blank = () => ({ status: ".", at: 0, tools: new Set(), waits: new Set(), questions: new Set() })

// A tool error can be recovered by the model. Only a *session* error is red.
function transition(s, type, p) {
  function stop(status) {
    s.tools.clear(); s.waits.clear(); s.questions.clear()
    return status
  }
  function work() {
    return s.waits.size ? "W" : s.tools.size ? "T" : "B"
  }
  function failure(error) {
    return stop(/abort|cancel/i.test(error?.name || error?._tag || "") ? "X" : "E")
  }
  switch (type) {
    case "session.archived":
    case "session.deleted": return stop(".")
    case "session.execution.started": return stop("B")
    case "session.step.started":
    case "busy": return work()
    case "session.retry.scheduled":
    case "retry":
      if (s.waits.size) return "W"
      return stop("R")
    case "session.execution.interrupted": return stop("X")
    case "session.execution.failed":
    case "session.error": return failure(p.error)
    case "message.updated":
      if (p.info?.role === "assistant" && p.info.error) return failure(p.info.error)
      break
    case "session.execution.succeeded": return stop("D")
    case "session.idle":
    case "idle":
      // v1 reports idle after errors and aborted turns, too.
      if (active(s.status)) return stop("D")
      break
    case "permission.asked":
    case "question.asked":
      s.waits.add(p.id); return "W"
    case "permission.replied":
    case "question.rejected":
    case "question.replied":
      if (s.waits.delete(p.requestID)) return work()
      break
    case "session.tool.input.started":
      if (p.name === "question") s.questions.add(p.id)
      break
    case "session.tool.called":
      s.tools.add(p.id)
      if (s.questions.has(p.id)) s.waits.add("tool:" + p.id)
      return work()
    case "session.tool.success":
    case "session.tool.failed":
      s.questions.delete(p.id); s.waits.delete("tool:" + p.id)
      if (s.tools.delete(p.id) && active(s.status)) return work()
      break
    case "message.part.updated": {
      const t = p.part
      if (t?.type !== "tool") break
      const id = t.callID || t.id
      if (["pending","running"].includes(t.state?.status)) {
        s.tools.add(id)
        if (t.tool === "question") s.waits.add("tool:" + id)
        return work()
      }
      s.waits.delete("tool:" + id)
      if (s.tools.delete(id) && active(s.status)) return work()
      break
    }
  }
}

function createHub() {
  const sessions = new Map()
  let child, timer, tick, retryAt = 0, blocked = false, stamp = 0
  function send() {
    timer = undefined
    if (!child && Date.now() >= retryAt) {
      retryAt = Date.now() + 5000
      const proc = spawn(python, ["-I", "-u", bridge], {
        stdio: ["pipe", "ignore", "ignore"], windowsHide: true
      })
      child = proc
      blocked = false
      const gone = () => { if (child === proc) child = undefined }
      proc.on("error", gone); proc.on("exit", gone)
      proc.stdin.on("error", gone)
      proc.unref(); proc.stdin.unref?.()
    }
    if (!child || blocked) return
    const frames = []
    for (const [id,s] of sessions) {
      const age = Date.now() - s.at
      if ((!active(s.status) && s.status !== "E" && age > 3600000) ||
          (["X","."].includes(s.status) && age > 6000)) {
        sessions.delete(id); continue
      }
      frames.push([hash(id), s.status, s.at])
    }
    const proc = child
    if (!proc.stdin.write(JSON.stringify(frames) + "\n")) {
      blocked = true
      proc.stdin.once("drain", () => { if (child === proc) { blocked = false; queue() } })
    }
  }
  function queue() {
    if (!timer) { timer = setTimeout(send, 22); timer.unref?.() }
  }
  function event(e) {
    try {
      const p = e?.data ?? e?.properties ?? {}
      const id = p.sessionID ?? p.part?.sessionID ??
        (e.type.startsWith("session.") ? p.info?.id : p.info?.sessionID)
      if (!id) return
      const type = e.type === "session.status" ? p.status?.type : e.type
      if (!type || !(type.startsWith("session.") || type === "busy" || type === "idle" ||
          type === "retry" || type === "message.part.updated" || type === "message.updated" ||
          type.startsWith("permission.") || type.startsWith("question."))) return
      const s = sessions.get(id) || blank()
      const next = transition(s, type, p)
      if (!next || next === s.status) return
      s.status = next
      stamp = Math.max(Date.now(), stamp + 1)
      s.at = stamp
      sessions.set(id, s)
      queue()
    } catch { /* a bad or unknown event must not break OpenCode */ }
  }
  function shutdown() {
    clearInterval(tick); clearTimeout(timer)
    child?.stdin.end()
    child = undefined
    delete globalThis[key]
  }
  tick = setInterval(queue, 1200)
  tick.unref?.()
  queue()
  return { event, shutdown, users: 0 }
}

function connect() {
  const hub = globalThis[key] ??= createHub()
  hub.users++
  let closed = false
  return {
    event: hub.event,
    close() {
      if (!closed && --hub.users === 0) hub.shutdown()
      closed = true
    }
  }
}

async function server() {
  const client = connect()
  return { event: async ({event}) => {
    if (event.type === "server.instance.disposed") client.close()
    else client.event(event)
  }}
}

async function setup(ctx) {
  const client = connect()
  const controller = new AbortController()
  void (async () => {
    for await (const event of ctx.event.subscribe({signal: controller.signal})) client.event(event)
  })().catch(() => {}).finally(client.close)
  return () => { controller.abort(); client.close() }
}

// OpenCode 1.18.29+ and 2.x; the installer can also emit a legacy function export.
export default { id: "clawd64", server, setup }
