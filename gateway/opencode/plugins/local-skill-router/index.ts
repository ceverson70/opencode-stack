import { Plugin } from "@opencode/plugin"
import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"

const catalog = fileURLToPath(new URL("../../upstream-skills/catalog.json", import.meta.url))
const endpoint = "http://127.0.0.1:11434/v1/systemone"
interface SkillEntry {
  id: string
  triggers: string[]
  criteria?: string
}

function candidateCriteria(entries: SkillEntry[], query: string): Record<string, string> {
  const normalize = (text: string) => " " + text.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim() + " "
  const request = normalize(query)
  const eligible = entries.flatMap((entry) => {
    if (!Array.isArray(entry.triggers)) return []
    const matches = entry.triggers.filter((trigger) => request.includes(normalize(trigger)))
    if (!matches.length) return []
    return [{ entry, weight: Math.max(...matches.map((trigger) => trigger.split(" ").length)) }]
  })
  eligible.sort((left, right) => right.weight - left.weight)
  return Object.fromEntries([
    ...eligible.slice(0, 8).map(({ entry }) => [entry.id, entry.criteria ?? "Use for this task only when it directly requires the workflow: " + entry.triggers.join(", ")]),
    ["none", "No eligible workflow directly helps the current task."],
  ])
}
const credentials = /-----BEGIN [^-]+PRIVATE KEY-----|(?:bearer|api[_ -]?key|access[_ -]?token|password|secret)\s*[:=]\s*\S{8,}|\b(?:sk-(?:proj-)?|gh[pousr]_|github_pat_|AKIA)[a-zA-Z0-9_-]{12,}/i

async function select(query: string, options: Record<string, string>): Promise<string | undefined> {
  try {
    const response = await fetch(endpoint, {
      method: "POST", headers: { "Content-Type": "application/json" },
      signal: AbortSignal.timeout(3_000),
      body: JSON.stringify({
        model: "strands-decider:2b-nvfp4", state: query, keep_alive: "5m",
        questions: { selection: {
          type: "choice",
          instructions: "Select a workflow only if its specific procedure directly helps execute the user's current request. When a request has several steps, prefer the workflow that delivers the requested result. Choose none for tangential similarity or simple explanation.",
          criteria: options,
        } },
      }),
    })
    if (!response.ok) return
    const { answers } = await response.json() as {
      answers: { selection: { choice: string; abstain?: boolean; low_confidence?: boolean } }
    }
    const answer = answers.selection
    if (answer && !answer.abstain && !answer.low_confidence && Object.hasOwn(options, answer.choice)) {
      return answer.choice
    }
  } catch {
    return undefined
  }
}

interface MessageText {
  role?: string
  content?: string | Array<{ type?: string; text?: string }>
}

export default Plugin.define({
  id: "local-skill-router",
  async setup(ctx) {
    const entries = JSON.parse(readFileSync(catalog, "utf8")) as SkillEntry[]
    const cache = new Map<string, { query: string; decision: Promise<string | undefined> }>()
    await ctx.session.hook("context", async (event) => {
      const user = (event.messages as MessageText[]).findLast((message) => message.role === "user")
      const content = user?.content
      const text = typeof content === "string" ? content : (content ?? [])
        .filter((part) => part.type === "text")
        .map((part) => part.text ?? "").join("\n")
      const query = text.trim().slice(0, 1500)
      if (!query || credentials.test(text) || /(?:^|\s)@[a-z][a-z0-9-]+/.test(query)) return
      const options = candidateCriteria(entries, query)
      if (Object.keys(options).length === 1) return
      let current = cache.get(event.sessionID)
      if (!current || current.query !== query) {
        if (cache.size >= 128 && !current) {
          const oldest = cache.keys().next()
          if (!oldest.done) cache.delete(oldest.value)
        }
        current = { query, decision: select(query, options) }
        cache.set(event.sessionID, current)
      }
      const skill = await current.decision
      if (skill && skill !== "none" && Object.hasOwn(options, skill)) {
        event.system.push({ type: "text",
          text: "Local skill selector recommendation: " + skill +
            ". Load this exact ID using the native skill tool before following its workflow, unless it is already loaded or the task now has different requirements.",
        })
      }
    })
  },
})
