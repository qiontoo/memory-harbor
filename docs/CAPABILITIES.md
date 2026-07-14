# Capability Matrix

Memory Harbor is a local-first agent memory control plane with an executable core. The table distinguishes implemented behavior from optional extensions and deliberate non-goals.

| Capability | Status | Evidence |
| --- | --- | --- |
| Progressive startup context | Implemented | `AGENTS.md`, `MOC.md`, `agent/active-context.md` |
| Deterministic task recall | Implemented | `recall_memory`, `recall` CLI, recall tests |
| Reproducible retrieval regression | Implemented | `evaluate` CLI and `evals/retrieval-cases.json` |
| Reviewable session capture | Implemented | `capture_memory`, `capture` CLI, `agent/inbox/` |
| Draft/current/history separation | Implemented | default recall exclusions and `--include-history` |
| Sensitive snippet suppression | Implemented | recall result policy and tests |
| Secret rejection at capture | Implemented | `SECRET_PATTERNS`, capture tests |
| Cross-agent bootstrap | Implemented | reversible managed blocks for four agent families |
| Atomic local writes | Implemented | `write_utf8_atomic` |
| Public-template verification | Implemented | `verify --profile public` |
| Customized private-vault verification | Implemented | `verify --profile private` |
| Frontmatter, wikilink, UTF-8, denied-path checks | Implemented | verifier and tests |
| Explicit verified Git synchronization | Implemented | `sync`, `sync.ps1`, `sync.sh` |
| Windows, Linux, macOS CI | Implemented | `.github/workflows/quality.yml` |
| Obsidian UI | Optional | Markdown vault works without Obsidian |
| Embeddings or vector database | Optional extension | not required for the deterministic core |
| Hosted account or telemetry | Not required | no runtime service or third-party package |
| Hidden background upload | Deliberately absent | synchronization is explicit and reviewable |

## Architectural distinction

Many memory projects optimize only storage or only retrieval. Memory Harbor treats the full control loop as one auditable system:

```text
session signal -> secret scan -> candidate inbox -> human/agent review
       -> durable memory lanes -> deterministic recall -> task context
       -> verification -> explicit versioned synchronization
```

The absence of a mandatory vector service is not the absence of retrieval. The absence of a hidden collector is not the absence of capture. Both functions are implemented as inspectable, composable commands that agents, hooks, schedulers, or humans can invoke.

## Claims policy

Evaluate the project by executable behavior, tests, safety boundaries, portability, and failure handling. Marketing superlatives are intentionally avoided; every capability claim above names its evidence surface.
