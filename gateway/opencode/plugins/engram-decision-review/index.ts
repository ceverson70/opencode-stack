import { Plugin } from "@opencode/plugin"
import { spawn } from "node:child_process"
import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { TASK_FIELD } from "../local-routing/task-signals.ts"

const policy = fileURLToPath(new URL("../engram-memory/decision_feedback.py", import.meta.url))
const catalog = fileURLToPath(new URL("../../upstream-skills/catalog.json", import.meta.url))
const registry = fileURLToPath(new URL("../../../litellm.json", import.meta.url))
const python = "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
const taskID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/
const tools = new Set(["read", "grep", "glob", "shell", "edit", "write", "apply_patch", "subagent", "skill",
  "search", "call", "mcp_search", "mcp_call", "litellm_tools_mcp_tool_search", "litellm_tools_mcp_tool_call"])
const kinds = ["route", "skill", "tool"]
const classes = ["debug", "feature", "planning", "review", "documentation", "testing", "other"]
const reviews = ["approve", "reject", "defer"]

type Observation = { choice: string; outcome: "succeeded" | "error"; tool_target?: string }
type Task = { id: string; tool?: Observation; skill?: Observation }
type Result = { status: string; receipt?: string; review?: string; error?: string; observation?: Observation & {
  tier?: string; effort?: string
} }

function local(payload: object, signal: AbortSignal): Promise<Result> {
  return new Promise((resolve, reject) => {
    const child = spawn(python, ["-B", policy], {
      stdio: ["pipe", "pipe", "ignore"], signal,
      env: { HOME: process.env.HOME, PATH: "/usr/bin:/bin" },
    })
    let stdout = ""
    child.stdout.setEncoding("utf8").on("data", (chunk) => { stdout += chunk })
    child.stdin.on("error", () => {})
    child.on("error", reject)
    child.on("close", () => {
      try { resolve(JSON.parse(stdout)) }
      catch { reject(new Error("Local decision review returned no result.")) }
    })
    child.stdin.end(JSON.stringify(payload))
  })
}

export default Plugin.define({
  id: "engram-decision-review",
  async setup(ctx) {
    const skills = new Set((JSON.parse(readFileSync(catalog, "utf8")) as { id: string }[]).map(({ id }) => id))
    const configured = (JSON.parse(readFileSync(registry, "utf8")) as {
      mcp_servers: Record<string, { allowed_tools?: string[] }>
    }).mcp_servers
    const targets = new Set(Object.entries(configured ?? {}).flatMap(([server, options]) =>
      (options.allowed_tools ?? []).map((tool) => `${server}-${tool}`)))
    const sessions = new Map<string, { current: Task; previous?: Task }>()
    const output = (value: unknown) => ({ content: JSON.stringify(value) })

    await ctx.session.hook("context", (event) => {
      const latest = event.messages.findLast((message) => message.role === "user")
      const id = latest?.metadata?.[TASK_FIELD]
      if (typeof id !== "string" || !taskID.test(id)) return
      const session = sessions.get(event.sessionID)
      if (session?.current.id === id) return
      if (sessions.size >= 128 && !session) {
        const oldest = sessions.keys().next()
        if (!oldest.done) sessions.delete(oldest.value)
      }
      sessions.set(event.sessionID, { current: { id }, previous: session?.current })
    }, { providerID: "local-gateway" })

    await ctx.tool.hook("execute.after", (event) => {
      if (!("sessionID" in event) || typeof event.sessionID !== "string" ||
        (event.status !== "completed" && event.status !== "error") || !tools.has(event.tool)) return
      const task = sessions.get(event.sessionID)?.current
      if (!task) return
      const outcome = event.status === "completed" ? "succeeded" : "error"
      task.tool = { choice: event.tool, outcome }
      if (event.tool === "litellm_tools_mcp_tool_call" && event.input && typeof event.input === "object") {
        const target = (event.input as { tool_name?: unknown }).tool_name
        if (typeof target === "string" && targets.has(target)) task.tool.tool_target = target
      }
      if (event.tool === "skill" && event.input && typeof event.input === "object") {
        const { name, id } = event.input as { name?: unknown; id?: unknown }
        const choice = typeof name === "string" ? name : id
        if (typeof choice === "string" && skills.has(choice)) task.skill = { choice, outcome }
      }
    })

    await ctx.tool.transform((available) => {
      available.add({
        name: "local_decision_review",
        description: "Use only when the user asks to review a model route, tool choice, or loaded skill for local Strands feedback. Shows a real observed choice from the previous turn when available, then asks the user to approve, reject, or defer it.",
        options: { codemode: false },
        input: {
          type: "object",
          properties: {
            kind: { type: "string", enum: kinds },
            task_class: { type: "string", enum: classes },
          },
          required: ["kind", "task_class"], additionalProperties: false,
        },
        execute: async (args, { sessionID, signal }) => {
          const { kind, task_class } = args as { kind: "route" | "skill" | "tool"; task_class: string }
          if (!kinds.includes(kind) || !classes.includes(task_class)) return output({ status: "unavailable" })
          const tasks = sessions.get(sessionID)
          const { location: { directory: root } } = await ctx.session.get({ sessionID })
          for (const task of [tasks?.previous, tasks?.current]) {
            if (!task) continue
            const observed = kind === "route" ? {} : task[kind]
            if (!observed) continue
            const payload = { root, kind, task_class, task: task.id, ...observed }
            const plan = await local({ ...payload, operation: "prepare" }, signal)
            if (plan.status !== "ready" || !plan.observation || !plan.receipt) continue
            const { choice, outcome, tier, effort, tool_target } = plan.observation
            const detail = [`Task: ${task_class}`, `Observed ${kind}: ${choice}`, `Outcome: ${outcome}`, tool_target, tier, effort]
              .filter(Boolean).join("\n")
            const { id: formID } = await ctx.session.form.create({
              sessionID, title: "Review a recorded OpenCode choice?",
              fields: [{
                key: "decision", type: "string", required: true, custom: false, title: "Decision",
                description: detail,
                options: reviews.map((value) => ({ value, label: value[0].toUpperCase() + value.slice(1) })),
              }],
            })
            const ref = { sessionID, formID }
            try {
              const deadline = Date.now() + 180_000
              while (!signal.aborted && Date.now() < deadline) {
                const { state } = await ctx.session.form.get(ref)
                if (state.status === "answered") {
                  const review = state.answer.decision
                  if (typeof review === "string" && reviews.includes(review)) {
                    return output(await local({ ...payload, operation: "commit", receipt: plan.receipt, review }, signal))
                  }
                  break
                }
                if (state.status !== "pending") break
                await new Promise((resolve) => setTimeout(resolve, 600))
              }
              return output({ status: "dismissed" })
            } finally {
              await ctx.session.form.cancel(ref).catch(() => {})
            }
          }
          return output({ status: "unavailable", error: "No eligible choice was observed in this session." })
        },
      })
    })
  },
})
