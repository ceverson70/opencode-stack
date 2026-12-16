# Engram feedback and telemetry

Reviewed labels, local storage, and task outcome fields. See the [reference index](../reference.md) for related sections.

## Engram feedback and context

| Export `decision_task` | Version | Stored judgment and context |
| --- | ---: | --- |
| `preference_review` | 1 for Approve and Reject, 2 for explicit Defer | Reviewed proposal, sanitized evidence, category and review type, project identifier, Strands choice, and review timestamp |
| `route_review` | 1 | Observed deployment, effort and tier when recorded, outcome, task class, and explicit review |
| `tool_review` | 1 | Observed allowed tool name, and target only when allowed, outcome, task class, and explicit review |
| `skill_review` | 1 | Observed curated skill name, outcome, task class, and explicit review |

Each export entry has a decision type and version plus its review. Route, tool, and skill reviews require explicit feedback through the form and omit prompts, raw tool arguments, tool output, and task or session identifiers. An outcome in an observation describes what the instrumentation saw. The person’s Approve, Reject, or Defer is the training judgment. Dismissing the form or letting it expire creates no label. Deferring a proposed replacement keeps the current approved memory. The export is private local JSONL and requires a new destination file. [Export implementation](../../gateway/opencode/plugins/engram-memory/memory.py) · [Observed decisions](../../gateway/opencode/plugins/engram-memory/decision_feedback.py)

DCP runs in automatic mode and allows model-initiated compression. OpenCode’s native auto-compaction remains available. Sprint handoffs preserve milestone notes and a native checkpoint. The free `free-repo-reader` helper uses read, glob, and grep on the pinned Muse route. The shell output preview limit is 1,000 lines or 32 KiB.

## Local telemetry fields

| Store | Record details |
| --- | --- |
| `~/.engram/opencode-policy/policy.sqlite3` | Preference labels and scoped Engram policy. An explicit deferral creates a label without changing the note. |
| `~/.engram/opencode-policy/decisions.sqlite3` | Explicit review labels for observed routes, tools, and skills, with a local deduplication receipt. |
| `~/.engram/opencode-policy/engram/` | Local Engram memory state. |
| `${XDG_STATE_HOME:-~/.local/state}/opencode/routing/outcomes.jsonl` | OpenCode-side task outcomes for local troubleshooting. |
| `~/.config/rex/gateway/runtime/work-task-usage.jsonl` | Gateway-side deployment, effort, tier, usage, cost, and fallback observations. This ledger contains task identifiers for local correlation. |

The decision export uses `review` values `approve`, `reject`, and `defer`. The task classes are `debug`, `feature`, `planning`, `review`, `documentation`, `testing`, and `other`. `tool_target` is present only for a supported target from the configured allowlist. The exported decision rows use a local pseudonymous project identifier. [Feedback schema and allowlists](../../gateway/opencode/plugins/engram-memory/decision_feedback.py) · [Routing metering](routing.md#current-mac-example-spend-and-usage)
