# Security Policy

## Supported versions

Security fixes are applied to the latest release and the default branch.

## Report a vulnerability

Use GitHub's private vulnerability reporting for this repository. Do not open a public issue containing a credential, private path, personal note, or exploit detail that could put users at risk.

Include the affected version, reproduction steps, impact, and the smallest safe proof of concept. You can expect an acknowledgement within seven days.

## Vault safety

Memory Harbor is a structure and local tool, not a secret manager.

Never commit:

- passwords, access tokens, cookies, API keys, OAuth payloads, or private keys;
- `.env`, `.secrets/`, credential exports, browser profiles, or account backups;
- raw chat archives or agent traces that may contain copied credentials;
- Obsidian plugin data or machine-specific state without deliberate review.

Run this before every push:

```bash
python scripts/memory_harbor.py verify
```

The verifier catches common secret formats and denied paths, but no pattern scanner can prove that prose is safe. Review the complete diff before publication.

## Incident response

If a secret reaches Git:

1. Revoke or rotate it immediately.
2. Stop synchronization and identify every affected clone and ref.
3. Remove it from the current tree and repository history.
4. Add a regression check when the exposure pattern can be detected safely.

History rewriting is not a substitute for credential rotation.
