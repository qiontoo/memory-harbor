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

`capture` can be called by an agent at session close, by a user, or by an external hook. Each candidate can carry a stable memory ID, subject, source, confidence, recorded/observed time, validity interval, and superseded memory IDs. Memory Harbor does not silently elevate captured text into trusted memory.

`recall` is deterministic and dependency-free. It builds four ranked views over the current Markdown corpus:

1. field relevance across path, title, headings, scope, and body;
2. portable Unicode BM25, including CJK unigram/bigram tokens;
3. wikilink graph expansion from directly relevant seeds;
4. temporal proximity when an `--as-of` snapshot or explicit date is requested.

Weighted Reciprocal Rank Fusion combines the lists without comparing incompatible raw scores. Direct textual evidence remains dominant; graph and time are conservative expansion signals. Every result reports strategy ranks and component scores.

Drafts and inactive history remain outside current recall by default. A superseded memory is suppressed from current results, while `--as-of` can reconstruct facts valid at an earlier point. Sensitive pages may be ranked, but their content is never emitted.

## Progressive delivery

Recall separates finding a page from deciding how much of it enters an agent prompt:

- L0 (`--context-level 0`): one compact abstract/snippet.
- L1 (`--context-level 1`): heading overview plus a larger excerpt.
- L2 (`--context-level 2`): bounded page detail without frontmatter.

`--max-tokens` applies a deterministic budget across returned context. This keeps a broad search from silently becoming a prompt dump.

## Governance and audit

`doctor` is a read-only maintenance pass. It reports probable duplicate active pages, multiple current memories for the same subject without a supersession link, invalid or overdue `review_after` dates, and summary counts suitable for CI or dashboards.

`--audit` on recall or capture writes a local ignored JSONL receipt. It stores operation time, hashes, and result paths, never the query text or captured prose. This provides useful operation evidence without creating a second memory corpus.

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
- temporal interval, confidence, stable-ID uniqueness, and self-supersession errors;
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

Synchronization first fetches and rebases, then stages the final worktree. Verification runs after the pull and again against an archive of the exact Git tree that will be committed. This closes the gap where autostash restoration or upstream changes could previously alter content after verification.

## Upstream synthesis boundary

The architecture adopts multi-strategy fusion, bitemporal facts, progressive context, explicit memory actions, file/index consistency, and offline governance from established projects without importing their service stacks or code. See [Upstream Synthesis](UPSTREAM-SYNTHESIS.md).
