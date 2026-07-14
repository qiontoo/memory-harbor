# Installation

## Requirements

- Git
- Python 3.9 or newer
- One or more supported coding agents

No Python packages, daemon, database, API key, or administrator privilege is required.

## Agent-assisted installation

The safest fast path is the paste-ready prompt in the main [README](../README.md). It tells the agent to inspect the repository, preserve existing files, preview changes, and report evidence.

## Manual installation

```bash
git clone https://github.com/qiontoo/memory-harbor.git ~/.memory-harbor
cd ~/.memory-harbor
python scripts/memory_harbor.py verify
python scripts/memory_harbor.py install --agent all --dry-run
python scripts/memory_harbor.py install --agent all
```

Install selected bridges:

```bash
python scripts/memory_harbor.py install --agent codex claude
```

Supported values are `all`, `codex`, `claude`, `gemini`, and `opencode`.

## Managed paths

| Agent | Default path |
| --- | --- |
| Codex | `~/.codex/AGENTS.md` |
| Claude Code | `~/.claude/CLAUDE.md` |
| Gemini CLI | `~/.gemini/GEMINI.md` |
| OpenCode | `~/.config/opencode/AGENTS.md` |

When `CODEX_HOME` is set, the Codex bridge is installed under that directory. This matches Codex's official global instruction discovery behavior.

Use `--home <path>` only for an isolated profile, test fixture, or managed workstation layout. It changes the base directory for every bridge except an explicit `CODEX_HOME`.

## Backups and idempotency

If a target file already exists, installation writes a sibling backup such as:

```text
AGENTS.md.memory-harbor.bak-20260714-153000
```

The installer then adds or replaces only the managed block. Running the same installation again makes no change when the block is current.

## Uninstall

Preview and remove all managed blocks:

```bash
python scripts/memory_harbor.py uninstall --agent all --dry-run
python scripts/memory_harbor.py uninstall --agent all
```

Uninstall does not delete the vault, user-authored instructions, or backups. If a file contains only the managed block, it is left as an empty file rather than deleted unexpectedly.

## Update

```bash
cd ~/.memory-harbor
git pull --ff-only
python scripts/memory_harbor.py verify
python scripts/memory_harbor.py install --agent all
```

Re-running install refreshes the pointer if the vault path or managed block format changes.

## Verify agent discovery

- Codex: start a new session and ask it to list active instruction sources.
- Claude Code: start a new session and ask it to identify its global memory pointer.
- Gemini CLI: use its memory inspection command or start a new session.
- OpenCode: start a new session and ask it to summarize its global instructions.

Agents generally load global instruction files at session start. Restart the agent after installation.
