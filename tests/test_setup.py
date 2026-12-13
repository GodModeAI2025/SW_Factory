"""Check installation in isolation using a CLI recorder in a disposable package."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
RECORDER = """import json, sys
from pathlib import Path
root = Path(sys.argv[2])
with (root/'calls.txt').open('a') as log:
    print(json.dumps(sys.argv), file=log)
"""


class InstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.package = self.base / "Quellpaket"
        self.package.mkdir()
        self.target = self.base / "Neue Fabrik"
        for name in ("hf", "Einrichten.command", "src/setup_factory.py"):
            self.assertTrue(os.access(SOURCE / name, os.R_OK), name + " fehlt")
        for p in (
            SOURCE / "hf",
            SOURCE / "Einrichten.command",
            *(SOURCE / n for n in (".gitignore", ".hf-root", "AGENTS.md", "betrieb.json", "LICENSE")),
        ):
            shutil.copy2(p, self.package)
        shutil.copytree(SOURCE / "src", self.package / "src")
        (self.package / "src/factory.py").write_text(RECORDER)
        shutil.copytree(SOURCE / "01-ADRs", self.package / "01-ADRs")
        shutil.copytree(SOURCE / "00-Skills", self.package / "00-Skills")
        (self.package / "src/privat.py").write_text("privat")
        (self.package / ".herdr-factory").mkdir()
        (self.package / ".herdr-factory/person.json").write_text("privat")

    def cli(self, path, *args, data="", fail=False):
        result = subprocess.run([path, *args], cwd=self.base, input=data, text=True, capture_output=True, timeout=15)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode == 0, not fail, result.stderr + result.stdout)
        return result

    def calls(self, folder):
        return [json.loads(s) for s in (folder / "calls.txt").read_text().splitlines()]

    def test_source_git_reports_new_code_and_docs_but_no_project_or_runtime_files(self):
        self.cli("git", "-C", self.package, "init", "-q", "--template=", "-b", "main")
        visible = (
            "README.md",
            "LICENSE",
            "Einrichten.command",
            "Demo starten.command",
            "src/modul.py",
            "tests/test_modul.py",
            "tools/karte.py",
            "tools/archify-de/text.json",
            "docs/index.html",
            "docs/assets/test.svg",
            "docs/architektur/daten.json",
            "docs/NEU.md",
            ".github/workflows/check.yml",
        )
        private = (
            "Kunde A/src/modul.py",
            "Kunde A/LICENSE",
            "Kunde A/factory/Handoffs/test.md",
            ".herdr-factory/zustand/test.json",
            "src/__pycache__/modul.pyc",
            "docs/.env.local",
            "tests/debug.log",
            "tools/schluessel.pem",
            "docs/factory/Handoffs/test.md",
            "docs/privat.zip",
            "tools/Export.bundle",
        )
        for name in (*visible, *private):
            path = self.package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        paths = self.cli("git", "-C", self.package, "ls-files", "-oz", "--exclude-standard").stdout.split("\0")
        self.assertEqual(set(visible) - set(paths), set())
        self.assertEqual(set(private) & set(paths), set())

    def test_workspace_keeps_projects_named_like_source_directories_out_of_git(self):
        self.target.mkdir()
        for name in ("src", "docs", "tools", ".github", "README.md", "Kunde A"):
            project = self.target / name
            project.mkdir()
            self.cli("git", "-C", project, "init", "-q", "--template=", "-b", "main")
            (project / "privat.py").write_text("privat")
        self.cli(self.package / "hf", "einrichten", self.target)
        self.assertEqual(
            (self.target / ".gitignore").read_bytes(), (self.package / "src/arbeitsbereich.gitignore").read_bytes()
        )
        self.assertEqual(self.cli("git", "-C", self.target, "status", "--porcelain", "-uall").stdout, "")
        self.assertNotIn("160000 ", self.cli("git", "-C", self.target, "ls-files", "-s").stdout)
        self.assertEqual(self.cli("git", "-C", self.target, "add", "--dry-run", "-A").stdout, "")

    def test_direct_and_installed_starters_pass_physical_root_and_literal_arguments(self):
        self.cli(self.package / "hf", "frage", "a b", "$HOME")
        self.assertEqual(
            self.calls(self.package),
            [[str(self.package / "src/factory.py"), "--hauptordner", str(self.package), "frage", "a b", "$HOME"]],
        )
        self.cli(self.package / "hf", "einrichten", self.target)
        app = self.target / ".herdr-factory/app"
        self.assertTrue((app / "issue_bridge.py").is_file())
        self.assertFalse((app / "privat.py").exists())
        self.assertFalse((self.target / ".herdr-factory/person.json").exists())
        for part in ("LICENSE", "00-Skills/rollen.json", "00-Skills/hf-entwicklung/SKILL.md"):
            self.assertEqual((self.target / part).read_bytes(), (self.package / part).read_bytes())
        self.assertEqual(
            self.cli("git", "-C", self.target, "show", "HEAD:LICENSE").stdout, (SOURCE / "LICENSE").read_text()
        )
        self.assertTrue((self.target / ".herdr-factory/projekte").is_dir())
        self.assertTrue((self.target / ".herdr-factory/zustand").is_dir())
        self.cli(self.target / "hf", "liste")
        self.assertEqual(
            self.calls(self.target), [[str(app / "factory.py"), "--hauptordner", str(self.target), "liste"]]
        )

    def test_collision_and_git_root_fail_before_writing(self):
        for name in ("hf", "LICENSE", "00-Skills", ".herdr-factory", ".git"):
            with self.subTest(name=name):
                root = self.base / ("target-" + name)
                root.mkdir()
                (root / name).write_text("behalten")
                self.cli(self.package / "hf", "einrichten", root, fail=True)
                self.assertEqual(list(root.iterdir()), [root / name])
                self.assertEqual((root / name).read_text(), "behalten")
        (self.package / ".git").mkdir()
        self.cli(self.package / "hf", "liste", fail=True)
        self.assertFalse((self.package / "calls.txt").exists())

    def test_installer_does_not_follow_links(self):
        template = self.package / "src/arbeitsbereich.gitignore"
        template.rename(self.base / "original")
        template.symlink_to(self.base / "original")
        self.cli(self.package / "hf", "einrichten", self.target, fail=True)
        self.assertFalse(self.target.exists())
        template.unlink()
        (self.base / "original").rename(template)
        self.target.mkdir()
        (self.target / "hf").symlink_to(self.base / "missing")
        self.cli(self.package / "hf", "einrichten", self.target, fail=True)
        self.assertFalse((self.base / "missing").exists())
        (self.package / "00-Skills/hf-basis/ref").symlink_to(self.package / "src/privat.py")
        self.cli(self.package / "hf", "einrichten", self.base / "unsafe", fail=True)
        self.assertFalse((self.base / "unsafe").exists())

    def test_refuses_linked_source_tree(self):
        (self.package / "src").rename(self.base / "other")
        (self.package / "src").symlink_to(self.base / "other")
        self.cli(self.package / "hf", "liste", fail=True)
        self.assertFalse((self.package / "calls.txt").exists())

    def test_interactive_existing_folder_preserves_projects_and_delegates_choices(self):
        self.target.mkdir()
        marker = self.target / "App A"
        marker.mkdir()
        (marker / "file").write_text("kept")
        answers = [
            str(self.target),
            "provider/opus",
            "provider/sonnet",
            "",
            "App A",
            "1",
            "Anne",
            "a@example.invalid",
            "Anne",
            "App B",
            "2",
            "Ben",
            "b@example.invalid",
            "App C",
            "3",
            "Carl",
            "c@example.invalid",
            "",
        ]
        self.cli(self.package / "Einrichten.command", data="\n".join(answers) + "\n")
        self.assertEqual((marker / "file").read_text(), "kept")
        self.assertEqual(
            [call[3:] for call in self.calls(self.target)],
            [
                ["modelle", "--opus", "provider/opus", "--sonnet", "provider/sonnet"],
                ["projekt", "App A", "--autor", "Anne", "--email", "a@example.invalid", "--github", "Anne"],
                ["projekt", "App B", "--autor", "Ben", "--email", "b@example.invalid", "--lokal"],
                ["projekt", "App C", "--autor", "Carl", "--email", "c@example.invalid", "--lokal", "--neu"],
            ],
        )

    def test_dialog_can_leave_models_and_projects_unconfigured(self):
        self.cli(self.package / "hf", "einrichten", data="\n\n\n")
        self.assertFalse((self.package / "calls.txt").exists())

    def test_refuses_installation_inside_any_source_project(self):
        repo = self.base / "Quellprojekt"
        (repo / ".git").mkdir(parents=True)
        self.cli(self.package / "hf", "einrichten", repo / "intern" / "Fabrik", fail=True)
        self.assertEqual(list(repo.iterdir()), [repo / ".git"])
