# Capability Matrix

Memory Harbor is a local-first agent memory control plane with an executable core. The table distinguishes implemented behavior from optional extensions and deliberate non-goals.

| Capability | Status | Evidence |
| --- | --- | --- |
| Progressive startup context | Implemented | `AGENTS.md`, `MOC.md`, `agent/active-context.md` |
| Explainable hybrid task recall | Implemented | field + BM25 + wikilink graph + temporal rankings, weighted RRF, per-result `explain` |
| Temporal snapshots and supersession | Implemented | `recorded_at`, `observed_at`, `valid_from`, `valid_to`, `supersedes`, `recall --as-of` |
| Progressive context delivery | Implemented | `--context-level 0/1/2`, `--max-tokens`, sensitive-content suppression |
| Reproducible retrieval regression | Implemented | `evaluate` CLI and `evals/retrieval-cases.json` |
| Reviewable session capture | Implemented | `capture_memory`, `capture` CLI, `agent/inbox/` |
| Provenance and confidence | Implemented | stable `memory_id`, `source`, `subject`, `confidence`, observation and validity fields |
| Draft/current/history separation | Implemented | default recall exclusions and `--include-history` |
| Sensitive snippet suppression | Implemented | recall result policy and tests |
| Secret rejection at capture | Implemented | `SECRET_PATTERNS`, capture tests |
| Cross-agent bootstrap | Implemented | reversible managed blocks for four agent families |
| Atomic local writes | Implemented | `write_utf8_atomic` |
| Public-template verification | Implemented | `verify --profile public` |
| Customized private-vault verification | Implemented | `verify --profile private` |
| Frontmatter, wikilink, UTF-8, denied-path checks | Implemented | verifier and tests |
| Explicit verified Git synchronization | Implemented | `sync`, `sync.ps1`, `sync.sh` |
| Post-pull staged-tree verification | Implemented | `verify_staged_tree` verifies the exact Git tree before commit |
| Governance doctor | Implemented | duplicate, unresolved-current-conflict, and review-due checks |
| Content-minimized operation audit | Implemented, opt-in | local ignored JSONL with query/source hashes and result paths |
| Windows, Linux, macOS CI | Implemented | `.github/workflows/quality.yml` |
| Obsidian UI | Optional | Markdown vault works without Obsidian |
| Embeddings or vector database | Optional extension | not required for the deterministic core |
| Hosted account or telemetry | Not required | no runtime service or third-party package |
| Hidden background upload | Deliberately absent | synchronization is explicit and reviewable |

## Architectural distinction

Many memory projects optimize only storage or only retrieval. Memory Harbor treats the full control loop as one auditable system:

```text
session signal -> secret scan -> candidate inbox -> human/agent review
       -> temporal/provenance envelope -> durable memory lanes
       -> hybrid rank fusion -> progressive task context
       -> doctor -> post-pull staged verification -> explicit synchronization
```

The absence of a mandatory vector service is not the absence of retrieval. The portable core combines lexical field evidence, BM25, the vault's wikilink graph, and temporal signals. Optional semantic or service backends may be added later without replacing Markdown authority.

## Claims policy

Evaluate the project by executable behavior, tests, safety boundaries, portability, and failure handling. Marketing superlatives are intentionally avoided; every capability claim above names its evidence surface.
