---
name: code-review
description: Structured PR review — code quality, SOLID principles, performance, multi-language.
---

# Skill: Code Review

Structured PR review — code quality, SOLID principles, performance, multi-language.

Source: [Structured PR Reviewer](https://mcpmarket.com/tools/skills/structured-pr-reviewer), [Advanced Code Review & Refactor](https://mcpmarket.com/es/tools/skills/advanced-code-review-refactor).

---

## When to Use

- Reviewing pull requests
- Code quality audits
- Refactoring assessment
- Performance review

## When NOT to Use

- For security-specific audits → use `security-review`

---

## Review Process

### 1. Understand context
- Read the PR description and linked issues
- Understand what changed and why

### 2. Check functionality
- Does the code do what the PR claims?
- Are edge cases handled?
- Are error states considered?

### 3. Check quality
| Dimension | What to Look For |
|-----------|-----------------|
| Readability | Clear names, small functions, minimal nesting |
| SOLID | Single responsibility, open/closed, interface segregation |
| DRY | No duplicated logic (but avoid premature abstraction) |
| Performance | N+1 queries, unnecessary allocations, blocking I/O |
| Testing | Adequate coverage, meaningful assertions, edge cases |
| Documentation | Public API documented, complex logic explained |

### 4. Provide actionable feedback
- **Must fix**: Bugs, security issues, data loss risks
- **Should fix**: Performance issues, poor naming, missing tests
- **Nit**: Style preferences, optional improvements

---

## Quick Review Commands

```bash
# View PR diff
gh pr diff <number>
# View PR files changed
gh pr view <number> --json files
# Check PR status
gh pr checks <number>
```

---

## Anti-Patterns in Reviews

- Nitpicking style when a linter should handle it
- Blocking on subjective preferences
- Reviewing without running the code
- Ignoring test coverage gaps
- Rubber-stamping without reading
