# Memory Harbor Instructions

This repository is a local-first, Markdown source of truth for durable agent memory.

## Startup

1. Read `MOC.md` and `agent/active-context.md`.
2. Extract 3-8 non-secret keywords from the current request.
3. Search `people/`, `projects/`, `notes/`, `agent/`, and `tasks/` for relevant context.
4. Load only the smallest useful set of pages. Do not read the full vault by default.
5. Check `TODO.md` and `agent/open-loops.md` when unresolved work may affect the task.

## Placement

- Current facts that change the next session: `agent/active-context.md`
- Completed important work: `agent/progress.md`
- Durable choices and rationale: `agent/decisions.md`
- Verified failure modes: `agent/mistakes.md`
- Reusable procedures: `notes/`
- Project state: `projects/`
- Stable collaboration preferences: `people/`
- Concrete next actions: `TODO.md`
- Questions requiring research or input: `agent/open-loops.md`

## Safety

- Never store passwords, tokens, cookies, private keys, full credential blobs, or raw account exports.
- Treat `.env`, `.secrets/`, `raw/`, Obsidian plugin data, and local agent traces as non-publishable.
- Prefer safe locations and live verification commands over copying sensitive values.
- Do not turn the vault into a chat transcript. Preserve decisions, constraints, evidence, and reusable procedures.

## Maintenance

- Keep `agent/active-context.md` under 60 lines.
- Update frontmatter dates when meaning changes.
- Preserve valid user content and make narrowly scoped edits.
- Run `python scripts/memory_harbor.py verify` before committing.
- Record meaningful repository changes in `agent/progress.md`; do not record trivial formatting churn.
