"""Verwaltete Arbeitskopien. Reale Git-Commits nur in den Testverzeichnissen."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
from test_control import Managed, good

import factory as f
import ledger
import skill_library


class LocalCommit(Managed):
    def setUp(self):
        super().setUp()
        self.register("Anderer Name")
        load = patch("capacity.measure", return_value=good())
        load.start()
        self.addCleanup(load.stop)
        self.key = self.new("Anderer Name", "src/neu.py")
        self.clone = Path(self.run_hf("start", self.key)["clone"])
        (self.clone / "src").mkdir()
        (self.clone / "src/neu.py").write_text("n=1\n")

    def test_operator_commits_only_the_scoped_file_in_named_clone(self):
        before = f.head(self.root / "Anderer Name")
        t = self.run_hf("festhalten", self.key, "Neue Summe")
        self.assertEqual(f.head(self.root / "Anderer Name"), before)
        self.assertEqual(f.git(self.clone, "log", "-1", "--format=%an %ae"), "Anderer Name a@example.invalid")
        self.assertEqual(f.git(self.clone, "show", "--format=", "--name-only", "HEAD"), "src/neu.py")
        self.assertEqual(t["status"], "AKTIV")
        self.assertEqual(f.git(self.clone, "status", "--porcelain"), "")

    def test_no_hidden_or_foreign_stage(self):
        (self.clone / "fremd").write_text("extra")
        with self.assertRaises(ValueError):
            self.run_hf("festhalten", self.key, "Übernahme")
        self.assertFalse(f.git(self.clone, "diff", "--cached", "--name-only"))
        (self.clone / "fremd").unlink()
        f.git(self.clone, "add", "src/neu.py")
        with self.assertRaises(ValueError):
            self.run_hf("festhalten", self.key, "Vorgemerkt")
        self.assertEqual(f.git(self.clone, "diff", "--cached", "--name-only"), "src/neu.py")

    def test_explicit_central_codex_model(self):
        self.run_hf(
            "modelle",
            "--opus",
            "anthropic/claude-opus-abc",
            "--sonnet",
            "anthropic/claude-sonnet-abc",
            "--codex",
            "my-codex",
        )
        for role in ["tester", "reviewer"]:
            self.assertEqual(skill_library.select([], "GETESTET", role)["resolved"], "my-codex")
        before = f.head(self.root)
        with self.assertRaises(ValueError):
            self.run_hf("modelle", "--opus", "x/opus", "--sonnet", "x/sonnet", "--codex", "--kein modell")
        self.assertEqual(f.head(self.root), before)


class SubprocessAccess(unittest.TestCase):
    def test_git_does_not_inherit_model_github_or_herdr_credentials(self):
        names = (
            "GH_TOKEN",
            "GITHUB_TOKEN",
            "HF_ANTHROPIC_API_KEY",
            "HF_OPENAI_API_KEY",
            "HERDR_SOCKET_PATH",
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "SSH_AUTH_SOCK",
        )
        with patch.dict(os.environ, {k: "example" for k in names}), patch("ledger.sp.run") as git:
            git.return_value.returncode = 0
            git.return_value.stdout = b""
            ledger.git_bytes(Path("."), "status")
            env = git.call_args.kwargs["env"]
            self.assertFalse(set(names) & set(env))
            self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "file")
