# Contributing

Memory Harbor favors small, reviewable changes that keep the vault portable and understandable.

## Before opening a pull request

1. Create a focused branch.
2. Keep all examples synthetic and public-safe.
3. Add or update tests for installer and verifier behavior.
4. Run:

   ```bash
   python scripts/memory_harbor.py verify
   python -m unittest discover -s tests -v
   ```

5. Review the complete diff for personal paths, credentials, generated files, and unrelated changes.

## Design constraints

- Python 3.9+ standard library only for core tooling.
- Plain Markdown remains the source of truth.
- Installers must preserve existing agent instructions and edit only their managed block.
- Windows, Linux, and macOS behavior must remain covered by CI.
- New integrations need a documented global instruction path and reversible installation.

## Commit messages

Use short imperative messages such as:

- `docs: clarify migration boundary`
- `feat: add reversible agent bridge`
- `fix: preserve newline on uninstall`
- `test: cover existing instruction backup`
