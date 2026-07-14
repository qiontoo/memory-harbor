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

## Verification profiles

- `--profile public` enforces secret checks, denied paths, and known private-template regression literals. Use it for the reusable public project.
- `--profile private` keeps secret, denied-path, structure, metadata, and link checks while allowing legitimate private hostnames, paths, and operational context.

Capture always applies common secret-pattern rejection before writing a candidate. A candidate still requires human or agent review because unknown secret formats and confidential ordinary prose cannot be detected reliably.

## Recommended deployment

- Keep the working vault local or in a private repository.
- Protect the remote account with strong authentication.
- Use explicit synchronization after verification instead of unattended auto-push.
- Keep Obsidian plugin runtime and per-device state out of Git.
- Rotate any credential that was committed, even if history is later rewritten.
