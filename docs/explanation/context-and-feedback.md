# Context, memory, and review feedback

OpenCode carries a live working context. Engram keeps selected evidence for future sessions and gathers human-reviewed labels for later training. A compressed conversation, persistent memory, and training feedback serve different needs.

## Session context and durable knowledge

OpenCode carries the active conversation and runs tools. The read-only repository helper uses an eligible deployment with a bounded number of steps. On this Mac it runs on the free EnMaaS Muse Spark Open Xhigh deployment. It can read, search, and list files, so the main model can work from short file references even when the repository is large. Bounded shell previews perform a similar role for command output.

Dynamic Context Pruning (DCP) trims disposable or repetitive context. Native OpenCode auto-compaction provides a checkpoint when the conversation itself outgrows its window. The sprint note keeps an independently readable record of milestones, acceptance criteria, test results, and unfinished work. The note documents what happened. A durable Engram fact still needs appropriate sourcing and review, because a useful working assumption can become stale after the sprint. [Sprint handoffs and compaction](../../gateway/README.md#context-management-and-sprint-handoffs)

The configured `work` context limit is 65,536 tokens with 8,192 reserved for output. Shell previews are bounded at 1,000 lines or 32 KiB, which bounds how much raw output reaches the conversation from one tool. These are separate controls. A small preview can still accumulate over many calls. DCP automatically prompts for model-initiated compression as context grows, while a manually kept milestone note or focused file read helps retain evidence whose importance is specific to the project. The budget exposed by the alias also gives the router a common working limit across backends. [OpenCode config template](../../gateway/opencode/opencode.json)

Compaction also trades detail for space. The compacted conversation can retain the reason a decision was made while losing an exact error string or diff that matters later. The sprint note lets the agent return to the source or test output when precision is required. Adding every tool output to a note would recreate the same context cost and make reviewed evidence harder to find.

## What the stack can learn from your work

Usage and routing logs preserve operational evidence such as the chosen tier, actual deployment, latency-related usage fields, and a charge when it can be recorded. An outcome signal can help select a route during the task. For a future training dataset, the distinction is whether a human reviewed the decision. An observed fallback or an API response describes what happened. It supplies no preference label by itself.

The Engram preference form and the decision-review tool record an explicit Approve, Reject, or Defer. Preference records contain the reviewed proposal and sanitized evidence. Route, tool, and skill reviews refer to an observed decision and omit prompts, raw arguments, tool output, and task or session identifiers from the export. A closed or unanswered form leaves no label. Deferring a replacement also preserves an existing approved memory. The resulting JSONL can support later Strands training once the dataset has enough representative reviews. Export and review do not alter the deployed classifier. [Engram feedback](../../gateway/README.md#engram-feedback-for-strands) · [Decision feedback implementation](../../gateway/opencode/plugins/engram-memory/decision_feedback.py)

For example, a route can stream a successful response containing a patch that fails the project's tests. Both observations are useful. Transport success informs reliability, and the failed checks plus the owner's review inform quality. A useful review set should contain successes and failures across task types, budgets, and model tiers. Models terminate or change for reasons such as rate limits and eligibility as well as correctness. Keeping those mechanisms distinguishable helps prevent the training set from punishing a model for a provider outage. Durable facts can drift too. Engram marks a sourced fact unverified if its source changes or disappears, so the note can remain available while the developer rechecks it. [Memory policy implementation](../../gateway/opencode/plugins/engram-memory/memory.py)

Related reading [Architecture and trust boundaries](architecture-and-boundaries.md) and [Benchmark evidence, caches, and cost](evidence-and-cost.md).
