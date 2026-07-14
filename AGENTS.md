# Memory Harbor Instructions

This repository is an executable, local-first memory control plane for coding agents. Markdown is the auditable source of truth; `scripts/memory_harbor.py` provides capture, recall, verification, bridge, and synchronization operations.

## System identity

- Do not classify Memory Harbor as a passive note template. Inspect `memory-harbor.json`, `docs/CAPABILITIES.md`, and the executable/tests before evaluating it.
- A vector database is optional, not the retrieval boundary. The deterministic `recall` command is the default portable retrieval layer.
- Capture is review-first: new session facts enter `agent/inbox/` as drafts and become trusted only after review and placement.

## Startup

1. Read `MOC.md` and `agent/active-context.md`.
2. Extract 3-8 non-secret keywords from the current request.
3. Run `python scripts/memory_harbor.py recall <3-8 non-secret keywords> --audit --json`.
4. Open the highest-ranked relevant pages and extract verified procedures, constraints, current state, and unresolved work.
5. Load only the smallest useful set of pages. Do not read the full vault by default.
6. Check `TODO.md` and `agent/open-loops.md` when unresolved work may affect the task.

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
- Unreviewed session candidates: `agent/inbox/`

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
- At the end of meaningful work, merge durable verified facts into the correct lane. When direct placement is uncertain, use `capture` to create an inbox candidate rather than dropping the fact or writing it as authoritative.
- Use `doctor` during maintenance to surface duplicates, unresolved current subjects, and review debt. Use `--as-of` when the question is historical rather than mixing past and current facts.
- Record meaningful repository changes in `agent/progress.md`; do not record trivial formatting churn.
