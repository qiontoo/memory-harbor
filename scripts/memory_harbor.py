#!/usr/bin/env python3
"""Memory Harbor installer, verifier, and explicit Git synchronizer."""

from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Iterable, Sequence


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
    "SECURITY.md",
    "LICENSE",
    "agent/active-context.md",
    "agent/decisions.md",
    "agent/progress.md",
    "agent/mistakes.md",
    "agent/open-loops.md",
    "docs/ARCHITECTURE.md",
    "docs/INSTALLATION.md",
    "docs/SECURITY-MODEL.md",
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
            "`agent/active-context.md`, then load only task-relevant pages. Never copy credentials, "
            "private keys, cookies, or raw secret material into prompts, logs, or commits.",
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


def scan_repository(root: Path) -> list[str]:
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
        for name, pattern in PRIVATE_TEMPLATE_PATTERNS.items():
            if pattern.search(content):
                findings.append(f"{name}: {relative}")
    return sorted(set(findings))


def verify_repository(root: Path) -> tuple[list[str], dict[str, int]]:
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

    findings.extend(scan_repository(root))
    metrics = {
        "files": sum(1 for _ in iter_repository_files(root)),
        "markdown": len(markdown_files),
        "knowledge_pages": len(knowledge_markdown_files(root)),
    }
    return sorted(set(findings)), metrics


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


def synchronize(root: Path, message: str, remote: str, branch: str, no_push: bool, skip_verify: bool) -> None:
    root = root.expanduser().resolve()
    if not skip_verify:
        findings, metrics = verify_repository(root)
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    ensure_supported_python()
    args = build_parser().parse_args(argv)
    try:
        if args.command == "verify":
            findings, metrics = verify_repository(args.vault)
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
        )
        return 0
    except HarborError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
