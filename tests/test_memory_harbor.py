from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "memory_harbor", ROOT / "scripts" / "memory_harbor.py"
)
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
        self.assertEqual(
            1, len(list(target.parent.glob("AGENTS.md.memory-harbor.bak-*")))
        )

    def test_repeated_install_is_idempotent(self) -> None:
        self.update(requested_agents=["gemini"])
        target = self.home / ".gemini" / "GEMINI.md"
        first = target.read_bytes()
        messages = self.update(requested_agents=["gemini"])
        self.assertEqual(first, target.read_bytes())
        self.assertTrue(any("already current" in message for message in messages))
        self.assertEqual(
            0, len(list(target.parent.glob("GEMINI.md.memory-harbor.bak-*")))
        )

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
        metadata: dict[str, str] | None = None,
    ) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        frontmatter = [
            "---",
            "type: note",
            "scope: synthetic-test",
            f"status: {status}",
            "updated: 2026-07-15",
            f"sensitivity: {sensitivity}",
        ]
        frontmatter.extend(f"{key}: {value}" for key, value in (metadata or {}).items())
        path.write_text(
            "\n".join(
                (
                    *frontmatter,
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
        self.write_page(
            "notes/release.md", "Release Safety", "Verified deployment workflow."
        )
        self.write_page(
            "notes/old-release.md",
            "Old Release",
            "Historic deployment.",
            status="stale",
        )
        report = harbor.recall_memory(self.root, ["release", "deployment"], top_k=5)
        paths = [item["path"] for item in report["results"]]
        self.assertEqual("notes/release.md", paths[0])
        self.assertNotIn("notes/old-release.md", paths)
        historical = harbor.recall_memory(
            self.root, ["historic", "deployment"], top_k=5, include_history=True
        )
        self.assertIn(
            "notes/old-release.md", [item["path"] for item in historical["results"]]
        )

    def test_sensitive_recall_withholds_snippet(self) -> None:
        self.write_page(
            "projects/private.md",
            "Private Deployment",
            "Sensitive synthetic deployment context.",
            sensitivity="sensitive",
        )
        report = harbor.recall_memory(self.root, ["deployment"])
        self.assertIsNone(report["results"][0]["snippet"])
        self.assertEqual("[sensitive title omitted]", report["results"][0]["title"])

    def test_token_budget_preserves_ranked_results(self) -> None:
        self.write_page(
            "notes/large.md",
            "Large Deployment Guide",
            "deployment " + "context " * 200,
        )
        report = harbor.recall_memory(
            self.root, ["deployment"], top_k=5, context_level=2, max_tokens=1
        )
        self.assertEqual(1, report["result_count"])
        self.assertEqual("notes/large.md", report["results"][0]["path"])
        self.assertIsNone(report["results"][0]["snippet"])

    def test_recall_rejects_secret_like_query_without_echo(self) -> None:
        secret = "ghp_" + "abcdefghijklmnopqrstuvwxyz123456"
        with self.assertRaisesRegex(
            harbor.HarborError, "Recall keywords rejected"
        ) as raised:
            harbor.recall_memory(self.root, [secret])
        self.assertNotIn(secret, str(raised.exception))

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
        self.assertIn("recorded_at: 2026-07-15T12:00:00Z", rendered)
        self.assertIn("valid_from: 2026-07-15T12:00:00Z", rendered)
        self.assertIn("memory_id: mem-", rendered)
        self.assertIn("agent/decisions.md", rendered)
        report = harbor.recall_memory(self.root, ["release"])
        self.assertEqual(0, report["result_count"])

    def test_capture_rejects_common_secret(self) -> None:
        with self.assertRaises(harbor.HarborError):
            harbor.capture_memory(
                self.root,
                title="Unsafe candidate",
                kind="fact",
                content="token = " + "ghp_" + "abcdefghijklmnopqrstuvwxyz123456",
            )

    def test_capture_validates_temporal_interval_and_supersession(self) -> None:
        with self.assertRaises(harbor.HarborError):
            harbor.capture_memory(
                self.root,
                title="Invalid interval",
                kind="fact",
                content="A fact with an inverted validity interval.",
                valid_from="2026-07-15",
                valid_to="2026-07-14",
            )
        _target, rendered = harbor.capture_memory(
            self.root,
            title="Replacement fact",
            kind="fact",
            content="The replacement is current.",
            subject="deployment-endpoint",
            observed_at="2026-07-15T10:00:00Z",
            supersedes=["mem-old-fact"],
            confidence=0.9,
            dry_run=True,
            now=harbor.dt.datetime(2026, 7, 15, 12, 0, 0),
        )
        self.assertIn('subject: "deployment-endpoint"', rendered)
        self.assertIn('supersedes: "mem-old-fact"', rendered)
        self.assertIn("confidence: 0.90", rendered)

    def test_temporal_snapshot_and_supersession(self) -> None:
        self.write_page(
            "notes/old-endpoint.md",
            "Old Endpoint",
            "Deployment endpoint alpha.",
            status="stale",
            metadata={
                "memory_id": "mem-old-endpoint",
                "subject": "deployment-endpoint",
                "valid_from": "2026-01-01T00:00:00Z",
                "valid_to": "2026-07-01T00:00:00Z",
            },
        )
        self.write_page(
            "notes/new-endpoint.md",
            "New Endpoint",
            "Deployment endpoint beta.",
            metadata={
                "memory_id": "mem-new-endpoint",
                "subject": "deployment-endpoint",
                "valid_from": "2026-07-01T00:00:00Z",
                "supersedes": "mem-old-endpoint",
            },
        )
        current = harbor.recall_memory(
            self.root, ["deployment", "endpoint"], include_history=True
        )
        self.assertEqual("notes/new-endpoint.md", current["results"][0]["path"])
        historical = harbor.recall_memory(
            self.root, ["deployment", "endpoint"], as_of="2026-06-01", top_k=5
        )
        paths = [item["path"] for item in historical["results"]]
        self.assertIn("notes/old-endpoint.md", paths)
        self.assertNotIn("notes/new-endpoint.md", paths)
        later = harbor.recall_memory(
            self.root, ["deployment", "endpoint"], as_of="2026-07-15", top_k=5
        )
        later_paths = [item["path"] for item in later["results"]]
        self.assertNotIn("notes/old-endpoint.md", later_paths)
        self.assertIn("notes/new-endpoint.md", later_paths)

    def test_hybrid_recall_explains_bm25_and_graph(self) -> None:
        self.write_page(
            "notes/source.md",
            "Release Source",
            "A deployment checklist links to [[notes/rollback-details]].",
        )
        self.write_page(
            "notes/rollback-details.md",
            "Rollback Details",
            "Corrective recovery steps.",
        )
        report = harbor.recall_memory(self.root, ["deployment", "checklist"], top_k=5)
        by_path = {item["path"]: item for item in report["results"]}
        self.assertIn("notes/source.md", by_path)
        self.assertIn("bm25", by_path["notes/source.md"]["explain"]["strategy_ranks"])
        self.assertIn("notes/rollback-details.md", by_path)
        self.assertIn(
            "graph", by_path["notes/rollback-details.md"]["explain"]["strategy_ranks"]
        )

    def test_audit_log_hashes_query_and_omits_content(self) -> None:
        path = harbor.append_audit_event(
            self.root,
            "recall",
            {
                "query_hash": harbor.content_fingerprint("private query"),
                "result_paths": ["notes/a.md"],
            },
        )
        content = path.read_text(encoding="utf-8")
        self.assertNotIn("private query", content)
        self.assertIn("query_hash", content)

    def test_doctor_detects_conflict_duplicate_and_review_debt(self) -> None:
        shared = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
        self.write_page(
            "notes/one.md",
            "Endpoint One",
            shared,
            metadata={
                "memory_id": "mem-endpoint-one",
                "subject": "endpoint",
                "review_after": "2026-01-01",
            },
        )
        self.write_page(
            "notes/two.md",
            "Endpoint Two",
            shared,
            metadata={"memory_id": "mem-endpoint-two", "subject": "endpoint"},
        )
        report = harbor.doctor_memory(self.root, today=harbor.dt.date(2026, 7, 15))
        codes = {finding["code"] for finding in report["findings"]}
        self.assertIn("probable-duplicate", codes)
        self.assertIn("unresolved-current-conflict", codes)
        self.assertIn("review-due", codes)


class VerificationTests(unittest.TestCase):
    def test_repository_verifies(self) -> None:
        findings, metrics = harbor.verify_repository(ROOT)
        self.assertEqual([], findings)
        self.assertGreaterEqual(metrics["knowledge_pages"], 10)

    def test_retrieval_regression_passes(self) -> None:
        report = harbor.evaluate_retrieval(
            ROOT, ROOT / "evals" / "retrieval-cases.json"
        )
        self.assertTrue(report["passed"])
        self.assertEqual(1.0, report["metrics"]["top3_recall"])

    def test_secret_scanner_detects_token(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            note = root / "notes" / "unsafe.md"
            note.parent.mkdir(parents=True)
            note.write_text(
                "token = " + "ghp_" + "abcdefghijklmnopqrstuvwxyz123456\n",
                encoding="utf-8",
            )
            findings = harbor.scan_repository(root)
        self.assertTrue(any("GitHub token" in finding for finding in findings))

    def test_secret_scanner_has_no_core_file_blind_spots(self) -> None:
        for relative in ("scripts/memory_harbor.py", "tests/test_memory_harbor.py"):
            with (
                self.subTest(relative=relative),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                target = root / relative
                target.parent.mkdir(parents=True)
                target.write_text(
                    "token = " + "ghp_" + "abcdefghijklmnopqrstuvwxyz123456\n",
                    encoding="utf-8",
                )
                findings = harbor.scan_repository(root)
                self.assertTrue(any(relative in finding for finding in findings))

    def test_scanner_detects_private_template_regression(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            note = root / "notes" / "private.md"
            note.parent.mkdir(parents=True)
            note.write_text(
                "Connect to " + "qint-" + "vm before deployment.\n", encoding="utf-8"
            )
            findings = harbor.scan_repository(root)
        self.assertTrue(
            any("private host regression" in finding for finding in findings)
        )

    def test_private_profile_allows_private_context_but_not_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            note = root / "notes" / "private.md"
            note.parent.mkdir(parents=True)
            note.write_text(
                "Connect to " + "qint-" + "vm before deployment.\n", encoding="utf-8"
            )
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
        self.assertTrue(
            any("denied path: raw/capture.txt" in finding for finding in findings)
        )

    def test_sync_verifies_after_pull_and_checks_staged_tree(self) -> None:
        events: list[str] = []

        def fake_git(_root, arguments, check=True):
            command = " ".join(arguments)
            events.append(command)
            if arguments == ["branch", "--show-current"]:
                return harbor.subprocess.CompletedProcess(arguments, 0, "main\n", "")
            if arguments == ["remote", "get-url", "origin"]:
                return harbor.subprocess.CompletedProcess(
                    arguments, 0, "https://example.invalid/repo\n", ""
                )
            if arguments == ["diff", "--cached", "--quiet"]:
                return harbor.subprocess.CompletedProcess(arguments, 0, "", "")
            return harbor.subprocess.CompletedProcess(arguments, 0, "", "")

        def fake_verify(*_args, **_kwargs):
            events.append("verify-worktree")
            return [], {"files": 1, "markdown": 1, "knowledge_pages": 1}

        def fake_staged(*_args, **_kwargs):
            events.append("verify-staged")
            return [], {"git_tree": "abc123"}

        with (
            mock.patch.object(harbor, "run_git", side_effect=fake_git),
            mock.patch.object(harbor, "verify_repository", side_effect=fake_verify),
            mock.patch.object(harbor, "verify_staged_tree", side_effect=fake_staged),
        ):
            harbor.synchronize(
                Path("."),
                "test sync",
                "origin",
                "main",
                True,
                False,
            )

        self.assertLess(
            events.index("pull --rebase --autostash origin main"),
            events.index("verify-worktree"),
        )
        self.assertLess(events.index("add -A"), events.index("verify-worktree"))
        self.assertLess(events.index("verify-worktree"), events.index("verify-staged"))


if __name__ == "__main__":
    unittest.main()
