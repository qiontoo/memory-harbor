# Upstream Synthesis

Memory Harbor studies established memory systems, then adapts only the parts that preserve a local Markdown source of truth, review-first authority, deterministic fallback behavior, and low operational cost. The implementation is an independent clean-room synthesis; no upstream source code is vendored.

## Adopted design principles

| Upstream | Principle retained | Memory Harbor adaptation |
| --- | --- | --- |
| [Hindsight](https://github.com/vectorize-io/hindsight) | Multi-strategy retrieval, Reciprocal Rank Fusion, provenance, token-bounded context | Field, BM25, wikilink-graph, and temporal rankings are fused with explainable weighted RRF; results obey a context budget |
| [Graphiti](https://github.com/getzep/graphiti) | Separate ingestion time from fact-valid time; preserve supersession and source lineage | `recorded_at`, `observed_at`, `valid_from`, `valid_to`, `supersedes`, `source`, and `confidence` remain visible in Markdown frontmatter |
| [OpenViking](https://github.com/volcengine/OpenViking) | Progressive L0/L1/L2 context and crash-aware writes | `--context-level 0/1/2`, token-bounded recall, atomic candidate writes, and staged-tree verification without adopting its service stack |
| [Mem0](https://github.com/mem0ai/mem0) | Explicit add/update/delete/no-op memory decisions | Review candidates carry stable IDs, subjects, validity, and supersession instead of silently overwriting authority |
| [Basic Memory](https://github.com/basicmachines-co/basic-memory) | Human-readable files as truth with a materialized search layer and consistency checks | Markdown remains authoritative; portable BM25 is rebuilt from files on demand and `doctor` checks governance debt |
| [MemOS](https://github.com/MemTensor/MemOS) | Feedback, deduplication, consolidation, and offline reflection | `doctor` detects probable duplicates, unresolved current conflicts, and review debt; write-back remains review-first |

## Deliberately not absorbed

- Mandatory hosted services, API keys, telemetry, or background upload.
- A graph database, vector service, Redis, Postgres, or container stack as a core requirement.
- LLM-generated facts becoming authoritative without inbox review.
- Multi-tenant enterprise control planes in the portable personal/small-team core.
- AGPL implementation code from OpenViking or Basic Memory. Their product ideas were studied, but their code was not copied into this MIT repository.
- Raw-score merging across incompatible retrieval methods. Rank fusion is used because BM25, field, graph, and time scores have different scales.

## Research baseline

The synthesis was reviewed against these upstream commits on 2026-07-15:

| Project | Commit | License at review time |
| --- | --- | --- |
| Hindsight | `25df91c` | MIT |
| Graphiti | `526dcad` | Apache-2.0 |
| OpenViking | `1c46d44` | AGPL-3.0 |
| Mem0 | `ccbe586` | Apache-2.0 |
| Basic Memory | `f5c3c6c` | AGPL-3.0 |
| MemOS | `13fbd43` | Apache-2.0 |

Upstream projects evolve independently. This document records design provenance, not compatibility or endorsement.
