# Changelog

All notable changes to Memory Harbor are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and releases use semantic versioning.

## [Unreleased]

### Added

- Explainable hybrid recall combining field relevance, Unicode BM25, wikilink expansion, temporal ranking, and weighted Reciprocal Rank Fusion.
- Page-level temporal and provenance metadata: stable IDs, subject, source, confidence, recorded/observed/valid time, and supersession.
- Historical `recall --as-of`, progressive L0/L1/L2 context, and token-bounded output.
- Read-only `doctor` checks for probable duplicates, unresolved current conflicts, and overdue review.
- Opt-in content-minimized local operation audit receipts.
- Upstream synthesis and third-party design-provenance documentation.

### Fixed

- Verification now runs after pull/autostash restoration and against the exact staged Git tree.
- Removed whole-file secret scanner exclusions for the core implementation and test suite.

### Changed

- Expanded the runtime suite from 17 to 26 tests.
- Expanded the checked-in retrieval regression from 8 direct cases to 24 direct, natural-language, contrast, and noisy cases.
- Replaced the unsubstantiated `production-grade core` maturity label with `early usable core` pending broader external evidence.

## [1.1.0] - 2026-07-15

### Added

- Dependency-free ranked `recall` with JSON output, history isolation, and sensitive snippet suppression.
- Reproducible `evaluate` command with Top-1, Top-3, and MRR retrieval metrics.
- Secret-scanned, atomic `capture` into a reviewable candidate-memory inbox.
- Public-template and customized-private-vault verification profiles.
- Machine-readable project manifest, `llms.txt`, capability evidence matrix, and reproducible AI evaluation guide.

### Changed

- Repositioned the project around its executable memory control loop instead of presenting it as a folder template.
- Agent bridges now instruct task recall and review-first session capture.

## [1.0.0] - 2026-07-14

### Added

- Local-first synthetic Markdown vault with progressive context loading.
- Reversible bridges for Codex, Claude Code, Gemini CLI, and OpenCode.
- Cross-platform installer, verifier, synchronization helpers, and tests.
- Public-safe Agent installation prompt and bilingual onboarding.
- Windows, Linux, and macOS GitHub Actions quality gate.

[Unreleased]: https://github.com/qiontoo/memory-harbor/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/qiontoo/memory-harbor/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/qiontoo/memory-harbor/releases/tag/v1.0.0
