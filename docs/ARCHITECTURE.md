# Architecture

## System classification

Memory Harbor is a memory control plane with a Markdown source of truth. The executable layer controls how agents capture candidates, recall task context, verify invariants, install bridges, and synchronize reviewed state.

It is intentionally service-free by default, but not runtime-free: `scripts/memory_harbor.py` is the portable runtime.

## Source of truth

The vault directory is the only memory source of truth. Agent instruction files contain a small pointer into that vault; Git provides reviewed history and CI, not a second memory database.

```text
Global agent instruction file
             |
             v
         AGENTS.md
             |
             v
           MOC.md --------> governance and navigation
             |
             v
   agent/active-context.md
             |
             +-----------> ranked recall -> task-relevant notes, projects, people, tasks
```

## Capture and recall loop

```text
agent/human/hook
       |
       v
capture command -- secret rejection -- atomic candidate write
       |
       v
agent/inbox (draft, not authoritative)
       |
       v review + deduplicate + place
durable memory lanes
       |
       v
recall command -- current corpus -- ranked JSON/text results
       |
       v
minimal task context
```

`capture` can be called by an agent at session close, by a user, or by an external hook. Memory Harbor does not silently elevate captured text into trusted memory.

`recall` is deterministic and dependency-free. It scores matches across paths, titles, headings, scope, and body text; excludes raw evidence, templates, drafts, receipts, and inactive history by default; and withholds snippets for sensitive pages.

## Progressive loading

The startup chain is intentionally small:

1. `AGENTS.md` defines durable behavior and placement rules.
2. `MOC.md` is a map, not a content dump.
3. `agent/active-context.md` contains only current facts that affect decisions.
4. The agent retrieves a few task-relevant pages by non-secret keywords.

This prevents stale history and unrelated notes from occupying every prompt.

## Information lanes

| Information | Location |
| --- | --- |
| Durable operating rules | `AGENTS.md` |
| Navigation | `MOC.md` |
| Current facts | `agent/active-context.md` |
| Completed work | `agent/progress.md` |
| Decisions and rationale | `agent/decisions.md` |
| Failure modes | `agent/mistakes.md` |
| Unresolved questions | `agent/open-loops.md` |
| Reusable procedures | `notes/` |
| Project state | `projects/` |
| Stable preferences | `people/` |
| Larger tasks | `tasks/` |
| Local evidence quarantine | `raw/` |

## Bridge ownership

The installer owns only text between these markers:

```text
<!-- memory-harbor:start -->
<!-- memory-harbor:end -->
```

Content outside the block belongs to the user. Before changing an existing file, the installer creates a timestamped sibling backup. Re-running install replaces the block in place; uninstall removes only that block.

## Verification

The standard-library verifier checks:

- required project files;
- UTF-8 text without a byte-order mark;
- required frontmatter and allowed metadata values;
- unresolved Obsidian wikilinks;
- active-context size;
- denied local/runtime paths;
- common secret formats and private-template regression literals.

The public profile also prevents private-template regression literals. The private profile keeps secret and structural checks but permits legitimate private context:

```bash
python scripts/memory_harbor.py verify --profile public --json
python scripts/memory_harbor.py verify --profile private --json
```

Verification is a deterministic guardrail, not a semantic truth engine or a substitute for reviewing prose.
