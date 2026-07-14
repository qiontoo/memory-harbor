# Customization

## Replace the examples

The starter vault contains only synthetic material. Replace it gradually:

1. Put explicit, stable working preferences in `people/collaboration-preferences.md`.
2. Add one current project page under `projects/`.
3. Rewrite `agent/active-context.md` with only facts that affect the next session.
4. Move reusable procedures into `notes/` after they have been verified.
5. Remove the Harbor Demo page and its links when no synthetic examples remain.

Run private-profile verification after each batch so broken links and metadata errors stay easy to locate:

```bash
python scripts/memory_harbor.py verify --profile private --json
```

## Import an existing vault

Do not copy an entire private vault into a public fork.

For a private installation:

1. Inventory files and classify them as current memory, reusable guidance, raw evidence, generated state, or secrets.
2. Move secrets and raw exports outside the repository before the first commit.
3. Import concise current pages in small batches.
4. Run the verifier and manually review the full Git diff after every batch.
5. Start with a clean Git history if the old history ever tracked plugin data or credentials.

## Capture and recall

Use `capture` when a session produces a durable fact but its final destination or wording still needs review. Captured pages remain drafts under `agent/inbox/` and are excluded from default recall.

Use `recall` before substantive work instead of loading the whole vault:

```bash
python scripts/memory_harbor.py recall project deployment failure --top-k 5 --json
```

## Frontmatter

Knowledge pages use:

```yaml
---
type: note
scope: release
status: active
updated: 2026-07-14
tags:
  - runbook
---
```

Allowed types are `index`, `protocol`, `ledger`, `receipt`, `task`, `person`, `project`, and `note`. Allowed statuses are `active`, `draft`, `paused`, `done`, and `stale`. Use lowercase kebab-case scopes.

## Keep memory useful

- Prefer a short current fact plus a link to a detailed page.
- Preserve the rationale for decisions, including superseded decisions.
- Record verified failure modes with a prevention rule.
- Remove obsolete facts from active context instead of appending corrections forever.
- Store evidence dates and live verification commands for facts that change frequently.
