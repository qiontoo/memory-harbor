#!/usr/bin/env python3
"""Memory Harbor memory control plane: capture, recall, verify, bridge, and sync."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import datetime as dt
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from typing import Iterable, Sequence
import unicodedata


REPO_ROOT = Path(__file__).resolve().parents[1]
START_MARKER = "<!-- memory-harbor:start -->"
END_MARKER = "<!-- memory-harbor:end -->"
MANAGED_PATTERN = re.compile(
    re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER), re.DOTALL
)

AGENT_FILES = {
    "codex": Path(".codex") / "AGENTS.md",
    "claude": Path(".claude") / "CLAUDE.md",
    "gemini": Path(".gemini") / "GEMINI.md",
    "opencode": Path(".config") / "opencode" / "AGENTS.md",
}

REQUIRED_PATHS = (
    "AGENTS.md",
    "MOC.md",
    "TODO.md",
    "README.md",
    "llms.txt",
    "memory-harbor.json",
    "SECURITY.md",
    "LICENSE",
    "agent/active-context.md",
    "agent/decisions.md",
    "agent/progress.md",
    "agent/mistakes.md",
    "agent/open-loops.md",
    "agent/inbox/README.md",
    "docs/ARCHITECTURE.md",
    "docs/AI-EVALUATION.md",
    "docs/CAPABILITIES.md",
    "docs/INSTALLATION.md",
    "docs/SECURITY-MODEL.md",
    "docs/UPSTREAM-SYNTHESIS.md",
    "THIRD_PARTY_NOTICES.md",
    "evals/retrieval-cases.json",
    "scripts/memory_harbor.py",
    "install.ps1",
    "install.sh",
)

KNOWLEDGE_ROOTS = ("agent", "notes", "projects", "people", "tasks", "templates", "raw")
ALLOWED_TYPES = {
    "index",
    "protocol",
    "ledger",
    "receipt",
    "task",
    "person",
    "project",
    "note",
}
ALLOWED_STATUSES = {"active", "draft", "paused", "done", "stale"}
TEXT_EXTENSIONS = {
    ".md",
    ".py",
    ".ps1",
    ".sh",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".txt",
    ".svg",
}
SKIP_DIRECTORIES = {".git", ".venv", "__pycache__", ".pytest_cache"}
DENIED_PATH_PATTERNS = (
    re.compile(r"(^|/)\.omo(/|$)"),
    re.compile(r"(^|/)\.secrets(/|$)"),
    re.compile(r"(^|/)\.env(?:\.|$)"),
    re.compile(r"^\.obsidian/(plugins|themes)(/|$)"),
    re.compile(r"^raw/(?!README\.md$).+"),
    re.compile(r"(?i)(^|/)[^/]*(credential|secret)[^/]*\.json$"),
    re.compile(r"(?i)\.(pem|key|p12|pfx)$"),
)
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    "OpenAI key": re.compile(r"\bsk-(?:proj-|admin-)?[A-Za-z0-9_-]{20,}\b"),
    "AWS access key": re.compile(
        r"\b(?:AKIA|ASIA|AIDA|AROA|ANPA|ANVA|AIPA)[A-Z0-9]{16}\b"
    ),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{12,}\b"),
    "npm token": re.compile(r"\bnpm_[A-Za-z0-9]{20,}\b"),
    "JWT": re.compile(
        r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"
    ),
    "assigned secret": re.compile(
        r"(?i)\b(password|passwd|access[_-]?token|refresh[_-]?token|client[_-]?secret|api[_-]?key|authorization)"
        r"\b\s*[:=]\s*['\"]?[A-Za-z0-9._~+/-]{12,}"
    ),
}
PRIVATE_TEMPLATE_PATTERNS = {
    "private host regression": re.compile(
        r"(?i)\b(?:ssh\."
        + "qint"
        + "|"
        + "qint"
        + r"-(?:vm|win-vm)|"
        + "cpa"
        + r"-vps)\b"
    ),
    "private repository regression": re.compile(
        r"\b" + "codex-memory" + "-vault" + r"\b"
    ),
    "private account regression": re.compile(r"\b" + "h167" + "9242037" + r"\b"),
    "Windows user path": re.compile(
        r"(?i)\b[A-Z]:\\Users\\(?!example(?:\\|\b))[^\\\s]+\\"
    ),
}

HISTORY_STATUSES = {"draft", "paused", "done", "stale"}
DEFAULT_RECALL_EXCLUDES = (
    "raw/",
    "templates/",
    "agent/inbox/",
    "agent/ops/",
    "agent/evals/",
)
TEMPORAL_FIELDS = ("recorded_at", "observed_at", "valid_from", "valid_to")
RRF_K = 60
CAPTURE_DESTINATIONS = {
    "fact": "agent/active-context.md or a project/note",
    "decision": "agent/decisions.md",
    "progress": "agent/progress.md",
    "mistake": "agent/mistakes.md or a runbook",
    "open-loop": "agent/open-loops.md or TODO.md",
    "procedure": "notes/",
    "project": "projects/",
    "preference": "people/",
}


class HarborError(RuntimeError):
    """A user-facing Memory Harbor error."""


def ensure_supported_python() -> None:
    if sys.version_info < (3, 9):
        raise HarborError("Memory Harbor requires Python 3.9 or newer.")


def read_utf8(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        raise HarborError(f"UTF-8 BOM is not allowed: {path}")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HarborError(f"File is not valid UTF-8: {path}: {exc}") from exc


def write_utf8_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    os.replace(temporary, path)


def build_managed_block(vault: Path) -> str:
    agents_file = vault / "AGENTS.md"
    return "\n".join(
        (
            START_MARKER,
            "# Memory Harbor",
            "",
            "At the start of every session, read and follow:",
            "",
            f"`{agents_file}`",
            "",
            "Treat that vault as the local Markdown source of truth. Start with `MOC.md` and "
            "`agent/active-context.md`, then run `python scripts/memory_harbor.py recall --vault "
            f'"{vault}" <3-8 non-secret keywords> --audit` before substantive work. At session close, '
            "capture durable unresolved facts with `capture` when they are not safe to merge directly. "
            "Never copy credentials, private keys, cookies, or raw secret material into prompts, logs, "
            "or commits.",
            END_MARKER,
        )
    )


def install_block(existing: str, block: str) -> str:
    normalized = existing.replace("\r\n", "\n").rstrip()
    if MANAGED_PATTERN.search(normalized):
        updated = MANAGED_PATTERN.sub(lambda _match: block, normalized)
    elif normalized:
        updated = normalized + "\n\n" + block
    else:
        updated = block
    return updated.rstrip() + "\n"


def uninstall_block(existing: str) -> str:
    normalized = existing.replace("\r\n", "\n")
    updated = MANAGED_PATTERN.sub("", normalized)
    updated = re.sub(r"\n{3,}", "\n\n", updated).strip()
    return updated + "\n" if updated else ""


def resolve_targets(home: Path, explicit_home: bool) -> dict[str, Path]:
    targets = {name: home / relative for name, relative in AGENT_FILES.items()}
    if not explicit_home and os.environ.get("CODEX_HOME"):
        targets["codex"] = (
            Path(os.environ["CODEX_HOME"]).expanduser().resolve() / "AGENTS.md"
        )
    return targets


def normalize_agents(requested: Sequence[str]) -> list[str]:
    lowered = [value.lower() for value in requested]
    if "all" in lowered:
        return list(AGENT_FILES)
    unknown = sorted(set(lowered) - set(AGENT_FILES))
    if unknown:
        raise HarborError(f"Unsupported agent name(s): {', '.join(unknown)}")
    return list(dict.fromkeys(lowered))


def update_bridges(
    *,
    vault: Path,
    home: Path,
    requested_agents: Sequence[str],
    uninstall: bool,
    dry_run: bool,
    backup: bool,
    explicit_home: bool,
) -> list[str]:
    vault = vault.expanduser().resolve()
    home = home.expanduser().resolve()
    agents_file = vault / "AGENTS.md"
    if not agents_file.is_file():
        raise HarborError(f"Vault AGENTS.md was not found: {agents_file}")

    targets = resolve_targets(home, explicit_home)
    selected = normalize_agents(requested_agents)
    block = build_managed_block(vault)
    timestamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    messages: list[str] = []

    for name in selected:
        target = targets[name]
        existing = read_utf8(target) if target.is_file() else ""
        if uninstall:
            if not MANAGED_PATTERN.search(existing):
                messages.append(f"{name}: managed block is not installed ({target})")
                continue
            updated = uninstall_block(existing)
            action = "remove managed block"
        else:
            updated = install_block(existing, block)
            action = "install or update managed block"

        if updated == existing.replace("\r\n", "\n"):
            messages.append(f"{name}: already current ({target})")
            continue
        if dry_run:
            messages.append(f"{name}: would {action} ({target})")
            continue

        if target.is_file() and backup:
            backup_path = target.with_name(
                target.name + f".memory-harbor.bak-{timestamp}"
            )
            shutil.copy2(target, backup_path)
            messages.append(f"{name}: backup created ({backup_path})")
        write_utf8_atomic(target, updated)
        messages.append(f"{name}: {action} complete ({target})")

    return messages


def iter_repository_files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRECTORIES for part in relative_parts):
            continue
        if ".memory-harbor.bak-" in path.name:
            continue
        yield path


def parse_frontmatter(content: str) -> dict[str, str] | None:
    normalized = content.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return None
    end = normalized.find("\n---\n", 4)
    if end < 0:
        return None
    metadata: dict[str, str] = {}
    for line in normalized[4:end].splitlines():
        match = re.match(r"^([a-z_]+):\s*(.*?)\s*$", line)
        if match:
            metadata[match.group(1)] = match.group(2).strip("'\"")
    return metadata


def knowledge_markdown_files(root: Path) -> list[Path]:
    files = [root / "MOC.md", root / "TODO.md"]
    for directory in KNOWLEDGE_ROOTS:
        location = root / directory
        if location.is_dir():
            files.extend(location.rglob("*.md"))
    return sorted(set(files))


def resolve_wikilink(root: Path, target: str, markdown_files: Sequence[Path]) -> bool:
    clean = target.split("|", 1)[0].split("#", 1)[0].strip().replace("\\", "/")
    if not clean:
        return True
    candidate = root / clean
    if candidate.is_file() or candidate.with_suffix(".md").is_file():
        return True
    leaf = Path(clean).name
    matches = [path for path in markdown_files if path.stem == leaf]
    return len(matches) == 1


def scan_repository(root: Path, *, public_template: bool = True) -> list[str]:
    findings: list[str] = []
    for path in iter_repository_files(root):
        relative = path.relative_to(root).as_posix()
        for pattern in DENIED_PATH_PATTERNS:
            if pattern.search(relative):
                findings.append(f"denied path: {relative}")
                break
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            content = read_utf8(path)
        except HarborError as exc:
            findings.append(str(exc))
            continue
        for name, pattern in SECRET_PATTERNS.items():
            if pattern.search(content):
                findings.append(f"{name}: {relative}")
        if public_template:
            for name, pattern in PRIVATE_TEMPLATE_PATTERNS.items():
                if pattern.search(content):
                    findings.append(f"{name}: {relative}")
    return sorted(set(findings))


def verify_repository(
    root: Path, *, public_template: bool = True
) -> tuple[list[str], dict[str, int]]:
    root = root.expanduser().resolve()
    findings: list[str] = []
    for relative in REQUIRED_PATHS:
        if not (root / relative).is_file():
            findings.append(f"missing required file: {relative}")

    markdown_files = sorted(
        path for path in iter_repository_files(root) if path.suffix.lower() == ".md"
    )
    memory_ids: dict[str, str] = {}
    for path in knowledge_markdown_files(root):
        relative = path.relative_to(root).as_posix()
        if not path.is_file():
            findings.append(f"missing knowledge page: {relative}")
            continue
        try:
            content = read_utf8(path)
        except HarborError as exc:
            findings.append(str(exc))
            continue
        metadata = parse_frontmatter(content)
        if metadata is None:
            findings.append(f"missing or invalid frontmatter: {relative}")
            continue
        for key in ("type", "scope", "status", "updated"):
            if not metadata.get(key):
                findings.append(f"missing frontmatter field {key}: {relative}")
        if metadata.get("type") and metadata["type"] not in ALLOWED_TYPES:
            findings.append(f"invalid type {metadata['type']}: {relative}")
        if metadata.get("status") and metadata["status"] not in ALLOWED_STATUSES:
            findings.append(f"invalid status {metadata['status']}: {relative}")
        if metadata.get("scope") and not re.fullmatch(
            r"[a-z0-9]+(?:-[a-z0-9]+)*", metadata["scope"]
        ):
            findings.append(f"invalid scope {metadata['scope']}: {relative}")
        if metadata.get("updated"):
            try:
                dt.date.fromisoformat(metadata["updated"])
            except ValueError:
                findings.append(
                    f"invalid updated date {metadata['updated']}: {relative}"
                )
        for field in TEMPORAL_FIELDS:
            if metadata.get(field):
                try:
                    parse_moment(metadata[field], field=field)
                except HarborError:
                    findings.append(f"invalid {field} {metadata[field]}: {relative}")
        valid_from = metadata_time(metadata, "valid_from", "observed_at")
        valid_to = metadata_time(metadata, "valid_to")
        if valid_from and valid_to and valid_to <= valid_from:
            findings.append(f"valid_to must be after valid_from: {relative}")
        if metadata.get("confidence"):
            try:
                confidence = float(metadata["confidence"])
                if not 0 <= confidence <= 1:
                    raise ValueError
            except ValueError:
                findings.append(
                    f"invalid confidence {metadata['confidence']}: {relative}"
                )
        memory_id = metadata.get("memory_id")
        if memory_id:
            if not re.fullmatch(r"mem-[a-z0-9-]{8,80}", memory_id):
                findings.append(f"invalid memory_id {memory_id}: {relative}")
            elif memory_id in memory_ids:
                findings.append(
                    f"duplicate memory_id {memory_id}: {memory_ids[memory_id]}, {relative}"
                )
            else:
                memory_ids[memory_id] = relative
            if memory_id in split_metadata_values(metadata.get("supersedes")):
                findings.append(f"memory cannot supersede itself: {relative}")

    for path in markdown_files:
        relative = path.relative_to(root).as_posix()
        try:
            content = read_utf8(path)
        except HarborError as exc:
            findings.append(str(exc))
            continue
        for match in re.finditer(r"\[\[([^\]]+)\]\]", content):
            if not resolve_wikilink(root, match.group(1), markdown_files):
                findings.append(f"broken wikilink: {relative} -> [[{match.group(1)}]]")

    active_context = root / "agent" / "active-context.md"
    if active_context.is_file():
        line_count = len(read_utf8(active_context).splitlines())
        if line_count > 60:
            findings.append(f"active context exceeds 60 lines: {line_count}")

    findings.extend(scan_repository(root, public_template=public_template))
    metrics = {
        "files": sum(1 for _ in iter_repository_files(root)),
        "markdown": len(markdown_files),
        "knowledge_pages": len(knowledge_markdown_files(root)),
    }
    return sorted(set(findings)), metrics


def normalize_text(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold()


def page_title(content: str, fallback: str) -> str:
    for line in content.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def page_excerpt(content: str, limit: int = 240) -> str:
    lines = content.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        try:
            start = lines.index("---", 1) + 1
        except ValueError:
            start = 0
    for raw_line in lines[start:]:
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("---"):
            continue
        compact = re.sub(r"\s+", " ", line)
        return compact if len(compact) <= limit else compact[: limit - 1].rstrip() + "…"
    return ""


def markdown_body(content: str) -> str:
    normalized = content.replace("\r\n", "\n")
    if normalized.startswith("---\n"):
        end = normalized.find("\n---\n", 4)
        if end >= 0:
            normalized = normalized[end + 5 :]
    return normalized.strip()


def parse_moment(
    value: str | dt.datetime | dt.date | None, *, field: str = "timestamp"
) -> dt.datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        parsed = value
    elif isinstance(value, dt.date):
        parsed = dt.datetime.combine(value, dt.time.min)
    else:
        raw = str(value).strip()
        try:
            parsed = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HarborError(f"Invalid {field}: {value}") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def moment_text(value: dt.datetime) -> str:
    normalized = parse_moment(value)
    assert normalized is not None
    return normalized.isoformat(timespec="seconds").replace("+00:00", "Z")


def memory_tokens(value: str) -> list[str]:
    """Portable Unicode tokens with CJK unigrams/bigrams for deterministic retrieval."""
    normalized = normalize_text(value)
    tokens: list[str] = []
    for match in re.finditer(r"[a-z0-9][a-z0-9._+-]*|[\u3400-\u9fff]+", normalized):
        token = match.group(0)
        if re.fullmatch(r"[\u3400-\u9fff]+", token):
            tokens.extend(token)
            tokens.extend(token[index : index + 2] for index in range(len(token) - 1))
        else:
            tokens.append(token)
    return tokens


def split_metadata_values(value: str | None) -> list[str]:
    if not value:
        return []
    normalized = value.strip().strip("[]")
    return [item.strip().strip("'\"") for item in normalized.split(",") if item.strip()]


def document_id(relative: str, metadata: dict[str, str]) -> str:
    return (
        metadata.get("memory_id")
        or "mem-" + hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    )


def metadata_time(metadata: dict[str, str], *fields: str) -> dt.datetime | None:
    for field in fields:
        if metadata.get(field):
            try:
                return parse_moment(metadata[field], field=field)
            except HarborError:
                return None
    return None


def temporal_match(metadata: dict[str, str], reference: dt.datetime) -> bool:
    recorded = metadata_time(metadata, "recorded_at")
    valid_from = metadata_time(metadata, "valid_from", "observed_at")
    valid_to = metadata_time(metadata, "valid_to")
    if recorded and recorded > reference:
        return False
    if valid_from and valid_from > reference:
        return False
    if valid_to and valid_to <= reference:
        return False
    return True


def extract_wikilinks(content: str) -> list[str]:
    links: list[str] = []
    for match in re.finditer(r"\[\[([^\]]+)\]\]", content):
        target = (
            match.group(1).split("|", 1)[0].split("#", 1)[0].strip().replace("\\", "/")
        )
        if target:
            links.append(target)
    return links


def load_recall_documents(
    root: Path,
    *,
    include_history: bool,
    as_of: dt.datetime | None,
) -> list[dict[str, object]]:
    documents: list[dict[str, object]] = []
    for path in knowledge_markdown_files(root):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        lowered_path = relative.lower()
        if lowered_path.startswith(("raw/", "templates/")):
            continue
        if (
            not include_history
            and as_of is None
            and lowered_path.startswith(DEFAULT_RECALL_EXCLUDES)
        ):
            continue
        content = read_utf8(path)
        metadata = parse_frontmatter(content) or {}
        status = metadata.get("status", "unknown")
        if status == "draft" and not include_history:
            continue
        if not include_history and as_of is None and status in HISTORY_STATUSES:
            continue
        if as_of is not None and not temporal_match(metadata, as_of):
            continue
        title = page_title(content, path.stem)
        headings = "\n".join(
            line for line in content.splitlines() if line.startswith("#")
        )
        documents.append(
            {
                "id": document_id(relative, metadata),
                "path": relative,
                "content": content,
                "metadata": metadata,
                "title": title,
                "headings": headings,
                "tokens": memory_tokens(
                    "\n".join((relative, title, headings, content))
                ),
                "links": extract_wikilinks(content),
            }
        )

    if not include_history:
        superseded = {
            old_id
            for document in documents
            for old_id in split_metadata_values(document["metadata"].get("supersedes"))  # type: ignore[union-attr]
        }
        documents = [
            document for document in documents if document["id"] not in superseded
        ]
    return documents


def field_rankings(
    documents: Sequence[dict[str, object]], term_pairs: Sequence[tuple[str, str]]
) -> tuple[list[str], dict[str, float], dict[str, list[str]]]:
    scores: dict[str, float] = {}
    matches: dict[str, list[str]] = {}
    for document in documents:
        relative = str(document["path"])
        title = str(document["title"])
        headings = str(document["headings"])
        content = str(document["content"])
        metadata = document["metadata"]
        assert isinstance(metadata, dict)
        surfaces = {
            "path": normalize_text(relative),
            "title": normalize_text(title),
            "headings": normalize_text(headings),
            "scope": normalize_text(str(metadata.get("scope", ""))),
            "body": normalize_text(content),
        }
        score = 0.0
        matched: list[str] = []
        for term, original in term_pairs:
            term_score = 0.0
            if term in surfaces["path"]:
                term_score += 70
            if term in surfaces["title"]:
                term_score += 100
            if term in surfaces["headings"]:
                term_score += 50
            if term in surfaces["scope"]:
                term_score += 30
            term_score += min(surfaces["body"].count(term), 6) * 10
            if term_score:
                matched.append(original)
                score += term_score
        if score:
            if metadata.get("status") == "active":
                score += 10
            scores[relative] = score
            matches[relative] = matched
    ranking = sorted(scores, key=lambda path: (-scores[path], path))
    return ranking, scores, matches


def bm25_rankings(
    documents: Sequence[dict[str, object]], query_tokens: Sequence[str]
) -> tuple[list[str], dict[str, float]]:
    if not documents or not query_tokens:
        return [], {}
    counters = {
        str(document["path"]): Counter(document["tokens"]) for document in documents
    }
    lengths = {path: sum(counter.values()) for path, counter in counters.items()}
    average_length = sum(lengths.values()) / max(len(lengths), 1)
    document_frequency = Counter(
        token
        for token in set(query_tokens)
        for counter in counters.values()
        if token in counter
    )
    query_frequency = Counter(query_tokens)
    scores: dict[str, float] = defaultdict(float)
    k1 = 1.5
    b = 0.75
    total = len(counters)
    for path, counter in counters.items():
        for token, query_count in query_frequency.items():
            frequency = counter.get(token, 0)
            if not frequency:
                continue
            df = document_frequency[token]
            inverse_document_frequency = math.log(1 + (total - df + 0.5) / (df + 0.5))
            denominator = frequency + k1 * (
                1 - b + b * lengths[path] / max(average_length, 1)
            )
            scores[path] += (
                inverse_document_frequency
                * frequency
                * (k1 + 1)
                / denominator
                * query_count
            )
    ranking = sorted(scores, key=lambda path: (-scores[path], path))
    return ranking, dict(scores)


def graph_rankings(
    documents: Sequence[dict[str, object]], seed_rankings: Sequence[Sequence[str]]
) -> tuple[list[str], dict[str, float]]:
    by_path = {str(document["path"]): document for document in documents}
    by_stem: dict[str, list[str]] = defaultdict(list)
    for path in by_path:
        by_stem[Path(path).stem].append(path)

    edges: dict[str, set[str]] = defaultdict(set)
    for path, document in by_path.items():
        for target in document["links"]:
            target_path = str(target).removesuffix(".md") + ".md"
            candidates = (
                [target_path]
                if target_path in by_path
                else by_stem.get(Path(str(target)).stem, [])
            )
            if len(candidates) == 1:
                edges[path].add(candidates[0])
                edges[candidates[0]].add(path)

    scores: dict[str, float] = defaultdict(float)
    for ranking in seed_rankings:
        for rank, seed in enumerate(ranking[:8], 1):
            for neighbor in edges.get(seed, set()):
                if neighbor != seed:
                    scores[neighbor] += 1.0 / rank
    ranking = sorted(scores, key=lambda path: (-scores[path], path))
    return ranking, dict(scores)


def temporal_rankings(
    documents: Sequence[dict[str, object]], candidates: set[str], reference: dt.datetime
) -> tuple[list[str], dict[str, float]]:
    scores: dict[str, float] = {}
    for document in documents:
        path = str(document["path"])
        if path not in candidates:
            continue
        metadata = document["metadata"]
        assert isinstance(metadata, dict)
        moment = metadata_time(
            metadata, "observed_at", "valid_from", "updated", "recorded_at"
        )
        if moment is None:
            continue
        distance_days = abs((reference - moment).total_seconds()) / 86400
        scores[path] = 1.0 / (1.0 + distance_days / 30.0)
    ranking = sorted(scores, key=lambda path: (-scores[path], path))
    return ranking, scores


def reciprocal_rank_fusion(
    rankings: dict[str, Sequence[str]], *, weights: dict[str, float] | None = None
) -> tuple[list[str], dict[str, float], dict[str, dict[str, int]]]:
    scores: dict[str, float] = defaultdict(float)
    ranks: dict[str, dict[str, int]] = defaultdict(dict)
    for strategy, ranking in rankings.items():
        weight = (weights or {}).get(strategy, 1.0)
        for rank, path in enumerate(ranking, 1):
            scores[path] += weight / (RRF_K + rank)
            ranks[path][strategy] = rank
    ordered = sorted(scores, key=lambda path: (-scores[path], path))
    return ordered, dict(scores), dict(ranks)


def context_for_level(content: str, headings: str, level: int) -> str:
    if level == 0:
        return page_excerpt(content, 240)
    if level == 1:
        overview = " | ".join(
            line.lstrip("# ").strip() for line in headings.splitlines()[:8]
        )
        excerpt = page_excerpt(content, 480)
        return " — ".join(part for part in (overview, excerpt) if part)
    compact = re.sub(r"\s+", " ", markdown_body(content)).strip()
    return compact[:2000] + ("…" if len(compact) > 2000 else "")


def estimate_tokens(value: str) -> int:
    cjk = len(re.findall(r"[\u3400-\u9fff]", value))
    non_cjk = re.sub(r"[\u3400-\u9fff]", " ", value)
    return cjk + len(re.findall(r"\w+|[^\w\s]", non_cjk, re.UNICODE))


def recall_memory(
    root: Path,
    keywords: Sequence[str],
    *,
    top_k: int = 5,
    include_history: bool = False,
    as_of: str | dt.datetime | dt.date | None = None,
    context_level: int = 0,
    max_tokens: int = 2048,
) -> dict[str, object]:
    root = root.expanduser().resolve()
    term_pairs = list(
        dict.fromkeys(
            (normalize_text(value.strip()), value.strip())
            for value in keywords
            if value.strip()
        )
    )
    if not term_pairs:
        raise HarborError("Recall requires at least one non-empty keyword.")
    unsafe_query = secret_findings("\n".join(keywords))
    if unsafe_query:
        raise HarborError("Recall keywords rejected by secret scanner.")
    if not 1 <= top_k <= 50:
        raise HarborError("top-k must be between 1 and 50.")
    if context_level not in {0, 1, 2}:
        raise HarborError("context-level must be 0, 1, or 2.")
    if max_tokens < 1:
        raise HarborError("max-tokens must be positive.")

    reference = parse_moment(as_of, field="as-of") if as_of is not None else None
    documents = load_recall_documents(
        root, include_history=include_history, as_of=reference
    )
    query_tokens = memory_tokens(" ".join(keywords))
    field_ranking, field_scores, matches = field_rankings(documents, term_pairs)
    bm25_ranking, bm25_scores = bm25_rankings(documents, query_tokens)
    graph_ranking, graph_scores = graph_rankings(
        documents, (field_ranking, bm25_ranking)
    )
    candidates = set(field_ranking) | set(bm25_ranking) | set(graph_ranking)
    temporal_query = reference is not None or any(
        re.fullmatch(r"(?:19|20)\d{2}(?:-\d{2}(?:-\d{2})?)?", token)
        for token in query_tokens
    )
    if temporal_query:
        temporal_reference = reference or dt.datetime.now(dt.timezone.utc)
        temporal_ranking, temporal_scores = temporal_rankings(
            documents, candidates, temporal_reference
        )
    else:
        temporal_ranking, temporal_scores = [], {}
    strategy_rankings = {
        "field": field_ranking,
        "bm25": bm25_ranking,
        "graph": graph_ranking,
        "temporal": temporal_ranking,
    }
    ordered, fused_scores, strategy_ranks = reciprocal_rank_fusion(
        strategy_rankings,
        weights={"field": 5.0, "bm25": 3.0, "graph": 0.25, "temporal": 0.25},
    )
    by_path = {str(document["path"]): document for document in documents}

    results: list[dict[str, object]] = []
    used_tokens = 0
    for relative in ordered:
        document = by_path[relative]
        metadata = document["metadata"]
        assert isinstance(metadata, dict)
        sensitivity = str(metadata.get("sensitivity", "internal"))
        context = None
        context_tokens = 0
        if sensitivity != "sensitive":
            candidate_context = context_for_level(
                str(document["content"]), str(document["headings"]), context_level
            )
            context_tokens = estimate_tokens(candidate_context)
            if candidate_context and used_tokens + context_tokens <= max_tokens:
                context = candidate_context
                used_tokens += context_tokens
        results.append(
            {
                "memory_id": document["id"],
                "path": relative,
                "title": document["title"]
                if sensitivity != "sensitive"
                else "[sensitive title omitted]",
                "score": round(fused_scores[relative] * 10000, 4),
                "matched_keywords": matches.get(relative, []),
                "status": metadata.get("status", "unknown"),
                "sensitivity": sensitivity,
                "observed_at": metadata.get("observed_at"),
                "valid_from": metadata.get("valid_from"),
                "valid_to": metadata.get("valid_to"),
                "snippet": context,
                "estimated_tokens": context_tokens if context is not None else 0,
                "explain": {
                    "strategy_ranks": strategy_ranks.get(relative, {}),
                    "field_score": round(field_scores.get(relative, 0.0), 4),
                    "bm25_score": round(bm25_scores.get(relative, 0.0), 4),
                    "graph_score": round(graph_scores.get(relative, 0.0), 4),
                    "temporal_score": round(temporal_scores.get(relative, 0.0), 4),
                },
            }
        )
        if len(results) >= top_k:
            break
    return {
        "schema_version": 2,
        "mode": "temporal_snapshot"
        if reference
        else ("current_and_history" if include_history else "current_only"),
        "keywords": list(keywords),
        "as_of": moment_text(reference) if reference else None,
        "retrieval": "field+bm25+wikilink+temporal-rrf",
        "context_level": context_level,
        "max_tokens": max_tokens,
        "estimated_tokens": used_tokens,
        "result_count": len(results),
        "results": results,
    }


def slugify(value: str) -> str:
    ascii_value = (
        unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value.casefold()).strip("-")
    return slug[:60] or "memory-candidate"


def yaml_quote(value: str) -> str:
    return (
        '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'
    )


def secret_findings(content: str) -> list[str]:
    return [
        name for name, pattern in SECRET_PATTERNS.items() if pattern.search(content)
    ]


def render_capture_candidate(
    *,
    title: str,
    kind: str,
    content: str,
    source: str,
    sensitivity: str,
    now: dt.datetime,
    observed_at: dt.datetime,
    valid_from: dt.datetime,
    valid_to: dt.datetime | None,
    supersedes: Sequence[str],
    confidence: float,
    subject: str,
) -> str:
    destination = CAPTURE_DESTINATIONS[kind]
    memory_id = (
        "mem-"
        + hashlib.sha256(
            f"{moment_text(now)}\n{title}\n{content}".encode("utf-8")
        ).hexdigest()[:16]
    )
    metadata_lines = [
        "---",
        "type: receipt",
        "scope: agent-inbox",
        "status: draft",
        f"updated: {now.date().isoformat()}",
        f"sensitivity: {sensitivity}",
        f"memory_id: {memory_id}",
        f"memory_kind: {kind}",
        f"source: {yaml_quote(source)}",
        f"subject: {yaml_quote(subject)}",
        f"confidence: {confidence:.2f}",
        f"recorded_at: {moment_text(now)}",
        f"observed_at: {moment_text(observed_at)}",
        f"valid_from: {moment_text(valid_from)}",
    ]
    if valid_to is not None:
        metadata_lines.append(f"valid_to: {moment_text(valid_to)}")
    if supersedes:
        metadata_lines.append(f"supersedes: {yaml_quote(','.join(supersedes))}")
    metadata_lines.extend(
        [
            "---",
            "",
            f"# {title.strip()}",
            "",
            "## Candidate",
            "",
            content.strip(),
            "",
            "## Review",
            "",
            f"- Suggested destination: `{destination}`",
            "- [ ] Confirm the statement is durable and factual.",
            "- [ ] Merge with an existing page instead of duplicating it.",
            "- [ ] Remove or generalize details that should not be retained.",
            "",
        ]
    )
    return "\n".join(metadata_lines)


def capture_memory(
    root: Path,
    *,
    title: str,
    kind: str,
    content: str,
    source: str = "agent-session",
    sensitivity: str = "internal",
    subject: str = "",
    observed_at: str | dt.datetime | dt.date | None = None,
    valid_from: str | dt.datetime | dt.date | None = None,
    valid_to: str | dt.datetime | dt.date | None = None,
    supersedes: Sequence[str] = (),
    confidence: float = 1.0,
    dry_run: bool = False,
    now: dt.datetime | None = None,
) -> tuple[Path, str]:
    root = root.expanduser().resolve()
    if kind not in CAPTURE_DESTINATIONS:
        raise HarborError(f"Unsupported capture kind: {kind}")
    if sensitivity not in {"public", "internal", "sensitive"}:
        raise HarborError(f"Unsupported sensitivity: {sensitivity}")
    if not title.strip() or not content.strip():
        raise HarborError("Capture title and content must not be empty.")
    if not 0.0 <= confidence <= 1.0:
        raise HarborError("Capture confidence must be between 0 and 1.")
    unsafe = secret_findings("\n".join((title, content, source)))
    if unsafe:
        raise HarborError("Capture rejected by secret scanner: " + ", ".join(unsafe))
    timestamp = parse_moment(
        now or dt.datetime.now(dt.timezone.utc), field="recorded-at"
    )
    assert timestamp is not None
    observed = parse_moment(observed_at, field="observed-at") or timestamp
    valid_start = parse_moment(valid_from, field="valid-from") or observed
    valid_end = parse_moment(valid_to, field="valid-to")
    if valid_end is not None and valid_end <= valid_start:
        raise HarborError("valid-to must be later than valid-from.")
    clean_supersedes = [value.strip() for value in supersedes if value.strip()]
    subject_value = subject.strip() or slugify(title)
    filename = f"{timestamp.strftime('%Y-%m-%d')}-{slugify(title)}.md"
    target = root / "agent" / "inbox" / filename
    suffix = 2
    while target.exists():
        target = target.with_name(f"{target.stem}-{suffix}.md")
        suffix += 1
    rendered = render_capture_candidate(
        title=title,
        kind=kind,
        content=content,
        source=source,
        sensitivity=sensitivity,
        now=timestamp,
        observed_at=observed,
        valid_from=valid_start,
        valid_to=valid_end,
        supersedes=clean_supersedes,
        confidence=confidence,
        subject=subject_value,
    )
    if not dry_run:
        write_utf8_atomic(target, rendered)
    return target, rendered


def content_fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def append_audit_event(root: Path, operation: str, payload: dict[str, object]) -> Path:
    """Append a content-minimized local operation receipt; never log query or memory text."""
    root = root.expanduser().resolve()
    target = root / ".memory-harbor" / "audit.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "schema_version": 1,
        "event_id": "evt-" + os.urandom(8).hex(),
        "recorded_at": moment_text(dt.datetime.now(dt.timezone.utc)),
        "operation": operation,
        **payload,
    }
    encoded = (json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    descriptor = os.open(target, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
    try:
        os.write(descriptor, encoded)
    finally:
        os.close(descriptor)
    return target


def jaccard_similarity(left: Sequence[str], right: Sequence[str]) -> float:
    left_set = set(left)
    right_set = set(right)
    if not left_set or not right_set:
        return 0.0
    return len(left_set & right_set) / len(left_set | right_set)


def doctor_memory(root: Path, *, today: dt.date | None = None) -> dict[str, object]:
    root = root.expanduser().resolve()
    documents = load_recall_documents(root, include_history=True, as_of=None)
    current = [
        document
        for document in documents
        if document["metadata"].get("status") == "active"  # type: ignore[union-attr]
    ]
    findings: list[dict[str, object]] = []
    for index, left in enumerate(current):
        left_tokens = memory_tokens(markdown_body(str(left["content"])))
        if len(set(left_tokens)) < 8:
            continue
        for right in current[index + 1 :]:
            right_tokens = memory_tokens(markdown_body(str(right["content"])))
            similarity = jaccard_similarity(left_tokens, right_tokens)
            if similarity >= 0.82:
                findings.append(
                    {
                        "severity": "warn",
                        "code": "probable-duplicate",
                        "paths": [left["path"], right["path"]],
                        "similarity": round(similarity, 4),
                    }
                )

    by_subject: dict[str, list[dict[str, object]]] = defaultdict(list)
    for document in current:
        metadata = document["metadata"]
        assert isinstance(metadata, dict)
        subject = str(metadata.get("subject", "")).strip()
        if subject:
            by_subject[subject].append(document)
    for subject, group in sorted(by_subject.items()):
        if len(group) < 2:
            continue
        ids = {str(document["id"]) for document in group}
        superseded = {
            old_id
            for document in group
            for old_id in split_metadata_values(document["metadata"].get("supersedes"))  # type: ignore[union-attr]
        }
        unresolved_ids = ids - superseded
        if len(unresolved_ids) > 1:
            findings.append(
                {
                    "severity": "warn",
                    "code": "unresolved-current-conflict",
                    "subject": subject,
                    "paths": [
                        document["path"]
                        for document in group
                        if document["id"] in unresolved_ids
                    ],
                }
            )

    reference_date = today or dt.date.today()
    for document in current:
        metadata = document["metadata"]
        assert isinstance(metadata, dict)
        review_after = metadata.get("review_after")
        if not review_after:
            continue
        try:
            due = dt.date.fromisoformat(str(review_after))
        except ValueError:
            findings.append(
                {
                    "severity": "error",
                    "code": "invalid-review-after",
                    "path": document["path"],
                    "value": review_after,
                }
            )
            continue
        if due <= reference_date:
            findings.append(
                {
                    "severity": "warn",
                    "code": "review-due",
                    "path": document["path"],
                    "review_after": review_after,
                }
            )

    counts = Counter(str(finding["code"]) for finding in findings)
    return {
        "schema_version": 1,
        "score_kind": "memory_governance",
        "passed": not any(finding["severity"] == "error" for finding in findings),
        "metrics": {
            "documents": len(documents),
            "current_documents": len(current),
            "findings": len(findings),
            "finding_counts": dict(sorted(counts.items())),
        },
        "findings": findings,
    }


def evaluate_retrieval(root: Path, cases_file: Path) -> dict[str, object]:
    try:
        payload = json.loads(read_utf8(cases_file))
    except (json.JSONDecodeError, OSError) as exc:
        raise HarborError(
            f"Unable to read retrieval cases: {cases_file}: {exc}"
        ) from exc
    cases = payload.get("cases") if isinstance(payload, dict) else None
    if not isinstance(cases, list) or not cases:
        raise HarborError("Retrieval evaluation requires a non-empty 'cases' array.")

    results: list[dict[str, object]] = []
    top1_hits = 0
    top3_hits = 0
    reciprocal_rank_total = 0.0
    for case in cases:
        if not isinstance(case, dict):
            raise HarborError("Each retrieval case must be an object.")
        case_id = str(case.get("id", "")).strip()
        keywords = case.get("keywords")
        expected = str(case.get("expected_path", "")).strip().replace("\\", "/")
        if (
            not case_id
            or not isinstance(keywords, list)
            or not keywords
            or not expected
        ):
            raise HarborError(
                "Each retrieval case requires id, keywords, and expected_path."
            )
        report = recall_memory(root, [str(value) for value in keywords], top_k=5)
        returned = [str(item["path"]) for item in report["results"]]
        rank = returned.index(expected) + 1 if expected in returned else 0
        top1 = rank == 1
        top3 = 0 < rank <= 3
        top1_hits += int(top1)
        top3_hits += int(top3)
        reciprocal_rank_total += 1 / rank if rank else 0
        results.append(
            {
                "id": case_id,
                "expected_path": expected,
                "returned_paths": returned,
                "rank": rank,
                "top1": top1,
                "top3": top3,
            }
        )

    total = len(results)
    metrics = {
        "cases": total,
        "top1_accuracy": round(top1_hits / total, 4),
        "top3_recall": round(top3_hits / total, 4),
        "mean_reciprocal_rank": round(reciprocal_rank_total / total, 4),
    }
    passed = metrics["top1_accuracy"] >= 0.75 and metrics["top3_recall"] == 1.0
    return {
        "schema_version": 1,
        "score_kind": "retrieval_regression",
        "passed": passed,
        "thresholds": {"top1_accuracy": 0.75, "top3_recall": 1.0},
        "metrics": metrics,
        "cases": results,
    }


def run_git(
    root: Path, arguments: Sequence[str], *, check: bool = True
) -> subprocess.CompletedProcess[str]:
    process = subprocess.run(
        ["git", "-C", str(root), *arguments],
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    if check and process.returncode != 0:
        detail = process.stderr.strip() or process.stdout.strip()
        raise HarborError(f"git {' '.join(arguments)} failed: {detail}")
    return process


def verify_staged_tree(
    root: Path, *, public_template: bool
) -> tuple[list[str], dict[str, object]]:
    tree = run_git(root, ["write-tree"]).stdout.strip()
    archive = subprocess.run(
        ["git", "-C", str(root), "archive", "--format=tar", tree],
        capture_output=True,
    )
    if archive.returncode != 0:
        detail = archive.stderr.decode("utf-8", errors="replace").strip()
        raise HarborError(f"Unable to archive staged tree {tree}: {detail}")
    with tempfile.TemporaryDirectory(prefix="memory-harbor-staged-") as temporary:
        destination = Path(temporary).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive.stdout), mode="r:") as bundle:
            for member in bundle.getmembers():
                target = (destination / member.name).resolve()
                try:
                    target.relative_to(destination)
                except ValueError as exc:
                    raise HarborError(
                        f"Unsafe path in staged archive: {member.name}"
                    ) from exc
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source = bundle.extractfile(member)
                    if source is None:
                        raise HarborError(
                            f"Unable to extract staged file: {member.name}"
                        )
                    with source, target.open("wb") as handle:
                        shutil.copyfileobj(source, handle)
                else:
                    raise HarborError(
                        f"Unsupported entry in staged archive: {member.name}"
                    )
        findings, metrics = verify_repository(
            destination, public_template=public_template
        )
    metrics["git_tree"] = tree  # type: ignore[assignment]
    return findings, metrics


def synchronize(
    root: Path,
    message: str,
    remote: str,
    branch: str,
    no_push: bool,
    skip_verify: bool,
    profile: str = "public",
) -> None:
    root = root.expanduser().resolve()
    current = run_git(root, ["branch", "--show-current"]).stdout.strip()
    if current != branch:
        raise HarborError(
            f"Switch to branch '{branch}' before synchronizing (current: '{current}')."
        )

    remote_result = run_git(root, ["remote", "get-url", remote], check=False)
    has_remote = remote_result.returncode == 0
    if has_remote:
        run_git(root, ["fetch", remote, branch])
        run_git(root, ["pull", "--rebase", "--autostash", remote, branch])
    elif not no_push:
        raise HarborError(f"Git remote '{remote}' is not configured.")

    run_git(root, ["add", "-A"])
    run_git(root, ["diff", "--cached", "--check"])
    if not skip_verify:
        findings, metrics = verify_repository(root, public_template=profile == "public")
        if findings:
            raise HarborError(
                "Verification failed after pull:\n- " + "\n- ".join(findings)
            )
        staged_findings, staged_metrics = verify_staged_tree(
            root, public_template=profile == "public"
        )
        if staged_findings:
            raise HarborError(
                "Staged-tree verification failed:\n- " + "\n- ".join(staged_findings)
            )
        print(
            f"VERIFY PASS: worktree and staged tree {staged_metrics['git_tree']} "
            f"({metrics['files']} files, {metrics['markdown']} Markdown)."
        )
    staged = run_git(root, ["diff", "--cached", "--quiet"], check=False)
    if staged.returncode == 0:
        print("No changes to synchronize.")
        return
    if staged.returncode != 1:
        raise HarborError("Unable to inspect staged changes.")

    run_git(root, ["commit", "-m", message])
    if not no_push:
        run_git(root, ["push", remote, branch])
    print("Local commit created." if no_push else "Synchronization complete.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    verify = subparsers.add_parser(
        "verify", help="Verify structure and public-safety boundaries"
    )
    verify.add_argument("--vault", type=Path, default=REPO_ROOT)
    verify.add_argument("--profile", choices=("public", "private"), default="public")
    verify.add_argument("--json", action="store_true", dest="as_json")

    recall = subparsers.add_parser(
        "recall", help="Rank task-relevant memory without a database"
    )
    recall.add_argument("keywords", nargs="+")
    recall.add_argument("--vault", type=Path, default=REPO_ROOT)
    recall.add_argument("--top-k", type=int, default=5)
    recall.add_argument("--include-history", action="store_true")
    recall.add_argument(
        "--as-of", help="Recall the facts valid at an ISO date or timestamp"
    )
    recall.add_argument("--context-level", type=int, choices=(0, 1, 2), default=0)
    recall.add_argument("--max-tokens", type=int, default=2048)
    recall.add_argument(
        "--audit",
        action="store_true",
        help="Append a content-minimized local audit event",
    )
    recall.add_argument("--json", action="store_true", dest="as_json")

    capture = subparsers.add_parser(
        "capture", help="Create a reviewable candidate memory"
    )
    capture.add_argument("--title", required=True)
    capture.add_argument("--kind", choices=tuple(CAPTURE_DESTINATIONS), required=True)
    capture_input = capture.add_mutually_exclusive_group(required=True)
    capture_input.add_argument("--content")
    capture_input.add_argument("--stdin", action="store_true")
    capture.add_argument("--source", default="agent-session")
    capture.add_argument(
        "--sensitivity", choices=("public", "internal", "sensitive"), default="internal"
    )
    capture.add_argument("--subject", default="")
    capture.add_argument("--observed-at")
    capture.add_argument("--valid-from")
    capture.add_argument("--valid-to")
    capture.add_argument("--supersedes", action="append", default=[])
    capture.add_argument("--confidence", type=float, default=1.0)
    capture.add_argument("--vault", type=Path, default=REPO_ROOT)
    capture.add_argument("--dry-run", action="store_true")
    capture.add_argument(
        "--audit",
        action="store_true",
        help="Append a content-minimized local audit event",
    )

    doctor = subparsers.add_parser(
        "doctor", help="Detect review debt, duplicates, and unresolved conflicts"
    )
    doctor.add_argument("--vault", type=Path, default=REPO_ROOT)
    doctor.add_argument("--json", action="store_true", dest="as_json")

    evaluate = subparsers.add_parser(
        "evaluate", help="Run reproducible retrieval regression cases"
    )
    evaluate.add_argument("--vault", type=Path, default=REPO_ROOT)
    evaluate.add_argument(
        "--cases", type=Path, default=REPO_ROOT / "evals" / "retrieval-cases.json"
    )
    evaluate.add_argument("--json", action="store_true", dest="as_json")

    for command in ("install", "uninstall"):
        bridge = subparsers.add_parser(
            command, help=f"{command.title()} global agent bridges"
        )
        bridge.add_argument("--agent", nargs="+", default=["all"])
        bridge.add_argument("--vault", type=Path, default=REPO_ROOT)
        bridge.add_argument("--home", type=Path)
        bridge.add_argument("--dry-run", action="store_true")
        bridge.add_argument("--no-backup", action="store_true")

    sync = subparsers.add_parser(
        "sync", help="Verify, commit, and explicitly push vault updates"
    )
    sync.add_argument("--message", required=True)
    sync.add_argument("--vault", type=Path, default=REPO_ROOT)
    sync.add_argument("--remote", default="origin")
    sync.add_argument("--branch", default="main")
    sync.add_argument("--no-push", action="store_true")
    sync.add_argument("--skip-verify", action="store_true")
    sync.add_argument("--profile", choices=("public", "private"), default="public")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    ensure_supported_python()
    args = build_parser().parse_args(argv)
    try:
        if args.command == "verify":
            findings, metrics = verify_repository(
                args.vault, public_template=args.profile == "public"
            )
            if args.as_json:
                print(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "passed": not findings,
                            "profile": args.profile,
                            "metrics": metrics,
                            "findings": findings,
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                return 1 if findings else 0
            if findings:
                print("VERIFY FAILED", file=sys.stderr)
                for finding in findings:
                    print(f"- {finding}", file=sys.stderr)
                return 1
            print(
                f"VERIFY PASS: {metrics['files']} files, {metrics['markdown']} Markdown, "
                f"{metrics['knowledge_pages']} knowledge pages."
            )
            return 0

        if args.command == "recall":
            report = recall_memory(
                args.vault,
                args.keywords,
                top_k=args.top_k,
                include_history=args.include_history,
                as_of=args.as_of,
                context_level=args.context_level,
                max_tokens=args.max_tokens,
            )
            if args.audit:
                append_audit_event(
                    args.vault,
                    "recall",
                    {
                        "query_hash": content_fingerprint("\n".join(args.keywords)),
                        "as_of": report["as_of"],
                        "result_paths": [item["path"] for item in report["results"]],
                    },
                )
            if args.as_json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                for index, item in enumerate(report["results"], 1):
                    snippet = item["snippet"] or "[snippet withheld]"
                    print(
                        f"{index}. {item['path']} (score={item['score']})\n   {snippet}"
                    )
            return 0

        if args.command == "capture":
            content = sys.stdin.read() if args.stdin else args.content
            target, rendered = capture_memory(
                args.vault,
                title=args.title,
                kind=args.kind,
                content=content,
                source=args.source,
                sensitivity=args.sensitivity,
                subject=args.subject,
                observed_at=args.observed_at,
                valid_from=args.valid_from,
                valid_to=args.valid_to,
                supersedes=args.supersedes,
                confidence=args.confidence,
                dry_run=args.dry_run,
            )
            if args.audit and not args.dry_run:
                append_audit_event(
                    args.vault,
                    "capture",
                    {
                        "path": target.relative_to(
                            args.vault.expanduser().resolve()
                        ).as_posix(),
                        "kind": args.kind,
                        "source_hash": content_fingerprint(args.source),
                    },
                )
            print(f"CAPTURE {'PREVIEW' if args.dry_run else 'CREATED'}: {target}")
            if args.dry_run:
                print(rendered)
            return 0

        if args.command == "doctor":
            report = doctor_memory(args.vault)
            if args.as_json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                metrics = report["metrics"]
                print(
                    f"DOCTOR {'PASS' if report['passed'] else 'FAIL'}: "
                    f"documents={metrics['documents']}, findings={metrics['findings']}"
                )
                for finding in report["findings"]:
                    print(f"- {finding['code']}: {finding}")
            return 0 if report["passed"] else 1

        if args.command == "evaluate":
            report = evaluate_retrieval(args.vault, args.cases)
            if args.as_json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                metrics = report["metrics"]
                print(
                    f"RETRIEVAL {'PASS' if report['passed'] else 'FAIL'}: "
                    f"top1={metrics['top1_accuracy']:.1%}, top3={metrics['top3_recall']:.1%}, "
                    f"MRR={metrics['mean_reciprocal_rank']:.4f}, cases={metrics['cases']}"
                )
            return 0 if report["passed"] else 1

        if args.command in {"install", "uninstall"}:
            explicit_home = args.home is not None
            home = args.home if explicit_home else Path.home()
            messages = update_bridges(
                vault=args.vault,
                home=home,
                requested_agents=args.agent,
                uninstall=args.command == "uninstall",
                dry_run=args.dry_run,
                backup=not args.no_backup,
                explicit_home=explicit_home,
            )
            for message in messages:
                print(message)
            return 0

        synchronize(
            args.vault,
            args.message,
            args.remote,
            args.branch,
            args.no_push,
            args.skip_verify,
            args.profile,
        )
        return 0
    except HarborError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
