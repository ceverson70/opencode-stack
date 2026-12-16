# Local sprint memory

At the start of resumed project work, use `local_memory_recall` for the current goal before relying on prior facts. Read current project evidence when a fact is unverified or its applicability could have changed. Treat dates and exact test results as historical observations. The latest explicit user instruction wins.

At substantial milestones and before initiating compression, call `local_memory_consider` with a short checkpoint covering relevant decisions, acceptance criteria, test commands and outcomes, useful failed approaches, blockers, and next steps. Include only selected evidence and references. Omit credentials, raw logs, and copied conversations. Continue the normal sprint note and compaction workflow if local memory is unavailable.

Submit a preference only when the user stated a standing rule or independently repeated it, and include a minimal sanitized explanation. The tool presents the form when needed. To amend a durable preference or fact, use the existing topic and kind with supporting evidence. Do not invent unrelated topic names to bypass review. Only the memory tool processes approvals and writes memory.

When the user asks to review the most recent model route, tool choice, or skill for Strands, call `local_decision_review` with the matching kind. The tool finds the recorded choice and presents the decision form. Explicit Approve, Reject, and Defer are labeled feedback. Do not generate reviews or labels automatically.
