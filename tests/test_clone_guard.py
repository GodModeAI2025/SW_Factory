"""Lokale Repositories prüfen die Bindung eines Auftrags an seinen Arbeitsklon."""

import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from clone_guard import check
from factory import checkout, git, head


class CloneGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.home = self.directory / "Meine Kartei"
        self.home.mkdir()
        self.source = self.directory / "Quellprojekt"
        self.source.mkdir()
        git(self.source, "init", "-q", "--template=", "-b", "main")
        git(self.source, "commit", "-qm", "Start", "--allow-empty")
        key = "HF-CDEF1234"
        self.clone = self.home / key
        self.ticket = dict(id=key, repo=str(self.source), clone=str(self.clone), base=head(self.source))
        checkout(self.source, self.clone, self.ticket["base"], key)

    def rejected(self):
        with self.assertRaises((ValueError, RuntimeError)):
            check(self.home, self.ticket)

    def test_return_expected_clone_with_uncommitted_work(self):
        (self.clone / "lokal").write_text("Noch in Arbeit")
        self.assertEqual(check(self.home, self.ticket), self.clone)
        self.assertEqual((self.clone / "lokal").read_text(), "Noch in Arbeit")

    def test_rejects_directory_alias_to_source(self):
        self.clone.rename(self.directory / "Archiv")
        self.clone.symlink_to(self.source, target_is_directory=True)
        self.rejected()

    def test_copied_board_cannot_use_another_boards_clone(self):
        copy = self.directory / "Kopie"
        copy.mkdir()
        with self.assertRaises((ValueError, RuntimeError)):
            check(copy, self.ticket)

    def test_rejects_missing_clone_directory(self):
        self.clone.rename(self.directory / "Archiv")
        self.rejected()
        self.assertFalse(self.clone.exists())

    def test_rejects_change_in_source_base(self):
        git(self.source, "commit", "-qm", "Projektbasis geändert", "--allow-empty")
        self.rejected()

    def test_rejects_another_branch_with_same_commit(self):
        git(self.clone, "switch", "-qc", "experiment")
        self.rejected()

    def test_rejects_detached_head(self):
        git(self.clone, "switch", "-q", "--detach")
        self.rejected()

    def test_rejects_unrelated_history_on_the_right_branch(self):
        tree = git(self.clone, "rev-parse", "HEAD^{tree}")
        unrelated = git(self.clone, "commit-tree", tree, "-m", "Unabhängige Historie")
        git(self.clone, "update-ref", "HEAD", unrelated)
        self.rejected()

    def test_rejects_new_remote_without_contacting_it(self):
        git(self.clone, "remote", "add", "origin", self.source.as_uri())
        self.rejected()

    def test_rejects_git_dir_symlink_even_with_valid_branch(self):
        moved = self.directory / "Metadaten"
        metadata = self.clone / ".git"
        metadata.rename(moved)
        metadata.symlink_to(moved, target_is_directory=True)
        self.rejected()

    def test_rejects_worktree_redirected_by_local_config(self):
        git(self.clone, "config", "--local", "core.worktree", str(self.source))
        self.rejected()

    def test_rejects_borrowed_object_store(self):
        info = self.clone / ".git" / "objects" / "info"
        info.mkdir(exist_ok=True)
        (info / "alternates").write_text(str(self.source / ".git" / "objects") + "\n")
        self.rejected()
