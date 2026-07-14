<p align="center">
  <img src="assets/banner.svg" alt="Memory Harbor: local-first continuity for coding agents" width="100%">
</p>

<p align="center">
  <a href="https://github.com/qiontoo/memory-harbor/actions/workflows/quality.yml"><img alt="Quality" src="https://github.com/qiontoo/memory-harbor/actions/workflows/quality.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-0f766e.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-2563eb.svg"></a>
  <a href="https://agents.md/"><img alt="AGENTS.md" src="https://img.shields.io/badge/AGENTS.md-compatible-f59e0b.svg"></a>
</p>

<p align="center">
  <strong>A local-first, auditable Markdown memory vault for coding agents.</strong><br>
  Keep decisions, current context, runbooks, and lessons useful across sessions without adding a database or sending your notes to another service.
</p>

<p align="center"><a href="docs/README.zh-CN.md">简体中文</a> · <a href="docs/INSTALLATION.md">Installation</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="docs/SECURITY-MODEL.md">Security model</a></p>

## Give this to your agent

Copy the prompt below into Codex, Claude Code, Gemini CLI, OpenCode, or another coding agent with shell and file access. It performs a reviewable installation and preserves existing global instructions.

```text
Install Memory Harbor from https://github.com/qiontoo/memory-harbor on this machine.

You are authorized to create the vault under ~/.memory-harbor and to add only Memory Harbor's managed block to supported global agent instruction files. Do not request administrator privileges.

Requirements:
1. Before changing anything, inspect README.md, SECURITY.md, and scripts/memory_harbor.py in the repository.
2. If ~/.memory-harbor does not exist, clone the repository there with `gh repo clone qiontoo/memory-harbor ~/.memory-harbor` when GitHub CLI is available, otherwise use `git clone https://github.com/qiontoo/memory-harbor.git ~/.memory-harbor`.
3. If that path already exists, verify it is the Memory Harbor Git repository. Never delete, replace, reset, or overwrite an unrelated directory or uncommitted work.
4. Select an available Python 3.9+ interpreter and run `python scripts/memory_harbor.py verify` from the vault.
5. Preview the bridge installation with `python scripts/memory_harbor.py install --agent all --dry-run`, then install it with `python scripts/memory_harbor.py install --agent all`.
6. Preserve all existing content in AGENTS.md, CLAUDE.md, and GEMINI.md files. The installer may edit only the block between `memory-harbor:start` and `memory-harbor:end`, and must create backups before changing existing files.
7. Run verification again. Do not import chat logs, credentials, tokens, cookies, raw account exports, .env files, or private keys into the vault.
8. Report the vault path, instruction files changed, backups created, verification result, and the exact command for future updates. If a prerequisite is missing or a path is ambiguous, stop before mutation and explain the evidence.
```

The prompt intentionally asks the agent to inspect the installer before running it. Memory Harbor does not recommend opaque `curl | sh` installation.

## What you get

| Capability | Included |
| --- | --- |
| Small startup context | `AGENTS.md -> MOC.md -> agent/active-context.md` |
| Durable memory lanes | decisions, progress, mistakes, open loops, projects, people, and runbooks |
| Cross-agent bridge | Codex, Claude Code, Gemini CLI, and OpenCode |
| Safe updates | Managed blocks, timestamped backups, idempotent install and uninstall |
| Deterministic quality | Frontmatter, wikilink, secret-pattern, denied-path, and size checks |
| Portable source of truth | Plain Markdown and optional Obsidian, with no runtime database |
| CI | Windows, Linux, and macOS verification with no third-party Python packages |

## Manual quick start

```bash
git clone https://github.com/qiontoo/memory-harbor.git ~/.memory-harbor
cd ~/.memory-harbor

python scripts/memory_harbor.py verify
python scripts/memory_harbor.py install --agent all --dry-run
python scripts/memory_harbor.py install --agent all
```

Windows users can use the wrapper:

```powershell
.\install.ps1 -Agent all -DryRun
.\install.ps1 -Agent all
```

macOS and Linux users can use:

```bash
./install.sh --agent all --dry-run
./install.sh --agent all
```

## Keep it current

Memory Harbor never pushes in the background. After editing your vault, run an explicit verified sync:

```bash
./sync.sh "docs: update project memory"
```

On Windows:

```powershell
.\sync.ps1 -Message "docs: update project memory"
```

The sync helper verifies the public-safety boundary, rebases from `origin/main`, reviews the staged tree for whitespace errors, creates a commit, and pushes. Use `--no-push` or `-NoPush` when you only want the local commit.

To receive upstream template improvements without replacing your notes, review and merge the upstream diff in Git, then refresh the managed pointers:

```bash
git pull --ff-only
python scripts/memory_harbor.py verify
python scripts/memory_harbor.py install --agent all
```

Keep personal vaults in private repositories. The public Memory Harbor repository contains only the reusable template and synthetic examples.

## How it works

```mermaid
flowchart LR
    A["Global agent instruction"] --> B["Memory Harbor AGENTS.md"]
    B --> C["MOC.md"]
    C --> D["active-context.md"]
    C --> E["Task-relevant notes"]
    E --> F["Decisions, runbooks, projects, people"]
    G["Human edits in Markdown or Obsidian"] --> C
    H["verify + Git history"] --> C
```

Agents load a deliberately small startup chain, then retrieve only the pages relevant to the current task. Historical receipts, raw evidence, and inactive material stay outside the default context.

## Supported bridges

| Agent | Managed global instruction file |
| --- | --- |
| Codex | `~/.codex/AGENTS.md` |
| Claude Code | `~/.claude/CLAUDE.md` |
| Gemini CLI | `~/.gemini/GEMINI.md` |
| OpenCode | `~/.config/opencode/AGENTS.md` |

Codex's global `AGENTS.md` location follows the official discovery rules: `CODEX_HOME` when set, otherwise `~/.codex`. See [Installation](docs/INSTALLATION.md) for overrides and uninstall behavior.

## Customize safely

1. Replace the synthetic facts in `agent/active-context.md`, `people/`, and `projects/`.
2. Keep credentials and raw exports outside Git. Store only the safe location and live verification command when needed.
3. Keep current facts in active context, completed work in progress, durable choices in decisions, and reusable procedures in notes.
4. Run `python scripts/memory_harbor.py verify` before every push.

Read [Customization](docs/CUSTOMIZATION.md) before importing an existing knowledge base.

## Design references

Memory Harbor builds on useful ideas from:

- [AGENTS.md](https://github.com/agentsmd/agents.md): a predictable instruction file for coding agents.
- [Agent Skills](https://github.com/agentskills/agentskills): portable, inspectable agent workflows.
- [cursor-memory-bank](https://github.com/vanzan01/cursor-memory-bank): a small current-context layer and explicit memory lifecycle.
- [agent-memory-framework](https://github.com/polyarslan/agent-memory-framework): framework-independent Markdown memory and lintable structure.
- [multibrain-setup](https://github.com/seiz888/multibrain-setup): cross-agent bootstrap scripts and paste-ready triggers.

Memory Harbor keeps the portable Markdown and progressive-loading ideas, while avoiding an MCP server, vector database, hidden capture process, and automatic publication of private notes.

## License

[MIT](LICENSE). Your vault content remains yours.
