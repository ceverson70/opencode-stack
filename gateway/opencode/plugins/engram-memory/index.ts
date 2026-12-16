import { Plugin } from "@opencode/plugin"
import { spawn } from "node:child_process"
import { fileURLToPath } from "node:url"

const policy = fileURLToPath(new URL("./memory.py", import.meta.url))
const python = "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
const categories = ["workflow", "testing", "communication", "review"]
const string = { type: "string" }
const output = (value: unknown) => ({ content: JSON.stringify(value) })

function local(payload: object, signal: AbortSignal): Promise<any> {
  return new Promise((resolve, reject) => {
    const child = spawn(python, ["-B", policy], {
      stdio: ["pipe", "pipe", "ignore"],
      env: { HOME: process.env.HOME, PATH: "/usr/bin:/bin" },
      signal,
    })
    let stdout = ""
    child.stdout.setEncoding("utf8").on("data", (chunk) => { stdout += chunk })
    child.stdin.on("error", () => {})
    child.on("error", reject)
    child.on("close", () => {
      try { resolve(JSON.parse(stdout)) }
      catch { reject(new Error("The local memory policy returned no result.")) }
    })
    child.stdin.end(JSON.stringify(payload))
  })
}

export default Plugin.define({
  id: "engram-memory",
  async setup(ctx) {
    async function decide(sessionID, signal, title: string, description: string) {
      const form = await ctx.session.form.create({
        sessionID, title,
        fields: [{
          key: "decision", type: "string", required: true, custom: false, title: "Decision",
          description,
          options: [
            { value: "approve", label: "Approve as written" },
            { value: "reject", label: "Reject" },
            { value: "defer", label: "Defer" },
          ],
        }],
      })
      const ref = { sessionID, formID: form.id }
      try {
        const deadline = Date.now() + 180_000
        while (!signal.aborted && Date.now() < deadline) {
          const { state } = await ctx.session.form.get(ref)
          if (state.status === "answered") {
            const decision = state.answer.decision
            if (decision === "approve" || decision === "reject" || decision === "defer") return { review: decision }
            return { action: "cancelled" }
          }
          if (state.status !== "pending") return { action: "cancelled" }
          await new Promise((resolve) => setTimeout(resolve, 600))
        }
        return { action: signal.aborted ? "cancelled" : "timed_out" }
      } finally {
        await ctx.session.form.cancel(ref).catch(() => {})
      }
    }

    await ctx.tool.transform((tools) => {
      tools.add({
        name: "local_memory_recall",
        description: "Recall selected local sprint evidence, durable facts, and approved workflow preferences for this workspace.",
        options: { codemode: false },
        input: { type: "object", properties: { query: string }, required: ["query"], additionalProperties: false },
        execute: async (args, context) => {
          const { query } = args as { query: string }
          const { location: { directory: root } } = await ctx.session.get({ sessionID: context.sessionID })
          return output(await local({ operation: "recall", root, query }, context.signal))
        },
      })
      tools.add({
        name: "local_memory_consider",
        description: "Submit a concise milestone, sourced durable fact, or recurring workflow preference to local memory. The tool handles Strands screening and real user approval. Use the same stable topic when revising a fact or preference.",
        options: { codemode: false },
        input: {
          type: "object",
          properties: {
            kind: { type: "string", enum: ["checkpoint", "fact", "preference"] },
            category: { type: "string", enum: categories },
            topic: { type: "string", description: "Stable lowercase key, e.g. testing/unit-command" },
            text: { type: "string", description: "Concise note or proposed standing preference" },
            evidence: { type: "string", description: "Brief sanitized observations, test command/outcome, or why the preference is recurring" },
            source: { type: "string", description: "Project-relative source file for a fact, otherwise empty" },
          },
          required: ["kind", "category", "topic", "text", "evidence", "source"],
          additionalProperties: false,
        },
        execute: async (args, context) => {
          const { sessionID, signal } = context
          const { location: { directory: root } } = await ctx.session.get({ sessionID })
          const candidate = args as { kind: string; category: string; text: string; evidence: string }
          const prepared = await local({ operation: "prepare", root, candidate }, signal)
          if (!prepared.plan || ["skip", "duplicate"].includes(prepared.plan.action)) {
            return output(prepared.plan ?? prepared)
          }
          const { plan, verdict } = prepared
          let review: string | null = null
          if (plan.action === "replace" || plan.action === "review") {
            const replacing = plan.action === "replace"
            const description = replacing
              ? "Current: " + plan.old_text + "\nProposed: " + candidate.text + "\nEvidence: " + candidate.evidence
              : candidate.text + "\nEvidence: " + candidate.evidence
            const decision = await decide(sessionID, signal,
              replacing ? "Replace a durable memory?" : "Save this standing preference?", description)
            if (decision.review === undefined) return output({ action: decision.action })
            review = decision.review
          }
          const result = await local({
            operation: "commit", root, candidate, session: sessionID, plan, verdict, review,
          }, signal)
          return output(result)
        },
      })
    })
    await ctx.session.hook("compaction", (event) => {
      event.system.push({ type: "text", text:
        "Preserve the last local memory checkpoint, unsaved milestone details, exact evidence, and open work. Save any unsaved milestone with local_memory_consider after resuming." })
    })
  },
})
