---
type: note
scope: release
status: active
updated: 2026-07-14
tags:
  - runbook
  - release
---

# Verified Release Runbook

## Preconditions

- The worktree is clean.
- Tests and repository verification pass on the intended release commit.
- The changelog describes user-visible changes.

## Procedure

1. Pull the default branch without force-updating local work.
2. Run the project's test and verification commands.
3. Inspect the staged diff for credentials, generated files, and unrelated changes.
4. Create an annotated version tag only after all checks pass.
5. Push the commit and tag, then verify the remote workflow result.

## Rollback

- Do not move an existing public tag. Publish a corrective patch release and document the reason.
