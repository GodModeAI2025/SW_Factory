"""Fachrollen bleiben an Projekt, Auftrag, Skill und Befugnisse ihrer Basisrolle gebunden."""

import json
from pathlib import Path
from unittest.mock import patch

from test_leitstand import DeskBase

import ledger
import teams


class Groups(DeskBase):
    def edit(self, *args):
        return self.run_hf("team", "--projekt", "A", *args, "--bestaetigt")

    def test_definitions_live_in_the_right_git_and_are_pinned_to_the_job(self):
        previous = ledger.git(self.root / "A", "rev-parse", "HEAD")
        old = self.new("A")
        self.edit("--name", "schnittstelle", "--rolle", "architekt", "--skill", "hf-web", "--pflicht")
        current = self.new("A")
        other = self.new("B")
        self.edit("--name", "schnittstelle", "--entfernen")
        self.assertFalse(teams.group(self.board.get(old)))
        self.assertFalse(teams.group(self.board.get(other)))
        self.assertTrue(teams.group(self.board.get(current))["schnittstelle"]["pflicht"])
        self.assertFalse(self.run_hf("team", "--projekt", "A")["lokal"])
        self.assertEqual(ledger.git(self.root / "A", "rev-parse", "HEAD"), previous)
        self.assertEqual(ledger.git(self.root / "A", "status", "--porcelain"), "")
        blob = ledger.git(self.root / "A", "show", f"factory/stand:factory/Auftraege/{current}.json")
        self.assertIn("schnittstelle", json.loads(blob)["vorgaben"]["team"])
        self.assertNotIn("A/factory/Team.json", self.tracked())

    def test_specialist_requires_authenticated_completion_before_development(self):
        self.edit("--name", "schnittstelle", "--rolle", "architekt", "--skill", "hf-web", "--pflicht")
        key = self.new("A")
        self.run_hf("start", key)
        with self.assertRaisesRegex(ValueError, "schnittstelle"):
            self.run_hf("sitzung", key, "--bestaetigt")
        opts = ("sitzung", key, "--rolle", "schnittstelle", "--bestaetigt")
        s = self.run_hf(*opts)["session"]
        self.assertEqual(s["role"], "architekt")
        self.assertIn("hf-web", s["skills"])
        self.assertNotEqual(s["cwd"], self.board.get(key)["clone"])
        self.run_hf("abmelden", key, "--beendet")
        with self.assertRaisesRegex(ValueError, "Pflichtrolle"):
            self.run_hf("brief", key)
        s = self.run_hf(*opts)["session"]
        self.outputs[s["name"]] = f"HF_OUT {s['channel']} FERTIG Grenze bestätigt. HF_ENDE"
        self.run_hf("leitstand", "--einmal")
        self.assertEqual(self.run_hf("brief", key)["role"], "entwickler")

    def test_central_tester_must_work_on_this_tested_revision(self):
        self.run_hf("team", "--meta", "--name", "mobile", "--rolle", "tester", "--skill", "hf-swift",
                    "--pflicht", "--bestaetigt")
        for project in ("A", "B"):
            self.assertIn("mobile", self.run_hf("team", "--projekt", project)["zentral"])
        key = self.new("A")
        clone = Path(self.run_hf("start", key)["clone"])
        (clone / "test.py").write_text("a = 1")
        self.run_hf("festhalten", key, "Test")
        with patch("process_guard.test_run", return_value=type("Result", (), dict(returncode=0, stdout=b""))()):
            rev = self.run_hf("test", key, "--", "python3", "-V")["tested"]["head"]
        verdict = ("urteil", key, rev, "--von", "Lea", "--ok", "--befund", "Korrekt")
        with self.assertRaisesRegex(ValueError, "mobile"):
            self.run_hf(*verdict)
        s = self.run_hf("sitzung", key, "--rolle", "mobile", "--bestaetigt")["session"]
        self.assertEqual(s["kind"], "codex")
        self.outputs[s["name"]] = f"HF_OUT {s['channel']} FERTIG Getestet. HF_ENDE"
        self.run_hf("leitstand", "--einmal")
        self.assertIn("mobile", teams.outstanding(self.board.get(key), head="f" * 40))
        self.assertEqual(self.run_hf(*verdict)["status"], "GEPRUEFT")

    def test_invalid_assignments_never_grant_a_privileged_role(self):
        for name, role, skill in (("x", "tester", "hf-meta"), ("meta", "tester", "hf-web"),
                                  ("x", "architekt", "../secret"), ("bad name", "tester", "hf-web")):
            with self.assertRaises(ValueError):
                self.edit("--name", name, "--rolle", role, "--skill", skill)
        with self.assertRaises(ValueError):
            self.run_hf("team", "--meta", "--name", "abc", "--rolle", "tester", "--skill", "hf-swift")
        self.assertFalse((self.root / "A/factory/Team.json").exists())

    def test_new_global_specialist_cannot_break_an_existing_project_team(self):
        self.edit("--name", "ansicht", "--rolle", "reviewer", "--skill", "hf-web")
        with self.assertRaisesRegex(ValueError, "bereits lokal"):
            self.run_hf("team", "--meta", "--name", "ansicht", "--rolle", "tester", "--skill", "hf-swift",
                        "--bestaetigt")
        self.assertIn("ansicht", teams.group(self.board.get(self.new("A"))))
        self.assertNotIn("ansicht", self.run_hf("team", "--meta")["zentral"])
        self.assertTrue((self.root / "A/factory/Team.json").exists())

    def test_team_recovery_checks_pending_and_local_files(self):
        with patch("journal_git.advance", side_effect=RuntimeError("Unterbrechung")), self.assertRaises(RuntimeError):
            self.edit("--name", "ui", "--rolle", "reviewer", "--skill", "hf-web")
        with self.assertRaises(ValueError):
            self.new("A")
        self.run_hf("journal", "A", "--wiederherstellen")
        self.assertIn("ui", self.run_hf("team", "--projekt", "A")["lokal"])
        (self.root / "A/factory/Team.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.new("A")
