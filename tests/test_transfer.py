"""Integrationstests für die Übergabe mit lokalen Git-Repositories."""

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from transfer import export_ticket, import_ticket


def git(repo, *args):
    env = {
        "PATH": os.environ["PATH"],
        "TMPDIR": tempfile.gettempdir(),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_ALLOW_PROTOCOL": "file",
    }
    return subprocess.check_output(
        ["git", "-C", str(repo), "-c", "user.name=Transfer Test", "-c", "user.email=transfer@example.invalid", *args],
        env=env,
        text=True,
    ).strip()


class TransferTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "Projekt"
        self.package = root / "Übergabe 1"
        self.target = root / "neuer Klon"
        self.repo.mkdir()
        git(self.repo, "init", "--quiet", "--template=", "-b", "main")
        self.file = self.repo / "test.txt"
        self.file.write_text("Start")
        git(self.repo, "add", "test.txt")
        git(self.repo, "commit", "-qm", "Start")
        self.base = git(self.repo, "rev-parse", "HEAD")
        self.file.write_text("Ergebnis")
        git(self.repo, "commit", "-qam", "Änderung")
        self.head = git(self.repo, "rev-parse", "HEAD")
        self.ticket = {
            "id": "HF-7A09C234",
            "title": "Übergabe",
            "base": self.base,
            "scope": ["test.txt"],
            "history": [{"text": "Frage offen"}],
            "project": "test",
        }

    def test_roundtrip_without_source_or_remote(self):
        git(self.repo, "remote", "add", "origin", "https://example.invalid/repo.git")
        export_ticket(self.repo, self.package, self.ticket)
        bundle = self.package / "history.bundle"
        meta = (self.package / "ticket.json").read_text(encoding="utf-8")
        self.assertIn(hashlib.sha256(bundle.read_bytes()).hexdigest(), meta)
        self.assertNotIn(str(self.repo), meta)
        self.assertNotIn("example.invalid", meta)
        self.repo.rename(self.repo.with_name("verschoben"))
        self.assertEqual(import_ticket(self.package, self.target), self.ticket)
        self.assertEqual(git(self.target, "rev-parse", "HEAD"), self.head)
        self.assertEqual(git(self.target, "rev-parse", "HEAD^"), self.base)
        self.assertEqual(git(self.target, "branch", "--show-current"), "ticket/HF-7A09C234")
        self.assertEqual(git(self.target, "remote"), "")
        self.assertEqual(git(self.target, "status", "--porcelain"), "")
        self.assertEqual((self.target / "test.txt").read_text(), "Ergebnis")

    def test_refuses_uncommitted_changes(self):
        for state in ("neu", "geändert", "vorgemerkt"):
            with self.subTest(state=state):
                if state == "neu":
                    (self.repo / "neu").write_text("neu")
                else:
                    (self.repo / "neu").unlink(missing_ok=True)
                    self.file.write_text("anders")
                    if state == "vorgemerkt":
                        git(self.repo, "add", "test.txt")
                dest = self.package.with_name(state)
                with self.assertRaises((ValueError, RuntimeError)):
                    export_ticket(self.repo, dest, self.ticket)
                self.assertFalse(dest.exists())

    def test_requires_full_history(self):
        shallow = self.repo.with_name("flach")
        git(self.repo, "clone", "--quiet", "--depth=1", self.repo.as_uri(), str(shallow))
        with self.assertRaises((ValueError, RuntimeError)):
            export_ticket(shallow, self.package, dict(self.ticket, base=self.head))
        self.assertFalse(self.package.exists())

    def test_rejects_non_ancestor_base_and_non_commit(self):
        tree = git(self.repo, "rev-parse", "HEAD^{tree}")
        other = git(self.repo, "commit-tree", tree, "-m", "Unabhängig")
        for i, base in enumerate((other, tree, self.base[:8], "HEAD", "0" * 40)):
            with self.subTest(base=base):
                dest = self.package.with_name(str(i))
                with self.assertRaises((ValueError, RuntimeError)):
                    export_ticket(self.repo, dest, dict(self.ticket, base=base))
                self.assertFalse(dest.exists())

    def test_rejects_invalid_id(self):
        with self.assertRaises((ValueError, RuntimeError)):
            export_ticket(self.repo, self.package, dict(self.ticket, id="../test"))
        self.assertFalse(self.package.exists())

    def test_no_export_into_source(self):
        with self.assertRaises((ValueError, RuntimeError)):
            export_ticket(self.repo, self.repo / "Paket", self.ticket)
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_never_overwrites_existing_directory(self):
        export_ticket(self.repo, self.package, self.ticket)
        marker = self.package / "ticket.json"
        original = marker.read_bytes()
        with self.assertRaises((ValueError, RuntimeError)):
            export_ticket(self.repo, self.package, self.ticket)
        self.assertEqual(marker.read_bytes(), original)
        self.target.mkdir()
        with self.assertRaises((ValueError, RuntimeError)):
            import_ticket(self.package, self.target)
        self.assertEqual(list(self.target.iterdir()), [])

    def test_import_rejects_bad_hash_or_changed_head_or_base(self):
        export_ticket(self.repo, self.package, self.ticket)
        meta = self.package / "ticket.json"
        original = json.loads(meta.read_text(encoding="utf-8"))
        # Auch eine gültige Git-ID aus demselben Bundle ist nicht der vereinbarte HEAD.
        for change in (
            {"head": self.base},
            {"sha256": "0" * 64},
            {"ticket": dict(self.ticket, base="a" * 40)},
            {"ticket": dict(self.ticket, title="Verändert")},
            {"ticket": dict(self.ticket, id="falsch")},
        ):
            with self.subTest(field=change):
                self.target = self.target.with_name(self.target.name + "-neu")
                meta.write_text(json.dumps({**original, **change}), encoding="utf-8")
                with self.assertRaises((ValueError, RuntimeError)):
                    import_ticket(self.package, self.target)
                self.assertFalse(self.target.exists())

    def test_import_rejects_corrupted_bundle(self):
        export_ticket(self.repo, self.package, self.ticket)
        with (self.package / "history.bundle").open("ab") as bundle:
            bundle.write(b"zusatz")
        with self.assertRaises((ValueError, RuntimeError)):
            import_ticket(self.package, self.target)
        self.assertFalse(self.target.exists())

    def test_import_rejects_broken_manifest(self):
        export_ticket(self.repo, self.package, self.ticket)
        for meta in ([], {}, {"head": "-h", "ticket": None}):
            with self.subTest(meta=meta):
                (self.package / "ticket.json").write_text(json.dumps(meta), encoding="utf-8")
                with self.assertRaises((ValueError, RuntimeError)):
                    import_ticket(self.package, self.target)
                self.assertFalse(self.target.exists())

    def test_sha256_repository_roundtrip(self):
        repo = self.repo.with_name("sha256")
        repo.mkdir()
        git(repo, "init", "--quiet", "--template=", "-b", "main", "--object-format=sha256")
        git(repo, "commit", "-qm", "Start", "--allow-empty")
        base = git(repo, "rev-parse", "HEAD")
        export_ticket(repo, self.package, dict(self.ticket, base=base))
        import_ticket(self.package, self.target)
        self.assertEqual(git(self.target, "rev-parse", "HEAD"), base)

    def test_refuses_changes_hidden_from_status(self):
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                self.file.write_text("Ergebnis")
                git(self.repo, "update-index", flag, "test.txt")
                self.file.write_text("lokal geändert")
                dest = self.package.with_name(flag)
                with self.assertRaises((ValueError, RuntimeError)):
                    export_ticket(self.repo, dest, self.ticket)
                self.assertFalse(dest.exists())
                git(self.repo, "update-index", "--no-" + flag[2:], "test.txt")
