#!/usr/bin/env python3
"""Memory Harbor memory control plane: capture, recall, verify, bridge, and sync."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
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
    "evals/retrieval-cases.json",
    "scripts/memory_harbor.py",
    "install.ps1",
    "install.sh",
)

KNOWLEDGE_ROOTS = ("agent", "notes", "projects", "people", "tasks", "templates", "raw")
ALLOWED_TYPES = {"index", "protocol", "ledger", "receipt", "task", "person", "project", "note"}
ALLOWED_STATUSES = {"active", "draft", "paused", "done", "stale"}
TEXT_EXTENSIONS = {".md", ".py", ".ps1", ".sh", ".json", ".yml", ".yaml", ".toml", ".txt", ".svg"}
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
    "AWS access key": re.compile(r"\b(?:AKIA|ASIA|AIDA|AROA|ANPA|ANVA|AIPA)[A-Z0-9]{16}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{12,}\b"),
    "npm token": re.compile(r"\bnpm_[A-Za-z0-9]{20,}\b"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    "assigned secret": re.compile(
        r"(?i)\b(password|passwd|access[_-]?token|refresh[_-]?token|client[_-]?secret|api[_-]?key|authorization)"
        r"\b\s*[:=]\s*['\"]?[A-Za-z0-9._~+/-]{12,}"
    ),
}
PRIVATE_TEMPLATE_PATTERNS = {
    "private host regression": re.compile(r"(?i)\b(?:ssh\.qint|qint-(?:vm|win-vm)|cpa-vps)\b"),
    "private repository regression": re.compile(r"\bcodex-memory-vault\b"),
    "private account regression": re.compile(r"\bh1679242037\b"),
    "Windows user path": re.compile(r"(?i)\b[A-Z]:\\Users\\(?!example(?:\\|\b))[^\\\s]+\\"),
}
SCAN_ALLOWLIST = {
    "scripts/memory_harbor.py",
    "tests/test_memory_harbor.py",
}

HISTORY_STATUSES = {"draft", "paused", "done", "stale"}
DEFAULT_RECALL_EXCLUDES = ("raw/", "templates/", "agent/inbox/", "agent/ops/", "agent/evals/")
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
            f"\"{vault}\" <3-8 non-secret keywords>` before substantive work. At session close, "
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
        targets["codex"] = Path(os.environ["CODEX_HOME"]).expanduser().resolve() / "AGENTS.md"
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
            backup_path = target.with_name(target.name + f".memory-harbor.bak-{timestamp}")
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
        if relative in SCAN_ALLOWLIST:
            continue
        for name, pattern in SECRET_PATTERNS.items():
            if pattern.search(content):
                findings.append(f"{name}: {relative}")
        if public_template:
            for name, pattern in PRIVATE_TEMPLATE_PATTERNS.items():
                if pattern.search(content):
                    findings.append(f"{name}: {relative}")
    return sorted(set(findings))


def verify_repository(root: Path, *, public_template: bool = True) -> tuple[list[str], dict[str, int]]:
    root = root.expanduser().resolve()
    findings: list[str] = []
    for relative in REQUIRED_PATHS:
        if not (root / relative).is_file():
            findings.append(f"missing required file: {relative}")

    markdown_files = sorted(path for path in iter_repository_files(root) if path.suffix.lower() == ".md")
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
        if metadata.get("scope") and not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", metadata["scope"]):
            findings.append(f"invalid scope {metadata['scope']}: {relative}")
        if metadata.get("updated"):
            try:
                dt.date.fromisoformat(metadata["updated"])
            except ValueError:
                findings.append(f"invalid updated date {metadata['updated']}: {relative}")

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


def recall_memory(
    root: Path,
    keywords: Sequence[str],
    *,
    top_k: int = 5,
    include_history: bool = False,
) -> dict[str, object]:
    root = root.expanduser().resolve()
    term_pairs = list(
        dict.fromkeys((normalize_text(value.strip()), value.strip()) for value in keywords if value.strip())
    )
    if not term_pairs:
        raise HarborError("Recall requires at least one non-empty keyword.")
    if not 1 <= top_k <= 50:
        raise HarborError("top-k must be between 1 and 50.")

    ranked: list[dict[str, object]] = []
    for path in knowledge_markdown_files(root):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        lowered_path = relative.lower()
        if lowered_path.startswith(("raw/", "templates/")):
            continue
        if not include_history and lowered_path.startswith(DEFAULT_RECALL_EXCLUDES):
            continue
        content = read_utf8(path)
        metadata = parse_frontmatter(content) or {}
        if not include_history and metadata.get("status") in HISTORY_STATUSES:
            continue

        title = page_title(content, path.stem)
        headings = "\n".join(line for line in content.splitlines() if line.startswith("#"))
        normalized_path = normalize_text(relative)
        normalized_title = normalize_text(title)
        normalized_headings = normalize_text(headings)
        normalized_body = normalize_text(content)
        normalized_scope = normalize_text(metadata.get("scope", ""))
        score = 0
        matched: list[str] = []
        for term, original in term_pairs:
            term_score = 0
            if term in normalized_path:
                term_score += 70
            if term in normalized_title:
                term_score += 100
            if term in normalized_headings:
                term_score += 50
            if term in normalized_scope:
                term_score += 30
            term_score += min(normalized_body.count(term), 6) * 10
            if term_score:
                matched.append(original)
                score += term_score
        if not matched:
            continue
        if metadata.get("status") == "active":
            score += 10
        sensitivity = metadata.get("sensitivity", "internal")
        ranked.append(
            {
                "path": relative,
                "title": title,
                "score": score,
                "matched_keywords": matched,
                "status": metadata.get("status", "unknown"),
                "sensitivity": sensitivity,
                "snippet": None if sensitivity == "sensitive" else page_excerpt(content),
            }
        )

    ranked.sort(key=lambda item: (-int(item["score"]), str(item["path"])))
    results = ranked[:top_k]
    return {
        "schema_version": 1,
        "mode": "current_and_history" if include_history else "current_only",
        "keywords": list(keywords),
        "result_count": len(results),
        "results": results,
    }


def slugify(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value.casefold()).strip("-")
    return slug[:60] or "memory-candidate"


def yaml_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def secret_findings(content: str) -> list[str]:
    return [name for name, pattern in SECRET_PATTERNS.items() if pattern.search(content)]


def render_capture_candidate(
    *,
    title: str,
    kind: str,
    content: str,
    source: str,
    sensitivity: str,
    now: dt.datetime,
) -> str:
    destination = CAPTURE_DESTINATIONS[kind]
    return "\n".join(
        (
            "---",
            "type: receipt",
            "scope: agent-inbox",
            "status: draft",
            f"updated: {now.date().isoformat()}",
            f"sensitivity: {sensitivity}",
            f"memory_kind: {kind}",
            f"source: {yaml_quote(source)}",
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
        )
    )


def capture_memory(
    root: Path,
    *,
    title: str,
    kind: str,
    content: str,
    source: str = "agent-session",
    sensitivity: str = "internal",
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
    unsafe = secret_findings("\n".join((title, content, source)))
    if unsafe:
        raise HarborError("Capture rejected by secret scanner: " + ", ".join(unsafe))
    timestamp = now or dt.datetime.now()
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
    )
    if not dry_run:
        write_utf8_atomic(target, rendered)
    return target, rendered


def evaluate_retrieval(root: Path, cases_file: Path) -> dict[str, object]:
    try:
        payload = json.loads(read_utf8(cases_file))
    except (json.JSONDecodeError, OSError) as exc:
        raise HarborError(f"Unable to read retrieval cases: {cases_file}: {exc}") from exc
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
        if not case_id or not isinstance(keywords, list) or not keywords or not expected:
            raise HarborError("Each retrieval case requires id, keywords, and expected_path.")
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


def run_git(root: Path, arguments: Sequence[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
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
    if not skip_verify:
        findings, metrics = verify_repository(root, public_template=profile == "public")
        if findings:
            raise HarborError("Verification failed before sync:\n- " + "\n- ".join(findings))
        print(
            f"VERIFY PASS: {metrics['files']} files, {metrics['markdown']} Markdown, "
            f"{metrics['knowledge_pages']} knowledge pages."
        )

    current = run_git(root, ["branch", "--show-current"]).stdout.strip()
    if current != branch:
        raise HarborError(f"Switch to branch '{branch}' before synchronizing (current: '{current}').")

    remote_result = run_git(root, ["remote", "get-url", remote], check=False)
    has_remote = remote_result.returncode == 0
    if has_remote:
        run_git(root, ["fetch", remote, branch])
        run_git(root, ["pull", "--rebase", "--autostash", remote, branch])
    elif not no_push:
        raise HarborError(f"Git remote '{remote}' is not configured.")

    run_git(root, ["add", "-A"])
    run_git(root, ["diff", "--cached", "--check"])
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

    verify = subparsers.add_parser("verify", help="Verify structure and public-safety boundaries")
    verify.add_argument("--vault", type=Path, default=REPO_ROOT)
    verify.add_argument("--profile", choices=("public", "private"), default="public")
    verify.add_argument("--json", action="store_true", dest="as_json")

    recall = subparsers.add_parser("recall", help="Rank task-relevant memory without a database")
    recall.add_argument("keywords", nargs="+")
    recall.add_argument("--vault", type=Path, default=REPO_ROOT)
    recall.add_argument("--top-k", type=int, default=5)
    recall.add_argument("--include-history", action="store_true")
    recall.add_argument("--json", action="store_true", dest="as_json")

    capture = subparsers.add_parser("capture", help="Create a reviewable candidate memory")
    capture.add_argument("--title", required=True)
    capture.add_argument("--kind", choices=tuple(CAPTURE_DESTINATIONS), required=True)
    capture_input = capture.add_mutually_exclusive_group(required=True)
    capture_input.add_argument("--content")
    capture_input.add_argument("--stdin", action="store_true")
    capture.add_argument("--source", default="agent-session")
    capture.add_argument("--sensitivity", choices=("public", "internal", "sensitive"), default="internal")
    capture.add_argument("--vault", type=Path, default=REPO_ROOT)
    capture.add_argument("--dry-run", action="store_true")

    evaluate = subparsers.add_parser("evaluate", help="Run reproducible retrieval regression cases")
    evaluate.add_argument("--vault", type=Path, default=REPO_ROOT)
    evaluate.add_argument("--cases", type=Path, default=REPO_ROOT / "evals" / "retrieval-cases.json")
    evaluate.add_argument("--json", action="store_true", dest="as_json")

    for command in ("install", "uninstall"):
        bridge = subparsers.add_parser(command, help=f"{command.title()} global agent bridges")
        bridge.add_argument("--agent", nargs="+", default=["all"])
        bridge.add_argument("--vault", type=Path, default=REPO_ROOT)
        bridge.add_argument("--home", type=Path)
        bridge.add_argument("--dry-run", action="store_true")
        bridge.add_argument("--no-backup", action="store_true")

    sync = subparsers.add_parser("sync", help="Verify, commit, and explicitly push vault updates")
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
            findings, metrics = verify_repository(args.vault, public_template=args.profile == "public")
            if args.as_json:
                print(json.dumps({"schema_version": 1, "passed": not findings, "profile": args.profile, "metrics": metrics, "findings": findings}, ensure_ascii=False, indent=2))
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
            )
            if args.as_json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                for index, item in enumerate(report["results"], 1):
                    snippet = item["snippet"] or "[snippet withheld]"
                    print(f"{index}. {item['path']} (score={item['score']})\n   {snippet}")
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
                dry_run=args.dry_run,
            )
            print(f"CAPTURE {'PREVIEW' if args.dry_run else 'CREATED'}: {target}")
            if args.dry_run:
                print(rendered)
            return 0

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
