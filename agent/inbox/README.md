---
type: index
scope: agent-inbox
status: active
updated: 2026-07-15
tags:
  - capture
  - review
sensitivity: internal
---

# Candidate Memory Inbox

This is the review boundary between session capture and durable memory.

Create a candidate without editing trusted memory directly:

```bash
python scripts/memory_harbor.py capture \
  --title "Decision or fact to review" \
  --kind decision \
  --content "Concise candidate content" \
  --source "session-close"
```

Agents and humans must review candidates before merging them into decisions, progress, mistakes, open loops, notes, projects, or people. A candidate is not authoritative merely because it was captured.

The default `recall` corpus excludes this directory. Use `--include-history` only when investigation genuinely requires drafts and historical material.
