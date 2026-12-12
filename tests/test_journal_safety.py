"""Projektgrenze bei Änderungen und Unterbrechungen mit echten Git-Ordnern."""

from unittest.mock import patch

import _paths  # noqa: F401
from test_control import Managed, good

import factory as f
import journal_git as j


class Safety(Managed):
    def setUp(self):
        super().setUp()
        self.register("Projekt Eins")
        self.repo = self.root / "Projekt Eins"
        self.area = self.repo / ".git/herdr-factory"
        self.key = self.new(self.repo.name)
        pressure = patch("capacity.measure", return_value=good())
        pressure.start()
        self.addCleanup(pressure.stop)

    def test_two_named_clones_belong_to_different_lanes(self):
        other = self.new(self.repo.name, "a.py")
        for key in (self.key, other):
            t = self.run_hf("start", key)
            c = self.area / key / self.repo.name
            self.assertEqual(self.board.checked(t), c)
            self.assertFalse((c / "factory").exists())
            self.assertEqual(f.git(c, "branch", "--show-current"), "ticket/" + key)
        self.assertNotEqual(self.board.get(self.key)["clone"], self.board.get(other)["clone"])

    def test_modified_definition_stops_before_creating_a_clone(self):
        definition = self.repo / "factory/AGENTS.md"
        definition.write_text("Veränderte Regeln")
        with self.assertRaises(ValueError):
            self.run_hf("start", self.key)
        self.assertFalse((self.area / self.key).exists())
        self.run_hf("sichern", "--projekt", self.repo.name)
        self.assertEqual(self.run_hf("start", self.key)["status"], "AKTIV")

    def test_cannot_rebind_journal_to_another_remote(self):
        self.run_hf("archivieren", self.key, "--bestaetigt")
        f.git(self.repo, "remote", "add", "origin", "https://github.com/Test/Fremd.git")
        with self.assertRaises(ValueError):
            self.run_hf("projekt", self.repo.name, "--autor", "A", "--email", "a@example.invalid", "--wechsel")

    def fail_during(self, method):
        old = f.git(self.repo, "rev-parse", j.BRANCH)
        with (
            patch(method, side_effect=RuntimeError("Unterbrechung")),
            self.assertRaisesRegex(RuntimeError, "Unterbrechung"),
        ):
            self.run_hf("frage", self.key, "Welcher Weg?")
        self.assertTrue((self.area / "vorgang.json").is_file())
        return old

    def recover(self):
        with self.assertRaises(ValueError):
            self.run_hf("journal", self.repo.name)
        saved = self.run_hf("journal", self.repo.name, "--wiederherstellen")
        self.assertEqual(saved["commit"], f.git(self.repo, "rev-parse", j.BRANCH))
        self.assertFalse((self.area / "vorgang.json").exists())
        self.assertEqual(self.board.get(self.key)["pending"]["text"], "Welcher Weg?")
        self.assertEqual(self.run_hf("journal", self.repo.name)["wiederhergestellt"], 0)

    def test_recover_intent_before_update_ref(self):
        old = self.fail_during("journal_git.advance")
        self.assertEqual(old, f.git(self.repo, "rev-parse", j.BRANCH))
        self.recover()

    def test_recover_intent_after_update_ref(self):
        old = self.fail_during("project_journal.finish")
        self.assertNotEqual(old, f.git(self.repo, "rev-parse", j.BRANCH))
        self.recover()

    def test_external_change_during_interruption_not_replayed(self):
        old = self.fail_during("journal_git.advance")
        foreign = f.head(self.repo)
        f.git(self.repo, "update-ref", j.BRANCH, foreign, old)
        with self.assertRaises(ValueError):
            self.run_hf("journal", self.repo.name, "--wiederherstellen")
        self.assertEqual(f.git(self.repo, "rev-parse", j.BRANCH), foreign)
        self.assertTrue((self.area / "vorgang.json").exists())

    def test_import_never_creates_a_clone_on_invalid_journal(self):
        self.run_hf("start", self.key)
        self.run_hf("pause", self.key)
        dest = self.root.parent / "Transfer"
        self.run_hf("export", self.key, str(dest))
        other = self.root.parent / "Empfang"
        import setup_factory

        setup_factory.install(other)
        f.git(other, "clone", "--single-branch", "--no-local", str(self.repo), self.repo.name)
        self.root = other
        copy = other / self.repo.name
        f.git(copy, "remote", "remove", "origin")
        self.run_hf("projekt", self.repo.name, "--lokal", "--autor", "A", "--email", "a@example.invalid")
        (copy / "factory/AGENTS.md").write_text("abweichend")
        with self.assertRaises(ValueError):
            self.run_hf("import", str(dest), self.repo.name)
        self.assertFalse((copy / ".git/herdr-factory" / self.key).exists())
