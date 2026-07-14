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


class VerificationTests(unittest.TestCase):
    def test_repository_verifies(self) -> None:
        findings, metrics = harbor.verify_repository(ROOT)
        self.assertEqual([], findings)
        self.assertGreaterEqual(metrics["knowledge_pages"], 10)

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
