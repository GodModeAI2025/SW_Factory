"""Werkzeugdaten sind deklarativ. Nur feste Versionsaufrufe und explizite Entscheidungen."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_leitstand import DeskBase
from test_flow_base import git

import toolchain
import process_guard
import runtime_files


class Requirements(DeskBase):
    def package(self):
        key = self.new("A")
        self.run_hf("werkzeug", key, "node", "22", "--grund", "Test")
        empty = self.run_hf("laufzeit", key)
        self.assertIsNone(empty["sha256"])
        src = Path(empty["programm"])
        src.parent.mkdir()
        src.write_text("#!/bin/sh\nprintf 'v22.1.0\\n'\n")
        src.chmod(0o755)
        return key, src, self.run_hf("laufzeit", key)["sha256"]

    def test_project_local_approval_is_rechecked_and_does_not_change_another_job(self):
        key, src, digest = self.package()
        other = self.new("B")
        with patch("toolchain.version", return_value="21.2.0"), self.assertRaisesRegex(ValueError, "nicht bestätigt"):
            self.run_hf("laufzeit", key, "--sha256", digest, "--bestaetigt")
        with patch("toolchain.version", return_value="22.1.0"):
            self.run_hf("laufzeit", key, "--sha256", digest, "--bestaetigt")
        self.assertNotIn("pakete", self.board.get(other))
        self.run_hf("start", other)
        s = self.run_hf("sitzung", other, "--bestaetigt")["session"]
        self.assertFalse((Path(s["runner"]) / runtime_files.FOLDER).exists())
        self.run_hf("start", key)
        src.write_text("#!/bin/sh\nexit 0")
        with self.assertRaisesRegex(ValueError, "verändert"):
            self.run_hf("sitzung", key, "--bestaetigt")
        self.assertEqual(len(self.panes), 1)

    def test_no_external_reference_or_silent_replacement(self):
        key, src, digest = self.package()
        src.write_text("changed")
        with patch("toolchain.version", side_effect=AssertionError), self.assertRaisesRegex(ValueError, "Prüfsumme"):
            self.run_hf("laufzeit", key, "--sha256", digest, "--bestaetigt")
        (src.parent / "other").symlink_to(self.root / "privat.txt")
        with self.assertRaisesRegex(ValueError, "Verweis"):
            self.run_hf("laufzeit", key)
        self.assertEqual(self.board.get(key)["status"], "WARTET")

    def test_scans_only_committed_root_files_without_executing_them(self):
        repo = self.root / "A"
        (repo / ".nvmrc").write_text("v22")
        (repo / "package.json").write_text('{"engines":{"node":">=22"},"scripts":{"install":"touch surprise"}}')
        (repo / ".tool-versions").write_text("java 21\nnodejs 22.1\n")
        (repo / "pyproject.toml").write_text('[project]\nrequires-python = ">=3.10,<4"')
        (repo / "global.json").write_text('{"sdk":{"version":"8.0.100"}}')
        (repo / ".python-version").symlink_to(self.root / "privat.txt")
        (repo / ".java-version").write_text("$(touch surprise)")
        git(repo, "add", "--", ".nvmrc", "package.json", ".tool-versions", "pyproject.toml", "global.json",
            ".python-version", ".java-version")
        git(repo, "commit", "-qm", "Laufzeiten")
        (repo / ".nvmrc").write_text("19")
        with patch("toolchain.version", side_effect=AssertionError):
            data = self.run_hf("umgebung", "A")
            job = self.board.get(self.new("A"))
        docs = data["vorgaben"]
        self.assertEqual(job["vorgaben"]["umgebung"], docs)
        self.assertIn({"datei": ".nvmrc", "werkzeug": "node", "version": "22"}, docs)
        self.assertIn({"datei": "global.json", "werkzeug": "dotnet", "version": "8.0.100"}, docs)
        self.assertEqual(len([v for v in docs if "hinweis" in v]), 2)
        self.assertNotIn("privat", str(docs))
        self.assertNotIn("surprise", str(docs))
        self.assertFalse((repo / "surprise").exists())
        self.assertFalse(self.run_hf("umgebung", "B")["vorgaben"])
        with patch("toolchain.version", return_value="3.11.3") as check:
            measured = self.run_hf("umgebung", "A", "--pruefen")
            self.assertEqual(check.call_count, 4)
            self.assertIn("passt", str(measured["vorgaben"]))

    def test_missing_tool_is_a_question_and_never_a_shell_operation(self):
        key, s = self.worker()
        self.outputs[s["name"]] = f"HF_OUT {s['channel']} WERKZEUG java 21 Build benötigt ein neues JDK. HF_ENDE"
        self.run_hf("leitstand", "--einmal")
        pending = self.board.get(key)["pending"]
        self.assertEqual(pending["werkzeug"]["name"], "java")
        self.assertFalse(self.board.get(key)["session"])
        with self.assertRaises(ValueError):
            self.run_hf("antwort", pending["key"], "Installer ausführen")
        self.run_hf("antwort", pending["key"], "bereit")
        with patch("toolchain.version", return_value="17.0.1"), self.assertRaisesRegex(ValueError, "java 21"):
            self.run_hf("start", key)
        with patch("toolchain.version", return_value="21.0.5"):
            self.assertEqual(self.run_hf("start", key)["status"], "AKTIV")
        self.assertEqual(len(self.panes), 1)

    def test_alternative_needs_a_reason_and_does_not_add_a_capability(self):
        key = self.new("A")
        for name, value in (("node", "22;echo"), ("curl", "1"), ("/tmp/test", "2")):
            with self.assertRaises(ValueError):
                self.run_hf("werkzeug", key, name, value, "--grund", "Test")
        item = self.run_hf("werkzeug", key, "python", "3.11", "--grund", "Test")
        with self.assertRaises(ValueError):
            self.run_hf("antwort", item["pending"]["key"], "Alternative")
        self.run_hf("antwort", item["pending"]["key"], "Alternative vorhandenes Skript verwenden")
        with patch("toolchain.version", side_effect=AssertionError):
            self.run_hf("start", key)
        self.assertIn("vorhandenes Skript", self.run_hf("brief", key)["prompt"])

    def test_exact_and_range_checks_never_claim_unsupported_syntax(self):
        self.assertEqual(toolchain.compare("21.0.1", "21"), "passt")
        self.assertEqual(toolchain.compare("21.0.1", "21.0.2"), "abweichend")
        self.assertEqual(toolchain.compare("3.9", ">=3.10,<4"), "abweichend")
        self.assertEqual(toolchain.compare("4.1", ">=3.10,<4"), "abweichend")
        self.assertEqual(toolchain.compare("3.13", ">=3.10,<4"), "passt")
        self.assertEqual(toolchain.compare("22.1", "^22"), "manuell prüfen")
        self.assertEqual(toolchain.compare(None, "22"), "nicht nachgewiesen")


@unittest.skipUnless(os.getenv("HF_GUARD_TEST") == "1", "Geschützter Suchpfad auf macOS")
class ToolProbe(unittest.TestCase):
    def test_version_probe_and_test_share_read_only_selected_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            area = Path(tmp).resolve()
            package = runtime_files.source(area, "node", "22")
            exe = package / "bin/node"
            exe.parent.mkdir(parents=True)
            exe.write_text("#!/bin/sh\nprintf 'v22.1.0\\n'\n")
            exe.chmod(0o755)
            (package / "bin/git").write_text("Kein Programm")
            digest = runtime_files.fingerprint(package, "node")
            self.assertEqual(toolchain.version("node", (area, "22", digest)), "22.1.0")
            folder = area / "test"
            work = folder / "arbeit"
            work.mkdir(parents=True)
            runtime_files.stage(folder, area, {"node": "22"}, {"node": digest})
            run = process_guard.test_run(["/bin/sh", "-c",
                'node --version && test "$(command -v git)" != "$1/bin/git" && '
                '! /bin/cat "$2" && ! /usr/bin/touch "$1/node/blocked"', "test", str(folder / runtime_files.FOLDER),
                str(exe)], work)
            self.assertEqual(run.returncode, 0, run.stdout)
            self.assertIn(b"v22.1.0", run.stdout)
            self.assertFalse((folder / runtime_files.FOLDER / "node/blocked").exists())
            self.assertFalse((folder / runtime_files.FOLDER / "bin/git").exists())

    def test_apple_command_line_tools_python(self):
        self.assertEqual(toolchain.compare(toolchain.version("python"), ">=3"), "passt")
