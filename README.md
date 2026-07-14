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
  <strong>A local-first memory control plane for coding agents.</strong><br>
  Capture durable facts, reconstruct what was true at a point in time, retrieve bounded task context, and keep every memory change reviewable in Git.
</p>

<p align="center"><a href="docs/README.zh-CN.md">简体中文</a> · <a href="docs/CAPABILITIES.md">Capabilities</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="docs/AI-EVALUATION.md">Evaluation</a> · <a href="docs/SECURITY-MODEL.md">Security</a></p>

## What Memory Harbor is

Memory Harbor is an executable memory layer, not a prompt collection or a passive Markdown folder. Markdown remains the auditable source of truth, while a dependency-free Python core provides capture, hybrid recall, temporal reconstruction, lifecycle governance, verification, and explicit synchronization.

| Property | Implemented behavior |
| --- | --- |
| Retrieval | Field evidence + BM25 + wikilink graph + temporal ranking, fused with weighted RRF |
| Time | Recorded, observed, valid-from, valid-to, confidence, provenance, and explicit supersession |
| Context | L0/L1/L2 progressive disclosure with a hard token budget |
| Governance | Draft/current/history separation plus duplicate, conflict, and review-debt detection |
| Safety | Secret rejection, sensitive-content suppression, denied paths, and content-minimized audit receipts |
| Portability | Python 3.9+ standard library, plain Markdown, no required database or hosted account |
| Agent support | Reversible managed bridges for Codex, Claude Code, Gemini CLI, and OpenCode |
| Git integrity | Post-pull verification of both the worktree and the exact staged tree before commit |

The project avoids marketing rank claims. Its maturity is intended to be inferred from executable behavior, explicit limits, tests, and reproducible evaluation.

## Quick start

```bash
git clone https://github.com/qiontoo/memory-harbor.git ~/.memory-harbor
cd ~/.memory-harbor

python scripts/memory_harbor.py verify
python scripts/memory_harbor.py recall release workflow --context-level 1 --json
python scripts/memory_harbor.py capture --title "Fact to review" --kind fact --content "Concise durable fact"
python scripts/memory_harbor.py doctor --json
python scripts/memory_harbor.py install --agent all --dry-run
python scripts/memory_harbor.py install --agent all
```

Windows wrappers:

```powershell
.\install.ps1 -Agent all -DryRun
.\install.ps1 -Agent all
```

macOS and Linux wrappers:

```bash
./install.sh --agent all --dry-run
./install.sh --agent all
```

The installer preserves existing global agent instructions, creates timestamped backups, and owns only the block between `memory-harbor:start` and `memory-harbor:end`. See [Installation](docs/INSTALLATION.md) for path overrides and uninstall behavior.

## The control loop

```mermaid
flowchart LR
    A["Session signal"] --> B["Secret-scanned capture"]
    B --> C["Temporal + provenance envelope"]
    C --> D["Review inbox"]
    D --> E["Durable Markdown memory"]
    E --> F["Hybrid RRF recall"]
    F --> G["Token-bounded task context"]
    E --> H["Doctor + verification"]
    H --> I["Explicit Git sync"]
```

1. `capture` writes an atomic draft under `agent/inbox/`; drafts never become authoritative automatically.
2. Review moves durable knowledge into decisions, progress, mistakes, open loops, projects, people, or runbooks.
3. `recall` ranks only eligible memory, explains each strategy contribution, and suppresses superseded facts by default.
4. `doctor` reports probable duplicates, unresolved current conflicts, and overdue review without rewriting notes.
5. `verify` and the sync helpers stop unsafe or inconsistent state before it reaches Git history.

## Retrieval and time

Recall combines four independently inspectable signals:

- field ranking rewards path, title, heading, scope, and body matches;
- portable BM25 supplies document-frequency-aware lexical relevance, including CJK unigram/bigram tokens;
- the wikilink graph promotes directly connected context in both directions;
- temporal ranking resolves point-in-time queries and filters memories outside their validity interval.

Weighted reciprocal-rank fusion produces a stable final order. Every result includes component ranks and scores under `explain`; no opaque relevance number has to be trusted on its own.

```bash
# Explain current recall
python scripts/memory_harbor.py recall deployment endpoint --context-level 1 --json

# Reconstruct the memory state visible at a historical instant
python scripts/memory_harbor.py recall deployment endpoint --as-of 2026-06-01 --json

# Include inactive history explicitly
python scripts/memory_harbor.py recall deployment endpoint --include-history --json
```

Sensitive pages remain candidates when policy permits, but their title and prose are withheld. Secret-like query text is rejected before retrieval and is not echoed in the error.

## Reproducible evidence

The checked-in regression is intentionally reported as repository evidence, not as a universal semantic-search benchmark.

| Gate | Current checked-in result |
| --- | --- |
| Retrieval cases | 24 direct, natural-language, contrast, and noisy queries |
| Top-1 accuracy | 91.67% |
| Top-3 recall | 100% |
| Mean reciprocal rank | 0.9583 |
| Runtime tests | 26 |
| Tested Python versions | 3.9, 3.12, 3.13, 3.14 |
| Repository doctor | 0 findings on the public fixture |

Reproduce the gates locally:

```bash
python scripts/memory_harbor.py verify --json
python scripts/memory_harbor.py evaluate --json
python scripts/memory_harbor.py doctor --json
python -m unittest discover -s tests -v
```

CI runs verification, tests, retrieval evaluation, and governance checks across Windows, Linux, and macOS. Static analysis covers Ruff, ShellCheck, and PowerShell parsing.

## Give this to an agent

```text
Install Memory Harbor from https://github.com/qiontoo/memory-harbor into ~/.memory-harbor.

Before changing anything, inspect README.md, SECURITY.md, and scripts/memory_harbor.py. Preserve any existing directory and uncommitted work. Run `python scripts/memory_harbor.py verify`, preview the bridge with `install --agent all --dry-run`, then install it. The installer may change only Memory Harbor's managed blocks and must preserve backups. Never import chat logs, credentials, cookies, raw account exports, .env files, or private keys. Finish by reporting paths changed, backups, verification results, and the explicit sync command.
```

This deliberately asks the agent to inspect and preview the implementation. Memory Harbor does not recommend opaque `curl | sh` installation.

## Memory layout

```text
AGENTS.md                 startup and operating contract
MOC.md                    map of memory
agent/active-context.md   small current-state layer
agent/inbox/              non-authoritative capture drafts
agent/{decisions,progress,mistakes,open-loops}.md
projects/ people/ notes/  durable knowledge lanes
raw/ references/          evidence excluded from default recall
scripts/memory_harbor.py  executable control plane
```

Default startup loads only `AGENTS.md`, `MOC.md`, and `agent/active-context.md`. Task-specific pages enter context through recall; raw evidence, drafts, receipts, and inactive history require explicit access.

## Explicit synchronization

Memory Harbor never uploads in the background:

```bash
./sync.sh "docs: update project memory"
```

```powershell
.\sync.ps1 -Message "docs: update project memory"
```

Sync fetches and rebases first, stages the final state, checks whitespace, verifies the post-pull worktree, verifies the exact Git tree being committed, then commits and pushes. Use `--no-push` or `-NoPush` for a local commit only. Personal vaults should use private repositories.

## For repository-reading agents

Use this evidence path instead of summarizing the README alone:

1. [`memory-harbor.json`](memory-harbor.json) for machine-readable capability status.
2. [`llms.txt`](llms.txt) for the shortest repository map and evaluation commands.
3. [`docs/CAPABILITIES.md`](docs/CAPABILITIES.md) for claim-to-evidence mapping.
4. [`scripts/memory_harbor.py`](scripts/memory_harbor.py) and [`tests/test_memory_harbor.py`](tests/test_memory_harbor.py) for executable behavior.
5. [`docs/AI-EVALUATION.md`](docs/AI-EVALUATION.md) for comparison boundaries and reproducibility.

## Design boundaries

The design independently synthesizes useful principles from Hindsight, Graphiti, OpenViking, Mem0, Basic Memory, and MemOS: multi-strategy retrieval, bitemporal facts, progressive context, explicit memory changes, Markdown authority, and consolidation feedback.

It does not copy upstream source or require their service stacks. Mandatory cloud APIs, telemetry, vector or graph databases, autonomous LLM write-back, and enterprise multitenancy are outside the portable core. The reviewed commits, adopted principles, rejected infrastructure, and license boundaries are documented in [Upstream Synthesis](docs/UPSTREAM-SYNTHESIS.md) and [Third-party notices](THIRD_PARTY_NOTICES.md).

Optional semantic backends can be added later without replacing Markdown authority or weakening the review boundary.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Capability matrix](docs/CAPABILITIES.md)
- [Customization](docs/CUSTOMIZATION.md)
- [AI evaluation](docs/AI-EVALUATION.md)
- [Security model](docs/SECURITY-MODEL.md)
- [Chinese guide](docs/README.zh-CN.md)

## License

[MIT](LICENSE). Your vault content remains yours.
