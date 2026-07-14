# Security Model

## Trust boundary

Memory Harbor assumes the local user and chosen coding agents can read the vault. It does not encrypt files or isolate one local agent from another.

Git remotes, shared workstations, cloud backups, Obsidian plugins, agent logs, and copied prompts are separate disclosure surfaces. Configure each deliberately.

## Data classes

| Class | Example | Repository policy |
| --- | --- | --- |
| Public guidance | generic runbook, template, architecture | safe for a public template after review |
| Private context | internal project state, hostnames, personal preferences | private repository only |
| Secret | token, password, cookie, private key | never store in the vault |
| Raw evidence | logs, exports, transcripts | local quarantine, then summarize |

## Public-template rule

Never make a personal vault public by flipping repository visibility. Create a separate repository from synthetic examples, inspect its complete history, and publish that sanitized artifact.

## Scanner limits

The verifier detects common credential formats, denied paths, and known private-template regression literals. It cannot determine whether ordinary prose contains confidential business facts, personal information, or an unfamiliar credential format.

Human review remains required.

No implementation or test file is excluded wholesale from secret scanning. Synthetic credential fixtures are assembled at runtime so the scanner can inspect its own source and tests without creating blind spots.

## Verification profiles

- `--profile public` enforces secret checks, denied paths, and known private-template regression literals. Use it for the reusable public project.
- `--profile private` keeps secret, denied-path, structure, metadata, and link checks while allowing legitimate private hostnames, paths, and operational context.

Capture always applies common secret-pattern rejection before writing a candidate. A candidate still requires human or agent review because unknown secret formats and confidential ordinary prose cannot be detected reliably.

## Recall and audit disclosure

- `sensitivity: sensitive` suppresses returned content, but path, title, score, and matching metadata can still reveal that a memory exists. This is disclosure minimization, not an ACL.
- `--audit` is opt-in. Receipts are stored under the ignored `.memory-harbor/` directory and contain hashes plus result paths, not query text or memory prose.
- Temporal and provenance metadata may itself be private. Keep customized vaults private even when secret scanning passes.

## Synchronization integrity

`sync` verifies after remote pull/autostash restoration, stages the final worktree, and verifies an archive of the exact staged Git tree. This makes the committed snapshot the verified snapshot. It does not scan prior Git history; use a dedicated history scanner before publishing a repository that may already have contained secrets.

## Recommended deployment

- Keep the working vault local or in a private repository.
- Protect the remote account with strong authentication.
- Use explicit synchronization after verification instead of unattended auto-push.
- Keep Obsidian plugin runtime and per-device state out of Git.
- Rotate any credential that was committed, even if history is later rewritten.
