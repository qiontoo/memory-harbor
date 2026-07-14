from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("memory_harbor", ROOT / "scripts" / "memory_harbor.py")
assert SPEC and SPEC.loader
harbor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(harbor)


class BridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.vault = self.root / "vault"
        self.home = self.root / "home"
        self.vault.mkdir()
        self.home.mkdir()
        (self.vault / "AGENTS.md").write_text("# Test Vault\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def update(self, **overrides):
        arguments = {
            "vault": self.vault,
            "home": self.home,
            "requested_agents": ["all"],
            "uninstall": False,
            "dry_run": False,
            "backup": True,
            "explicit_home": True,
        }
        arguments.update(overrides)
        return harbor.update_bridges(**arguments)

    def test_install_all_creates_managed_files(self) -> None:
        messages = self.update()
        self.assertEqual(4, sum("complete" in message for message in messages))
        for target in harbor.resolve_targets(self.home, True).values():
            content = target.read_text(encoding="utf-8")
            self.assertIn(harbor.START_MARKER, content)
            self.assertIn(str(self.vault.resolve() / "AGENTS.md"), content)

    def test_existing_content_is_preserved_and_backed_up(self) -> None:
        target = self.home / ".codex" / "AGENTS.md"
        target.parent.mkdir(parents=True)
        target.write_text("# Existing rules\n\n- Keep this.\n", encoding="utf-8")
        self.update(requested_agents=["codex"])
        content = target.read_text(encoding="utf-8")
        self.assertIn("# Existing rules", content)
        self.assertIn("- Keep this.", content)
        self.assertEqual(1, len(list(target.parent.glob("AGENTS.md.memory-harbor.bak-*"))))

    def test_repeated_install_is_idempotent(self) -> None:
        self.update(requested_agents=["gemini"])
        target = self.home / ".gemini" / "GEMINI.md"
        first = target.read_bytes()
        messages = self.update(requested_agents=["gemini"])
        self.assertEqual(first, target.read_bytes())
        self.assertTrue(any("already current" in message for message in messages))
        self.assertEqual(0, len(list(target.parent.glob("GEMINI.md.memory-harbor.bak-*"))))

    def test_uninstall_removes_only_managed_block(self) -> None:
        target = self.home / ".claude" / "CLAUDE.md"
        target.parent.mkdir(parents=True)
        target.write_text("# Existing rules\n", encoding="utf-8")
        self.update(requested_agents=["claude"])
        self.update(requested_agents=["claude"], uninstall=True)
        self.assertEqual("# Existing rules\n", target.read_text(encoding="utf-8"))

    def test_dry_run_does_not_write(self) -> None:
        messages = self.update(requested_agents=["opencode"], dry_run=True)
        target = self.home / ".config" / "opencode" / "AGENTS.md"
        self.assertFalse(target.exists())
        self.assertTrue(any("would install" in message for message in messages))

    def test_codex_home_is_honored_without_explicit_home(self) -> None:
        alternate = self.root / "codex-profile"
        with mock.patch.dict(os.environ, {"CODEX_HOME": str(alternate)}):
            targets = harbor.resolve_targets(self.home, False)
        self.assertEqual(alternate.resolve() / "AGENTS.md", targets["codex"])

    def test_managed_block_teaches_recall_and_capture(self) -> None:
        block = harbor.build_managed_block(self.vault)
        self.assertIn("memory_harbor.py recall", block)
        self.assertIn("capture", block)


class MemoryRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write_page(
        self,
        relative: str,
        title: str,
        body: str,
        *,
        status: str = "active",
        sensitivity: str = "internal",
    ) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "\n".join(
                (
                    "---",
                    "type: note",
                    "scope: synthetic-test",
                    f"status: {status}",
                    "updated: 2026-07-15",
                    f"sensitivity: {sensitivity}",
                    "---",
                    "",
                    f"# {title}",
                    "",
                    body,
                    "",
                )
            ),
            encoding="utf-8",
        )
        return path

    def test_recall_ranks_title_and_excludes_history(self) -> None:
        self.write_page("notes/release.md", "Release Safety", "Verified deployment workflow.")
        self.write_page("notes/old-release.md", "Old Release", "Historic deployment.", status="stale")
        report = harbor.recall_memory(self.root, ["release", "deployment"], top_k=5)
        paths = [item["path"] for item in report["results"]]
        self.assertEqual("notes/release.md", paths[0])
        self.assertNotIn("notes/old-release.md", paths)
        historical = harbor.recall_memory(
            self.root, ["historic", "deployment"], top_k=5, include_history=True
        )
        self.assertIn("notes/old-release.md", [item["path"] for item in historical["results"]])

    def test_sensitive_recall_withholds_snippet(self) -> None:
        self.write_page(
            "projects/private.md",
            "Private Deployment",
            "Sensitive synthetic deployment context.",
            sensitivity="sensitive",
        )
        report = harbor.recall_memory(self.root, ["deployment"])
        self.assertIsNone(report["results"][0]["snippet"])

    def test_capture_creates_reviewable_draft(self) -> None:
        target, rendered = harbor.capture_memory(
            self.root,
            title="Release decision",
            kind="decision",
            content="Use the verified release checklist.",
            source="unit-test",
            now=harbor.dt.datetime(2026, 7, 15, 12, 0, 0),
        )
        self.assertTrue(target.is_file())
        self.assertIn("status: draft", rendered)
        self.assertIn("agent/decisions.md", rendered)
        report = harbor.recall_memory(self.root, ["release"])
        self.assertEqual(0, report["result_count"])

    def test_capture_rejects_common_secret(self) -> None:
        with self.assertRaises(harbor.HarborError):
            harbor.capture_memory(
                self.root,
                title="Unsafe candidate",
                kind="fact",
                content="token = ghp_abcdefghijklmnopqrstuvwxyz123456",
            )


class VerificationTests(unittest.TestCase):
    def test_repository_verifies(self) -> None:
        findings, metrics = harbor.verify_repository(ROOT)
        self.assertEqual([], findings)
        self.assertGreaterEqual(metrics["knowledge_pages"], 10)

    def test_retrieval_regression_passes(self) -> None:
        report = harbor.evaluate_retrieval(ROOT, ROOT / "evals" / "retrieval-cases.json")
        self.assertTrue(report["passed"])
        self.assertEqual(1.0, report["metrics"]["top3_recall"])

    def test_secret_scanner_detects_token(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            note = root / "notes" / "unsafe.md"
            note.parent.mkdir(parents=True)
            note.write_text("token = ghp_abcdefghijklmnopqrstuvwxyz123456\n", encoding="utf-8")
            findings = harbor.scan_repository(root)
        self.assertTrue(any("GitHub token" in finding for finding in findings))

    def test_scanner_detects_private_template_regression(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            note = root / "notes" / "private.md"
            note.parent.mkdir(parents=True)
            note.write_text("Connect to qint-vm before deployment.\n", encoding="utf-8")
            findings = harbor.scan_repository(root)
        self.assertTrue(any("private host regression" in finding for finding in findings))

    def test_private_profile_allows_private_context_but_not_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            note = root / "notes" / "private.md"
            note.parent.mkdir(parents=True)
            note.write_text("Connect to qint-vm before deployment.\n", encoding="utf-8")
            findings = harbor.scan_repository(root, public_template=False)
        self.assertEqual([], findings)

    def test_raw_readme_is_allowed_but_raw_payload_is_denied(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            raw = root / "raw"
            raw.mkdir()
            (raw / "README.md").write_text("# Quarantine\n", encoding="utf-8")
            self.assertEqual([], harbor.scan_repository(root))
            (raw / "capture.txt").write_text("synthetic payload\n", encoding="utf-8")
            findings = harbor.scan_repository(root)
        self.assertTrue(any("denied path: raw/capture.txt" in finding for finding in findings))


if __name__ == "__main__":
    unittest.main()
