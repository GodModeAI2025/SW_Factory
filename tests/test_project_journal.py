"""Echte Projekt-Gits. Keine Modellaufrufe und keine Veröffentlichungen."""

import json
import os
from pathlib import Path
from unittest.mock import patch

import _paths  # noqa: F401
from test_control import Managed, good
from test_leitstand import DeskBase

import factory as f
import ledger

BRANCH = "refs/heads/factory/stand"
ERRORS = (ValueError, RuntimeError)


class Journal(Managed):
    def source(self, name="A", fmt="sha1"):
        p = self.root / name
        p.mkdir()
        f.git(p, "init", "--template=", "-q", "-b", "projekt", "--object-format=" + fmt)
        (p / "code").write_text("eins")
        f.git(p, "add", "code")
        f.git(p, "commit", "-qm", "Ursprung")
        return p

    def bind(self, name="A", *options):
        return self.run_hf(
            "projekt", name, "--lokal", "--autor", "Autor " + name, "--email", "a@example.invalid", *options
        )

    def test_journal_preserves_code_index_head_config_and_staged_work(self):
        p = self.source("App A")
        (p / "code").write_text("vorgemerkt")
        f.git(p, "add", "code")
        (p / "code").write_text("noch in Arbeit")
        (p / "privat").write_text("BLEIBT PRIVAT")
        exclude = p / ".git/info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_bytes(b"/logs/\r\n# eigene Zeile")

        def snap():
            return [
                f.head(self.root),
                f.head(p),
                f.git(p, "branch", "--show-current"),
                f.git(p, "status", "--porcelain"),
                *((p / x).read_bytes() for x in (".git/index", ".git/config", "code")),
            ]

        before = snap()
        with patch.dict(os.environ, GIT_AUTHOR_NAME="Fremd", GIT_COMMITTER_EMAIL="falsch@example.invalid"):
            self.bind("App A")
            first = f.git(p, "rev-parse", BRANCH)
            key = self.new()
            self.run_hf("frage", key, "Welcher Name?")
        self.assertEqual(before, snap())
        self.assertTrue(exclude.read_bytes().startswith(b"/logs/\r\n# eigene Zeile\n"))
        self.assertEqual(f.git(p, "rev-list", "--max-parents=0", BRANCH), first)
        self.assertNotEqual(first, f.head(p))
        self.assertEqual(
            set(f.git(p, "log", "--format=%an %ae %cn %ce", BRANCH).splitlines()),
            {"Autor App A a@example.invalid Autor App A a@example.invalid"},
        )
        files = f.git(p, "ls-tree", "-r", "--name-only", BRANCH).splitlines()
        self.assertTrue(all(x.startswith("factory/") for x in files))
        self.assertIn("factory/AGENTS.md", files)
        self.assertIn("factory/Auftraege/" + key + ".json", files)
        self.assertIn("Welcher Name?", f.git(p, "show", BRANCH + ":factory/Auftraege/" + key + ".json"))
        self.assertFalse(any((self.root / x).exists() for x in ["Leitung", "Handoffs", "Auftraege"]))

    def test_abort_before_overwriting_reserved_folder_branch_or_symlink(self):
        for name, kind in [("P1", "folder"), ("P2", "branch"), ("P3", "link"), ("P4", "index"), ("P5", "case")]:
            p = self.source(name)
            folder = p / "factory"
            if kind == "folder":
                folder.mkdir()
                (folder / "AGENTS.md").write_text("Fremde Datei")
            if kind == "branch":
                f.git(p, "branch", "factory/stand")
            if kind == "link":
                folder.symlink_to(self.root)
            if kind == "index":
                folder.write_text("reserviert")
                f.git(p, "add", "factory")
                folder.unlink()
            if kind == "case":
                (p / "Factory").mkdir()
            before = f.git(p, "status", "--porcelain"), f.git(p, "show-ref")
            with self.subTest(case=kind), self.assertRaises(ERRORS):
                self.bind(name)
            self.assertEqual(before, (f.git(p, "status", "--porcelain"), f.git(p, "show-ref")))
            self.assertFalse((self.root / ".herdr-factory/projekte" / (name + ".json")).exists())
            if kind == "folder":
                self.assertEqual((folder / "AGENTS.md").read_text(), "Fremde Datei")

    def test_journal_repair_recreates_only_missing_files(self):
        self.register("A")
        key = self.new("A")
        p = self.root / "A"
        file = p / "factory/Auftraege" / (key + ".json")
        old = file.read_bytes()
        file.unlink()
        self.run_hf("journal", "A", "--wiederherstellen")
        self.assertEqual(file.read_bytes(), old)
        file.write_text("manuelle Änderung")
        with self.assertRaises(ERRORS):
            self.run_hf("journal", "A", "--wiederherstellen")
        with self.assertRaises(ERRORS):
            self.run_hf("frage", key, "Was tun?")
        self.assertEqual(file.read_text(), "manuelle Änderung")
        self.assertEqual(self.board.get(key)["status"], "BEREIT")

    def test_unexpected_journal_tip_blocks_new_actions(self):
        self.register("A")
        p = self.root / "A"
        before = f.head(p)
        branch = f.git(p, "rev-parse", BRANCH)
        f.git(p, "update-ref", BRANCH, before, branch)
        with self.assertRaises(ERRORS):
            self.new("A")
        self.assertEqual(f.git(p, "rev-parse", BRANCH), before)
        self.assertFalse(self.run_hf("liste"))

    def test_reserved_names_invalid_only_at_project_root(self):
        self.register("A")
        for path in ["factory", "Factory/secret", "FACTORY/Handoffs/a.md"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.new("A", path)
        self.new("A", "src/factory/parser.py")

    def test_sha256_and_clone_without_journal_objects(self):
        p = self.source(fmt="sha256")
        self.bind()
        key = self.new("A")
        tip = f.git(p, "rev-parse", BRANCH)
        self.assertEqual(len(tip), 64)
        with patch("capacity.measure", return_value=good()):
            clone = Path(self.run_hf("start", key)["clone"])
        self.assertTrue(clone.is_relative_to(p / ".git/herdr-factory"))
        self.assertFalse((clone / "factory").exists())
        self.assertFalse(f.git(clone, "remote"))
        with self.assertRaises(RuntimeError):
            f.git(clone, "cat-file", "-e", tip)
        self.assertEqual(f.head(clone), f.head(p))

    def test_import_of_known_journal_is_explicit_and_never_resumes_work(self):
        p = self.source()
        self.bind()
        key = self.new("A")
        other = self.root.parent / "Andere"
        import setup_factory

        setup_factory.install(other)
        f.git(other, "clone", "--no-local", str(p), "A")
        f.git(other / "A", "remote", "remove", "origin")
        bundle = self.root.parent / "Journal.bundle"
        f.git(p, "bundle", "create", str(bundle), BRANCH)
        f.git(other / "A", "fetch", str(bundle), BRANCH + ":" + BRANCH)
        self.root = other
        with self.assertRaises(ERRORS):
            self.bind()
        self.bind("A", "--journal-uebernehmen")
        self.assertEqual(f.git(other / "A", "rev-parse", BRANCH), f.git(p, "rev-parse", BRANCH))
        self.assertTrue((other / "A/factory/Auftraege" / (key + ".json")).exists())
        self.assertEqual(self.run_hf("liste"), [])
        self.assertFalse(self.run_hf("meta")["aktiv"])

    def test_profile_change_applies_only_to_new_journal_commits(self):
        self.register("A")
        old = self.new("A")
        self.run_hf("archivieren", old, "--bestaetigt")
        self.run_hf("projekt", "A", "--wechsel", "--lokal", "--autor", "Neu", "--email", "neu@example.invalid")
        self.new("A")
        self.assertEqual(f.git(self.root / "A", "log", "-2", "--format=%an", BRANCH).splitlines(), ["Neu", "A"])


class JournalDesk(DeskBase):
    def test_handoff_and_raw_issue_stay_in_the_right_project(self):
        root_head = f.head(self.root)
        key, s = self.worker()
        t = self.board.get(key)
        t["issue"] = {"url": "https://github.com/Test/A/issues/1", "body": "NICHT_VERSIONIEREN"}
        self.board.save(t, "verknüpft")
        self.run_hf("abmelden", key, "--beendet", "--notiz", "NUR_IN_PROJEKT_A")
        p = self.root / "A"
        h = "factory/Handoffs/" + key + ".md"
        self.assertEqual(ledger.git_bytes(p, "show", BRANCH + ":" + h), (p / h).read_bytes())
        self.assertIn("NUR_IN_PROJEKT_A", (p / h).read_text())
        self.assertTrue(Path(s["cwd"]).is_relative_to(p / ".git/herdr-factory"))
        self.assertEqual(root_head, f.head(self.root))
        self.assertNotIn(key, f.git(self.root / "B", "ls-tree", "--name-only", "-r", BRANCH))
        with (
            patch("issue_ops.github"),
            patch(
                "issue_bridge.activity",
                return_value={"fingerprint": "f1", "anzahl": 1, "letzter_hinweis": "KOMMENTAR_NUR_IN_A"},
            ),
        ):
            self.run_hf("leitstand", "--einmal")
        for folder in (self.root / ".herdr-factory", self.root / "B/factory", self.root / "B/.git/herdr-factory"):
            for file in folder.rglob("*"):
                if file.is_file():
                    for private in [b"NICHT_VERSIONIEREN", b"NUR_IN_PROJEKT_A", b"KOMMENTAR_NUR_IN_A"]:
                        self.assertNotIn(private, file.read_bytes(), str(file))
        self.assertIn("NICHT_VERSIONIEREN", json.dumps(self.board.get(key)))
        self.assertNotIn("NICHT_VERSIONIEREN", f.git(p, "show", BRANCH + ":factory/Auftraege/" + key + ".json"))

    def test_saving_one_project_definition_does_not_change_its_neighbour(self):
        p = self.root / "A"
        file = p / "factory/AGENTS.md"
        file.write_text(file.read_text() + "\nNur A.\n")
        with self.assertRaises(ValueError):
            self.run_hf("orchestrator", "A", "--bestaetigt")
        self.run_hf("sichern", "--projekt", "A")
        self.assertIn("Nur A.", f.git(p, "show", BRANCH + ":factory/AGENTS.md"))
        self.assertNotIn("Nur A.", f.git(self.root / "B", "show", BRANCH + ":factory/AGENTS.md"))
        lead = self.run_hf("orchestrator", "A", "--bestaetigt")
        self.assertEqual(lead["cwd"], str(p / "factory"))
        self.assertIn("Nur A.", self.prompts[-1][1])
