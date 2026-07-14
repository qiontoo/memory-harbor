---
type: ledger
scope: memory-harbor
status: active
updated: 2026-07-14
tags:
  - decisions
---

# Decisions

## 2026-07-14 - Markdown remains the source of truth

Decision:

- Store durable memory in reviewable Markdown files.
- Do not require a vector database, background capture service, or hosted memory API.
- Use deterministic search first and add optional retrieval tools only when the vault's scale justifies them.

Why:

- A plain-text source is portable, diffable, recoverable, and usable by humans and multiple agents.
